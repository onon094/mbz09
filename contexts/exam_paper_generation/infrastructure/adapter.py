"""出题生产者适配器：清洗 → 题量 → 分配 → 分批调用模型 → 校验 → 返回 dict。

本文件属于 exam_paper_generation 的 infrastructure 层，实现 self_practice 定义的
``QuestionGenerationPort``（结构性子类型，不 import 该上下文）。只依赖自己的
domain 与 shared 的真实模型入口 ``ainvoke_llm``；不暴露 REST、不直接读写数据库。

配置来源（均由模块常量给出，符合设计说明书 §8.4）：
- 单次输出上限 LLM_MAX_TOKENS=2048，决定不定项 ≤5、论述 ≤3、场景 ≤1；
- 并发 Semaphore(3)，失败业务侧重试 1 次，仍失败丢弃该批并记 warning；
- 全部失败抛 UpstreamError，由编排者决定不落库。
"""

import asyncio
import logging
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
from contexts.exam_paper_generation.domain.schemas import (
    GENERATION_REQUEST_SCHEMA,
    GENERATION_RESULT_SCHEMA,
)
from contexts.exam_paper_generation.domain.validate import (
    normalize_questions,
    parse_json_object,
)
from shared.common.exception.errors import UpstreamError
from shared.infrastructure.llm import ainvoke_llm

logger = logging.getLogger(__name__)

# 每批题量：受 LLM_MAX_TOKENS=2048 约束（§8.4）。
BATCH_SIZES: dict[str, int] = {"indefinite": 5, "essay": 3, "scenario": 1}
# 模型并发上限（§8.4）。
MAX_CONCURRENCY = 3
# 业务侧失败重试次数；SDK 自身另有有限重试。
MAX_RETRIES = 1
# 生成题型的执行顺序，保证同输入同输出。
GENERATION_TYPES: tuple[str, ...] = ("indefinite", "essay", "scenario")


class ExamPaperGeneratorAdapter:
    """出题适配器；方法名与返回结构即 self_practice 的端口契约。"""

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
        planned = normalize_counts(request["counts"])
        code_available = any(has_code_block(item["content"]) for item in items)
        allocated = allocate_counts(planned, code_available)
        warnings: list[str] = []
        if planned["code"] > 0 and allocated["code"] == 0:
            warnings.append("code_skipped: no_code_block")

        questions: list[dict[str, Any]] = []
        questions.extend(
            await self._generate_by_types(allocated, items, mode, warnings)
        )
        questions.extend(self._build_code_question(allocated, items, warnings))

        if not questions:
            raise UpstreamError("出题模型全部失败，未生成任何题目")
        self._warn_shortfalls(allocated, questions, warnings)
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

    async def _generate_by_types(
        self,
        allocated: dict[str, int],
        items: list[dict[str, Any]],
        mode: str,
        warnings: list[str],
    ) -> list[dict[str, Any]]:
        """并发执行三类模型的批量生成。

        参数:
            allocated: 应用门禁后的题量。
            items: 清洗后的素材。
            mode: practice 或 chapter_exam。
            warnings: 告警收集列表，函数原地追加。

        返回:
            list[dict[str, Any]]: 按题型顺序排列的合法题目。
        """
        context = build_source_context(items, mode)
        semaphore = asyncio.Semaphore(MAX_CONCURRENCY)
        tasks: list[asyncio.Task] = []
        for question_type in GENERATION_TYPES:
            total = allocated.get(question_type, 0)
            batch_size = BATCH_SIZES[question_type]
            for batch_index, start in enumerate(range(0, total, batch_size)):
                count = min(batch_size, total - start)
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
                        )
                    )
                )
        if not tasks:
            return []
        batches = await asyncio.gather(*tasks)
        questions: list[dict[str, Any]] = []
        for batch in batches:
            questions.extend(batch)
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
    ) -> list[dict[str, Any]]:
        """生成一个批次；失败重试一次后返回空列表并记 warning。

        参数:
            semaphore: 控制模型并发 3。
            question_type: 本批题型。
            count: 本批题量。
            context: 带编号素材上下文。
            mode: practice 或 chapter_exam。
            items: 素材列表，用于溯源。
            start_index: 本批兜底素材下标。
            batch_index: 批次序号，仅用于日志与告警。
            warnings: 告警收集列表。

        返回:
            list[dict[str, Any]]: 合法题目；失败时为空列表。
        """
        messages = build_generation_messages(question_type, count, context, mode)
        async with semaphore:
            for attempt in range(MAX_RETRIES + 1):
                try:
                    text = await ainvoke_llm(messages)
                    payload = parse_json_object(text)
                    if payload is None:
                        raise ValueError("模型输出不是 JSON 对象")
                    questions = normalize_questions(
                        payload.get("questions"), question_type, items, start_index
                    )
                    if not questions:
                        raise ValueError("模型输出没有合法题目")
                    return questions
                except Exception:
                    logger.warning(
                        "practice_generation_batch_failed",
                        extra={
                            "question_type": question_type,
                            "batch_index": batch_index,
                            "retry": attempt,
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
