from types import SimpleNamespace
from typing import Annotated
from uuid import uuid4

import httpx
import pytest
from fastapi import Depends
from sqlalchemy import func, select

from api.lead_writer import AuditedLeadWriter
from api.main import create_app
from shared.common.exception.errors import ForbiddenError
from shared.common.util.data import utc_now
from shared.infrastructure.config.settings import Settings
from shared.infrastructure.db import Base, transaction
from shared.infrastructure.db.models import (
    CrmLead,
    OperationLog,
    SysRole,
    SysRolePermission,
    SysUser,
    SysUserRole,
)
from shared.infrastructure.security.tokens import hash_password
from shared.infrastructure.web.dependencies import get_current_identity, get_current_user

KEY = "test-0123456789-ABCDEFGHIJKLMNOP"


@pytest.fixture
async def app():
    app = create_app(
        Settings(
            _env_file=None,
            database_url="sqlite:///:memory:",
            jwt_secret_key=KEY,
            anonymous_rate_limit=3,
            llm_max_tokens=8192,
        )
    )

    @app.get("/api/v1/sales/probe")
    async def probe(identity: Annotated[object, Depends(get_current_identity)]):
        return {"visitor_id": identity.visitor_id}

    @app.get("/protected")
    async def protected(identity: Annotated[object, Depends(get_current_user)]):
        return {"user_id": identity.user_id}

    async with app.router.lifespan_context(app):
        async with app.state.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with app.state.session_factory() as db, transaction(db):
            db.add(SysUser(username="admin", password_hash=hash_password("testing-password")))
        yield app


async def test_anonymous_exception_is_sales_only_and_bounded(app):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app), base_url="http://test"
    ) as client:
        first = await client.get("/api/v1/sales/probe")
        assert first.status_code == 200
        assert first.json()["visitor_id"] == first.headers["x-visitor-id"]
        assert (await client.get("/api/v1/sales/probe")).json() == first.json()
        assert (await client.get("/protected")).status_code == 401
        assert (
            await client.get("/api/v1/sales/probe", headers={"Authorization": "Bearer bad"})
        ).status_code == 401
        assert (
            await client.get("/api/v1/sales/probe", headers={"X-Visitor-Id": "not-uuid"})
        ).status_code == 401
        assert (await client.get("/api/v1/sales/probe")).status_code == 429


async def test_login_me_logout_and_visitor(app):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://test") as c:
        assert (
            await c.post("/api/v1/auth/login", json={"username": "admin", "password": "bad"})
        ).status_code == 401
        response = await c.post(
            "/api/v1/auth/login", json={"username": "admin", "password": "testing-password"}
        )
        assert response.status_code == 200
        headers = {"Authorization": "Bearer " + response.json()["access_token"]}
        me = await c.get("/api/v1/auth/me", headers=headers)
        assert me.json()["username"] == "admin" and me.json()["permissions"] == []
        assert "password" not in me.text
        assert (await c.post("/api/v1/auth/logout", headers=headers)).json()[
            "token_revoked"
        ] is False
        visitor = await c.post("/api/v1/auth/visitor")
        assert visitor.status_code == 200
        assert (
            await c.get(
                "/api/v1/auth/me",
                headers={"Authorization": "Bearer " + visitor.json()["access_token"]},
            )
        ).status_code == 401


async def test_followup_and_audit_share_transaction(app):
    factory = app.state.session_factory
    async with factory() as db, transaction(db):
        user = await db.scalar(select(SysUser).where(SysUser.username == "admin"))
        role = SysRole(role_code="admin", role_name="admin")
        lead = CrmLead()
        db.add_all([role, lead])
        await db.flush()
        db.add_all(
            [
                SysUserRole(user_id=user.user_id, role_id=role.role_id),
                SysRolePermission(role_id=role.role_id, permission_code="admin:lead:follow"),
            ]
        )
        uid, lid = user.user_id, lead.lead_id
    entry = SimpleNamespace(
        follow_up_id=str(uuid4()), sales_user_id=uid, content="private phone content"
    )
    async with factory() as db:
        await AuditedLeadWriter(db).append_follow_up(
            lid, entry=entry, status="contacted", operator_id=uid, at=utc_now()
        )
        await db.rollback()
    async with factory() as db:
        assert (await db.get(CrmLead, lid)).follow_up_history == []
        assert await db.scalar(select(func.count()).select_from(OperationLog)) == 0
    async with factory() as db, transaction(db):
        writer = AuditedLeadWriter(db)
        await writer.append_follow_up(
            lid, entry=entry, status="contacted", operator_id=uid, at=utc_now()
        )
        await writer.append_follow_up(
            lid, entry=entry, status="contacted", operator_id=uid, at=utc_now()
        )
    async with factory() as db:
        assert len((await db.get(CrmLead, lid)).follow_up_history) == 1
        log = await db.scalar(select(OperationLog))
        assert log.after["follow_up_count"] == 1 and "private" not in str(log.after)
        with pytest.raises(ForbiddenError):
            await AuditedLeadWriter(db).append_follow_up(
                lid, entry=entry, status="contacted", operator_id=str(uuid4()), at=utc_now()
            )


async def test_answer_type_persisted(app):
    from shared.infrastructure.conversation import ConversationIdentity

    identity = ConversationIdentity(visitor_id=str(uuid4()))
    saved = await app.state.conversations.append_message(
        identity=identity,
        source="teaching",
        role="assistant",
        message="reply",
        answer_type="grounded",
    )
    rows = await app.state.conversations.list_messages(
        identity=identity, source="teaching", conversation_id=saved.conversation_id
    )
    assert rows[0].answer_type == "grounded"


async def test_external_login_verified_by_server_and_no_auto_admin(app, monkeypatch):
    from unittest.mock import AsyncMock

    app.state.settings.platform_api_base_url = "https://platform.test"
    monkeypatch.setattr(
        app.state.http,
        "post",
        AsyncMock(return_value={"code": 20000, "data": {"token": "external-private"}}),
    )
    monkeypatch.setattr(
        app.state.http,
        "get",
        AsyncMock(
            return_value={
                "code": 20000,
                "data": {"userInfo": {"id": "remote-12", "nickname": "student"}},
            }
        ),
    )
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://test") as c:
        login = await c.post(
            "/api/v1/auth/login", json={"mobile": "test-mobile", "password": "test-password"}
        )
        assert login.status_code == 200
        me = await c.get(
            "/api/v1/auth/me", headers={"Authorization": "Bearer " + login.json()["access_token"]}
        )
        assert me.json()["roles"] == [] and me.json()["permissions"] == []
        assert "external-private" not in login.text
        assert (
            await c.post(
                "/api/v1/auth/login", json={"mobile": "test-mobile", "password": "test-password"}
            )
        ).status_code == 200
        async with app.state.session_factory() as db:
            assert (
                await db.scalar(
                    select(func.count())
                    .select_from(SysUser)
                    .where(SysUser.external_user_id == "remote-12")
                )
                == 1
            )
        app.state.http.get.return_value = {"code": 20000, "data": {"userInfo": None}}
        assert (
            await c.post(
                "/api/v1/auth/login", json={"mobile": "test-mobile", "password": "test-password"}
            )
        ).status_code == 401


def test_upgrade_v05_keeps_messages_and_adds_nullable_answer_type(tmp_path):
    import sqlite3

    from alembic import command
    from alembic.config import Config

    config = Config("alembic.ini")
    config.attributes["settings"] = Settings(
        _env_file=None, database_url=f"sqlite:///{tmp_path/'upgrade.db'}"
    )
    config.attributes["configure_logger"] = False
    command.upgrade(config, "0001_v05_core")
    with sqlite3.connect(tmp_path / "upgrade.db") as conn:
        conn.execute(
            "INSERT INTO conversation_message(message_id,conversation_id,visitor_id,source,role,message,sequence_no,create_time) VALUES (?,?,?,?,?,?,?,?)",
            (
                str(uuid4()),
                str(uuid4()),
                str(uuid4()),
                "sales",
                "user",
                "old message",
                1,
                "2026-12-11 00:00:00",
            ),
        )
    command.upgrade(config, "head")
    with sqlite3.connect(tmp_path / "upgrade.db") as conn:
        assert conn.execute("SELECT message,answer_type FROM conversation_message").fetchone() == (
            "old message",
            None,
        )
    command.check(config)


async def test_draft_replace_ownership_and_submitted_protection(app):
    from shared.infrastructure.db.models import PracticeAnswer, PracticeQuestion, PracticeSession
    from shared.infrastructure.security.tokens import TokenService

    async with app.state.session_factory() as db, transaction(db):
        user = await db.scalar(select(SysUser).where(SysUser.username == "admin"))
        practice = PracticeSession(
            student_id=user.user_id,
            course_id="course",
            course_title="Course",
            video_ids=[],
            session_type="practice",
            full_score=10,
        )
        db.add(practice)
        await db.flush()
        question = PracticeQuestion(
            practice_id=practice.practice_id,
            question_type="essay",
            content={"stem": "question"},
            reference_answer="secret answer",
            explanation="secret explanation",
            full_score=10,
            sort_order=1,
        )
        db.add(question)
        await db.flush()
        uid, pid, qid = user.user_id, practice.practice_id, question.question_id
    headers = {"Authorization": "Bearer " + TokenService(app.state.settings).issue(uid)}
    url = f"/api/v1/practice/sessions/{pid}/draft"
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://test") as c:
        assert (await c.put(url, json={"answers": []})).status_code == 401
        body = {"answers": [{"question_id": qid, "answer_content": "draft"}]}
        assert (await c.put(url, json=body, headers=headers)).status_code == 200
        assert (await c.put(url, json=body, headers=headers)).status_code == 200
        result = await c.get(url, headers=headers)
        assert result.json()["answers"] == body["answers"]
        assert "secret" not in result.text
        assert (
            await c.put(
                url,
                json={"answers": [{"question_id": str(uuid4()), "answer_content": "bad"}]},
                headers=headers,
            )
        ).status_code == 422
        assert (await c.get(url, headers=headers)).json() == result.json()
        async with app.state.session_factory() as db, transaction(db):
            practice = await db.get(PracticeSession, pid)
            practice.status = "submitted"
        assert (await c.put(url, json={"answers": []}, headers=headers)).status_code == 409
    async with app.state.session_factory() as db:
        assert await db.scalar(select(func.count()).select_from(PracticeAnswer)) == 1


async def test_seed_is_explicit_idempotent_and_cannot_take_over_account(app, monkeypatch):
    import scripts.seed_rbac as seed

    monkeypatch.setattr(seed, "SessionLocal", app.state.session_factory)
    await seed.seed("newadmin", "long-admin-password")
    await seed.seed("newadmin", "long-admin-password")
    with pytest.raises(ValueError):
        await seed.seed("admin", "wrong-password-long")
    from scripts.seed_rbac import ALL_ADMIN_PERMISSIONS

    async with app.state.session_factory() as db:
        # 权限码必须与 authorize.ALL_PERMISSIONS 一致（含三期 3 个），
        # 历史上「代码校验 9 个、库里只种 3 个」正是后台全 403 的根因。
        admin_role_id = await db.scalar(
            select(SysRole.role_id).where(SysRole.role_code == "admin")
        )
        admin_permissions = await db.scalar(
            select(func.count())
            .select_from(SysRolePermission)
            .where(SysRolePermission.role_id == admin_role_id)
        )
        assert admin_permissions == len(ALL_ADMIN_PERMISSIONS)
        assert await db.scalar(select(func.count()).select_from(SysUserRole)) == 1


async def test_anonymous_cookie_survives_model_or_business_failure(app):
    from shared.common.exception.errors import ConflictError

    @app.get("/api/v1/sales/failure")
    async def fail(identity: Annotated[object, Depends(get_current_identity)]):
        raise ConflictError("test failure")

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://test") as c:
        failed = await c.get("/api/v1/sales/failure")
        assert failed.status_code == 409
        assert failed.headers["x-visitor-id"] == c.cookies.get("mbz_visitor_id")
        assert (await c.get("/api/v1/sales/probe")).json()["visitor_id"] == failed.headers[
            "x-visitor-id"
        ]
