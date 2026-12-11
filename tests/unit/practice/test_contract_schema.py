"""两份跨上下文 JSON Schema 必须逐字相等，防止字段漂移。"""

import jsonschema

from contexts.exam_grading.domain import schemas as grading_schemas
from contexts.exam_paper_generation.domain import schemas as generation_schemas
from contexts.self_practice.domain import contracts


def test_generation_schemas_match_producer_copy():
    assert (
        generation_schemas.GENERATION_REQUEST_SCHEMA
        == contracts.GENERATION_REQUEST_SCHEMA
    )
    assert (
        generation_schemas.GENERATION_RESULT_SCHEMA
        == contracts.GENERATION_RESULT_SCHEMA
    )


def test_grading_schemas_match_producer_copy():
    assert grading_schemas.GRADING_REQUEST_SCHEMA == contracts.GRADING_REQUEST_SCHEMA
    assert grading_schemas.GRADING_RESULT_SCHEMA == contracts.GRADING_RESULT_SCHEMA


def test_sample_generation_request_and_result_are_valid():
    request = {
        "mode": "practice",
        "course_id": "course-1",
        "chapter_id": None,
        "counts": {
            "indefinite": 1,
            "essay": 0,
            "code": 0,
            "scenario": 0,
            "total": 1,
        },
        "items": [
            {
                "video_id": "video-1",
                "chapter_id": "chapter-1",
                "title": "标题",
                "content": "正文",
                "summary": "摘要",
                "duration_seconds": 10.0,
            }
        ],
    }
    jsonschema.validate(request, contracts.GENERATION_REQUEST_SCHEMA)
    result = {
        "questions": [
            {
                "question_type": "indefinite",
                "content": {"stem": "题干", "options": ["A", "B", "C", "D"]},
                "reference_answer": {"correct_options": [0, 2]},
                "explanation": "解析",
                "video_id": "video-1",
                "chapter_id": "chapter-1",
                "full_score": 10.0,
            }
        ],
        "warnings": [],
    }
    jsonschema.validate(result, contracts.GENERATION_RESULT_SCHEMA)


def test_sample_grading_request_and_result_are_valid():
    request = {
        "items": [
            {
                "question_id": "q1",
                "question_type": "essay",
                "content": {"stem": "题干"},
                "reference_answer": {"reference": "参考", "key_points": ["一", "二", "三"]},
                "full_score": 10.0,
            }
        ],
        "answers": [{"question_id": "q1", "answer_content": "作答"}],
    }
    jsonschema.validate(request, contracts.GRADING_REQUEST_SCHEMA)
    result = {
        "results": [
            {
                "question_id": "q1",
                "is_correct": None,
                "score": None,
                "feedback": "AI 批改暂不可用，已转人工复核",
                "grading_status": "manual_review",
            }
        ]
    }
    jsonschema.validate(result, contracts.GRADING_RESULT_SCHEMA)
