"""后台题目查看接口：联表带上练习上下文，并返回题干/参考答案。"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import httpx
import pytest

from api.main import create_app
from contexts.admin_console.application.authorize import PERM_QUESTION_READ
from shared.infrastructure.config.settings import Settings
from shared.infrastructure.db import Base, transaction
from shared.infrastructure.db.models import (
    PracticeQuestion,
    PracticeSession,
    SysRole,
    SysRolePermission,
    SysUser,
    SysUserRole,
)
from shared.infrastructure.security.tokens import hash_password

KEY = "test-0123456789-ABCDEFGHIJKLMNOPQRSTUVWXYZ"
PASSWORD = "long-admin-password"
STARTED_AT = datetime(2026, 12, 15, 8, 0, tzinfo=timezone.utc)


@pytest.fixture
async def app():
    app = create_app(
        Settings(
            _env_file=None,
            app_env="test",
            database_url="sqlite:///:memory:",
            jwt_secret_key=KEY,
            redis_enabled=False,
            cache_backend="memory",
            memory_backend="memory",
        )
    )
    async with app.router.lifespan_context(app):
        async with app.state.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with app.state.session_factory() as db, transaction(db):
            admin_role = SysRole(role_code="admin", role_name="管理员")
            db.add(admin_role)
            await db.flush()
            db.add(
                SysRolePermission(
                    role_id=admin_role.role_id,
                    permission_code=PERM_QUESTION_READ,
                )
            )
            admin = SysUser(
                username="admin",
                password_hash=hash_password(PASSWORD),
            )
            student = SysUser(username="student", display_name="测试学员")
            db.add_all([admin, student])
            await db.flush()
            db.add(SysUserRole(user_id=admin.user_id, role_id=admin_role.role_id))

            session = PracticeSession(
                student_id=student.user_id,
                course_id="course-1",
                course_title="Python 基础",
                video_ids=["video-1"],
                session_type="practice",
                status="submitted",
                started_at=STARTED_AT,
                submitted_at=STARTED_AT + timedelta(minutes=30),
                total_score=8.0,
                full_score=10.0,
            )
            db.add(session)
            await db.flush()
            db.add_all(
                [
                    PracticeQuestion(
                        practice_id=session.practice_id,
                        video_id="video-1",
                        chapter_id="chapter-1",
                        question_type="indefinite",
                        content={
                            "stem": "下列说法正确的是？",
                            "options": ["甲", "乙", "丙", "丁"],
                        },
                        reference_answer={"correct_options": [0, 2]},
                        explanation="选项甲、丙正确。",
                        status="active",
                        full_score=5.0,
                        sort_order=1,
                        created_at=STARTED_AT,
                    ),
                    PracticeQuestion(
                        practice_id=session.practice_id,
                        video_id="video-1",
                        chapter_id="chapter-1",
                        question_type="essay",
                        content={"stem": "请说明注意力的作用。"},
                        reference_answer={
                            "reference": "让模型关注相关位置。",
                            "key_points": ["并行计算", "建立关联"],
                        },
                        explanation="从注意力机制定义回答。",
                        status="active",
                        full_score=5.0,
                        sort_order=2,
                        created_at=STARTED_AT + timedelta(seconds=1),
                    ),
                ]
            )
        yield app


@pytest.fixture
async def client(app):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield client


@pytest.fixture
async def headers(client):
    response = await client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": PASSWORD},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": "Bearer " + response.json()["access_token"]}


async def test_question_list_returns_readable_content_and_session_context(client, headers):
    response = await client.get(
        "/api/v1/admin/questions",
        headers=headers,
        params={"page_size": 10},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total"] == 2
    assert [item["sort_order"] for item in body["items"]] == [2, 1]

    essay, indefinite = body["items"]
    assert essay["course_id"] == "course-1"
    assert essay["course_title"] == "Python 基础"
    assert essay["session_type"] == "practice"
    assert essay["student_id"]
    assert essay["submitted_at"] == "2026-12-15T08:30:00Z"
    assert essay["question_text"] == "请说明注意力的作用。"
    assert essay["reference_answer_text"].startswith("让模型关注相关位置。")
    assert essay["reference_answer"]["key_points"] == ["并行计算", "建立关联"]
    assert essay["explanation"] == "从注意力机制定义回答。"

    assert indefinite["question_text"] == "下列说法正确的是？\nA. 甲\nB. 乙\nC. 丙\nD. 丁"
    assert indefinite["reference_answer_text"] == "A、C"
    assert indefinite["content"]["options"] == ["甲", "乙", "丙", "丁"]


async def test_question_list_keeps_type_filter(client, headers):
    response = await client.get(
        "/api/v1/admin/questions",
        headers=headers,
        params={"question_type": "indefinite"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["question_type"] == "indefinite"


async def test_question_list_requires_authentication(client):
    response = await client.get("/api/v1/admin/questions")
    assert response.status_code == 401
