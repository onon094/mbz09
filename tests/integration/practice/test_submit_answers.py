"""提交作答集成测试：判分、幂等、归属、形状校验与人工复核。"""

import asyncio

from practice_helpers import build_answers
from sqlalchemy import func, select

from shared.infrastructure.db.models import PracticeAnswer, PracticeSession


async def create_practice(env, practice_payload) -> dict:
    """通过 API 创建一道练习并返回 201 响应体。"""
    response = await env.client.post(
        "/api/v1/practice/sessions", json=practice_payload(), headers=env.headers
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_submit_answers_scores_and_is_idempotent(env, practice_payload):
    created = await create_practice(env, practice_payload)
    response = await env.client.post(
        f"/api/v1/practice/sessions/{created['practice_id']}/answers",
        json={"answers": build_answers(created["questions"])},
        headers=env.headers,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    # 10 道不定项 10 分 + 3 道论述 8 分 + 1 道场景 8 分 = 132。
    assert body["total_score"] == 132.0
    assert body["full_score"] == 140.0
    assert body["question_count"] == 14
    assert body["correct_count"] == 14
    assert len(body["results"]) == 14
    for result in body["results"]:
        assert result["grading_status"] == "graded"
        assert "reference_answer" in result
        assert "explanation" in result

    async with env.session_factory() as session:
        stored = await session.get(PracticeSession, created["practice_id"])
        answer_count = await session.scalar(
            select(func.count())
            .select_from(PracticeAnswer)
            .where(PracticeAnswer.practice_id == created["practice_id"])
        )
    assert stored is not None
    assert stored.status == "submitted"
    assert stored.total_score == 132
    assert stored.submitted_at is not None
    assert answer_count == 14

    generation_calls = env.fake_llm.generation_calls
    grading_calls = env.fake_llm.grading_calls
    repeated = await env.client.post(
        f"/api/v1/practice/sessions/{created['practice_id']}/answers",
        json={"answers": build_answers(created["questions"])},
        headers=env.headers,
    )
    assert repeated.status_code == 200
    assert repeated.json() == body
    # 幂等：第二次不重新出题、不重新调用判分模型。
    assert env.fake_llm.generation_calls == generation_calls
    assert env.fake_llm.grading_calls == grading_calls


async def test_submit_rejects_other_students_session(env, practice_payload):
    created = await create_practice(env, practice_payload)
    response = await env.client.post(
        f"/api/v1/practice/sessions/{created['practice_id']}/answers",
        json={"answers": build_answers(created["questions"])},
        headers=env.other_headers,
    )
    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"
    async with env.session_factory() as session:
        assert (
            await session.scalar(select(func.count()).select_from(PracticeAnswer)) == 0
        )


async def test_submit_unknown_session_returns_404(env):
    response = await env.client.post(
        "/api/v1/practice/sessions/00000000-0000-4000-8000-000000009999/answers",
        json={"answers": []},
        headers=env.headers,
    )
    assert response.status_code == 404


async def test_submit_rejects_invalid_answer_shape_without_partial_write(
    env, practice_payload
):
    created = await create_practice(env, practice_payload)
    answers = build_answers(created["questions"])
    answers[0]["answer_content"] = "0"  # 不定项必须是下标数组
    response = await env.client.post(
        f"/api/v1/practice/sessions/{created['practice_id']}/answers",
        json={"answers": answers},
        headers=env.headers,
    )
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
    async with env.session_factory() as session:
        assert (
            await session.scalar(select(func.count()).select_from(PracticeAnswer)) == 0
        )
        stored = await session.get(PracticeSession, created["practice_id"])
    assert stored is not None and stored.status == "in_progress"


async def test_duplicate_question_answer_is_rejected(env, practice_payload):
    created = await create_practice(env, practice_payload)
    answers = build_answers(created["questions"])
    answers.append(dict(answers[0]))
    response = await env.client.post(
        f"/api/v1/practice/sessions/{created['practice_id']}/answers",
        json={"answers": answers},
        headers=env.headers,
    )
    assert response.status_code == 422


async def test_missing_answers_are_scored_zero_and_persisted(env, practice_payload):
    created = await create_practice(env, practice_payload)
    first_question = created["questions"][0]
    response = await env.client.post(
        f"/api/v1/practice/sessions/{created['practice_id']}/answers",
        json={
            "answers": [
                {"question_id": first_question["question_id"], "answer_content": [0, 2]}
            ]
        },
        headers=env.headers,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total_score"] == 10.0
    assert body["correct_count"] == 1
    assert body["question_count"] == 14
    zero_results = [item for item in body["results"] if item["question_id"] != first_question["question_id"]]
    assert zero_results
    for result in zero_results:
        assert result["score"] == 0.0
        assert result["is_correct"] is False
    async with env.session_factory() as session:
        answer_count = await session.scalar(
            select(func.count())
            .select_from(PracticeAnswer)
            .where(PracticeAnswer.practice_id == created["practice_id"])
        )
    assert answer_count == 14


async def test_grading_failure_becomes_manual_review_not_zero(env, practice_payload):
    created = await create_practice(env, practice_payload)
    env.fake_llm.grading_failure = True
    response = await env.client.post(
        f"/api/v1/practice/sessions/{created['practice_id']}/answers",
        json={"answers": build_answers(created["questions"])},
        headers=env.headers,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    manual = [
        item for item in body["results"] if item["grading_status"] == "manual_review"
    ]
    assert len(manual) == 4  # 3 道论述 + 1 道场景
    for result in manual:
        assert result["score"] is None
        assert result["is_correct"] is None
        assert "人工复核" in result["feedback"]
    # 客观题 10 道全对计 100；待复核题目不计 0 分。
    assert body["total_score"] == 100.0
    assert body["correct_count"] == 10
    async with env.session_factory() as session:
        stored = await session.get(PracticeSession, created["practice_id"])
        manual_rows = (
            await session.scalars(
                select(PracticeAnswer).where(
                    PracticeAnswer.practice_id == created["practice_id"],
                    PracticeAnswer.grading_status == "manual_review",
                )
            )
        ).all()
    assert stored is not None and stored.status == "submitted"
    assert len(manual_rows) == 4
    assert all(row.score is None and row.is_correct is None for row in manual_rows)


async def test_concurrent_submit_only_grades_once(env, practice_payload):
    created = await create_practice(env, practice_payload)
    payload = {"answers": build_answers(created["questions"])}
    url = f"/api/v1/practice/sessions/{created['practice_id']}/answers"
    first, second = await asyncio.gather(
        env.client.post(url, json=payload, headers=env.headers),
        env.client.post(url, json=payload, headers=env.headers),
    )
    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    assert first.json() == second.json()
    # 同一练习并发提交只调用一组主观题判分模型（4 道）。
    assert env.fake_llm.grading_calls == 4

