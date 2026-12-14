"""self_practice 与两个生产者之间的 JSON Schema 契约（权威副本）。

本文件属于 domain 层，只保存 JSON 可序列化的 Schema 字典，不执行校验、不导入
jsonschema。编排者在收到生产者结果后自行校验；生产者在自己的
``domain/schemas.py`` 保留逐字一致的副本，并由
``tests/unit/practice/test_contract_schema.py`` 断言两份 Schema 相等，防止字段漂移。

约定：
- 所有字段 snake_case；
- 题量为非负整数，total 等于四类之和由业务规则保证；
- 生成结果中的题目不得提前暴露给前端；
- 判分结果中 manual_review 允许 score/is_correct 为 null，禁止写成 0。
"""

from typing import Any

# 四类题型的冻结枚举，与 v0.5 数据字典一致。
QUESTION_TYPES: tuple[str, ...] = ("indefinite", "essay", "code", "scenario")
# 两种会话模式的冻结枚举。
SESSION_MODES: tuple[str, ...] = ("practice", "chapter_exam")
# 判分状态枚举。
GRADING_STATUSES: tuple[str, ...] = ("pending", "graded", "manual_review")

_COUNT_PROPERTIES = {
    "indefinite": {"type": "integer", "minimum": 0},
    "essay": {"type": "integer", "minimum": 0},
    "code": {"type": "integer", "minimum": 0},
    "scenario": {"type": "integer", "minimum": 0},
    "total": {"type": "integer", "minimum": 0},
}

_CONTENT_ITEM_SCHEMA = {
    "type": "object",
    "required": ["video_id", "title", "content", "summary"],
    "properties": {
        "video_id": {"type": "string", "minLength": 1},
        "chapter_id": {"type": ["string", "null"]},
        "title": {"type": "string"},
        "content": {"type": "string"},
        "summary": {"type": "string"},
        "duration_seconds": {"type": ["number", "null"]},
    },
    "additionalProperties": False,
}

_GENERATED_QUESTION_SCHEMA = {
    "type": "object",
    "required": [
        "question_type",
        "content",
        "reference_answer",
        "explanation",
        "video_id",
        "chapter_id",
        "full_score",
    ],
    "properties": {
        "question_type": {"type": "string", "enum": list(QUESTION_TYPES)},
        "content": {"type": "object"},
        "reference_answer": {"type": "object"},
        "explanation": {"type": ["string", "null"]},
        "video_id": {"type": ["string", "null"]},
        "chapter_id": {"type": ["string", "null"]},
        "full_score": {"type": "number", "exclusiveMinimum": 0},
    },
    "additionalProperties": False,
}

# 出题请求：mode/course_id/counts/items 必填；items 至少 1 条。
GENERATION_REQUEST_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["mode", "course_id", "counts", "items"],
    "properties": {
        "mode": {"type": "string", "enum": list(SESSION_MODES)},
        "course_id": {"type": "string", "minLength": 1},
        "chapter_id": {"type": ["string", "null"]},
        "counts": {
            "type": "object",
            "required": ["indefinite", "essay", "code", "scenario", "total"],
            "properties": _COUNT_PROPERTIES,
            "additionalProperties": False,
        },
        "items": {
            "type": "array",
            "minItems": 1,
            "items": _CONTENT_ITEM_SCHEMA,
        },
        "avoid_stems": {
            "type": "array",
            "maxItems": 40,
            "items": {"type": "string", "maxLength": 200},
        },
    },
    "additionalProperties": False,
}

# 出题结果：questions 可以为空数组（由编排者判断是否全失败）并附 warnings。
GENERATION_RESULT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["questions", "warnings"],
    "properties": {
        "questions": {
            "type": "array",
            "items": _GENERATED_QUESTION_SCHEMA,
        },
        "warnings": {"type": "array", "items": {"type": "string"}},
    },
    "additionalProperties": False,
}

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
    """返回四份契约的浅拷贝，供测试或调用方只读比对。

    返回:
        dict[str, dict[str, Any]]: 键为 generation_request/generation_result/
        grading_request/grading_result 的 Schema 字典。
    """
    return {
        "generation_request": GENERATION_REQUEST_SCHEMA,
        "generation_result": GENERATION_RESULT_SCHEMA,
        "grading_request": GRADING_REQUEST_SCHEMA,
        "grading_result": GRADING_RESULT_SCHEMA,
    }
