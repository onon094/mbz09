"""主观题批改提示词（纯函数）。

本文件属于 exam_grading 的 domain 层，只负责拼装 messages；不调用模型、不解析结果。
提示词要求模型只输出 JSON，评分以参考要点覆盖为主，允许 0.5 粒度，并指出缺失要点。
"""

from typing import Any


def _content_text(content: dict[str, Any]) -> str:
    """把题干/场景拼成可读文本。

    参数:
        content: 题目 content JSON，可能含 stem/scenario。

    返回:
        str: 题干；场景题追加场景描述。
    """
    stem = str(content.get("stem") or "")
    scenario = content.get("scenario")
    if isinstance(scenario, str) and scenario.strip():
        return f"题干：{stem}\n场景：{scenario.strip()}"
    return f"题干：{stem}"


def _answer_text(answer_content: Any) -> str:
    """把学生作答转成文本，非字符串按 JSON 原样展示。

    参数:
        answer_content: 学生作答 JSON。

    返回:
        str: 可放入提示词的作答文本。
    """
    if isinstance(answer_content, str):
        return answer_content
    return str(answer_content)


def build_grading_messages(
    item: dict[str, Any], answer_content: Any
) -> list[dict[str, str]]:
    """构造一道主观题的批改提示词。

    参数:
        item: 含 question_type/content/reference_answer/full_score 的题目 dict。
        answer_content: 学生原始作答。

    返回:
        list[dict[str, str]]: 依次为 system 与 user 的消息列表。
    """
    full_score = float(item.get("full_score") or 0)
    reference = item.get("reference_answer") or {}
    reference_text = str(reference.get("reference") or "")
    key_points = reference.get("key_points") or []
    points_text = "\n".join(f"- {point}" for point in key_points) or "（无参考要点）"
    system = (
        "你是课程阅卷助手。\n"
        "【批改】只输出 JSON 对象，不要输出 Markdown 代码围栏或多余解释。\n"
        "评分规则：\n"
        "1. 以参考要点覆盖为主，允许 0.5 分粒度；\n"
        f"2. score 必须在 0 到 {full_score} 之间；\n"
        "3. 不编造参考要点之外的依据；\n"
        "4. 指出学生缺失的要点，中文 2–4 句，不评价学生人品。"
    )
    user = (
        f"{_content_text(item.get('content') or {})}\n\n"
        f"参考要点：{reference_text}\n{points_text}\n\n"
        f"满分：{full_score}\n"
        f"学生作答：{_answer_text(answer_content)}\n\n"
        '只输出：{"score": 数字, "feedback": "评语"}'
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]
