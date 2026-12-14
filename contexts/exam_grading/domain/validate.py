"""判分结果解析与校验（纯函数）。

本文件属于 exam_grading 的 domain 层：剥离模型输出的 Markdown 围栏、校验 JSON 结构、
裁剪分数到 [0, full_score]。解析失败返回 None，由适配器转 manual_review，
绝不把异常写成 0 分。
"""

import json
import re
from typing import Any

from contexts.exam_grading.domain.scoring import clamp_score

# Markdown 代码围栏，解析模型输出前剥离。
_FENCE_WRAPPER = re.compile(r"^\s*```(?:json)?\s*|\s*```\s*$", re.IGNORECASE)


def parse_json_object(text: str) -> dict[str, Any] | None:
    """从模型文本中解析 JSON 对象。

    参数:
        text: 模型返回文本，可能带代码围栏。

    返回:
        dict[str, Any] | None: 解析成功返回 dict，否则 None。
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


def normalize_subjective_output(
    text: str, full_score: float
) -> tuple[float | None, str | None]:
    """解析并校验模型批改输出。

    参数:
        text: 模型返回文本。
        full_score: 单题满分，必须大于 0。

    返回:
        tuple[float | None, str | None]: (裁剪后的分数, 评语)；解析失败返回 (None, None)。
    """
    payload = parse_json_object(text)
    if payload is None:
        return None, None
    score = payload.get("score")
    feedback = payload.get("feedback")
    if isinstance(score, bool) or not isinstance(score, int | float):
        return None, None
    if not isinstance(feedback, str) or not feedback.strip():
        return None, None
    return clamp_score(float(score), full_score), feedback.strip()
