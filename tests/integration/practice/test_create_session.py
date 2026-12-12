"""创建会话集成测试：鉴权、脱敏、题量、素材来源优先级与错误路径。"""

import json
import re

from sqlalchemy import func, select

from contexts.exam_paper_generation.infrastructure.quality import QualityGate
from shared.infrastructure.db.models import PracticeQuestion, PracticeSession

# 与 conftest 保持一致：测试学生与 mock 课程 ID。
STUDENT_ID = "00000000-0000-4000-8000-000000000001"
COURSE_ID = "course-mock-1"


async def test_create_practice_returns_sanitized_questions(env, practice_payload):
    response = await env.client.post(
        "/api/v1/practice/sessions", json=practice_payload(), headers=env.headers
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["practice_id"]
    assert body["session_type"] == "practice"
    # 第一档 10/3/1/1，无围栏代码块时不出代码题：14 题、满分 140。
    assert body["question_count"] == 14
    assert body["full_score"] == 140.0
    assert "code_skipped: no_code_block" in body["warnings"]
    assert body["questions"]
    for question in body["questions"]:
        assert set(question) == {
            "question_id",
            "sort_order",
            "question_type",
            "content",
            "full_score",
        }
        assert "reference_answer" not in question
        assert "explanation" not in question
    assert [question["sort_order"] for question in body["questions"]] == list(
        range(1, 15)
    )
    async with env.session_factory() as session:
        stored = await session.scalar(select(PracticeSession))
        question_count = await session.scalar(
            select(func.count()).select_from(PracticeQuestion)
        )
    assert stored is not None
    assert stored.student_id == STUDENT_ID
    assert stored.status == "in_progress"
    assert stored.total_score is None
    assert stored.full_score == 140
    assert stored.video_ids == ["inline-video-1", "inline-video-2"]
    assert question_count == 14


async def test_create_exam_uses_mock_source_and_fixed_counts(env, exam_payload):
    response = await env.client.post(
        "/api/v1/practice/sessions", json=exam_payload, headers=env.headers
    )
    assert response.status_code == 201, response.text
    body = response.json()
    # 考试固定 20/5/1/1，无代码块时 26 题、满分 260。
    assert body["question_count"] == 26
    assert body["full_score"] == 260.0
    counts: dict[str, int] = {}
    for question in body["questions"]:
        counts[question["question_type"]] = counts.get(question["question_type"], 0) + 1
    assert counts == {"indefinite": 20, "essay": 5, "scenario": 1}
    async with env.session_factory() as session:
        stored = await session.scalar(select(PracticeSession))
    assert stored is not None
    assert stored.session_type == "chapter_exam"
    assert len(stored.video_ids) == 8


async def test_exam_summary_code_block_generates_code_question(env):
    code_block = "\n".join(f"value_{index} = {index}" for index in range(20))
    payload = {
        "session_type": "chapter_exam",
        "course_id": "exam-code-course",
        "course_title": "含代码摘要的章节考试",
        "videos": [
            {
                "video_id": f"exam-code-video-{index + 1}",
                "chapter_id": "exam-code-chapter",
                "title": f"代码视频{index + 1}",
                "summary": f"代码摘要第{index + 1}节\n```python\n{code_block}\n```",
            }
            for index in range(8)
        ],
    }
    response = await env.client.post(
        "/api/v1/practice/sessions", json=payload, headers=env.headers
    )
    assert response.status_code == 201, response.text
    body = response.json()
    # 章节考试上下文是 summary；summary 中 20 行代码应触发 1 道代码题。
    assert body["question_count"] == 27
    assert body["full_score"] == 270.0
    assert any(
        question["question_type"] == "code" for question in body["questions"]
    )
    assert "code_skipped: no_code_block" not in body["warnings"]


async def test_inline_content_skips_course_source(env, practice_payload):
    payload = practice_payload()
    payload["course_id"] = "course-not-in-snapshot"
    response = await env.client.post(
        "/api/v1/practice/sessions", json=payload, headers=env.headers
    )
    assert response.status_code == 201, response.text
    assert response.json()["question_count"] == 14


async def test_create_requires_valid_local_user(env, practice_payload):
    payload = practice_payload()
    assert (
        await env.client.post("/api/v1/practice/sessions", json=payload)
    ).status_code == 401
    visitor_response = await env.client.post(
        "/api/v1/practice/sessions", json=payload, headers=env.visitor_headers
    )
    assert visitor_response.status_code == 401
    invalid_response = await env.client.post(
        "/api/v1/practice/sessions",
        json=payload,
        headers={"Authorization": "Bearer invalid-token"},
    )
    assert invalid_response.status_code == 401


async def test_practice_video_count_only_requires_at_least_one(env, practice_payload):
    response = await env.client.post(
        "/api/v1/practice/sessions",
        json=practice_payload(video_count=0),
        headers=env.headers,
    )
    assert response.status_code == 422, response.text
    assert response.json()["code"] == "VALIDATION_ERROR"

    # 条数不是准入条件；6 条也应正常出题，实际准入由前端累计时长控制。
    for video_count in (1, 6):
        response = await env.client.post(
            "/api/v1/practice/sessions",
            json=practice_payload(video_count=video_count),
            headers=env.headers,
        )
        assert response.status_code == 201, (video_count, response.text)


async def test_missing_inline_content_falls_back_to_source(env, practice_payload):
    payload = practice_payload()
    for video in payload["videos"]:
        video.pop("course_document")
    payload["course_id"] = COURSE_ID
    payload["videos"][0]["video_id"] = "video-1"
    payload["videos"][1]["video_id"] = "video-2"
    response = await env.client.post(
        "/api/v1/practice/sessions", json=payload, headers=env.headers
    )
    assert response.status_code == 201, response.text
    assert response.json()["question_count"] == 14


async def test_practice_tier_boundary_uses_content_chars(env):
    def payload(first_length: int, second_length: int) -> dict:
        return {
            "session_type": "practice",
            "course_id": "inline-course",
            "course_title": "边界课程",
            "videos": [
                {"video_id": "v1", "course_document": "字" * first_length},
                {"video_id": "v2", "course_document": "字" * second_length},
            ],
        }

    # 1499 字属于第一档：10+3+1=14；1500 字进入第二档：12+4+1=17。
    first = await env.client.post(
        "/api/v1/practice/sessions",
        json=payload(749, 750),
        headers=env.headers,
    )
    assert first.status_code == 201, first.text
    assert first.json()["question_count"] == 14
    second = await env.client.post(
        "/api/v1/practice/sessions",
        json=payload(750, 750),
        headers=env.headers,
    )
    assert second.status_code == 201, second.text
    assert second.json()["question_count"] == 17


async def test_unassembled_service_returns_503(env, practice_payload):
    env.app.state.practice_service = None
    response = await env.client.post(
        "/api/v1/practice/sessions", json=practice_payload(), headers=env.headers
    )
    assert response.status_code == 503
    assert response.json()["code"] == "PRACTICE_UNAVAILABLE"


async def test_exam_item_count_mismatch_only_warns(env):
    payload = {
        "session_type": "chapter_exam",
        "course_id": COURSE_ID,
        "course_title": "只选一讲的章节考试",
        "videos": [{"video_id": "video-1"}],
    }
    response = await env.client.post(
        "/api/v1/practice/sessions", json=payload, headers=env.headers
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["question_count"] == 26
    assert "exam_item_count_mismatch: 1/8" in body["warnings"]


async def test_unknown_course_or_video_returns_safe_error(env):
    payload = {
        "session_type": "practice",
        "course_id": "unknown-course",
        "course_title": "未知课程",
        "videos": [{"video_id": "video-1"}, {"video_id": "video-2"}],
    }
    response = await env.client.post(
        "/api/v1/practice/sessions", json=payload, headers=env.headers
    )
    assert response.status_code == 502
    assert response.json()["code"] == "COURSE_CONTENT_UNAVAILABLE"

    payload = {
        "session_type": "practice",
        "course_id": COURSE_ID,
        "course_title": "章节课程",
        "videos": [{"video_id": "video-1"}, {"video_id": "video-999"}],
    }
    response = await env.client.post(
        "/api/v1/practice/sessions", json=payload, headers=env.headers
    )
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


async def test_quality_rejected_practice_does_not_persist_session(env, practice_payload):
    async def reject_reviewer(messages, temperature=None):
        """把所有题目都评为低质量，验证质量门禁与不落库。"""
        user = messages[-1]["content"]
        indexes = [
            int(match)
            for match in re.findall(r"题目 (\d+)（source_index=", user)
        ]
        return json.dumps(
            {
                "reviews": [
                    {
                        "index": index,
                        "faithfulness": 1,
                        "answerability": 1,
                        "answer_correctness": 1,
                        "clarity": 1,
                        "distractor_quality": 1,
                        "evidence": ["内联知识点内联知识点"],
                        "reason": "质量不合格",
                    }
                    for index in indexes
                ]
            },
            ensure_ascii=False,
        )

    env.service.generation.quality_gate = QualityGate(
        mode="enforce", reviewer=reject_reviewer
    )
    response = await env.client.post(
        "/api/v1/practice/sessions", json=practice_payload(), headers=env.headers
    )
    assert response.status_code == 502, response.text
    assert response.json()["code"] == "UPSTREAM_ERROR"
    async with env.session_factory() as session:
        session_count = await session.scalar(
            select(func.count()).select_from(PracticeSession)
        )
        question_count = await session.scalar(
            select(func.count()).select_from(PracticeQuestion)
        )
    assert session_count == 0
    assert question_count == 0
