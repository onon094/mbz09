"""判分契约 Schema 副本（生产者侧）。

本文件属于 exam_grading 的 domain 层，是 ``self_practice/domain/contracts.py`` 中
判分请求/结果 Schema 的逐字副本。三个上下文零导入，两份 Schema 由
``tests/unit/practice/test_contract_schema.py`` 断言相等；修改时必须同步两侧。
"""

from typing import Any

# 四类题型的冻结枚举，与 v0.5 数据字典一致。
QUESTION_TYPES: tuple[str, ...] = ("indefinite", "essay", "code", "scenario")
# 两种会话模式的冻结枚举。
SESSION_MODES: tuple[str, ...] = ("practice", "chapter_exam")
# 判分状态枚举。
GRADING_STATUSES: tuple[str, ...] = ("pending", "graded", "manual_review")

_GRADE_ITEM_SCHEMA = {
    "type": "object",
    "required": ["question_id", "question_type", "content", "reference_answer", "full_score"],
    "properties": {
        "question_id": {"type": "string", "minLength": 1},
        "question_type": {"type": "string", "enum": list(QUESTION_TYPES)},
        "content": {"type": "object"},
        "reference_answer": {"type": "object"},
        "full_score": {"type": "number", "exclusiveMinimum": 0},
    },
    "additionalProperties": False,
}

# 判分请求：题目与作答都带 question_id，由生产者按 ID 对齐。
GRADING_REQUEST_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["items", "answers"],
    "properties": {
        "items": {"type": "array", "minItems": 1, "items": _GRADE_ITEM_SCHEMA},
        "answers": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["question_id", "answer_content"],
                "properties": {
                    "question_id": {"type": "string", "minLength": 1},
                    "answer_content": {},
                },
                "additionalProperties": False,
            },
        },
    },
    "additionalProperties": False,
}

# 判分结果：manual_review 时 score/is_correct 必须为 null，不得填 0。
GRADING_RESULT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["results"],
    "properties": {
        "results": {
            "type": "array",
            "items": {
                "type": "object",
                "required": [
                    "question_id",
                    "is_correct",
                    "score",
                    "feedback",
                    "grading_status",
                ],
                "properties": {
                    "question_id": {"type": "string", "minLength": 1},
                    "is_correct": {"type": ["boolean", "null"]},
                    "score": {"type": ["number", "null"]},
                    "feedback": {"type": ["string", "null"]},
                    "grading_status": {"type": "string", "enum": list(GRADING_STATUSES)},
                },
                "additionalProperties": False,
            },
        },
    },
    "additionalProperties": False,
}


def schema_documents() -> dict[str, dict[str, Any]]:
    """返回生产者侧两份判分契约，供测试与契约比对。

    返回:
        dict[str, dict[str, Any]]: grading_request/grading_result 两份 Schema。
    """
    return {
        "grading_request": GRADING_REQUEST_SCHEMA,
        "grading_result": GRADING_RESULT_SCHEMA,
    }
