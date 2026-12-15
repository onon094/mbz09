"""FR-027 题目与参考答案的中文可读文本。

数据库保留原始 JSON，管理端题目列表同时返回原始结构与本模块生成的
「题干/参考答案」文本，便于运营、教研直接阅读。这里只做展示整理，
不判分、不改写题型、不替代练习领域的结构校验。
"""

from __future__ import annotations

import json
from typing import Any

_OPTION_LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def _mapping(value: Any) -> dict[str, Any]:
    """把数据库 JSON 值转成字典；非对象按空结构处理。"""
    return value if isinstance(value, dict) else {}


def _text(value: Any) -> str:
    """把字段转成去除首尾空白的展示文本；None 返回空串。"""
    if value is None:
        return ""
    return str(value).strip()


def _fallback_json(value: dict[str, Any]) -> str:
    """题型专属字段缺失时退回格式化 JSON，避免页面只显示空白。"""
    if not value:
        return "—"
    try:
        return json.dumps(value, ensure_ascii=False, indent=2)
    except (TypeError, ValueError):
        return str(value)


def _option_letter(index: int) -> str:
    """选项下标转大写字母；超出 A-Z 时保留数字，避免渲染异常。"""
    if 0 <= index < len(_OPTION_LETTERS):
        return _OPTION_LETTERS[index]
    return str(index)


def _key_point_lines(reference: dict[str, Any]) -> list[str]:
    """把主观题评分要点整理成编号列表。"""
    points = reference.get("key_points")
    if not isinstance(points, list):
        return []
    lines: list[str] = []
    for point_index, point in enumerate(points, start=1):
        text = _text(point)
        if text:
            lines.append(f"{point_index}. {text}")
    return lines


def render_question_text(question_type: str, content: dict[str, Any] | None) -> str:
    """把题目 JSON 渲染为题干文本。

    参数:
        question_type: indefinite / essay / code / scenario。
        content: practice_question.content 原始 JSON。

    返回:
        str: 多行题干文本；缺少数据时返回「—」或格式化 JSON。
    """
    data = _mapping(content)
    if not data:
        return "—"

    if question_type == "indefinite":
        lines: list[str] = []
        stem = _text(data.get("stem"))
        if stem:
            lines.append(stem)
        options = data.get("options")
        if isinstance(options, list):
            for option_index, option in enumerate(options):
                lines.append(f"{_option_letter(option_index)}. {_text(option)}")
        return "\n".join(lines) if lines else _fallback_json(data)

    if question_type == "code":
        sections: list[str] = []
        stem = _text(data.get("stem"))
        if stem:
            sections.append(stem)
        code = _text(data.get("code"))
        if code:
            sections.append(f"【代码】\n{code}")
        return "\n\n".join(sections) if sections else _fallback_json(data)

    if question_type == "scenario":
        sections = []
        scenario = _text(data.get("scenario"))
        stem = _text(data.get("stem"))
        if scenario:
            sections.append(f"【场景】\n{scenario}")
        if stem:
            sections.append(f"【题目】\n{stem}" if scenario else stem)
        return "\n\n".join(sections) if sections else _fallback_json(data)

    if question_type == "essay":
        stem = _text(data.get("stem"))
        return stem or _fallback_json(data)

    return _fallback_json(data)


def render_reference_answer_text(
    question_type: str,
    reference_answer: dict[str, Any] | None,
) -> str:
    """把参考答案 JSON 渲染为可读文本。

    参数:
        question_type: indefinite / essay / code / scenario。
        reference_answer: practice_question.reference_answer 原始 JSON。

    返回:
        str: 不定项为选项字母，代码题为各空答案，主观题为参考要点；
        缺少数据时返回「—」或格式化 JSON。
    """
    data = _mapping(reference_answer)
    if not data:
        return "—"

    if question_type == "indefinite":
        correct_options = data.get("correct_options")
        if isinstance(correct_options, list) and correct_options:
            labels: list[str] = []
            for value in correct_options:
                if isinstance(value, int) and not isinstance(value, bool):
                    labels.append(_option_letter(value))
                else:
                    labels.append(_text(value))
            return "、".join(label for label in labels if label) or _fallback_json(data)
        return _fallback_json(data)

    if question_type == "code":
        blanks = data.get("blanks")
        if isinstance(blanks, list) and blanks:
            return "\n".join(
                f"空{blank_index}：{_text(answer) or '（空）'}"
                for blank_index, answer in enumerate(blanks, start=1)
            )
        return _fallback_json(data)

    if question_type in {"essay", "scenario"}:
        sections: list[str] = []
        reference = _text(data.get("reference"))
        if reference:
            sections.append(reference)
        points = _key_point_lines(data)
        if points:
            sections.append("评分要点：\n" + "\n".join(points))
        return "\n\n".join(sections) if sections else _fallback_json(data)

    return _fallback_json(data)
