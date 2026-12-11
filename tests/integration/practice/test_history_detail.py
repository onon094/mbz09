"""历史列表与会话详情集成测试：过滤、分页、路由顺序与脱敏。"""

from unittest.mock import AsyncMock

from practice_helpers import create_session, submit_session
from sqlalchemy.exc import SQLAlchemyError

from contexts.self_practice.infrastructure.repository import PracticeRepository

# 与 conftest 保持一致的主测试学生。
STUDENT_ID = "00000000-0000-4000-8000-000000000001"


async def test_recent_question_stems_are_available_for_regeneration(env, practice_payload):
    await create_session(env, practice_payload())

    async with env.session_factory() as session:
        repository = PracticeRepository(session)
        stems = await repository.list_recent_question_stems(
            student_id=STUDENT_ID,
            course_id="inline-course",
            session_type="practice",
        )
        other_course_stems = await repository.list_recent_question_stems(
            student_id=STUDENT_ID,
            course_id="other-course",
            session_type="practice",
        )

    assert len(stems) == 14
    assert all(isinstance(stem, str) and stem for stem in stems)
    assert other_course_stems == []


async def test_history_lists_only_submitted_and_filters_type(env, practice_payload, exam_payload):
    practice = await create_session(env, practice_payload())
    practice_result = await submit_session(env, practice["practice_id"], practice["questions"])
    exam = await create_session(env, exam_payload)
    await submit_session(env, exam["practice_id"], exam["questions"])
    # 第三条练习保持 in_progress，历史列表不应包含。
    in_progress = await create_session(env, practice_payload())

    response = await env.client.get("/api/v1/practice/sessions", headers=env.headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total"] == 2
    assert body["page"] == 1
    assert body["page_size"] == 20
    assert len(body["items"]) == 2
    assert all(item["status"] == "submitted" for item in body["items"])
    assert {item["session_type"] for item in body["items"]} == {"practice", "chapter_exam"}
    practice_item = next(item for item in body["items"] if item["session_type"] == "practice")
    assert practice_item["practice_id"] == practice["practice_id"]
    assert practice_item["question_count"] == 14
    assert practice_item["correct_count"] == 14
    assert practice_item["total_score"] == practice_result["total_score"]

    filtered = await env.client.get(
        "/api/v1/practice/sessions?session_type=chapter_exam", headers=env.headers
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["practice_id"] == exam["practice_id"]

    paged = await env.client.get(
        "/api/v1/practice/sessions?page=1&page_size=1", headers=env.headers
    )
    assert paged.status_code == 200
    assert paged.json()["total"] == 2
    assert len(paged.json()["items"]) == 1

    in_progress_list = await env.client.get(
        "/api/v1/practice/sessions/in-progress", headers=env.headers
    )
    assert in_progress_list.status_code == 200
    assert in_progress_list.json()["total"] == 1
    assert in_progress_list.json()["items"][0]["practice_id"] == in_progress["practice_id"]


async def test_in_progress_route_is_not_swallowed_by_detail(env, practice_payload):
    created = await create_session(env, practice_payload())
    response = await env.client.get(
        "/api/v1/practice/sessions/in-progress", headers=env.headers
    )
    assert response.status_code == 200
    assert response.json()["items"][0]["practice_id"] == created["practice_id"]


async def test_detail_of_in_progress_is_sanitized(env, practice_payload):
    created = await create_session(env, practice_payload())
    response = await env.client.get(
        f"/api/v1/practice/sessions/{created['practice_id']}", headers=env.headers
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "in_progress"
    assert body["total_score"] is None
    assert body["submitted_at"] is None
    assert body["question_count"] == 14
    assert body["correct_count"] == 0
    assert body["video_ids"] == ["inline-video-1", "inline-video-2"]
    for question in body["questions"]:
        assert "answer_content" not in question
        assert "is_correct" not in question
        assert "score" not in question
        assert "reference_answer" not in question
        assert "explanation" not in question


async def test_detail_after_submit_contains_review_fields(env, practice_payload):
    created = await create_session(env, practice_payload())
    submitted = await submit_session(env, created["practice_id"], created["questions"])
    response = await env.client.get(
        f"/api/v1/practice/sessions/{created['practice_id']}", headers=env.headers
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "submitted"
    assert body["total_score"] == 132.0
    assert body["correct_count"] == 14
    assert body["submitted_at"]
    for question, result in zip(body["questions"], submitted["results"], strict=False):
        assert question["answer_content"] is not None
        assert question["is_correct"] is True
        assert question["score"] == result["score"]
        assert question["grading_status"] == "graded"
        assert question["reference_answer"] == result["reference_answer"]
        assert question["explanation"] == result["explanation"]


async def test_other_student_cannot_read_detail(env, practice_payload):
    created = await create_session(env, practice_payload())
    response = await env.client.get(
        f"/api/v1/practice/sessions/{created['practice_id']}", headers=env.other_headers
    )
    assert response.status_code == 404


async def test_history_rejects_invalid_filters(env):
    for path in (
        "/api/v1/practice/sessions?session_type=quiz",
        "/api/v1/practice/sessions?page=0",
        "/api/v1/practice/sessions?page_size=101",
    ):
        response = await env.client.get(path, headers=env.headers)
        assert response.status_code == 422, path
        assert response.json()["code"] == "VALIDATION_ERROR"


async def test_database_error_maps_to_503(env, monkeypatch):
    monkeypatch.setattr(
        PracticeRepository,
        "get_session",
        AsyncMock(side_effect=SQLAlchemyError("database unavailable")),
    )
    response = await env.client.get(
        "/api/v1/practice/sessions/00000000-0000-4000-8000-000000009999",
        headers=env.headers,
    )
    assert response.status_code == 503
    assert response.json()["code"] == "DATABASE_ERROR"
