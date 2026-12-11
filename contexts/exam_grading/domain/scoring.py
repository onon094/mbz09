"""主观题评分口径与汇总辅助（纯函数）。

本文件属于 exam_grading 的 domain 层：满分裁剪到 [0, full_score]、按 0.6 阈值
判定是否及格、异常结果统一转 manual_review（分数与正确性保持 null，禁止写成 0）。
"""

from typing import Any

# 主观题及格比例（设计说明书 §9.3）。
PASS_RATIO = 0.6
# 人工复核固定反馈，避免把异常伪装成 0 分。
MANUAL_REVIEW_FEEDBACK = "AI 批改暂不可用，已转人工复核"


def round_score(value: float) -> float:
    """把分数保留两位小数。

    参数:
        value: 原始分数。

    返回:
        float: 两位小数分数。
    """
    return round(float(value), 2)


def clamp_score(value: float, full_score: float) -> float:
    """把模型返回的分数裁剪到 [0, full_score]。

    参数:
        value: 模型返回分数，可能越界。
        full_score: 单题满分，必须大于 0。

    返回:
        float: 合法分数，保留两位小数。

    异常:
        ValueError: full_score 不是正数。
    """
    if full_score <= 0:
        raise ValueError("full_score 必须大于 0")
    return round_score(min(max(float(value), 0.0), float(full_score)))


def subjective_is_correct(score: float | None, full_score: float) -> bool | None:
    """按「得分 ≥ 0.6 × 满分」判定主观题是否正确。

    参数:
        score: 已裁剪得分；None 表示待人工复核。
        full_score: 单题满分。

    返回:
        bool | None: None 表示未评分，不能当作错误答案。
    """
    if score is None:
        return None
    return float(score) >= float(full_score) * PASS_RATIO


def manual_review_result(question_id: str) -> dict[str, Any]:
    """构造人工复核结果（score/is_correct 为 null）。

    参数:
        question_id: 题目 ID。

    返回:
        dict[str, Any]: 符合判分结果契约的单题 dict。
    """
    return {
        "question_id": question_id,
        "is_correct": None,
        "score": None,
        "feedback": MANUAL_REVIEW_FEEDBACK,
        "grading_status": "manual_review",
    }


def graded_result(
    question_id: str, is_correct: bool, score: float, feedback: str
) -> dict[str, Any]:
    """构造已判分结果。

    参数:
        question_id: 题目 ID。
        is_correct: 是否正确/及格。
        score: 得分，保留两位小数。
        feedback: 面向学生的简短反馈。

    返回:
        dict[str, Any]: 符合判分结果契约的单题 dict。
    """
    return {
        "question_id": question_id,
        "is_correct": bool(is_correct),
        "score": round_score(score),
        "feedback": feedback,
        "grading_status": "graded",
    }
