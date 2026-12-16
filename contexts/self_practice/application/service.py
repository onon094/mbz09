"""self_practice 用例编排与事务边界。

本文件属于 application 层，实现设计说明书 §7.2 的五个用例：创建会话、提交作答、
历史列表、未完成列表、会话详情。职责：
- 每日限额（模块级 asyncio.Lock + 本地计数）；
- 解析请求素材（请求内联优先，其次按配置的素材源）；
- 调用出题/判分端口，校验跨上下文 JSON 契约；
- 生产者 dict ↔ 领域对象映射；
- 用 ``transaction(session)`` 包住写操作，保证「有会话必有题目」「有作答必有成绩」。

不直接依赖 FastAPI；Repository、Settings、两个生产者端口均通过构造参数注入。
"""

import asyncio
import functools
import logging
from decimal import Decimal
from typing import Any

import jsonschema
from jsonschema import ValidationError as JsonSchemaValidationError
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from contexts.self_practice.application import mappers
from contexts.self_practice.application.commands import (
    AnswerCommand,
    CreateSessionCommand,
    VideoCommand,
)
from contexts.self_practice.domain import rules
from contexts.self_practice.domain.contracts import (
    GENERATION_RESULT_SCHEMA,
    GRADING_RESULT_SCHEMA,
)
from contexts.self_practice.domain.errors import QuotaExceededError
from contexts.self_practice.domain.ports import (
    CourseContentSource,
    GradingPort,
    QuestionGenerationPort,
)
from contexts.self_practice.domain.types import (
    ContentItem,
    CreateSessionResult,
    GeneratedQuestion,
    GradeResult,
    NewAnswer,
    NewQuestion,
    NewSession,
    QuestionResult,
    QuestionView,
    SessionDetail,
    SessionSummary,
    StoredAnswer,
    StoredQuestion,
    StoredSession,
    SubmitResult,
)
from contexts.self_practice.infrastructure.repository import PracticeRepository
from contexts.self_practice.infrastructure.settings import PracticeSettings
from shared.common.exception.errors import (
    DatabaseError,
    NotFoundError,
    UpstreamError,
)
from shared.common.exception.errors import (
    ValidationError as PublicValidationError,
)
from shared.common.util.data import utc_now
from shared.common.util.ids import new_uuid
from shared.infrastructure.db.session import transaction

logger = logging.getLogger(__name__)

# 分页上限（api-contract §1）。
MAX_PAGE_SIZE = 100
# 列表默认页大小。
DEFAULT_PAGE_SIZE = 20


def _translate_database_errors(method: Any) -> Any:
    """把 SQLAlchemy 异常转成公共 DatabaseError（503）。

    参数:
        method: 被装饰的异步用例方法。

    返回:
        Callable: 包装后的方法；异常类型只改变对外契约，不吞掉业务异常。

    说明:
        公共 get_db 只负责回滚，没有全局 SQLAlchemy 异常映射；本模块在用例边界
        统一转 503 DATABASE_ERROR，避免把数据库细节暴露为 500。
    """

    @functools.wraps(method)
    async def wrapper(*args, **kwargs):
        try:
            return await method(*args, **kwargs)
        except SQLAlchemyError as exc:
            logger.exception("practice_database_error")
            raise DatabaseError() from exc

    return wrapper



class PracticeService:
    """自主练习编排服务；由 api 装配一次，每个用例接收一个 AsyncSession。"""

    def __init__(
        self,
        *,
        generation: QuestionGenerationPort,
        grading: GradingPort,
        settings: PracticeSettings,
        course_source: CourseContentSource | None = None,
    ):
        """保存注入的生产者端口、素材源与模块配置。

        参数:
            generation: 出题生产者端口。
            grading: 判分生产者端口。
            settings: 模块私有配置（限额开关、素材源、截断阈值等）。
            course_source: 课程素材源；request 模式为 None，只允许请求内联内容。

        副作用:
            初始化按学生的限额锁与按练习的提交锁字典，不访问数据库。
        """
        self.generation = generation
        self.grading = grading
        self.settings = settings
        self.course_source = course_source
        self._quota_locks: dict[str, asyncio.Lock] = {}
        self._submit_locks: dict[str, asyncio.Lock] = {}

    @_translate_database_errors
    async def create_session(
        self, session: AsyncSession, *, student_id: str, command: CreateSessionCommand
    ) -> CreateSessionResult:
        """创建练习/考试会话：限额 → 素材 → 题量 → 出题 → 单事务落库。

        参数:
            session: 当前请求的 AsyncSession。
            student_id: 来自验签 Token 的本地用户 ID，不信任请求体。
            command: 创建命令（课程、类型、videos[]）。

        返回:
            CreateSessionResult: 会话、脱敏题面与 warnings。

        异常:
            ValidationError: 条数/内容/作答形状非法（422）。
            QuotaExceededError: 当日额度用尽（429）。
            CourseContentUnavailable: 素材源不可用（502）。
            UpstreamError: 出题全部失败或结果违约（502）。

        副作用:
            写 practice_session 与 practice_question；成功即消耗当日额度。
        """
        self._validate_create_command(command)
        if not self.settings.quota_enabled:
            return await self._create_locked(session, student_id, command)
        lock = self._lock_for(student_id)
        async with lock:
            await self._check_quota(session, student_id, command.session_type)
            return await self._create_locked(session, student_id, command)

    @_translate_database_errors
    async def submit_answers(
        self,
        session: AsyncSession,
        *,
        student_id: str,
        practice_id: str,
        answers: list[AnswerCommand],
    ) -> SubmitResult:
        """提交作答：归属校验 → 幂等 → 形状校验 → 判分 → 单事务写回。

        参数:
            session: 当前请求的 AsyncSession。
            student_id: 当前学生 ID。
            practice_id: 练习 ID。
            answers: 提交的作答数组。

        返回:
            SubmitResult: 总分、正确数与逐题结果（含答案、解析）。

        异常:
            NotFoundError: 会话不存在、不属于本人，或旧 in_progress 已被替换（404）。
            ValidationError: 作答形状非法（422）。
            UpstreamError: 判分结果不符合契约（502）。

        副作用:
            写 practice_answer 并回填会话；已提交会话直接返回既有成绩，不再调用模型。
        """
        # 同一练习的并发提交在进程内串行：后到者会看到 submitted 并直接返回既有成绩，
        # 避免重复调用模型或触发作答唯一约束冲突。多进程部署仍由数据库唯一约束兜底。
        lock = self._submit_lock_for(practice_id)
        async with lock:
            return await self._submit_locked(
                session,
                student_id=student_id,
                practice_id=practice_id,
                answers=answers,
            )

    async def _submit_locked(
        self,
        session: AsyncSession,
        *,
        student_id: str,
        practice_id: str,
        answers: list[AnswerCommand],
    ) -> SubmitResult:
        """在提交锁内执行判分与落库。

        参数:
            session: 当前请求的 AsyncSession。
            student_id: 当前学生 ID。
            practice_id: 练习 ID。
            answers: 提交的作答数组。

        返回:
            SubmitResult: 判分结果。

        异常:
            NotFoundError/ValidationError/UpstreamError: 见 submit_answers。
        """
        repository = PracticeRepository(session)
        stored = await repository.get_session(practice_id, student_id)
        if stored is None:
            raise NotFoundError("练习不存在")
        await self._ensure_active_in_progress(repository, stored, student_id)
        questions = await repository.list_questions(practice_id)
        if stored.status == "submitted":
            existing = await repository.list_answers(practice_id, student_id)
            return self._build_submit_result(stored, questions, existing)

        normalized = self._normalize_answers(questions, answers)
        payload = await self.grading.grade(self._build_grade_request(questions, normalized))
        self._validate_payload(payload, GRADING_RESULT_SCHEMA, "判分结果不符合契约")
        results = self._parse_grade_results(questions, payload)
        records = self._build_answer_records(
            practice_id, student_id, questions, normalized, results
        )
        total_score = rules.sum_scores([item.score for item in results])
        correct_count = sum(1 for item in results if item.is_correct is True)
        submitted_at = utc_now()
        try:
            async with transaction(session):
                await repository.save_answers(records)
                await repository.update_session_score(practice_id, total_score, submitted_at)
        except IntegrityError:
            # 多进程并发提交时唯一约束可能先被另一请求写入；事务回滚后重新读取，
            # 若已提交则按幂等路径返回既有成绩，否则继续抛给公共异常映射。
            refreshed = await repository.get_session(practice_id, student_id)
            if refreshed is not None and refreshed.status == "submitted":
                existing = await repository.list_answers(practice_id, student_id)
                return self._build_submit_result(refreshed, questions, existing)
            raise
        logger.info(
            "practice_submit_complete",
            extra={
                "practice_id": practice_id,
                "question_count": len(questions),
                "correct_count": correct_count,
                "manual_review": sum(
                    1 for item in results if item.grading_status == "manual_review"
                ),
            },
        )
        return SubmitResult(
            practice_id=practice_id,
            total_score=total_score,
            full_score=stored.full_score,
            question_count=len(questions),
            correct_count=correct_count,
            results=[mappers.question_result(question, result) for question, result in zip(questions, results, strict=False)],
        )

    @_translate_database_errors
    async def list_history(
        self,
        session: AsyncSession,
        *,
        student_id: str,
        session_type: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[SessionSummary], int]:
        """分页查询已提交会话。

        参数:
            session: 当前请求的 AsyncSession。
            student_id: 当前学生 ID。
            session_type: 可选 practice/chapter_exam 过滤。
            page: 页码，从 1 开始。
            page_size: 每页条数，1–100。

        返回:
            tuple[list[SessionSummary], int]: 当前页摘要与总条数。

        异常:
            ValidationError: 分页参数或会话类型非法（422）。
        """
        if page < 1 or not 1 <= page_size <= MAX_PAGE_SIZE:
            raise PublicValidationError("分页参数不合法", details={"field": "page/page_size"})
        if session_type is not None and session_type not in {"practice", "chapter_exam"}:
            raise PublicValidationError(
                "session_type 只能是 practice 或 chapter_exam",
                details={"field": "session_type"},
            )
        repository = PracticeRepository(session)
        return await repository.list_sessions(
            student_id, session_type, offset=(page - 1) * page_size, limit=page_size
        )

    @_translate_database_errors
    async def list_in_progress(
        self, session: AsyncSession, *, student_id: str
    ) -> list[SessionSummary]:
        """查询当前学生每种类型唯一有效的未完成会话。

        参数:
            session: 当前请求的 AsyncSession。
            student_id: 当前学生 ID。

        返回:
            list[SessionSummary]: 每种类型最多一条；最新一条已提交时该类型不返回。

        说明:
            新旧判定按该学生该类型全部会话（含已提交）的 started_at 取最新一条。
            这样最新会话提交后，更早的 in_progress 不会重新出现在未完成列表里。
        """
        repository = PracticeRepository(session)
        summaries = await repository.list_in_progress(student_id)
        # 每种类型最新会话 ID；不在白名单内的 in_progress 都视为已被替换。
        latest_ids = {
            session_type: await repository.latest_session_id(student_id, session_type)
            for session_type in ("practice", "chapter_exam")
        }
        return [
            summary
            for summary in summaries
            if latest_ids.get(summary.session_type) == summary.practice_id
        ]

    async def _ensure_active_in_progress(
        self,
        repository: PracticeRepository,
        stored: StoredSession,
        student_id: str,
    ) -> None:
        """确认未完成会话没有被更新会话替换。

        参数:
            repository: 当前请求的仓储。
            stored: 已按归属查到的会话快照。
            student_id: 当前学生 ID。

        返回:
            无；未完成且仍是最新会话时直接返回。

        异常:
            NotFoundError: 该 in_progress 会话已被更新会话替换（404）。

        说明:
            已提交会话不受此限制，仍可查看结果与回顾。用“该类型全部会话的最新一条”
            而不是“最新一条 in_progress”，避免最新会话提交后旧会话重新变为可继续。
        """
        if stored.status != "in_progress":
            return
        latest_id = await repository.latest_session_id(student_id, stored.session_type)
        if latest_id != stored.practice_id:
            raise NotFoundError("练习不存在")

    @_translate_database_errors
    async def get_session_detail(
        self, session: AsyncSession, *, student_id: str, practice_id: str
    ) -> SessionDetail:
        """查询会话详情；不存在、越权或已被替换统一 404。

        参数:
            session: 当前请求的 AsyncSession。
            student_id: 当前学生 ID。
            practice_id: 练习 ID。

        返回:
            SessionDetail: 会话、题目、作答与聚合计数。

        异常:
            NotFoundError: 会话不存在、不属于本人，或旧 in_progress 已被替换（404）。
        """
        repository = PracticeRepository(session)
        stored = await repository.get_session(practice_id, student_id)
        if stored is None:
            raise NotFoundError("练习不存在")
        await self._ensure_active_in_progress(repository, stored, student_id)
        questions = await repository.list_questions(practice_id)
        answers = await repository.list_answers(practice_id, student_id)
        return SessionDetail(
            session=stored,
            questions=questions,
            answers=answers,
            question_count=len(questions),
            correct_count=sum(1 for answer in answers if answer.is_correct is True),
        )

    def _validate_create_command(self, command: CreateSessionCommand) -> None:
        """校验课程与素材条数。

        参数:
            command: 创建命令。

        返回:
            无。

        异常:
            ValidationError: 课程字段为空、练习条数为 0、考试显式传了空数组等。
        """
        if not command.course_id.strip():
            raise PublicValidationError("course_id 不能为空", details={"field": "course_id"})
        if not command.course_title.strip():
            raise PublicValidationError(
                "course_title 不能为空", details={"field": "course_title"}
            )
        if command.session_type == "practice":
            rules.validate_item_count("practice", len(command.videos))
            return
        if command.videos:
            rules.validate_item_count("chapter_exam", len(command.videos))

    async def _create_locked(
        self, session: AsyncSession, student_id: str, command: CreateSessionCommand
    ) -> CreateSessionResult:
        """限额锁内执行素材解析、出题与落库。

        参数:
            session: 当前请求的 AsyncSession。
            student_id: 当前学生 ID。
            command: 创建命令。

        返回:
            CreateSessionResult: 创建结果。

        异常:
            ValidationError/CourseContentUnavailable/UpstreamError: 见 create_session。
        """
        items = await self._resolve_content_items(command)
        prepared, warnings = rules.prepare_items(
            items,
            command.session_type,
            max_context_chars=self.settings.max_context_chars,
            practice_item_max_chars=self.settings.practice_item_max_chars,
            exam_summary_max_chars=self.settings.exam_summary_max_chars,
        )
        if command.session_type == "chapter_exam":
            expected = self.settings.exam_expected_item_count
            if len(prepared) != expected:
                # 期望条数只提示不阻断（§7.3.2）：老师可能按实际章节视频数组卷。
                warnings.append(f"exam_item_count_mismatch: {len(prepared)}/{expected}")
        # 题量按素材正文/摘要字符数统计，不含分节标题，保证 1499/1500 边界可预期。
        total_chars = sum(
            len(rules.context_text(item, command.session_type)) for item in prepared
        )
        counts = self._plan_counts(total_chars, command.session_type)
        # 同一学生同一课程最近出过的题干，用于避免重新出题只换说法。
        avoid_stems = await PracticeRepository(session).list_recent_question_stems(
            student_id=student_id,
            course_id=command.course_id,
            session_type=command.session_type,
        )
        valid, generation_warnings = await self._generate_questions(
            prepared, command, counts, avoid_stems
        )
        warnings.extend(generation_warnings)
        return await self._persist_created(
            session,
            student_id,
            command,
            prepared,
            valid,
            total_chars,
            warnings,
        )

    async def _generate_questions(
        self,
        prepared: list[ContentItem],
        command: CreateSessionCommand,
        counts: dict[str, int],
        avoid_stems: list[str] | None = None,
    ) -> tuple[list[GeneratedQuestion], list[str]]:
        """调用出题端口并做契约/结构兜底校验。

        参数:
            prepared: 已清洗截断的素材条目。
            command: 创建命令。
            counts: 题量计划。
            avoid_stems: 最近出过的题干，提示模型不要简单改写重复。

        返回:
            tuple[list[GeneratedQuestion], list[str]]: 合法题目与生产者 warnings。

        异常:
            UpstreamError: 结果不符合契约，或没有任何可用题目。
        """
        payload = await self.generation.generate(
            {
                "mode": command.session_type,
                "course_id": command.course_id,
                "chapter_id": command.chapter_id,
                "counts": counts,
                "items": [
                    {
                        "video_id": item.video_id,
                        "chapter_id": item.chapter_id,
                        "title": item.title,
                        "content": item.content,
                        "summary": item.summary,
                        "duration_seconds": item.duration_seconds,
                    }
                    for item in prepared
                ],
                "avoid_stems": list(avoid_stems or []),
            }
        )
        self._validate_payload(payload, GENERATION_RESULT_SCHEMA, "出题结果不符合契约")
        warnings = [str(item) for item in payload.get("warnings") or []]
        valid: list[GeneratedQuestion] = []
        for question in mappers.parse_generated_questions(payload):
            if rules.validate_generated_question(
                question.question_type, question.content, question.reference_answer
            ):
                valid.append(question)
            else:
                warnings.append("invalid_question_dropped")
        if not valid:
            raise UpstreamError("出题模型未返回可用题目")
        return valid, warnings

    async def _persist_created(
        self,
        session: AsyncSession,
        student_id: str,
        command: CreateSessionCommand,
        prepared: list[ContentItem],
        valid: list[GeneratedQuestion],
        total_chars: int,
        warnings: list[str],
    ) -> CreateSessionResult:
        """在单事务内写入会话与题目，并构造脱敏响应。

        参数:
            session: 当前请求的 AsyncSession。
            student_id: 当前学生 ID。
            command: 创建命令。
            prepared: 已清洗截断的素材条目。
            valid: 已校验的题目。
            total_chars: 用于日志的素材字符数。
            warnings: 已收集的 warnings。

        返回:
            CreateSessionResult: 会话、脱敏题面与去重后的 warnings。

        异常:
            UpstreamError: 单题满分非法。
        """
        practice_id = new_uuid()
        started_at = utc_now()
        new_questions, total_full_score = self._build_question_rows(practice_id, valid)
        stored = StoredSession(
            practice_id=practice_id,
            student_id=student_id,
            course_id=command.course_id,
            course_title=command.course_title,
            video_ids=[item.video_id for item in prepared],
            session_type=command.session_type,
            status="in_progress",
            started_at=started_at,
            submitted_at=None,
            total_score=None,
            full_score=total_full_score,
        )
        new_session = NewSession(
            practice_id=practice_id,
            student_id=student_id,
            course_id=command.course_id,
            course_title=command.course_title,
            video_ids=stored.video_ids,
            session_type=command.session_type,
            full_score=total_full_score,
            started_at=started_at,
        )
        async with transaction(session):
            await PracticeRepository(session).add_session_with_questions(
                new_session, new_questions
            )
        logger.info(
            "practice_create_complete",
            extra={
                "practice_id": practice_id,
                "session_type": command.session_type,
                "item_count": len(prepared),
                "total_chars": total_chars,
                "generated": len(new_questions),
                "warnings": len(warnings),
            },
        )
        views = [
            QuestionView(
                question_id=question.question_id,
                sort_order=question.sort_order,
                question_type=question.question_type,
                content=question.content,
                full_score=question.full_score,
            )
            for question in new_questions
        ]
        return CreateSessionResult(
            session=stored,
            questions=views,
            warnings=_dedupe_warnings(warnings),
        )

    def _build_question_rows(
        self, practice_id: str, valid: list[GeneratedQuestion]
    ) -> tuple[list[NewQuestion], Decimal]:
        """把生成题目转成待插入行，并计算整卷满分。

        参数:
            practice_id: 新会话 ID。
            valid: 已校验题目。

        返回:
            tuple[list[NewQuestion], Decimal]: 待插入题目与满分合计。

        异常:
            UpstreamError: 单题满分无法转 Decimal。
        """
        rows: list[NewQuestion] = []
        total_full_score = Decimal("0.00")
        for sort_order, question in enumerate(valid, start=1):
            try:
                full_score = rules.to_decimal(question.full_score)
            except ValueError as exc:
                raise UpstreamError("出题结果满分非法") from exc
            total_full_score += full_score
            rows.append(
                NewQuestion(
                    question_id=new_uuid(),
                    practice_id=practice_id,
                    video_id=question.video_id,
                    chapter_id=question.chapter_id,
                    question_type=question.question_type,
                    content=question.content,
                    reference_answer=question.reference_answer,
                    explanation=question.explanation,
                    full_score=full_score,
                    sort_order=sort_order,
                )
            )
        return rows, total_full_score

    async def _resolve_content_items(
        self, command: CreateSessionCommand
    ) -> list[ContentItem]:
        """按「请求内联优先」解析素材。

        参数:
            command: 创建命令。

        返回:
            list[ContentItem]: 原始素材条目（尚未清洗/截断）。

        异常:
            ValidationError: 请求模式无内容，或所选 video_id 不在课程素材中。
            CourseContentUnavailable: 素材源不可用。
        """
        inline_present = any(
            (video.course_document or "").strip() or (video.summary or "").strip()
            for video in command.videos
        )
        if inline_present:
            return [self._inline_item(command, video) for video in command.videos]
        if self.course_source is None:
            raise PublicValidationError(
                "未提供课程内容，且当前 COURSE_SOURCE=request",
                details={"field": "videos.course_document"},
            )
        fetched = await self.course_source.fetch(command.course_id)
        by_video_id = {
            str(item.get("video_id")): item for item in fetched if item.get("video_id")
        }
        if command.videos:
            missing = [
                video.video_id for video in command.videos if video.video_id not in by_video_id
            ]
            if missing:
                raise PublicValidationError(
                    "所选视频不属于该课程或素材已失效",
                    details={"field": "videos.video_id", "missing": missing},
                )
            return [
                self._merge_item(command, video, by_video_id[video.video_id])
                for video in command.videos
            ]
        # 考试可省略 videos：取该课程全部素材。
        return [self._source_item(command, item) for item in fetched]

    def _inline_item(self, command: CreateSessionCommand, video: VideoCommand) -> ContentItem:
        """把请求内联视频转成素材条目。

        参数:
            command: 创建命令，提供章节兜底。
            video: 请求中的视频。

        返回:
            ContentItem: 素材条目。
        """
        return ContentItem(
            video_id=video.video_id,
            chapter_id=video.chapter_id or command.chapter_id,
            title=video.title or video.video_id,
            content=video.course_document or "",
            summary=video.summary or "",
            duration_seconds=video.duration_seconds,
        )

    def _merge_item(
        self, command: CreateSessionCommand, video: VideoCommand, source: dict[str, Any]
    ) -> ContentItem:
        """合并请求元数据与素材源内容；请求内联字段优先。

        参数:
            command: 创建命令，提供章节兜底。
            video: 请求中的视频（可能只带 video_id）。
            source: 素材源返回的标准化条目。

        返回:
            ContentItem: 合并后的素材条目。
        """
        return ContentItem(
            video_id=video.video_id,
            chapter_id=video.chapter_id or source.get("chapter_id") or command.chapter_id,
            title=video.title or source.get("title") or video.video_id,
            content=(video.course_document or source.get("content") or ""),
            summary=(video.summary or source.get("summary") or ""),
            duration_seconds=video.duration_seconds
            if video.duration_seconds is not None
            else source.get("duration_seconds"),
        )

    def _source_item(self, command: CreateSessionCommand, source: dict[str, Any]) -> ContentItem:
        """把素材源条目转成领域对象。

        参数:
            command: 创建命令，提供章节兜底。
            source: 素材源返回的标准化条目。

        返回:
            ContentItem: 素材条目。
        """
        return ContentItem(
            video_id=str(source.get("video_id") or ""),
            chapter_id=source.get("chapter_id") or command.chapter_id,
            title=str(source.get("title") or source.get("video_id") or ""),
            content=str(source.get("content") or ""),
            summary=str(source.get("summary") or ""),
            duration_seconds=source.get("duration_seconds"),
        )

    def _plan_counts(self, total_chars: int, mode: str) -> dict[str, int]:
        """调用出题端口计算题量并校验返回结构。

        参数:
            total_chars: 合并上下文总字符数。
            mode: practice 或 chapter_exam。

        返回:
            dict[str, int]: 含五个键的题量计划。

        异常:
            UpstreamError: 生产者返回非法题量。
        """
        try:
            plan = self.generation.plan_counts(total_chars, mode)
            values = {
                key: int(plan[key])
                for key in ("indefinite", "essay", "code", "scenario", "total")
            }
        except (KeyError, TypeError, ValueError) as exc:
            raise UpstreamError("出题题量计划不符合契约") from exc
        if any(value < 0 for value in values.values()):
            raise UpstreamError("出题题量计划不能为负数")
        if values["total"] != sum(values[key] for key in ("indefinite", "essay", "code", "scenario")):
            raise UpstreamError("出题题量计划 total 不一致")
        return values

    async def _check_quota(
        self, session: AsyncSession, student_id: str, session_type: str
    ) -> None:
        """校验当日限额；拿锁后重查再写由调用方保证。

        参数:
            session: 当前请求的 AsyncSession。
            student_id: 当前学生 ID。
            session_type: practice 或 chapter_exam。

        返回:
            无。

        异常:
            QuotaExceededError: 当日次数已达上限（429）。
        """
        limit = rules.quota_limit(session_type)
        now = utc_now()
        start, end = rules.quota_window(now)
        quota_date = rules.shanghai_today(now).isoformat()
        repository = PracticeRepository(session)
        reset_at = await repository.quota_reset_at(student_id, session_type, quota_date)
        # 重置只影响额度口径：重置前已生成的会话仍保留，但不再计入今日已用次数。
        count_start = max(start, reset_at) if reset_at is not None else start
        count = await repository.count_by_day(
            student_id, session_type, count_start, end
        )
        if count >= limit:
            label = "练习" if session_type == "practice" else "考试"
            raise QuotaExceededError(
                f"今日{label}次数已用完",
                details={"limit": limit, "used": count, "session_type": session_type},
            )

    def _lock_for(self, student_id: str) -> asyncio.Lock:
        """取得某学生的限额锁；同一学生并发创建串行执行。

        参数:
            student_id: 学生 ID。

        返回:
            asyncio.Lock: 该学生的锁实例。
        """
        lock = self._quota_locks.get(student_id)
        if lock is None:
            lock = asyncio.Lock()
            self._quota_locks[student_id] = lock
        return lock

    def _submit_lock_for(self, practice_id: str) -> asyncio.Lock:
        """取得某练习的提交锁；同一练习并发提交串行执行。

        参数:
            practice_id: 练习 ID。

        返回:
            asyncio.Lock: 该练习的锁实例。
        """
        lock = self._submit_locks.get(practice_id)
        if lock is None:
            lock = asyncio.Lock()
            self._submit_locks[practice_id] = lock
        return lock

    def _normalize_answers(
        self, questions: list[StoredQuestion], answers: list[AnswerCommand]
    ) -> dict[str, Any]:
        """校验并归一化作答；缺答补空结构，多答/未知题忽略。

        参数:
            questions: 当前练习的全部题目。
            answers: 学生提交的作答数组。

        返回:
            dict[str, Any]: question_id → 归一化作答。

        异常:
            ValidationError: 同一题重复提交或作答形状不符（422）。
        """
        question_map = {question.question_id: question for question in questions}
        normalized: dict[str, Any] = {}
        for answer in answers:
            if answer.question_id not in question_map:
                # 多答忽略：不阻断整单，也不写入非本练习题目。
                continue
            if answer.question_id in normalized:
                raise PublicValidationError(
                    "同一题目不能重复提交作答",
                    details={"field": "answers.question_id", "question_id": answer.question_id},
                )
            question = question_map[answer.question_id]
            normalized[answer.question_id] = rules.normalize_answer_content(
                question.question_type, answer.answer_content
            )
        for question in questions:
            normalized.setdefault(
                question.question_id, rules.empty_answer_content(question.question_type)
            )
        return normalized

    def _build_grade_request(
        self, questions: list[StoredQuestion], normalized: dict[str, Any]
    ) -> dict[str, Any]:
        """组装判分请求（题目含参考答案，作答含缺答空结构）。

        参数:
            questions: 当前练习题目。
            normalized: question_id → 归一化作答。

        返回:
            dict[str, Any]: 符合判分请求 Schema 的 dict。
        """
        return {
            "items": [
                {
                    "question_id": question.question_id,
                    "question_type": question.question_type,
                    "content": question.content,
                    "reference_answer": question.reference_answer,
                    "full_score": float(question.full_score),
                }
                for question in questions
            ],
            "answers": [
                {
                    "question_id": question.question_id,
                    "answer_content": normalized[question.question_id],
                }
                for question in questions
            ],
        }

    def _parse_grade_results(
        self, questions: list[StoredQuestion], payload: dict[str, Any]
    ) -> list[GradeResult]:
        """把判分结果按题目顺序对齐并做兜底校验。

        参数:
            questions: 当前练习题目。
            payload: 已通过 Schema 校验的判分结果。

        返回:
            list[GradeResult]: 与题目同序的判分结果。

        说明:
            manual_review 强制 score/is_correct 为 None；缺失结果按人工复核处理，
            绝不补 0 分。
        """
        by_id = {item["question_id"]: item for item in payload["results"]}
        results: list[GradeResult] = []
        for question in questions:
            raw = by_id.get(question.question_id)
            if raw is None:
                results.append(self._manual_review(question))
                continue
            if raw["grading_status"] != "graded":
                results.append(self._manual_review(question, raw.get("feedback")))
                continue
            score_value = raw.get("score")
            is_correct = raw.get("is_correct")
            if score_value is None or is_correct is None:
                results.append(self._manual_review(question))
                continue
            try:
                score = self._clamp_score(rules.to_decimal(score_value), question.full_score)
            except ValueError:
                results.append(self._manual_review(question))
                continue
            results.append(
                GradeResult(
                    question_id=question.question_id,
                    is_correct=bool(is_correct),
                    score=score,
                    feedback=raw.get("feedback"),
                    grading_status="graded",
                )
            )
        return results

    def _manual_review(
        self, question: StoredQuestion, feedback: str | None = None
    ) -> GradeResult:
        """构造人工复核结果，分数与正确性保持 null。

        参数:
            question: 对应题目。
            feedback: 生产者反馈，可空。

        返回:
            GradeResult: grading_status=manual_review。
        """
        return GradeResult(
            question_id=question.question_id,
            is_correct=None,
            score=None,
            feedback=feedback or "AI 批改暂不可用，已转人工复核",
            grading_status="manual_review",
        )

    def _clamp_score(self, score: Decimal, full_score: Decimal) -> Decimal:
        """把分数裁剪到 [0, full_score]。

        参数:
            score: 判分结果分数。
            full_score: 单题满分。

        返回:
            Decimal: 合法分数。
        """
        return min(max(score, Decimal("0.00")), full_score)

    def _build_answer_records(
        self,
        practice_id: str,
        student_id: str,
        questions: list[StoredQuestion],
        normalized: dict[str, Any],
        results: list[GradeResult],
    ) -> list[NewAnswer]:
        """把判分结果转成待写入的作答记录。

        参数:
            practice_id: 练习 ID。
            student_id: 学生 ID。
            questions: 题目列表。
            normalized: 归一化作答。
            results: 与题目同序的判分结果。

        返回:
            list[NewAnswer]: 每题一条作答记录。
        """
        answered_at = utc_now()
        records: list[NewAnswer] = []
        for question, result in zip(questions, results, strict=False):
            records.append(
                NewAnswer(
                    answer_id=new_uuid(),
                    practice_id=practice_id,
                    question_id=question.question_id,
                    student_id=student_id,
                    answer_content=normalized[question.question_id],
                    is_correct=result.is_correct,
                    score=result.score,
                    feedback=result.feedback,
                    grading_status=result.grading_status,
                    answered_at=answered_at,
                )
            )
        return records

    def _build_submit_result(
        self,
        stored: StoredSession,
        questions: list[StoredQuestion],
        answers: list[StoredAnswer],
    ) -> SubmitResult:
        """已提交会话的幂等返回：用既有作答重建响应，不调用模型。

        参数:
            stored: 会话快照。
            questions: 题目列表。
            answers: 已落库作答。

        返回:
            SubmitResult: 与首次提交一致的成绩结构。
        """
        answer_map = {answer.question_id: answer for answer in answers}
        results: list[QuestionResult] = []
        correct_count = 0
        for question in questions:
            answer = answer_map.get(question.question_id)
            if answer is None:
                grade_result = self._manual_review(question)
            else:
                grade_result = GradeResult(
                    question_id=question.question_id,
                    is_correct=answer.is_correct,
                    score=answer.score,
                    feedback=answer.feedback,
                    grading_status=answer.grading_status,
                )
            if grade_result.is_correct is True:
                correct_count += 1
            results.append(mappers.question_result(question, grade_result))
        return SubmitResult(
            practice_id=stored.practice_id,
            total_score=stored.total_score,
            full_score=stored.full_score,
            question_count=len(questions),
            correct_count=correct_count,
            results=results,
        )

    def _validate_payload(
        self, payload: dict[str, Any], schema: dict[str, Any], message: str
    ) -> None:
        """用 JSON Schema 校验跨上下文结果。

        参数:
            payload: 生产者返回的 dict。
            schema: 权威副本 Schema。
            message: 校验失败时的安全提示。

        返回:
            无。

        异常:
            UpstreamError: 结构不符合契约。
        """
        try:
            jsonschema.validate(instance=payload, schema=schema)
        except JsonSchemaValidationError as exc:
            raise UpstreamError(message) from exc


def _dedupe_warnings(warnings: list[str]) -> list[str]:
    """去重 warning 并保持首次出现顺序。

    参数:
        warnings: 原始告警列表。

    返回:
        list[str]: 去重后的告警。
    """
    seen: set[str] = set()
    unique: list[str] = []
    for warning in warnings:
        if warning in seen:
            continue
        seen.add(warning)
        unique.append(warning)
    return unique
