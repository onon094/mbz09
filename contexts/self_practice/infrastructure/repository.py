"""self_practice 异步仓储。

本文件属于 self_practice 的 infrastructure 层：只导入集中 ORM（shared.infrastructure.
db.models 的 practice 三表），负责查询、写入与 ORM → 领域对象映射。仓储只 ``flush``，
不 ``commit``；事务边界由 application 用例通过 ``transaction(session)`` 控制。
"""

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from contexts.self_practice.domain.types import (
    NewAnswer,
    NewQuestion,
    NewSession,
    SessionSummary,
    StoredAnswer,
    StoredQuestion,
    StoredSession,
)
from shared.infrastructure.db.models import (
    PracticeAnswer,
    PracticeQuestion,
    PracticeQuotaReset,
    PracticeSession,
)


def _decimal(value: object) -> Decimal | None:
    """把数据库 Numeric 值转成两位小数 Decimal。

    参数:
        value: 数据库返回的 Decimal/float/None。

    返回:
        Decimal | None: 两位小数金额；None 原样返回。
    """
    if value is None:
        return None
    return Decimal(str(value)).quantize(Decimal("0.01"))


def _session_from_row(row: PracticeSession) -> StoredSession:
    """把 ORM 会话映射为领域快照。

    参数:
        row: practice_session ORM 行。

    返回:
        StoredSession: 应用层可读的领域对象。
    """
    return StoredSession(
        practice_id=row.practice_id,
        student_id=row.student_id,
        course_id=row.course_id,
        course_title=row.course_title,
        video_ids=list(row.video_ids or []),
        session_type=row.session_type,
        status=row.status,
        started_at=row.started_at,
        submitted_at=row.submitted_at,
        total_score=_decimal(row.total_score),
        full_score=_decimal(row.full_score) or Decimal("0.00"),
    )


def _question_from_row(row: PracticeQuestion) -> StoredQuestion:
    """把 ORM 题目映射为领域快照。

    参数:
        row: practice_question ORM 行。

    返回:
        StoredQuestion: 含参考答案的领域对象，只能在服务端使用。
    """
    return StoredQuestion(
        question_id=row.question_id,
        practice_id=row.practice_id,
        video_id=row.video_id,
        chapter_id=row.chapter_id,
        question_type=row.question_type,
        content=dict(row.content or {}),
        reference_answer=dict(row.reference_answer or {}),
        explanation=row.explanation,
        full_score=_decimal(row.full_score) or Decimal("0.00"),
        sort_order=row.sort_order,
        status=row.status,
    )


def _answer_from_row(row: PracticeAnswer) -> StoredAnswer:
    """把 ORM 作答映射为领域快照。

    参数:
        row: practice_answer ORM 行。

    返回:
        StoredAnswer: 应用层可读的领域对象。
    """
    return StoredAnswer(
        answer_id=row.answer_id,
        practice_id=row.practice_id,
        question_id=row.question_id,
        student_id=row.student_id,
        answer_content=row.answer_content,
        is_correct=row.is_correct,
        score=_decimal(row.score),
        feedback=row.feedback,
        grading_status=row.grading_status,
        answered_at=row.answered_at,
    )


class PracticeRepository:
    """practice 三表的异步仓储；每个请求/用例一个实例。"""

    def __init__(self, session: AsyncSession):
        """保存当前 AsyncSession。

        参数:
            session: 公共 get_db 提供的异步会话，事务由用例控制。
        """
        self.session = session

    async def add_session_with_questions(
        self, new_session: NewSession, questions: list[NewQuestion]
    ) -> None:
        """插入会话与全部题目（同一事务，绝不单独 commit）。

        参数:
            new_session: 待插入的会话字段。
            questions: 待插入题目，sort_order 从 1 连续递增。

        返回:
            无。

        副作用:
            写入 practice_session / practice_question 并 flush。
        """
        self.session.add(
            PracticeSession(
                practice_id=new_session.practice_id,
                student_id=new_session.student_id,
                course_id=new_session.course_id,
                course_title=new_session.course_title,
                video_ids=new_session.video_ids,
                session_type=new_session.session_type,
                status=new_session.status,
                started_at=new_session.started_at,
                full_score=new_session.full_score,
            )
        )
        # 集中 ORM 未声明 relationship，UoW 不保证按外键先插父表；显式 flush 父行，
        # 保证 SQLite 外键检查下 practice_question 能引用到 practice_session。
        await self.session.flush()
        self.session.add_all(
            [
                PracticeQuestion(
                    question_id=question.question_id,
                    practice_id=question.practice_id,
                    video_id=question.video_id,
                    chapter_id=question.chapter_id,
                    question_type=question.question_type,
                    content=question.content,
                    reference_answer=question.reference_answer,
                    explanation=question.explanation,
                    status=question.status,
                    full_score=question.full_score,
                    sort_order=question.sort_order,
                )
                for question in questions
            ]
        )
        await self.session.flush()

    async def get_session(self, practice_id: str, student_id: str) -> StoredSession | None:
        """按 practice_id 与 student_id 查会话，自带归属校验。

        参数:
            practice_id: 练习 ID。
            student_id: 当前登录学生 ID；不属于本人时返回 None（统一 404）。

        返回:
            StoredSession | None: 会话快照或 None。
        """
        # 查 practice_session：主键 + 学生归属，避免先查后判泄露他人会话是否存在。
        row = await self.session.scalar(
            select(PracticeSession).where(
                PracticeSession.practice_id == practice_id,
                PracticeSession.student_id == student_id,
            )
        )
        return _session_from_row(row) if row is not None else None

    async def list_questions(self, practice_id: str) -> list[StoredQuestion]:
        """按 sort_order 取某练习的全部题目。

        参数:
            practice_id: 练习 ID。

        返回:
            list[StoredQuestion]: 题目快照，顺序从 1 开始。
        """
        rows = (
            await self.session.scalars(
                select(PracticeQuestion)
                .where(PracticeQuestion.practice_id == practice_id)
                .order_by(PracticeQuestion.sort_order)
            )
        ).all()
        return [_question_from_row(row) for row in rows]

    async def list_recent_question_stems(
        self,
        student_id: str,
        course_id: str,
        session_type: str,
        limit: int = 20,
    ) -> list[str]:
        """取最近出过的题干，供重新出题时避免简单换说法重复。

        参数:
            student_id: 学生 ID。
            course_id: 课程 ID。
            session_type: practice 或 chapter_exam。
            limit: 最多返回多少条，默认 20。

        返回:
            list[str]: 去空白、去空的题干，按最近会话优先、题目顺序排列。
        """
        rows = (
            await self.session.execute(
                select(PracticeQuestion.content)
                .join(
                    PracticeSession,
                    PracticeQuestion.practice_id == PracticeSession.practice_id,
                )
                .where(
                    PracticeSession.student_id == student_id,
                    PracticeSession.course_id == course_id,
                    PracticeSession.session_type == session_type,
                )
                .order_by(
                    PracticeSession.started_at.desc(),
                    PracticeQuestion.sort_order,
                )
                .limit(limit)
            )
        ).all()

        stems: list[str] = []
        for (content,) in rows:
            stem = content.get("stem") if isinstance(content, dict) else None
            if isinstance(stem, str) and stem.strip():
                stems.append(stem.strip()[:200])
        return stems

    async def list_answers(self, practice_id: str, student_id: str) -> list[StoredAnswer]:
        """取某学生在该练习下的全部作答。

        参数:
            practice_id: 练习 ID。
            student_id: 学生 ID。

        返回:
            list[StoredAnswer]: 作答快照，按作答时间升序。
        """
        rows = (
            await self.session.scalars(
                select(PracticeAnswer)
                .where(
                    PracticeAnswer.practice_id == practice_id,
                    PracticeAnswer.student_id == student_id,
                )
                .order_by(PracticeAnswer.answered_at)
            )
        ).all()
        return [_answer_from_row(row) for row in rows]

    async def save_answers(self, answers: list[NewAnswer]) -> None:
        """插入全部作答记录并 flush。

        参数:
            answers: 待插入作答；每题一条，包括缺答补 0 分的记录。

        返回:
            无。

        副作用:
            写入 practice_answer；由用例事务统一提交。
        """
        self.session.add_all(
            [
                PracticeAnswer(
                    answer_id=answer.answer_id,
                    practice_id=answer.practice_id,
                    question_id=answer.question_id,
                    student_id=answer.student_id,
                    answer_content=answer.answer_content,
                    is_correct=answer.is_correct,
                    score=answer.score,
                    feedback=answer.feedback,
                    grading_status=answer.grading_status,
                    answered_at=answer.answered_at,
                )
                for answer in answers
            ]
        )
        await self.session.flush()

    async def update_session_score(
        self, practice_id: str, total_score: Decimal | None, submitted_at: datetime
    ) -> None:
        """回填会话总分、提交时间与状态。

        参数:
            practice_id: 练习 ID。
            total_score: 已判分题目得分之和；全部待复核时为 None。
            submitted_at: 提交时间，timezone-aware。

        返回:
            无。

        副作用:
            更新 practice_session 的 total_score/submitted_at/status。
        """
        await self.session.execute(
            update(PracticeSession)
            .where(PracticeSession.practice_id == practice_id)
            .values(total_score=total_score, submitted_at=submitted_at, status="submitted")
        )
        await self.session.flush()

    async def count_by_day(
        self, student_id: str, session_type: str, start: datetime, end: datetime
    ) -> int:
        """统计某学生某类型在自然日内的会话数（含 in_progress）。

        参数:
            student_id: 学生 ID。
            session_type: practice 或 chapter_exam。
            start: UTC 起点（含）。
            end: UTC 终点（不含）。

        返回:
            int: 会话条数，用于每日限额。
        """
        total = await self.session.scalar(
            select(func.count())
            .select_from(PracticeSession)
            .where(
                PracticeSession.student_id == student_id,
                PracticeSession.session_type == session_type,
                PracticeSession.started_at >= start,
                PracticeSession.started_at < end,
            )
        )
        return int(total or 0)

    async def quota_reset_at(
        self, student_id: str, session_type: str, quota_date: str
    ) -> datetime | None:
        """取学员某日某类型最近一次限额重置时刻。

        参数:
            student_id: 学员 ID。
            session_type: practice 或 chapter_exam。
            quota_date: 限额自然日（Asia/Shanghai），格式 YYYY-MM-DD。

        返回:
            datetime | None: 重置时刻（UTC-aware）；没有重置记录返回 None。
        """
        row = await self.session.get(
            PracticeQuotaReset, (student_id, session_type, quota_date)
        )
        return row.reset_at if row is not None else None

    async def list_sessions(
        self, student_id: str, session_type: str | None, offset: int, limit: int
    ) -> tuple[list[SessionSummary], int]:
        """分页查询已提交会话，并用两条聚合子查询取题目数与正确数。

        参数:
            student_id: 学生 ID。
            session_type: 可选类型过滤。
            offset: 跳过条数，>=0。
            limit: 本页条数，1–100。

        返回:
            tuple[list[SessionSummary], int]: 当前页摘要与总条数。
        """
        conditions = [
            PracticeSession.student_id == student_id,
            PracticeSession.status == "submitted",
        ]
        if session_type:
            conditions.append(PracticeSession.session_type == session_type)
        summaries, total = await self._query_summaries(
            conditions,
            order_by=PracticeSession.started_at.desc(),
            offset=offset,
            limit=limit,
        )
        return summaries, total

    async def latest_session_id(self, student_id: str, session_type: str) -> str | None:
        """查询某学生某类型最新创建的会话 ID（包含已提交会话）。

        参数:
            student_id: 学生 ID。
            session_type: practice 或 chapter_exam。

        返回:
            str | None: started_at 最大的会话 ID；该学生该类型没有会话时为 None。

        说明:
            先按 started_at 倒序、再按 practice_id 倒序兜底，保证同一微秒内结果稳定。
            该查询用于判断“当前唯一有效的未完成会话”：比它更早的 in_progress 即使
            数据仍在库中，也已在更新会话创建时被替换，不能再继续。
        """
        return await self.session.scalar(
            select(PracticeSession.practice_id)
            .where(
                PracticeSession.student_id == student_id,
                PracticeSession.session_type == session_type,
            )
            .order_by(
                PracticeSession.started_at.desc(),
                PracticeSession.practice_id.desc(),
            )
            .limit(1)
        )

    async def list_in_progress(self, student_id: str) -> list[SessionSummary]:
        """查询某学生全部未完成会话（不分页，按开始时间倒序）。

        参数:
            student_id: 学生 ID。

        返回:
            list[SessionSummary]: 未完成会话摘要；可能包含已被更新会话替换的旧记录，
                是否仍有效由 application 层用 latest_session_id 过滤。
        """
        summaries, _ = await self._query_summaries(
            [
                PracticeSession.student_id == student_id,
                PracticeSession.status == "in_progress",
            ],
            order_by=PracticeSession.started_at.desc(),
            offset=0,
            limit=None,
        )
        return summaries

    async def _query_summaries(
        self,
        conditions: list[Any],
        *,
        order_by: Any,
        offset: int,
        limit: int | None,
    ) -> tuple[list[SessionSummary], int]:
        """执行列表查询与聚合计数。

        参数:
            conditions: practice_session 过滤条件列表。
            order_by: 排序表达式。
            offset: 跳过条数。
            limit: 本页条数；None 表示不分页。

        返回:
            tuple[list[SessionSummary], int]: 摘要列表与总条数。
        """
        # 子查询 1：该练习的题目数；子查询 2：该练习 is_correct=true 的作答数。
        question_count = (
            select(func.count(PracticeQuestion.question_id))
            .where(PracticeQuestion.practice_id == PracticeSession.practice_id)
            .correlate(PracticeSession)
            .scalar_subquery()
        )
        correct_count = (
            select(func.count(PracticeAnswer.answer_id))
            .where(
                PracticeAnswer.practice_id == PracticeSession.practice_id,
                PracticeAnswer.is_correct.is_(True),
            )
            .correlate(PracticeSession)
            .scalar_subquery()
        )
        statement = (
            select(
                PracticeSession,
                question_count.label("question_count"),
                correct_count.label("correct_count"),
            )
            .where(*conditions)
            .order_by(order_by)
            .offset(offset)
        )
        if limit is not None:
            statement = statement.limit(limit)
        rows = (await self.session.execute(statement)).all()
        total = await self.session.scalar(
            select(func.count()).select_from(PracticeSession).where(*conditions)
        )
        summaries = [
            SessionSummary(
                practice_id=row[0].practice_id,
                session_type=row[0].session_type,
                course_id=row[0].course_id,
                course_title=row[0].course_title,
                question_count=int(row[1] or 0),
                correct_count=int(row[2] or 0),
                total_score=_decimal(row[0].total_score),
                full_score=_decimal(row[0].full_score) or Decimal("0.00"),
                started_at=row[0].started_at,
                submitted_at=row[0].submitted_at,
                status=row[0].status,
            )
            for row in rows
        ]
        return summaries, int(total or 0)
