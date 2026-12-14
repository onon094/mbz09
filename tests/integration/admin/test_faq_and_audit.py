"""后台三期接口联调：FAQ 管理 / 审计查询 / 用户增删 / 权限码替换。

用真实 ASGI + 内存库跑，覆盖：
- 本地账号登录（此前无种子账号导致「登录不了」）
- 权限码装载（此前库里只有 3 个码，后台全 403）
- FAQ 增删改 + 发布到销售助手可读的 Markdown
- 写操作是否落 operation_log
"""

import httpx
import pytest

from api.main import create_app
from contexts.admin_console.infrastructure.faq_publisher import MarkdownFaqPublisher
from contexts.admin_console.interface.dependencies import get_faq_publisher
from scripts.seed_rbac import ALL_ADMIN_PERMISSIONS
from shared.infrastructure.config.settings import Settings
from shared.infrastructure.db import Base, transaction
from shared.infrastructure.db.models import (
    OperationLog,
    SalesFaq,
    SysRole,
    SysRolePermission,
    SysUser,
    SysUserRole,
)
from shared.infrastructure.security.tokens import hash_password

KEY = "test-0123456789-ABCDEFGHIJKLMNOP"
PASSWORD = "long-admin-password"


@pytest.fixture
async def app(tmp_path):
    app = create_app(
        Settings(
            _env_file=None,
            app_env="test",
            database_url="sqlite:///:memory:",
            jwt_secret_key=KEY,
        )
    )
    # 发布目标改到临时目录，测试不碰仓库里的 faq.md
    app.dependency_overrides[get_faq_publisher] = lambda: MarkdownFaqPublisher(
        tmp_path / "faq.md"
    )
    app.state.faq_test_root = tmp_path
    async with app.router.lifespan_context(app):
        async with app.state.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with app.state.session_factory() as db, transaction(db):
            admin = SysRole(role_code="admin", role_name="管理员")
            student = SysRole(role_code="student", role_name="学员")
            db.add_all([admin, student])
            await db.flush()
            for code in ALL_ADMIN_PERMISSIONS:
                db.add(SysRolePermission(role_id=admin.role_id, permission_code=code))
            user = SysUser(username="admin", password_hash=hash_password(PASSWORD))
            db.add(user)
            await db.flush()
            db.add(SysUserRole(user_id=user.user_id, role_id=admin.role_id))
        yield app


@pytest.fixture
async def client(app):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app), base_url="http://test"
    ) as c:
        yield c


@pytest.fixture
async def headers(client):
    resp = await client.post(
        "/api/v1/auth/login", json={"username": "admin", "password": PASSWORD}
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert "platform_token" not in body
    return {"Authorization": "Bearer " + body["access_token"]}


async def test_login_returns_me_with_all_permissions(client, headers):
    me = await client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    body = me.json()
    assert body["roles"] == ["admin"]
    assert set(body["permissions"]) == set(ALL_ADMIN_PERMISSIONS)


async def test_login_rejects_wrong_password(client):
    resp = await client.post(
        "/api/v1/auth/login", json={"username": "admin", "password": "wrong-password"}
    )
    assert resp.status_code == 401


async def test_faq_crud_rebuild_and_audit(client, headers, app):
    created = await client.post(
        "/api/v1/admin/faqs",
        headers=headers,
        json={
            "category": "service",
            "question": "可以试听吗？",
            "answer": "可以，联系老师安排。",
            "keywords": "试听、体验",
        },
    )
    assert created.status_code == 201
    faq = created.json()
    assert len(faq["faq_id"]) == 12

    dup = await client.post(
        "/api/v1/admin/faqs",
        headers=headers,
        json={"category": "service", "question": "可以试听吗？", "answer": "重复"},
    )
    assert dup.status_code == 422

    listed = await client.get("/api/v1/admin/faqs", headers=headers)
    assert listed.status_code == 200
    assert listed.json()["total"] == 1

    cats = await client.get("/api/v1/admin/faqs/categories", headers=headers)
    assert {item["code"] for item in cats.json()} >= {"enrollment", "service"}

    updated = await client.put(
        f"/api/v1/admin/faqs/{faq['faq_id']}",
        headers=headers,
        json={"answer": "可以，先安排一次免费试听。", "keywords": "试听"},
    )
    assert updated.status_code == 200
    assert "免费" in updated.json()["answer"]

    rebuild = await client.post("/api/v1/admin/faqs/rebuild", headers=headers)
    assert rebuild.status_code == 200
    assert rebuild.json()["published"] == 1
    published_text = (app.state.faq_test_root / "faq.md").read_text(encoding="utf-8")
    assert "### 可以试听吗？" in published_text
    assert "关键词：试听" in published_text
    state = await client.get("/api/v1/admin/faqs/kb-status", headers=headers)
    assert state.json()["total_faqs"] == 1
    assert state.json()["pending_faqs"] == 0

    removed = await client.delete(f"/api/v1/admin/faqs/{faq['faq_id']}", headers=headers)
    assert removed.status_code == 204
    assert (await client.get(f"/api/v1/admin/faqs/{faq['faq_id']}", headers=headers)).status_code == 404

    logs = (await client.get("/api/v1/admin/audit-logs", headers=headers)).json()
    actions = {item["action"] for item in logs["items"]}
    assert {"faq.create", "faq.update", "faq.rebuild", "faq.delete"} <= actions

    async with app.state.session_factory() as db:
        assert (await db.get(SalesFaq, faq["faq_id"])) is None


async def test_user_create_delete_and_role_permissions(client, headers, app):
    created = await client.post(
        "/api/v1/admin/users",
        headers=headers,
        json={
            "username": "qa_user",
            "password": "Temp@12345",
            "display_name": "临时账号",
            "role_codes": ["student"],
        },
    )
    assert created.status_code == 201
    user_id = created.json()["user_id"]

    assert (
        await client.post(
            "/api/v1/admin/users",
            headers=headers,
            json={"username": "qa_user", "password": "Temp@12345"},
        )
    ).status_code == 422

    roles = (await client.get("/api/v1/admin/roles", headers=headers)).json()
    student = next(r for r in roles if r["role_code"] == "student")
    updated = await client.put(
        f"/api/v1/admin/roles/{student['role_id']}/permissions",
        headers=headers,
        json={"permission_codes": ["admin:question:read"]},
    )
    assert updated.status_code == 200
    assert updated.json()["permissions"] == ["admin:question:read"]

    bad = await client.put(
        f"/api/v1/admin/roles/{student['role_id']}/permissions",
        headers=headers,
        json={"permission_codes": ["admin:not-exist"]},
    )
    assert bad.status_code == 422

    me = (await client.get("/api/v1/auth/me", headers=headers)).json()
    assert (
        await client.delete(f"/api/v1/admin/users/{me['user_id']}", headers=headers)
    ).status_code == 422
    assert (
        await client.delete(f"/api/v1/admin/users/{user_id}", headers=headers)
    ).status_code == 204

    async with app.state.session_factory() as db:
        from sqlalchemy import func, select

        assert (await db.scalar(select(SysUser).where(SysUser.user_id == user_id))) is None
        assert (
            await db.scalar(select(func.count()).select_from(OperationLog))
        ) >= 3


async def test_permissions_required(client, app):
    async with app.state.session_factory() as db, transaction(db):
        role = SysRole(role_code="viewer", role_name="访客")
        db.add(role)
        await db.flush()
        user = SysUser(username="viewer", password_hash=hash_password(PASSWORD))
        db.add(user)
        await db.flush()
        db.add(SysUserRole(user_id=user.user_id, role_id=role.role_id))
    login = await client.post(
        "/api/v1/auth/login", json={"username": "viewer", "password": PASSWORD}
    )
    token = login.json()["access_token"]
    resp = await client.get(
        "/api/v1/admin/faqs", headers={"Authorization": "Bearer " + token}
    )
    assert resp.status_code == 403
