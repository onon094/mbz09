"""客观题确定性判分（纯函数）。

本文件属于 exam_grading 的 domain 层，实现设计说明书 §9.2：
- 不定项：所选下标集合与正确集合完全相等才得满分，否则 0；
- 代码：逐空 strip 后精确比对（区分大小写），按命中比例给分；
- 空作答：0 分且不调用模型；
- 缺答由适配器补 0 分并标注「未作答」。
"""

from typing import Any


def grade_indefinite(
    answer_content: Any, correct_options: Any, full_score: float
) -> tuple[bool, float, str]:
    """判分不定项选择题。

    参数:
        answer_content: 学生作答，期望为去重后的 int 列表。
        correct_options: 参考答案下标列表，非空且取值 0–3。
        full_score: 单题满分，必须大于 0。

    返回:
        tuple[bool, float, str]: (是否全对, 得分, 反馈文本)。
    """
    if not isinstance(answer_content, list) or not answer_content:
        return False, 0.0, "未作答"
    if not isinstance(correct_options, list) or not correct_options:
        return False, 0.0, "参考答案缺失"
    selected = {value for value in answer_content if isinstance(value, int) and not isinstance(value, bool)}
    correct = {value for value in correct_options if isinstance(value, int) and not isinstance(value, bool)}
    if selected == correct:
        return True, round(float(full_score), 2), "正确"
    return False, 0.0, "所选选项与正确答案不一致"


def grade_code(answer_content: Any, reference_blanks: Any, full_score: float) -> tuple[bool, float, str]:
    """判分代码填空题：按命中空数比例给分。

    参数:
        answer_content: 学生作答，期望为字符串数组。
        reference_blanks: 参考答案字符串数组，长度即总空数。
        full_score: 单题满分，必须大于 0。

    返回:
        tuple[bool, float, str]: (是否全对, 得分, 反馈文本)。
    """
    if not isinstance(reference_blanks, list) or not reference_blanks:
        return False, 0.0, "参考答案缺失"
    blanks = [str(value).strip() for value in reference_blanks]
    if not isinstance(answer_content, list) or not answer_content:
        return False, 0.0, "未作答"
    submitted = [str(value).strip() for value in answer_content]
    if all(not value for value in submitted):
        return False, 0.0, "未作答"
    hits = sum(
        1
        for index, expected in enumerate(blanks)
        if index < len(submitted) and submitted[index] == expected
    )
    score = round(float(full_score) * hits / len(blanks), 2)
    if hits == len(blanks):
        return True, score, "全部正确"
    return False, score, f"命中 {hits}/{len(blanks)} 个空"


def grade_objective(
    question_type: str, answer_content: Any, reference_answer: dict[str, Any], full_score: float
) -> tuple[bool, float, str]:
    """按题型分派客观题判分。

    参数:
        question_type: indefinite 或 code。
        answer_content: 学生作答 JSON。
        reference_answer: 参考答案 JSON。
        full_score: 单题满分。

    返回:
        tuple[bool, float, str]: (是否正确, 得分, 反馈)。

    异常:
        ValueError: 题型不是客观题。
    """
    if question_type == "indefinite":
        return grade_indefinite(
            answer_content, reference_answer.get("correct_options"), full_score
        )
    if question_type == "code":
        return grade_code(answer_content, reference_answer.get("blanks"), full_score)
    raise ValueError(f"不是客观题：{question_type}")
