"""出题契约 Schema 副本（生产者侧）。

本文件属于 exam_paper_generation 的 domain 层，是 ``self_practice/domain/contracts.py``
中出题请求/结果 Schema 的逐字副本。因三个上下文零导入，生产者不能 import 编排者的
契约；两份 Schema 由 ``tests/unit/practice/test_contract_schema.py`` 断言相等，
防止字段漂移。修改时必须同步两侧。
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


def schema_documents() -> dict[str, dict[str, Any]]:
    """返回生产者侧两份出题契约，供测试与契约比对。

    返回:
        dict[str, dict[str, Any]]: generation_request/generation_result 两份 Schema。
    """
    return {
        "generation_request": GENERATION_REQUEST_SCHEMA,
        "generation_result": GENERATION_RESULT_SCHEMA,
    }
