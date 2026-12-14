"""判分生产者适配器：客观题本地判定 + 主观题并行调用模型 + 异常转人工复核。

本文件属于 exam_grading 的 infrastructure 层，实现 self_practice 定义的
``GradingPort``（结构性子类型，不 import 该上下文）。只依赖自己的 domain 与
shared 的真实模型入口 ``ainvoke_llm``；不暴露 REST、不直接读写数据库。

关键约束（设计说明书 §9.4）：模型超时/不可用/JSON 非法时，单题返回
``grading_status=manual_review`` 且 score/is_correct 为 null，禁止写成 0 分。
"""

import asyncio
import logging
from typing import Any

import jsonschema
from jsonschema import ValidationError as JsonSchemaValidationError

from contexts.exam_grading.domain.objective import grade_objective
from contexts.exam_grading.domain.prompts import build_grading_messages
from contexts.exam_grading.domain.schemas import (
    GRADING_REQUEST_SCHEMA,
    GRADING_RESULT_SCHEMA,
)
from contexts.exam_grading.domain.scoring import (
    graded_result,
    manual_review_result,
    subjective_is_correct,
)
from contexts.exam_grading.domain.validate import normalize_subjective_output
from shared.common.exception.errors import UpstreamError
from shared.infrastructure.llm import ainvoke_llm

logger = logging.getLogger(__name__)

# 主观题模型并发上限（§9.3）。
MAX_CONCURRENCY = 3
# 业务侧失败重试次数；SDK 自身另有有限重试。
MAX_RETRIES = 1
# 客观题题型集合。
OBJECTIVE_TYPES = frozenset({"indefinite", "code"})


class ExamGradingAdapter:
    """判分适配器；方法名与返回结构即 self_practice 的端口契约。"""

    async def grade(self, request: dict[str, Any]) -> dict[str, Any]:
        """判分全部题目并返回 ``{"results": [...]}``。

        参数:
            request: 符合 GRADING_REQUEST_SCHEMA 的 dict。

        返回:
            dict[str, Any]: 与请求 items 同序的逐题判分结果。

        异常:
            UpstreamError: 请求或最终结果不符合契约（实现方内部错误）。
        """
        self._validate_request(request)
        items = request["items"]
        answers = self._answer_map(request["answers"])
        results: list[dict[str, Any] | None] = [None] * len(items)
        semaphore = asyncio.Semaphore(MAX_CONCURRENCY)
        tasks: list[tuple[int, asyncio.Task]] = []
        for index, item in enumerate(items):
            if item["question_type"] in OBJECTIVE_TYPES:
                results[index] = self._grade_objective(item, answers.get(item["question_id"]))
                continue
            answer = answers.get(item["question_id"])
            if not isinstance(answer, str) or not answer.strip():
                results[index] = graded_result(item["question_id"], False, 0.0, "未作答")
                continue
            tasks.append(
                (
                    index,
                    asyncio.create_task(
                        self._grade_subjective(semaphore, item, answer)
                    ),
                )
            )
        if tasks:
            graded = await asyncio.gather(*(task for _, task in tasks))
            for (index, _), result in zip(tasks, graded, strict=False):
                results[index] = result
        payload = {"results": results}
        self._validate_result(payload)
        logger.info(
            "practice_grading_complete",
            extra={
                "objective": sum(1 for item in items if item["question_type"] in OBJECTIVE_TYPES),
                "subjective": len(tasks),
                "manual_review": sum(
                    1 for result in results if result and result["grading_status"] == "manual_review"
                ),
            },
        )
        return payload

    def _answer_map(self, raw_answers: list[dict[str, Any]]) -> dict[str, Any]:
        """把作答数组转为 question_id -> answer_content 映射。

        参数:
            raw_answers: 请求 answers 数组。

        返回:
            dict[str, Any]: 重复 question_id 时后者覆盖前者。
        """
        return {
            str(answer["question_id"]): answer.get("answer_content")
            for answer in raw_answers
        }

    def _grade_objective(self, item: dict[str, Any], answer_content: Any) -> dict[str, Any]:
        """判分一道客观题；空作答/缺答直接 0 分，不调用模型。

        参数:
            item: 判分请求中的题目。
            answer_content: 学生作答；缺答时为 None。

        返回:
            dict[str, Any]: 判分结果。
        """
        is_correct, score, feedback = grade_objective(
            item["question_type"],
            answer_content,
            item.get("reference_answer") or {},
            float(item["full_score"]),
        )
        return graded_result(item["question_id"], is_correct, score, feedback)

    async def _grade_subjective(
        self, semaphore: asyncio.Semaphore, item: dict[str, Any], answer_content: str
    ) -> dict[str, Any]:
        """调用模型批改一道主观题；失败重试一次后转人工复核。

        参数:
            semaphore: 控制模型并发 3。
            item: 判分请求中的题目。
            answer_content: 非空学生作答。

        返回:
            dict[str, Any]: graded 或 manual_review 结果。
        """
        messages = build_grading_messages(item, answer_content)
        full_score = float(item["full_score"])
        async with semaphore:
            for attempt in range(MAX_RETRIES + 1):
                try:
                    text = await ainvoke_llm(messages, source="exam_grading")
                    score, feedback = normalize_subjective_output(text, full_score)
                    if score is None:
                        raise ValueError("模型输出不是合法判分 JSON")
                    return graded_result(
                        item["question_id"],
                        bool(subjective_is_correct(score, full_score)),
                        score,
                        feedback or "",
                    )
                except Exception:
                    logger.warning(
                        "practice_grading_item_failed",
                        extra={"question_id": item["question_id"], "retry": attempt},
                    )
        return manual_review_result(item["question_id"])

    def _validate_request(self, request: dict[str, Any]) -> None:
        """校验判分请求结构。

        参数:
            request: 编排者传入的判分请求。

        异常:
            UpstreamError: 结构不符合契约。
        """
        self._validate(request, GRADING_REQUEST_SCHEMA, "判分请求不符合契约")

    def _validate_result(self, payload: dict[str, Any]) -> None:
        """校验判分结果结构。

        参数:
            payload: 待返回的结果 dict。

        异常:
            UpstreamError: 结构不符合契约。
        """
        self._validate(payload, GRADING_RESULT_SCHEMA, "判分结果不符合契约")

    def _validate(self, payload: dict[str, Any], schema: dict[str, Any], message: str) -> None:
        """执行 JSON Schema 校验并转换异常类型。

        参数:
            payload: 待校验数据。
            schema: JSON Schema。
            message: 失败时抛出的安全提示。

        异常:
            UpstreamError: 校验失败。
        """
        try:
            jsonschema.validate(instance=payload, schema=schema)
        except JsonSchemaValidationError as exc:
            raise UpstreamError(message) from exc
