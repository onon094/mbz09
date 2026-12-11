"""self_practice 应用层映射器。

本文件属于 application 层，负责两件事：
1. 把出题生产者返回的 dict 转成领域对象 ``GeneratedQuestion``；
2. 把领域结果转成与 API 契约一致的普通 dict（时间用 ``iso8601`` 输出 Z 结尾，
   金额转 float，未提交详情不返回参考答案与解析）。

所有函数不访问数据库、不调用模型，便于单测。
"""

from decimal import Decimal
from typing import Any

from contexts.self_practice.domain.types import (
    CreateSessionResult,
    GeneratedQuestion,
    QuestionResult,
    QuestionView,
    SessionDetail,
    SessionSummary,
    StoredQuestion,
    SubmitResult,
)
from shared.common.util.data import iso8601


def _float(value: Decimal | None) -> float | None:
    """把 Decimal 金额转成 JSON number；None 保持 None。

    参数:
        value: 金额或 None。

    返回:
        float | None: 两位小数 float。
    """
    return None if value is None else float(value)


def parse_generated_questions(payload: dict[str, Any]) -> list[GeneratedQuestion]:
    """把生产者 questions 数组转成领域对象。

    参数:
        payload: 已通过 JSON Schema 校验的出题结果。

    返回:
        list[GeneratedQuestion]: 尚未分配 question_id/sort_order 的题目。
    """
    questions: list[GeneratedQuestion] = []
    for raw in payload.get("questions", []):
        questions.append(
            GeneratedQuestion(
                question_type=raw["question_type"],
                content=dict(raw.get("content") or {}),
                reference_answer=dict(raw.get("reference_answer") or {}),
                explanation=raw.get("explanation"),
                video_id=raw.get("video_id"),
                chapter_id=raw.get("chapter_id"),
                full_score=Decimal(str(raw["full_score"])).quantize(Decimal("0.01")),
            )
        )
    return questions


def question_view(question: StoredQuestion) -> QuestionView:
    """把已落库题目转成脱敏题面。

    参数:
        question: 已落库题目快照。

    返回:
        QuestionView: 只含 question_id/sort_order/question_type/content/full_score。
    """
    return QuestionView(
        question_id=question.question_id,
        sort_order=question.sort_order,
        question_type=question.question_type,
        content=question.content,
        full_score=question.full_score,
    )


def to_created_response(result: CreateSessionResult) -> dict[str, Any]:
    """把创建会话结果转成 201 响应体。

    参数:
        result: 应用层返回的会话、脱敏题面与告警。

    返回:
        dict[str, Any]: 与 §11.2 响应一致的 dict，不含参考答案与解析。
    """
    return {
        "practice_id": result.session.practice_id,
        "session_type": result.session.session_type,
        "question_count": len(result.questions),
        "full_score": _float(result.session.full_score),
        "warnings": list(result.warnings),
        "questions": [
            {
                "question_id": view.question_id,
                "sort_order": view.sort_order,
                "question_type": view.question_type,
                "content": view.content,
                "full_score": _float(view.full_score),
            }
            for view in result.questions
        ],
    }


def to_submit_response(result: SubmitResult) -> dict[str, Any]:
    """把提交判分结果转成 200 响应体。

    参数:
        result: 应用层返回的总分、正确数与逐题结果。

    返回:
        dict[str, Any]: 与 §11.3 响应一致的 dict（含答案与解析，提交后可见）。
    """
    return {
        "practice_id": result.practice_id,
        "total_score": _float(result.total_score),
        "full_score": _float(result.full_score),
        "question_count": result.question_count,
        "correct_count": result.correct_count,
        "results": [
            {
                "question_id": item.question_id,
                "question_type": item.question_type,
                "is_correct": item.is_correct,
                "score": _float(item.score),
                "full_score": _float(item.full_score),
                "grading_status": item.grading_status,
                "feedback": item.feedback,
                "reference_answer": item.reference_answer,
                "explanation": item.explanation,
            }
            for item in result.results
        ],
    }


def to_summary(summary: SessionSummary) -> dict[str, Any]:
    """把会话摘要转成列表行。

    参数:
        summary: 历史/未完成列表摘要。

    返回:
        dict[str, Any]: 与 §11.4 列表项一致的 dict。
    """
    return {
        "practice_id": summary.practice_id,
        "session_type": summary.session_type,
        "course_title": summary.course_title,
        "question_count": summary.question_count,
        "correct_count": summary.correct_count,
        "total_score": _float(summary.total_score),
        "full_score": _float(summary.full_score),
        "started_at": iso8601(summary.started_at),
        "submitted_at": iso8601(summary.submitted_at) if summary.submitted_at else None,
        "status": summary.status,
    }


def to_detail(detail: SessionDetail) -> dict[str, Any]:
    """把会话详情转成响应 dict，并按状态脱敏。

    参数:
        detail: 会话、题目、作答与聚合计数。

    返回:
        dict[str, Any]: 未提交时每题无答案/解析；已提交时追加判分字段。
    """
    answers = {answer.question_id: answer for answer in detail.answers}
    submitted = detail.session.status == "submitted"
    questions: list[dict[str, Any]] = []
    for question in detail.questions:
        item: dict[str, Any] = {
            "question_id": question.question_id,
            "sort_order": question.sort_order,
            "question_type": question.question_type,
            "content": question.content,
            "full_score": _float(question.full_score),
        }
        if submitted:
            answer = answers.get(question.question_id)
            item.update(
                {
                    "answer_content": answer.answer_content if answer else None,
                    "is_correct": answer.is_correct if answer else None,
                    "score": _float(answer.score) if answer else None,
                    "feedback": answer.feedback if answer else None,
                    "grading_status": answer.grading_status if answer else "pending",
                    "reference_answer": question.reference_answer,
                    "explanation": question.explanation,
                }
            )
        questions.append(item)
    return {
        "practice_id": detail.session.practice_id,
        "session_type": detail.session.session_type,
        "course_id": detail.session.course_id,
        "course_title": detail.session.course_title,
        "video_ids": detail.session.video_ids,
        "status": detail.session.status,
        "started_at": iso8601(detail.session.started_at),
        "submitted_at": iso8601(detail.session.submitted_at)
        if detail.session.submitted_at
        else None,
        "total_score": _float(detail.session.total_score),
        "full_score": _float(detail.session.full_score),
        "question_count": detail.question_count,
        "correct_count": detail.correct_count,
        "questions": questions,
    }


def question_result(question: StoredQuestion, result: Any) -> QuestionResult:
    """把已落库题目与判分结果合并成返回对象。

    参数:
        question: 题目快照（含参考答案与解析）。
        result: 领域 GradeResult。

    返回:
        QuestionResult: 提交后可见的逐题结果。
    """
    return QuestionResult(
        question_id=question.question_id,
        question_type=question.question_type,
        is_correct=result.is_correct,
        score=result.score,
        full_score=question.full_score,
        grading_status=result.grading_status,
        feedback=result.feedback,
        reference_answer=question.reference_answer,
        explanation=question.explanation,
    )
