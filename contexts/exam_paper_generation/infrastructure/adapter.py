"""出题生产者适配器：清洗 → 题量 → 分配 → 分批调用模型 → 校验 → 返回 dict。

本文件属于 exam_paper_generation 的 infrastructure 层，实现 self_practice 定义的
``QuestionGenerationPort``（结构性子类型，不 import 该上下文）。只依赖自己的
domain 与 shared 的真实模型入口 ``ainvoke_llm``；不暴露 REST、不直接读写数据库。

配置来源（均由模块常量给出，符合设计说明书 §8.4）：
- 单次输出上限由 LLM_MAX_TOKENS 控制，必须 ≥4096（本地 8192）；论述 3 题实测约
  2.2k~3k tokens，2048 会在 JSON 中途截断，整批作废并放大补题耗时；
- 并发 Semaphore(3)，失败业务侧重试 1 次，仍失败丢弃该批并记 warning；
- 某题型总数不足时最多补题四轮，补题只补差额，避免整卷缺题；
- 每批结果先过质量门禁（确定性校验 + 可选语义评审），再进入近似去重和补题；
- 全部失败抛 UpstreamError，由编排者决定不落库。
"""

import asyncio
import logging
import random
from typing import Any

import jsonschema
from jsonschema import ValidationError as JsonSchemaValidationError

from contexts.exam_paper_generation.domain.allocate import (
    allocate_counts,
    extract_code_source,
    has_code_block,
)
from contexts.exam_paper_generation.domain.blanking import blank_code_block
from contexts.exam_paper_generation.domain.clean import clean_markdown
from contexts.exam_paper_generation.domain.counts import normalize_counts, plan_counts
from contexts.exam_paper_generation.domain.prompts import (
    build_generation_messages,
    build_source_context,
)
from contexts.exam_paper_generation.domain.quality import is_near_duplicate
from contexts.exam_paper_generation.domain.schemas import (
    GENERATION_REQUEST_SCHEMA,
    GENERATION_RESULT_SCHEMA,
)
from contexts.exam_paper_generation.domain.validate import (
    normalize_questions,
    parse_json_object,
)
from contexts.exam_paper_generation.infrastructure.quality import QualityGate
from shared.common.exception.errors import UpstreamError
from shared.infrastructure.llm import ainvoke_llm

logger = logging.getLogger(__name__)

# 每批题量：论述 3 题约需 2.2k~3k 输出 token，LLM_MAX_TOKENS 必须 ≥4096（§8.4）。
BATCH_SIZES: dict[str, int] = {"indefinite": 5, "essay": 3, "scenario": 1}
# 模型并发上限（§8.4）。
MAX_CONCURRENCY = 3
# 业务侧失败重试次数；SDK 自身另有有限重试。
MAX_RETRIES = 1
# 某题型生成数量不足时，最多补题四轮；补题只补差额，不重复整套。
MAX_TOP_UP_ROUNDS = 4
# 补题批次的告警编号从 100 开始，避免和初始批次混淆。
TOP_UP_BATCH_INDEX_BASE = 100
# 生成题型的执行顺序，保证同输入同输出。
GENERATION_TYPES: tuple[str, ...] = ("indefinite", "essay", "scenario")
# 生成温度：比默认值略高，降低每次重新出题只换说法的概率。
GENERATION_TEMPERATURE = 0.9
# 每个批次的考查角度；重新出题时轮换，避免所有批次都问同一类问题。
BATCH_FOCUS: dict[str, tuple[str, ...]] = {
    "indefinite": (
        "概念定义与核心原理",
        "流程、步骤与先后顺序",
        "易混概念对比与常见误区",
        "应用场景、边界条件与局限性",
    ),
    "essay": (
        "原理阐述与因果分析",
        "流程设计与关键步骤",
        "方案对比与取舍",
        "实际应用、风险与改进",
    ),
    "scenario": (
        "问题诊断与方案设计",
        "流程设计与角色分工",
        "约束条件下的风险取舍",
        "方案优化与效果评估",
    ),
}


class ExamPaperGeneratorAdapter:
    """出题适配器；方法名与返回结构即 self_practice 的端口契约。"""

    def __init__(self, quality_gate: QualityGate | None = None):
        """保存质量门禁；默认从模块私有环境变量构造。

        参数:
            quality_gate: 可选质量门禁，测试可注入；None 时读取
                ``EXAM_QUALITY_REVIEW_MODE``，默认 off。

        异常:
            ValueError: 环境变量模式非法。
        """
        self.quality_gate = quality_gate or QualityGate.from_env()

    def plan_counts(self, total_chars: int, mode: str) -> dict[str, int]:
        """按模式与素材总字符数计算题量，见 ``counts.plan_counts``。"""
        return plan_counts(total_chars, mode)

    async def generate(self, request: dict[str, Any]) -> dict[str, Any]:
        """执行完整出题流水线并返回 ``{"questions": [...], "warnings": [...]}``。

        参数:
            request: 符合 GENERATION_REQUEST_SCHEMA 的 dict。

        返回:
            dict[str, Any]: 题目列表（含答案，仅供编排者落库）与告警列表。

        异常:
            UpstreamError: 请求不符合契约，或所有题型都未生成任何题目。
        """
        self._validate_request(request)
        mode = request["mode"]
        items = self._clean_items(request["items"])
        avoid_stems = [str(stem) for stem in request.get("avoid_stems") or []]
        variation_seed = random.randrange(0, 1_000_000)
        planned = normalize_counts(request["counts"])
        code_items = self._code_source_items(items, mode)
        code_available = any(has_code_block(item["content"]) for item in code_items)
        allocated = allocate_counts(planned, code_available)
        warnings: list[str] = []
        if planned["code"] > 0 and allocated["code"] == 0:
            warnings.append("code_skipped: no_code_block")

        questions: list[dict[str, Any]] = []
        questions.extend(
            await self._generate_by_types(
                allocated,
                items,
                mode,
                warnings,
                avoid_stems,
                variation_seed,
                course_id=request["course_id"],
                chapter_id=request.get("chapter_id"),
            )
        )
        questions.extend(self._build_code_question(allocated, code_items, warnings))

        if not questions:
            raise UpstreamError("出题模型全部失败，未生成任何题目")
        self._warn_shortfalls(allocated, questions, warnings)
        warnings = self._prune_recovered_warnings(allocated, questions, warnings)
        payload = {"questions": questions, "warnings": warnings}
        self._validate_result(payload)
        logger.info(
            "practice_generation_complete",
            extra={
                "mode": mode,
                "item_count": len(items),
                "planned": allocated.get("total", 0),
                "generated": len(questions),
                "warnings": len(warnings),
                "quality_mode": self.quality_gate.mode,
            },
        )
        return payload

    def _validate_request(self, request: dict[str, Any]) -> None:
        """用生产者侧 Schema 校验入参，失败转公共 UpstreamError。

        参数:
            request: 编排者传入的出题请求。

        异常:
            UpstreamError: 入参不符合契约（编排者 bug，不向前端泄露细节）。
        """
        try:
            jsonschema.validate(instance=request, schema=GENERATION_REQUEST_SCHEMA)
        except JsonSchemaValidationError as exc:
            logger.warning("practice_generation_invalid_request")
            raise UpstreamError("出题请求不符合契约") from exc

    def _clean_items(self, raw_items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """逐条清洗正文与摘要，并统一来源字段类型。

        参数:
            raw_items: Schema 校验后的素材列表。

        返回:
            list[dict[str, Any]]: 清洗后的素材，顺序不变。
        """
        cleaned: list[dict[str, Any]] = []
        for item in raw_items:
            cleaned.append(
                {
                    "video_id": str(item["video_id"]),
                    "chapter_id": None
                    if item.get("chapter_id") is None
                    else str(item["chapter_id"]),
                    "title": str(item.get("title") or ""),
                    "content": clean_markdown(str(item.get("content") or "")),
                    "summary": clean_markdown(str(item.get("summary") or "")),
                    "duration_seconds": item.get("duration_seconds"),
                }
            )
        return cleaned

    def _code_source_items(
        self, items: list[dict[str, Any]], mode: str
    ) -> list[dict[str, Any]]:
        """返回与出题上下文一致的代码题素材。

        章节考试的出题上下文是 summary（为空才回退正文前 800 字），
        因此代码块门禁和挖空也必须看同一段文本，不能只看 content。

        参数:
            items: 清洗后的素材列表。
            mode: practice 或 chapter_exam。

        返回:
            list[dict[str, Any]]: 代码题使用的新素材列表；视频/章节字段保持不变。
        """
        if mode != "chapter_exam":
            return items
        return [
            {
                **item,
                "content": str(item.get("summary") or "")
                or str(item.get("content") or "")[:800],
            }
            for item in items
        ]

    async def _generate_by_types(
        self,
        allocated: dict[str, int],
        items: list[dict[str, Any]],
        mode: str,
        warnings: list[str],
        avoid_stems: list[str],
        variation_seed: int,
        *,
        course_id: str | None = None,
        chapter_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """并发执行三类模型的批量生成。

        参数:
            allocated: 应用门禁后的题量。
            items: 清洗后的素材。
            mode: practice 或 chapter_exam。
            warnings: 告警收集列表，函数原地追加。
            avoid_stems: 最近出过的题干，透传给提示词和近似去重。
            variation_seed: 本次出题的随机种子，用于轮换批次角度和题序。
            course_id: 课程 ID，仅用于日志。
            chapter_id: 章节 ID，仅用于日志。

        返回:
            list[dict[str, Any]]: 按题型顺序排列的合法题目。
        """
        context = build_source_context(items, mode)
        semaphore = asyncio.Semaphore(MAX_CONCURRENCY)
        tasks: list[asyncio.Task] = []
        for question_type in GENERATION_TYPES:
            total = allocated.get(question_type, 0)
            batch_size = BATCH_SIZES[question_type]
            focuses = BATCH_FOCUS[question_type]
            for batch_index, start in enumerate(range(0, total, batch_size)):
                count = min(batch_size, total - start)
                focus = focuses[(batch_index + variation_seed) % len(focuses)]
                tasks.append(
                    asyncio.create_task(
                        self._run_batch(
                            semaphore,
                            question_type,
                            count,
                            context,
                            mode,
                            items,
                            start,
                            batch_index,
                            warnings,
                            focus,
                            avoid_stems,
                            course_id=course_id,
                            chapter_id=chapter_id,
                        )
                    )
                )
        if not tasks:
            return []
        batches = await asyncio.gather(*tasks)
        questions: list[dict[str, Any]] = []
        seen_stems: set[str] = set()
        for batch in batches:
            for question in batch:
                stem = question["content"]["stem"]
                if stem in seen_stems:
                    continue
                seen_stems.add(stem)
                questions.append(question)

        questions = self._filter_near_duplicates(
            questions, avoid_stems, course_id, chapter_id
        )
        near_stems = list(avoid_stems)
        near_stems.extend(
            question["content"]["stem"]
            for question in questions
            if question["question_type"] != "code"
        )
        questions = await self._fill_shortfalls(
            allocated,
            questions,
            items,
            mode,
            context,
            warnings,
            seen_stems,
            avoid_stems,
            near_stems,
            course_id=course_id,
            chapter_id=chapter_id,
        )
        ordered: list[dict[str, Any]] = []
        rng = random.Random(variation_seed)
        for question_type in GENERATION_TYPES:
            group = [
                question
                for question in questions
                if question["question_type"] == question_type
            ]
            rng.shuffle(group)
            ordered.extend(group)
        return ordered

    async def _fill_shortfalls(
        self,
        allocated: dict[str, int],
        questions: list[dict[str, Any]],
        items: list[dict[str, Any]],
        mode: str,
        context: str,
        warnings: list[str],
        seen_stems: set[str],
        avoid_stems: list[str],
        near_stems: list[str],
        *,
        course_id: str | None = None,
        chapter_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """按题型补齐模型少生成的题目差额。

        参数:
            allocated: 应用门禁后的目标题量。
            questions: 初始批次已生成的题目，函数原地追加并返回。
            items: 清洗后的素材。
            mode: practice 或 chapter_exam。
            context: 带编号的素材上下文。
            warnings: 告警收集列表。
            seen_stems: 已出现的题干集合，用于跨批次精确去重。
            avoid_stems: 最近出过的题干，避免补题又出旧题。
            near_stems: 参与近似去重的题干列表，函数原地追加新题。
            course_id: 课程 ID，仅用于日志。
            chapter_id: 章节 ID，仅用于日志。

        返回:
            list[dict[str, Any]]: 补齐后的题目列表。
        """
        semaphore = asyncio.Semaphore(MAX_CONCURRENCY)
        for question_type in GENERATION_TYPES:
            target = allocated.get(question_type, 0)
            current = sum(
                1 for question in questions if question["question_type"] == question_type
            )
            missing = target - current
            round_index = 0
            # 按目标题量决定最多补几轮：20 道不定项最多补 4 轮，
            # 1 道场景题最多补 1 轮，避免小题型做无意义重试。
            rounds_for_type = max(
                1,
                (target + BATCH_SIZES[question_type] - 1)
                // BATCH_SIZES[question_type],
            )
            max_rounds = min(MAX_TOP_UP_ROUNDS, rounds_for_type)

            while missing > 0 and round_index < max_rounds:
                count = min(missing, BATCH_SIZES[question_type])
                batch = await self._run_batch(
                    semaphore,
                    question_type,
                    count,
                    context,
                    mode,
                    items,
                    0,
                    TOP_UP_BATCH_INDEX_BASE + round_index,
                    warnings,
                    "查漏补缺：换一个前面批次没有覆盖的考点",
                    avoid_stems,
                    course_id=course_id,
                    chapter_id=chapter_id,
                )
                added = 0
                for question in batch:
                    stem = question["content"]["stem"]
                    if stem in seen_stems:
                        continue
                    if question["question_type"] != "code" and self._is_near_duplicate(
                        stem, near_stems
                    ):
                        self._log_near_duplicate(
                            question,
                            course_id,
                            chapter_id,
                            TOP_UP_BATCH_INDEX_BASE + round_index,
                        )
                        continue
                    seen_stems.add(stem)
                    if question["question_type"] != "code":
                        near_stems.append(stem)
                    questions.append(question)
                    added += 1

                # 模型连续返回重复题或空结果时停止，避免无意义地反复调用。
                if added == 0:
                    break
                missing -= added
                round_index += 1

        return questions

    async def _run_batch(
        self,
        semaphore: asyncio.Semaphore,
        question_type: str,
        count: int,
        context: str,
        mode: str,
        items: list[dict[str, Any]],
        start_index: int,
        batch_index: int,
        warnings: list[str],
        focus: str | None = None,
        avoid_stems: list[str] | None = None,
        *,
        course_id: str | None = None,
        chapter_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """生成一个批次；失败重试一次，仍失败返回空列表并记 warning。

        参数:
            semaphore: 控制模型并发 3，只包住生成调用，不包住质量评审。
            question_type: 本批题型。
            count: 本批题量。
            context: 带编号素材上下文。
            mode: practice 或 chapter_exam。
            items: 素材列表，用于溯源和评审。
            start_index: 本批兜底素材下标。
            batch_index: 批次序号，仅用于日志与告警。
            warnings: 告警收集列表。
            focus: 本批建议的考查角度。
            avoid_stems: 最近出过的题干，禁止重复。
            course_id: 课程 ID，仅用于日志。
            chapter_id: 章节 ID，仅用于日志。

        返回:
            list[dict[str, Any]]: 合法且通过质量门禁的题目；不足 count 时返回
            已生成的部分，由调用方按题型差额补题；全部失败时返回空列表。
        """
        messages = build_generation_messages(
            question_type,
            count,
            context,
            mode,
            avoid_stems=avoid_stems,
            focus=focus,
        )
        for attempt in range(MAX_RETRIES + 1):
            try:
                async with semaphore:
                    text = await ainvoke_llm(
                        messages, temperature=GENERATION_TEMPERATURE, source="exam_paper"
                    )
                payload = parse_json_object(text)
                if payload is None:
                    raise ValueError("模型输出不是 JSON 对象")
                questions = normalize_questions(
                    payload.get("questions"),
                    question_type,
                    items,
                    start_index,
                    limit=count,
                )
                if not questions:
                    raise ValueError("模型输出没有合法题目")
                quality = await self.quality_gate.apply(
                    question_type=question_type,
                    questions=questions,
                    items=items,
                    session_mode=mode,
                    course_id=course_id,
                    chapter_id=chapter_id,
                    batch_index=batch_index,
                )
                questions = quality.kept
                if not questions:
                    raise ValueError("质量校验后没有可用题目")
                for question in questions:
                    question.pop("_source_index", None)
                    question.pop("_source_index_valid", None)
                if len(questions) < count:
                    logger.warning(
                        "practice_generation_batch_short",
                        extra={
                            "question_type": question_type,
                            "batch_index": batch_index,
                            "requested": count,
                            "generated": len(questions),
                        },
                    )
                return questions
            except Exception as exc:
                logger.warning(
                    "practice_generation_batch_failed",
                    extra={
                        "question_type": question_type,
                        "batch_index": batch_index,
                        "retry": attempt,
                        # 记录失败类型与简短原因，便于区分模型截断、JSON 非法和网络错误；
                        # 不记录模型原文，避免日志膨胀或泄露参考答案。
                        "error_type": type(exc).__name__,
                        "error_message": str(exc)[:200],
                    },
                )
        warnings.append(f"{question_type}_batch_failed: {batch_index}")
        return []

    def _build_code_question(
        self,
        allocated: dict[str, int],
        items: list[dict[str, Any]],
        warnings: list[str],
    ) -> list[dict[str, Any]]:
        """从最长代码块确定性地生成 1 道代码题。

        参数:
            allocated: 应用门禁后的题量。
            items: 清洗后的素材。
            warnings: 告警收集列表。

        返回:
            list[dict[str, Any]]: 0 或 1 道代码题。
        """
        if allocated.get("code", 0) <= 0:
            return []
        source = extract_code_source(items)
        if source is None:
            warnings.append("code_skipped: no_code_block")
            return []
        item, code_block = source
        built = blank_code_block(code_block)
        if built is None:
            warnings.append("code_skipped: no_blankable_identifier")
            return []
        return [
            {
                "question_type": "code",
                "content": built["content"],
                "reference_answer": built["reference_answer"],
                "explanation": built["explanation"],
                "video_id": item.get("video_id"),
                "chapter_id": item.get("chapter_id"),
                "full_score": 10.0,
            }
        ]

    def _filter_near_duplicates(
        self,
        questions: list[dict[str, Any]],
        avoid_stems: list[str],
        course_id: str | None,
        chapter_id: str | None,
    ) -> list[dict[str, Any]]:
        """过滤同一份试卷内和历史题干近似重复的题目。

        参数:
            questions: 已通过确定性/语义质量门禁的题目。
            avoid_stems: 最近出过的题干。
            course_id: 课程 ID，仅用于日志。
            chapter_id: 章节 ID，仅用于日志。

        返回:
            list[dict[str, Any]]: 近似去重后的题目，保持原顺序。

        说明:
            代码题题干是固定模板，不参与近似比较；否则每次都会被判为重复。
        """
        kept: list[dict[str, Any]] = []
        known_stems = [str(stem) for stem in avoid_stems]
        for question in questions:
            stem = str(question["content"]["stem"])
            if question["question_type"] != "code" and self._is_near_duplicate(
                stem, known_stems
            ):
                self._log_near_duplicate(question, course_id, chapter_id, -1)
                continue
            kept.append(question)
            if question["question_type"] != "code":
                known_stems.append(stem)
        return kept

    def _is_near_duplicate(self, stem: str, known_stems: list[str]) -> bool:
        """判断题干是否与任一已知题干近似。

        参数:
            stem: 待判断题干。
            known_stems: 已知题干列表。

        返回:
            bool: 任一近似即返回 True。
        """
        return any(is_near_duplicate(stem, known) for known in known_stems)

    def _log_near_duplicate(
        self,
        question: dict[str, Any],
        course_id: str | None,
        chapter_id: str | None,
        batch_index: int,
    ) -> None:
        """记录近似重复题的丢弃日志。

        参数:
            question: 被丢弃的题目。
            course_id: 课程 ID。
            chapter_id: 章节 ID。
            batch_index: 批次序号；-1 表示汇总阶段。

        返回:
            无。

        副作用:
            写结构化日志，不记录参考答案。
        """
        content = question.get("content") or {}
        logger.warning(
            "practice_quality_question_dropped",
            extra={
                "action": "dropped",
                "mode": self.quality_gate.mode,
                "course_id": course_id,
                "chapter_id": chapter_id,
                "question_type": question.get("question_type"),
                "batch_index": batch_index,
                "source_index": question.get("_source_index"),
                "video_id": question.get("video_id"),
                "reasons": ["near_duplicate"],
                "stem_preview": " ".join(str(content.get("stem") or "").split())[:80],
            },
        )

    def _prune_recovered_warnings(
        self,
        allocated: dict[str, int],
        questions: list[dict[str, Any]],
        warnings: list[str],
    ) -> list[str]:
        """删除已经通过补题恢复的批次失败告警。

        参数:
            allocated: 目标题量。
            questions: 最终题目列表（含代码题）。
            warnings: 原始告警列表。

        返回:
            list[str]: 过滤后的告警；某题型最终数量达标时，
            不再展示该题型的 ``*_batch_failed``，避免用户看到已恢复的失败提示。
        """
        actual: dict[str, int] = {}
        for question in questions:
            question_type = question["question_type"]
            actual[question_type] = actual.get(question_type, 0) + 1

        recovered = {
            question_type
            for question_type in GENERATION_TYPES
            if actual.get(question_type, 0) >= allocated.get(question_type, 0)
            and actual.get(question_type, 0) > 0
        }
        return [
            warning
            for warning in warnings
            if not any(
                warning.startswith(f"{question_type}_batch_failed:")
                for question_type in recovered
            )
        ]

    def _warn_shortfalls(
        self,
        allocated: dict[str, int],
        questions: list[dict[str, Any]],
        warnings: list[str],
    ) -> None:
        """按题型比较计划与实际，记录缺题告警（不补题）。

        参数:
            allocated: 计划题量。
            questions: 已生成题目。
            warnings: 告警收集列表。
        """
        actual: dict[str, int] = {}
        for question in questions:
            key = question["question_type"]
            actual[key] = actual.get(key, 0) + 1
        for question_type in ("indefinite", "essay", "code", "scenario"):
            planned = allocated.get(question_type, 0)
            generated = actual.get(question_type, 0)
            if planned > generated:
                warnings.append(f"{question_type}_short: {generated}/{planned}")

    def _validate_result(self, payload: dict[str, Any]) -> None:
        """用生产者侧 Schema 校验最终结果。

        参数:
            payload: 待返回的题目与告警。

        异常:
            UpstreamError: 结果结构不符合契约。
        """
        try:
            jsonschema.validate(instance=payload, schema=GENERATION_RESULT_SCHEMA)
        except JsonSchemaValidationError as exc:
            raise UpstreamError("出题结果不符合契约") from exc
