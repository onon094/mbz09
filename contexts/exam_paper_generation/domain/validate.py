"""出题结果解析、校验与规范化（纯函数）。

本文件属于 exam_paper_generation 的 domain 层，执行设计说明书 §8.5 的 L1 结构校验
与 L2 可判定校验：选项数量、正确下标、题干非空、满分、要点数量。不合规题目
返回 None 由适配器丢弃并记 warning，不静默污染结果。

规范化结果额外保留内部素材下标，供 quality 门禁判断题目是否真的能溯源到素材；
该字段不属于对编排者的契约，适配器返回前删除。
"""

import json
import re
from typing import Any

from contexts.exam_paper_generation.domain.prompts import QUESTION_FULL_SCORE, TYPE_LABELS

# 不定项固定 4 个选项。
OPTION_COUNT = 4
# 论述/场景参考要点数量。
KEY_POINT_MIN = 3
KEY_POINT_MAX = 5
# Markdown 代码围栏，解析模型输出前剥离。
_FENCE_WRAPPER = re.compile(r"^\s*```(?:json)?\s*|\s*```\s*$", re.IGNORECASE)
# 解析开头常见的素材引用腔，如“素材指出，”“根据上述材料，”“文中提到：”。
# 只匹配句首，避免误删正文中正常出现的“材料”等词。
_META_EXPLANATION_PREFIX = re.compile(
    r"^(?:"
    r"(?:根据|从|结合|依据|按照)(?:上述|以上|提供的|所给|课程)?"
    r"(?:素材|材料|资料|课程内容|视频内容|文中|原文)(?:中|里)?\s*[：:，,。；;\s、]+"
    r"|(?:根据|从|结合|依据|按照)?(?:上述|以上|提供的|所给|课程)?"
    r"(?:素材|材料|资料|课程内容|视频内容|文中|原文)(?:中|里)?\s*"
    r"(?:指出|提到|显示|可知|说明|介绍|讲到|强调|认为|表明|写道|"
    r"可以看出|能够看出|不难看出|来看出|来看)\s*[：:，,。；;\s、]*"
    r")"
)


def parse_json_object(text: str) -> dict[str, Any] | None:
    """从模型文本中解析 JSON 对象，容忍 Markdown 代码围栏。

    参数:
        text: 模型返回的原始文本。

    返回:
        dict[str, Any] | None: 解析成功返回 dict；失败返回 None。
    """
    if not isinstance(text, str) or not text.strip():
        return None
    candidate = _FENCE_WRAPPER.sub("", text).strip()
    parsed = _loads(candidate)
    if parsed is not None:
        return parsed
    start = candidate.find("{")
    end = candidate.rfind("}")
    if start >= 0 and end > start:
        return _loads(candidate[start : end + 1])
    return None


def _loads(text: str) -> dict[str, Any] | None:
    """尝试 json.loads 并确认根节点是对象。

    参数:
        text: 候选 JSON 文本。

    返回:
        dict[str, Any] | None: 成功时返回对象，否则 None。
    """
    try:
        value = json.loads(text)
    except (ValueError, TypeError):
        return None
    return value if isinstance(value, dict) else None


def clean_explanation(text: str | None) -> str | None:
    """清理解析开头的素材引用腔，保留正文。

    参数:
        text: 模型返回的解析文本，可为 None。

    返回:
        str | None: 去掉“素材指出/根据材料/文中提到”等开头后的文本；
        没有匹配或清理后为空时返回原文。
    """
    if not isinstance(text, str):
        return text
    cleaned = _META_EXPLANATION_PREFIX.sub("", text).strip()
    return cleaned or text


def normalize_question(
    raw: Any,
    expected_type: str,
    items: list[dict[str, Any]],
    fallback_index: int = 0,
) -> dict[str, Any] | None:
    """校验单道模型输出并补齐来源字段。

    参数:
        raw: 模型返回的单题 dict。
        expected_type: 本批期望题型。
        items: 素材列表，用于按 source_index 取 video_id/chapter_id。
        fallback_index: source_index 缺失时的兜底素材下标。

    返回:
        dict[str, Any] | None: 规范化题目；结构或语义不合法返回 None。
        合法题目额外带有 ``_source_index``/``_source_index_valid`` 内部字段，
        供质量门禁取素材和判断溯源是否有效；适配器返回编排者前会删除它们。

    说明:
        ``source_index`` 是模型输出的内部字段；越界或缺失时仍使用兜底下标，
        但 ``_source_index_valid`` 为 False，由质量门禁决定是否丢弃。
    """
    if not isinstance(raw, dict) or raw.get("question_type") != expected_type:
        return None
    content, reference_answer = _normalize_payload(expected_type, raw)
    if content is None or reference_answer is None:
        return None
    explanation = raw.get("explanation")
    if explanation is not None and not isinstance(explanation, str):
        return None
    explanation = clean_explanation(explanation)
    if not items:
        return None
    resolved_index, source_valid = _resolve_source_index(
        raw.get("source_index"), items, fallback_index
    )
    item = items[resolved_index]
    return {
        "question_type": expected_type,
        "content": content,
        "reference_answer": reference_answer,
        "explanation": explanation,
        "video_id": item.get("video_id"),
        "chapter_id": item.get("chapter_id"),
        "full_score": QUESTION_FULL_SCORE,
        # 内部字段：质量门禁用它取对应素材，返回编排者前由适配器删除。
        "_source_index": resolved_index,
        "_source_index_valid": source_valid,
    }


def _normalize_payload(
    question_type: str, raw: dict[str, Any]
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """按题型规范化 content 与 reference_answer。

    参数:
        question_type: 题型。
        raw: 模型单题 dict。

    返回:
        tuple[dict | None, dict | None]: 两者都合法时返回结构；否则 (None, None)。
    """
    content = raw.get("content")
    reference = raw.get("reference_answer")
    if not isinstance(content, dict) or not isinstance(reference, dict):
        return None, None
    stem = content.get("stem")
    if not isinstance(stem, str) or not stem.strip():
        return None, None
    if question_type == "indefinite":
        return _normalize_indefinite(stem.strip(), content, reference)
    if question_type == "essay":
        normalized_reference = _normalize_key_points(reference)
        if normalized_reference is None:
            return None, None
        return {"stem": stem.strip()}, normalized_reference
    scenario = content.get("scenario")
    if not isinstance(scenario, str) or not scenario.strip():
        return None, None
    normalized_reference = _normalize_key_points(reference)
    if normalized_reference is None:
        return None, None
    return {"stem": stem.strip(), "scenario": scenario.strip()}, normalized_reference


def _normalize_indefinite(
    stem: str, content: dict[str, Any], reference: dict[str, Any]
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """校验不定项选项与正确下标。

    参数:
        stem: 已去空白的题干。
        content: 模型 content。
        reference: 模型 reference_answer。

    返回:
        tuple[dict | None, dict | None]: 合法结构或 (None, None)。
    """
    options = content.get("options")
    if not isinstance(options, list) or len(options) != OPTION_COUNT:
        return None, None
    cleaned_options = [option.strip() for option in options if isinstance(option, str)]
    if len(cleaned_options) != OPTION_COUNT or any(not option for option in cleaned_options):
        return None, None
    correct_options = reference.get("correct_options")
    if not isinstance(correct_options, list) or not correct_options:
        return None, None
    if any(
        isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < OPTION_COUNT
        for index in correct_options
    ):
        return None, None
    if len(correct_options) != len(set(correct_options)):
        return None, None
    return (
        {"stem": stem, "options": cleaned_options},
        {"correct_options": sorted(correct_options)},
    )


def _normalize_key_points(reference: dict[str, Any]) -> dict[str, Any] | None:
    """校验论述/场景参考答案的 reference 与 key_points。

    参数:
        reference: 模型 reference_answer。

    返回:
        dict | None: {"reference": str, "key_points": list[str]} 或 None。
    """
    reference_text = reference.get("reference")
    if not isinstance(reference_text, str) or not reference_text.strip():
        return None
    key_points = reference.get("key_points")
    if not isinstance(key_points, list) or not KEY_POINT_MIN <= len(key_points) <= KEY_POINT_MAX:
        return None
    cleaned = [point.strip() for point in key_points if isinstance(point, str)]
    if len(cleaned) != len(key_points) or any(not point for point in cleaned):
        return None
    return {"reference": reference_text.strip(), "key_points": cleaned}


def _resolve_source_index(
    source_index: Any, items: list[dict[str, Any]], fallback_index: int
) -> tuple[int, bool]:
    """解析模型素材下标，并标记它是否真实有效。

    参数:
        source_index: 模型输出的素材编号。
        items: 素材列表。
        fallback_index: 越界或缺失时使用的兜底下标。

    返回:
        tuple[int, bool]: (实际使用的素材下标, 模型下标是否有效)。
        无效时仍返回兜底下标，保证题目可落库；质量门禁再决定是否丢弃。
    """
    if (
        isinstance(source_index, int)
        and not isinstance(source_index, bool)
        and 0 <= source_index < len(items)
    ):
        return source_index, True
    return fallback_index % len(items), False


def normalize_questions(
    raw_questions: Any,
    expected_type: str,
    items: list[dict[str, Any]],
    start_index: int = 0,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    """批量校验模型输出并去重。

    参数:
        raw_questions: 模型 questions 数组。
        expected_type: 期望题型。
        items: 素材列表。
        start_index: 本批第一题的兜底素材下标。
        limit: 最多保留多少道；None 表示不限制。

    返回:
        list[dict[str, Any]]: 合法题目列表；同题干重复的只保留第一道。
    """
    if not isinstance(raw_questions, list):
        return []
    normalized: list[dict[str, Any]] = []
    seen_stems: set[str] = set()
    for offset, raw in enumerate(raw_questions):
        question = normalize_question(raw, expected_type, items, start_index + offset)
        if question is None:
            continue
        stem = question["content"]["stem"]
        if stem in seen_stems:
            continue
        seen_stems.add(stem)
        normalized.append(question)
        if limit is not None and len(normalized) >= limit:
            break
    return normalized


def type_label(question_type: str) -> str:
    """返回题型中文名，未知题型原样返回。

    参数:
        question_type: 题型枚举。

    返回:
        str: 中文名或原值。
    """
    return TYPE_LABELS.get(question_type, question_type)
