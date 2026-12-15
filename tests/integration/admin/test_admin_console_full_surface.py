"""管理后台全量接口测试（真实 App + 内存 SQLite + 可控外部依赖）。

覆盖 router 中 48 个 /admin 接口、认证 4 个接口（login/me/logout/password）
以及后台学情页使用的 3 个 /analytics 接口。外部依赖只用替身：

- teaching 知识库 HTTP（KB status/rebuild）→ FakeTeachingKb
- FAQ 发布文件、课件落盘目录、runtime JSON → tmp_path
- LLM（学情归因）→ 必然失败的 FailingLlm，验证降级而非真调模型

每个测试使用独立的内存数据库和独立运行时文件，不触碰仓库 data/ 与 UPLOADS。
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import httpx
import pytest
from sqlalchemy import select

from api.main import create_app
from contexts.admin_console.application.config import AdminConfig
from contexts.admin_console.domain.error import TeachingKbUnavailableError
from contexts.admin_console.infrastructure.document_storage import LocalDocumentStorage
from contexts.admin_console.infrastructure.faq_publisher import MarkdownFaqPublisher
from contexts.admin_console.infrastructure.runtime_store import STORE
from contexts.admin_console.interface.dependencies import (
    get_admin_config,
    get_document_storage,
    get_faq_publisher,
    get_teaching_kb,
)
from scripts.seed_rbac import ALL_ADMIN_PERMISSIONS
from shared.infrastructure.config.settings import Settings
from shared.infrastructure.db import Base, transaction
from shared.infrastructure.db.models import (
    ConversationMessage,
    CrmLead,
    KnowledgeDocument,
    LlmTokenUsage,
    OperationLog,
    PracticeAnswer,
    PracticeQuestion,
    PracticeSession,
    SysRole,
    SysRolePermission,
    SysUser,
    SysUserRole,
)
from shared.infrastructure.security.tokens import hash_password
from shared.infrastructure.web.dependencies import get_llm

KEY = "test-admin-full-surface-0123456789-ABCDEFGHIJKLMNOPQRSTUVWXYZ"
PASSWORD = "Admin@Test12345"
BASE_TIME = datetime(2026, 12, 1, 8, 0, tzinfo=timezone.utc)

ADMIN_ID = "10000000-0000-4000-8000-000000000001"
SALES_ID = "10000000-0000-4000-8000-000000000002"
STUDENT_ID = "10000000-0000-4000-8000-000000000003"
DISABLED_ID = "10000000-0000-4000-8000-000000000004"
LEAD_VIEWER_ID = "10000000-0000-4000-8000-000000000005"
LEAD_ID = "lead-1"
CONVERSATION_SALES = "11111111-1111-1111-1111-111111111111"
CONVERSATION_TEACHING = "22222222-2222-2222-2222-222222222222"
PRACTICE_SUBMITTED = "practice-1"
PRACTICE_IN_PROGRESS = "practice-2"
DOCUMENT_READY = "doc-1"
DOCUMENT_FAILED = "doc-2"
AUDIT_ID = "audit-seed-1"

#: 48 个 /api/v1/admin 接口（path 参数用占位值替换后发请求）。
ADMIN_ENDPOINTS: list[tuple[str, str]] = [
    ("GET", "/api/v1/admin/leads"),
    ("GET", "/api/v1/admin/leads/{lead_id}"),
    ("POST", "/api/v1/admin/leads/{lead_id}/follow-ups"),
    ("GET", "/api/v1/admin/conversations"),
    ("GET", "/api/v1/admin/conversations/{conversation_id}"),
    ("GET", "/api/v1/admin/questions"),
    ("POST", "/api/v1/admin/students/{student_id}/practice-quota/reset"),
    ("GET", "/api/v1/admin/documents"),
    ("GET", "/api/v1/admin/practice-sessions"),
    ("GET", "/api/v1/admin/practice-sessions/{practice_id}/answers"),
    ("POST", "/api/v1/admin/documents/{document_id}/index"),
    ("POST", "/api/v1/admin/documents/reindex"),
    ("POST", "/api/v1/admin/documents/upload"),
    ("POST", "/api/v1/admin/documents/rebuild"),
    ("GET", "/api/v1/admin/documents/kb-status"),
    ("GET", "/api/v1/admin/users"),
    ("POST", "/api/v1/admin/users"),
    ("PATCH", "/api/v1/admin/users/{user_id}/status"),
    ("PUT", "/api/v1/admin/users/{user_id}/roles"),
    ("GET", "/api/v1/admin/roles"),
    ("POST", "/api/v1/admin/roles"),
    ("DELETE", "/api/v1/admin/users/{user_id}"),
    ("PUT", "/api/v1/admin/users/{user_id}"),
    ("PUT", "/api/v1/admin/roles/{role_id}/permissions"),
    ("GET", "/api/v1/admin/audit-logs"),
    ("GET", "/api/v1/admin/faqs/categories"),
    ("POST", "/api/v1/admin/faqs/rebuild"),
    ("GET", "/api/v1/admin/faqs/kb-status"),
    ("GET", "/api/v1/admin/faqs"),
    ("POST", "/api/v1/admin/faqs"),
    ("GET", "/api/v1/admin/faqs/{faq_id}"),
    ("PUT", "/api/v1/admin/faqs/{faq_id}"),
    ("DELETE", "/api/v1/admin/faqs/{faq_id}"),
    ("POST", "/api/v1/admin/users/{user_id}/reset-password"),
    ("GET", "/api/v1/admin/roles/matrix"),
    ("PUT", "/api/v1/admin/roles/{role_id}"),
    ("DELETE", "/api/v1/admin/roles/{role_id}"),
    ("GET", "/api/v1/admin/permissions"),
    ("POST", "/api/v1/admin/permissions"),
    ("GET", "/api/v1/admin/permissions/tree"),
    ("PUT", "/api/v1/admin/permissions/{code}"),
    ("DELETE", "/api/v1/admin/permissions/{code}"),
    ("GET", "/api/v1/admin/config"),
    ("PUT", "/api/v1/admin/config"),
    ("GET", "/api/v1/admin/monitor/health"),
    ("GET", "/api/v1/admin/monitor/kb-tasks"),
    ("GET", "/api/v1/admin/monitor/token-usage"),
    ("GET", "/api/v1/admin/audit-logs/actions"),
]


class FailingLlm:
    """学情归因必须允许失败：被测接口要给出确定性兜底，而不是真连模型。"""

    async def ainvoke(self, *args, **kwargs):
        raise RuntimeError("llm intentionally unavailable")


class FakeTeachingKb:
    """可控的知识库端口，记录调用参数并允许按用例切换失败。"""

    def __init__(self) -> None:
        self.fail_status = False
        self.status_calls: list[str | None] = []
        self.rebuild_calls: list[dict] = []

    async def status(self, course_id: str | None = None) -> dict:
        self.status_calls.append(course_id)
        if self.fail_status:
            raise TeachingKbUnavailableError("fake teaching down")
        return {
            "is_rebuilding": False,
            "total_documents": 2,
            "ready_documents": 1,
            "indexing_documents": 0,
            "failed_documents": 1,
            "pending_documents": 0,
            "total_chunks": 7,
            "documents": [
                {"document_id": DOCUMENT_READY, "status": "ready", "chunk_count": 7},
                {"document_id": DOCUMENT_FAILED, "status": "failed", "error_message": "解析失败"},
            ],
        }

    async def rebuild(
        self,
        *,
        course_id: str | None = None,
        targets: list[dict] | None = None,
        force: bool = False,
    ) -> dict:
        self.rebuild_calls.append(
            {"course_id": course_id, "targets": targets, "force": force}
        )
        return {
            "processed": 1,
            "skipped": 0,
            "failed": 0,
            "total_chunks": 3,
            "errors": [],
        }


def _login(username: str = "admin", password: str = PASSWORD) -> dict:
    return {"username": username, "password": password}


async def _auth_headers(client: httpx.AsyncClient, username: str = "admin") -> dict:
    response = await client.post("/api/v1/auth/login", json=_login(username))
    assert response.status_code == 200, response.text
    return {"Authorization": "Bearer " + response.json()["access_token"]}


@pytest.fixture
async def env(tmp_path, monkeypatch):
    """建一个隔离的完整应用，并种下覆盖全部读接口所需的最小真实数据。"""
    faq_path = tmp_path / "faq.md"
    faq_path.write_text("# 销售助手 FAQ\n", encoding="utf-8")
    docs_dir = tmp_path / "docs"
    docs_dir.mkdir()
    runtime_file = tmp_path / "admin_runtime.json"

    # 全局单例 STORE 指向本用例的临时文件，防止测试写入 data/admin_runtime.json。
    monkeypatch.setattr(STORE, "_path", runtime_file)
    monkeypatch.setattr(STORE, "_data", None)

    settings = Settings(
        _env_file=None,
        app_env="test",
        database_url="sqlite+aiosqlite:///:memory:",
        jwt_secret_key=KEY,
        redis_enabled=False,
        cache_backend="memory",
        memory_backend="memory",
        access_token_expire_minutes=30,
        log_level="CRITICAL",
    )
    app = create_app(settings)
    fake_kb = FakeTeachingKb()
    app.dependency_overrides[get_faq_publisher] = lambda: MarkdownFaqPublisher(faq_path)
    app.dependency_overrides[get_admin_config] = lambda: AdminConfig(
        sales_faq_path=str(faq_path),
        docs_root=str(docs_dir),
    )
    app.dependency_overrides[get_document_storage] = lambda: LocalDocumentStorage(str(docs_dir))
    app.dependency_overrides[get_teaching_kb] = lambda: fake_kb
    app.dependency_overrides[get_llm] = FailingLlm

    async with app.router.lifespan_context(app):
        async with app.state.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        await _seed_database(app)
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            yield SimpleNamespace(
                app=app,
                client=client,
                fake_kb=fake_kb,
                tmp_path=tmp_path,
                faq_path=faq_path,
                docs_dir=docs_dir,
                runtime_file=runtime_file,
            )


@pytest.fixture
async def admin_headers(env):
    return await _auth_headers(env.client, "admin")


@pytest.fixture
async def student_headers(env):
    return await _auth_headers(env.client, "student1")


@pytest.fixture
async def lead_viewer_headers(env):
    return await _auth_headers(env.client, "lead_viewer")


async def _seed_database(app) -> None:
    """写入身份、线索、会话、练习、文档、审计和 token 用量的最小测试数据。"""
    now = datetime.now(timezone.utc)
    async with app.state.session_factory() as db, transaction(db):
        roles = {
            "admin": SysRole(role_id="r-admin", role_code="admin", role_name="管理员"),
            "teacher": SysRole(role_id="r-teacher", role_code="teacher", role_name="教师"),
            "sales": SysRole(role_id="r-sales", role_code="sales", role_name="课程顾问"),
            "student": SysRole(role_id="r-student", role_code="student", role_name="学员"),
            "kb_admin": SysRole(role_id="r-kb-admin", role_code="kb_admin", role_name="知识库管理员"),
            "lead_viewer": SysRole(
                role_id="r-lead-viewer", role_code="lead_viewer", role_name="线索只读"
            ),
        }
        db.add_all(roles.values())
        await db.flush()

        role_permissions = {
            "admin": ALL_ADMIN_PERMISSIONS,
            "teacher": (
                "admin:question:read",
                "admin:document:read",
                "admin:practice:read",
                "admin:student:read",
            ),
            "sales": ("admin:lead:read", "admin:lead:follow"),
            "kb_admin": ("admin:document:read", "admin:document:index"),
            "lead_viewer": ("admin:lead:read",),
        }
        for role_code, permission_codes in role_permissions.items():
            role = roles[role_code]
            for code in permission_codes:
                db.add(SysRolePermission(role_id=role.role_id, permission_code=code))

        users = [
            SysUser(
                user_id=ADMIN_ID,
                username="admin",
                password_hash=hash_password(PASSWORD),
                display_name="管理员",
                phone="13800000000",
                status="active",
            ),
            SysUser(
                user_id=SALES_ID,
                username="sales_rep",
                password_hash=hash_password(PASSWORD),
                display_name="销售甲",
                phone="13900000001",
                status="active",
            ),
            SysUser(
                user_id=STUDENT_ID,
                username="student1",
                password_hash=hash_password(PASSWORD),
                display_name="测试学员",
                phone="13700000002",
                status="active",
            ),
            SysUser(
                user_id=DISABLED_ID,
                username="disabled_user",
                password_hash=hash_password(PASSWORD),
                display_name="停用账号",
                status="disabled",
            ),
            SysUser(
                user_id=LEAD_VIEWER_ID,
                username="lead_viewer",
                password_hash=hash_password(PASSWORD),
                display_name="线索只读员",
                status="active",
            ),
        ]
        db.add_all(users)
        await db.flush()
        for user_id, role in (
            (ADMIN_ID, roles["admin"]),
            (SALES_ID, roles["sales"]),
            (STUDENT_ID, roles["student"]),
            (DISABLED_ID, roles["student"]),
            (LEAD_VIEWER_ID, roles["lead_viewer"]),
        ):
            db.add(SysUserRole(user_id=user_id, role_id=role.role_id))

        history = [
            {
                "follow_up_id": "follow-1",
                "sales_user_id": SALES_ID,
                "content": "第一次电话沟通",
                "created_at": (BASE_TIME + timedelta(hours=1)).isoformat().replace(
                    "+00:00", "Z"
                ),
            },
            {
                "follow_up_id": "follow-2",
                "sales_user_id": SALES_ID,
                "content": "已发送课程资料",
                "created_at": (BASE_TIME + timedelta(hours=2)).isoformat().replace(
                    "+00:00", "Z"
                ),
            },
        ]
        db.add_all(
            [
                CrmLead(
                    lead_id=LEAD_ID,
                    user_id=STUDENT_ID,
                    conversation_id=CONVERSATION_SALES,
                    name="张三",
                    phone="13812345678",
                    contact="微信 zs",
                    course_id="ai-fullstack",
                    category_id="cat-ai",
                    source="sales",
                    vip_registered=False,
                    remark="希望周末上课",
                    sales_user_id=SALES_ID,
                    last_follow_up_at=BASE_TIME + timedelta(hours=2),
                    follow_up_history=history,
                    status="contacted",
                    created_at=BASE_TIME,
                    updated_at=BASE_TIME + timedelta(hours=2),
                ),
                CrmLead(
                    lead_id="lead-2",
                    name="李四",
                    phone="13987654321",
                    contact="wx_lee",
                    course_id="data",
                    category_id="cat-data",
                    source="campaign",
                    vip_registered=True,
                    follow_up_history=[],
                    status="new",
                    created_at=BASE_TIME + timedelta(hours=1),
                    updated_at=BASE_TIME + timedelta(hours=1),
                ),
                CrmLead(
                    lead_id="lead-3",
                    name="王五",
                    phone="13600000000",
                    source="sales",
                    category_id="cat-ai",
                    vip_registered=False,
                    follow_up_history=[],
                    status="closed",
                    created_at=BASE_TIME + timedelta(hours=2),
                    updated_at=BASE_TIME + timedelta(hours=2),
                ),
            ]
        )
    await _seed_rest(app, now)


# ---------------------------------------------------------------- 认证
async def test_auth_login_me_logout_and_local_password(env):
    client = env.client

    anonymous = await client.get("/api/v1/auth/me")
    assert anonymous.status_code == 401
    assert anonymous.json()["code"] == "UNAUTHORIZED"

    wrong = await client.post("/api/v1/auth/login", json=_login(password="wrong-password"))
    assert wrong.status_code == 401

    login = await client.post("/api/v1/auth/login", json=_login())
    assert login.status_code == 200, login.text
    body = login.json()
    assert body["access_token"]
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 30 * 60
    assert body["user"]["user_id"] == ADMIN_ID
    assert body["user"]["username"] == "admin"
    assert body["user"]["roles"] == ["admin"]
    assert set(body["user"]["permissions"]) == set(ALL_ADMIN_PERMISSIONS)
    headers = {"Authorization": "Bearer " + body["access_token"]}

    me = await client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["user_id"] == ADMIN_ID
    assert me.json()["display_name"] == "管理员"
    assert "13800000000" not in me.text

    logout = await client.post("/api/v1/auth/logout", headers=headers)
    assert logout.status_code == 200
    assert logout.json() == {"logged_out": True, "token_revoked": False}

    # 停用账号不能走本地登录。
    disabled = await client.post(
        "/api/v1/auth/login", json=_login("disabled_user")
    )
    assert disabled.status_code == 401

    # 本地账号改密：原密码错、弱密码都不能通过；改完旧密码失效、新密码可登录。
    student_login = await client.post("/api/v1/auth/login", json=_login("student1"))
    assert student_login.status_code == 200
    student_headers = {
        "Authorization": "Bearer " + student_login.json()["access_token"]
    }
    bad_old = await client.post(
        "/api/v1/auth/password",
        headers=student_headers,
        json={"old_password": "not-the-password", "new_password": "NewPass@123"},
    )
    assert bad_old.status_code == 400
    assert bad_old.json()["code"] == "OLD_PASSWORD_MISMATCH"

    weak = await client.post(
        "/api/v1/auth/password",
        headers=student_headers,
        json={"old_password": PASSWORD, "new_password": "short"},
    )
    assert weak.status_code == 400
    assert weak.json()["code"] == "WEAK_PASSWORD"

    changed = await client.post(
        "/api/v1/auth/password",
        headers=student_headers,
        json={"old_password": PASSWORD, "new_password": "NewPass@123"},
    )
    assert changed.status_code == 200
    assert changed.json() == {"changed": True}

    old_login = await client.post("/api/v1/auth/login", json=_login("student1"))
    assert old_login.status_code == 401
    new_login = await client.post(
        "/api/v1/auth/login",
        json=_login("student1", "NewPass@123"),
    )
    assert new_login.status_code == 200


# ---------------------------------------------------------------- 全接口鉴权
async def test_admin_endpoint_inventory_matches_openapi(env):
    """接口清单必须与真实注册的 /api/v1/admin 路由完全一致，防止漏测。"""
    paths = env.app.openapi()["paths"]
    actual = {
        (method.upper(), path)
        for path, operations in paths.items()
        if path.startswith("/api/v1/admin")
        for method in operations
    }
    assert len(ADMIN_ENDPOINTS) == 48
    assert actual == set(ADMIN_ENDPOINTS)


async def test_every_admin_endpoint_requires_auth_and_permission(env, student_headers):
    client = env.client
    substitutions = {
        "lead_id": LEAD_ID,
        "conversation_id": CONVERSATION_SALES,
        "practice_id": PRACTICE_SUBMITTED,
        "document_id": DOCUMENT_READY,
        "user_id": STUDENT_ID,
        "student_id": STUDENT_ID,
        "role_id": "r-student",
        "faq_id": "missing-faq",
        "code": "admin:no:such:permission",
    }
    json_bodies = {
        "/api/v1/admin/leads/{lead_id}/follow-ups": {"content": "有效内容"},
        "/api/v1/admin/documents/rebuild": {"course_id": "ai-fullstack", "force": False},
        "/api/v1/admin/users": {
            "username": "matrix_user",
            "password": "Matrix@12345",
        },
        "/api/v1/admin/users/{user_id}/status": {"status": "disabled"},
        "/api/v1/admin/users/{user_id}/roles": {"role_codes": []},
        "/api/v1/admin/roles": {"role_code": "matrix_role", "role_name": "矩阵角色"},
        "/api/v1/admin/users/{user_id}": {"display_name": "矩阵"},
        "/api/v1/admin/roles/{role_id}/permissions": {"permission_codes": []},
        "/api/v1/admin/faqs": {
            "category": "service",
            "question": "矩阵测试问题",
            "answer": "矩阵测试答案",
        },
        "/api/v1/admin/faqs/{faq_id}": {"answer": "矩阵测试答案", "keywords": ""},
        "/api/v1/admin/users/{user_id}/reset-password": {"password": "Matrix@12345"},
        "/api/v1/admin/students/{student_id}/practice-quota/reset": {
            "session_type": "practice"
        },
        "/api/v1/admin/roles/{role_id}": {
            "role_code": "matrix_role",
            "role_name": "矩阵角色",
        },
        "/api/v1/admin/permissions": {
            "code": "admin:matrix:read",
            "label": "矩阵权限",
            "group": "矩阵",
        },
        "/api/v1/admin/permissions/{code}": {"label": "矩阵权限"},
        "/api/v1/admin/config": {"values": {"admin.max_upload_bytes": 2048}},
    }

    for method, template in ADMIN_ENDPOINTS:
        path = template.format(**substitutions)
        request_kwargs: dict = {}
        if template == "/api/v1/admin/documents/upload":
            request_kwargs = {
                "files": {"file": ("matrix.md", b"# matrix", "text/markdown")},
                "data": {"course_id": "ai-fullstack"},
            }
        elif template in json_bodies:
            request_kwargs = {"json": json_bodies[template]}

        anonymous = await client.request(method, path, **request_kwargs)
        assert anonymous.status_code == 401, (method, path, anonymous.text)

        denied = await client.request(
            method, path, headers=student_headers, **request_kwargs
        )
        assert denied.status_code == 403, (method, path, denied.text)

    # 非法 Bearer 不能降级成匿名或放行。
    invalid = await client.get(
        "/api/v1/admin/leads",
        headers={"Authorization": "Bearer not-a-valid-token"},
    )
    assert invalid.status_code == 401

    # 统一的错误契约：字符串 code + request_id。
    forbidden = await client.get("/api/v1/admin/leads", headers=student_headers)
    error_body = forbidden.json()
    assert error_body["code"] == "FORBIDDEN"
    assert error_body["message"]
    assert error_body["request_id"]


# ---------------------------------------------------------------- 线索
async def test_leads_list_detail_and_follow_up(env, admin_headers, lead_viewer_headers):
    client = env.client
    base = "/api/v1/admin/leads"

    listing = await client.get(base, headers=admin_headers)
    assert listing.status_code == 200, listing.text
    body = listing.json()
    assert body["total"] == 3
    assert [item["lead_id"] for item in body["items"]] == ["lead-3", "lead-2", LEAD_ID]
    assert "13812345678" not in listing.text
    lead_item = next(item for item in body["items"] if item["lead_id"] == LEAD_ID)
    assert lead_item["phone_masked"] == "138****5678"
    assert lead_item["vip_registered"] is False
    assert lead_item["last_follow_up_at"].endswith("Z")

    page_two = await client.get(
        base, headers=admin_headers, params={"page": 2, "page_size": 1}
    )
    assert page_two.status_code == 200
    assert page_two.json()["page"] == 2
    assert page_two.json()["page_size"] == 1
    assert page_two.json()["total"] == 3
    assert page_two.json()["items"][0]["lead_id"] == "lead-2"

    by_phone = await client.get(
        base, headers=admin_headers, params={"keyword": "13812345678"}
    )
    assert by_phone.status_code == 200
    assert by_phone.json()["total"] == 1
    assert by_phone.json()["items"][0]["lead_id"] == LEAD_ID
    assert "13812345678" not in by_phone.text

    by_contact = await client.get(base, headers=admin_headers, params={"keyword": "wx_lee"})
    assert [item["lead_id"] for item in by_contact.json()["items"]] == ["lead-2"]

    filtered = await client.get(
        base,
        headers=admin_headers,
        params={
            "status": "closed",
            "source": "sales",
            "category_id": "cat-ai",
            "vip_registered": "false",
        },
    )
    assert filtered.status_code == 200, filtered.text
    assert [item["lead_id"] for item in filtered.json()["items"]] == ["lead-3"]

    vip_only = await client.get(
        base, headers=admin_headers, params={"vip_registered": "true"}
    )
    assert [item["lead_id"] for item in vip_only.json()["items"]] == ["lead-2"]

    invalid_status = await client.get(
        base, headers=admin_headers, params={"status": "unknown"}
    )
    assert invalid_status.status_code == 422
    too_large = await client.get(base, headers=admin_headers, params={"page_size": 101})
    assert too_large.status_code == 422

    detail = await client.get(f"{base}/{LEAD_ID}", headers=admin_headers)
    assert detail.status_code == 200
    detail_body = detail.json()
    assert detail_body["phone_masked"] == "138****5678"
    assert "13812345678" not in detail.text
    assert detail_body["remark"] == "希望周末上课"
    assert [entry["follow_up_id"] for entry in detail_body["follow_up_history"]] == [
        "follow-2",
        "follow-1",
    ]
    assert (await client.get(f"{base}/missing-lead", headers=admin_headers)).status_code == 404

    # 只有读权限、没有跟进权限的账号不能写跟进。
    denied = await client.post(
        f"{base}/{LEAD_ID}/follow-ups",
        headers=lead_viewer_headers,
        json={"content": "越权跟进"},
    )
    assert denied.status_code == 403

    followed = await client.post(
        f"{base}/{LEAD_ID}/follow-ups",
        headers=admin_headers,
        json={"content": "  明天回访  ", "status": "converted"},
    )
    assert followed.status_code == 200, followed.text
    followed_body = followed.json()
    assert followed_body["lead_id"] == LEAD_ID
    assert followed_body["status"] == "converted"
    assert followed_body["sales_user_id"] == ADMIN_ID
    assert followed_body["last_follow_up_at"].endswith("Z")
    assert followed_body["entry"]["content"] == "明天回访"
    assert followed_body["entry"]["sales_user_id"] == ADMIN_ID

    after = await client.get(f"{base}/{LEAD_ID}", headers=admin_headers)
    assert after.status_code == 200
    after_body = after.json()
    assert after_body["status"] == "converted"
    assert after_body["sales_user_id"] == ADMIN_ID
    assert after_body["follow_up_history"][0]["content"] == "明天回访"
    assert len(after_body["follow_up_history"]) == 3

    # 不传 status 时保持现有状态。
    keep = await client.post(
        f"{base}/{LEAD_ID}/follow-ups",
        headers=admin_headers,
        json={"content": "继续跟进"},
    )
    assert keep.status_code == 200
    assert keep.json()["status"] == "converted"

    empty = await client.post(
        f"{base}/{LEAD_ID}/follow-ups", headers=admin_headers, json={"content": ""}
    )
    whitespace = await client.post(
        f"{base}/{LEAD_ID}/follow-ups", headers=admin_headers, json={"content": "   "}
    )
    too_long = await client.post(
        f"{base}/{LEAD_ID}/follow-ups",
        headers=admin_headers,
        json={"content": "x" * 501},
    )
    invalid = await client.post(
        f"{base}/{LEAD_ID}/follow-ups",
        headers=admin_headers,
        json={"content": "状态非法", "status": "archived"},
    )
    missing = await client.post(
        f"{base}/missing-lead/follow-ups",
        headers=admin_headers,
        json={"content": "无法写入"},
    )
    assert empty.status_code == 422
    assert whitespace.status_code == 422
    assert too_long.status_code == 422
    assert invalid.status_code == 422
    assert missing.status_code == 404

    async with env.app.state.session_factory() as db:
        audit = await db.scalar(
            select(OperationLog).where(
                OperationLog.action == "lead.follow_up",
                OperationLog.target_id == LEAD_ID,
            )
        )
        assert audit is not None
        assert audit.operator_id == ADMIN_ID
        assert audit.after["follow_up_count"] >= 3

# ---------------------------------------------------------------- 会话
async def test_conversations_list_detail_and_filters(env, admin_headers):
    client = env.client
    base = "/api/v1/admin/conversations"

    listing = await client.get(base, headers=admin_headers)
    assert listing.status_code == 200, listing.text
    body = listing.json()
    assert body["total"] == 2
    assert [item["conversation_id"] for item in body["items"]] == [
        CONVERSATION_TEACHING,
        CONVERSATION_SALES,
    ]
    teaching_item = body["items"][0]
    assert teaching_item["source"] == "teaching"
    assert teaching_item["message_count"] == 2
    assert teaching_item["visitor_id"]
    assert teaching_item["first_at"].endswith("Z")
    assert teaching_item["last_at"].endswith("Z")

    only_sales = await client.get(base, headers=admin_headers, params={"source": "sales"})
    assert only_sales.status_code == 200
    assert [item["conversation_id"] for item in only_sales.json()["items"]] == [
        CONVERSATION_SALES
    ]

    invalid_source = await client.get(
        base, headers=admin_headers, params={"source": "unknown"}
    )
    assert invalid_source.status_code == 422

    only_student = await client.get(
        base, headers=admin_headers, params={"user_id": STUDENT_ID}
    )
    assert only_student.status_code == 200
    assert [item["conversation_id"] for item in only_student.json()["items"]] == [
        CONVERSATION_SALES
    ]

    date_from = (BASE_TIME + timedelta(hours=3, minutes=30)).isoformat()
    after = await client.get(base, headers=admin_headers, params={"date_from": date_from})
    assert after.status_code == 200
    assert [item["conversation_id"] for item in after.json()["items"]] == [
        CONVERSATION_TEACHING
    ]
    date_to = (BASE_TIME + timedelta(hours=3, minutes=30)).isoformat()
    before = await client.get(base, headers=admin_headers, params={"date_to": date_to})
    assert before.status_code == 200
    assert [item["conversation_id"] for item in before.json()["items"]] == [
        CONVERSATION_SALES
    ]

    detail = await client.get(f"{base}/{CONVERSATION_SALES}", headers=admin_headers)
    assert detail.status_code == 200, detail.text
    detail_body = detail.json()
    assert detail_body["conversation_id"] == CONVERSATION_SALES
    assert detail_body["source"] == "sales"
    assert [message["sequence_no"] for message in detail_body["messages"]] == [1, 2]
    assert detail_body["messages"][0]["role"] == "user"
    assert detail_body["messages"][1]["source_refs"] == [{"title": "课程大纲"}]
    assert detail_body["messages"][0]["create_time"].endswith("Z")

    teaching_detail = await client.get(
        f"{base}/{CONVERSATION_TEACHING}", headers=admin_headers
    )
    assert teaching_detail.status_code == 200
    assert teaching_detail.json()["source"] == "teaching"
    assert len(teaching_detail.json()["messages"]) == 2
    missing = await client.get(f"{base}/missing-conversation", headers=admin_headers)
    assert missing.status_code == 404


# ---------------------------------------------------------------- 只读内容列表
async def test_question_document_and_practice_read_lists(env, admin_headers):
    client = env.client

    questions = await client.get("/api/v1/admin/questions", headers=admin_headers)
    assert questions.status_code == 200, questions.text
    question_body = questions.json()
    assert question_body["total"] == 2
    assert [item["question_id"] for item in question_body["items"]] == [
        "question-2",
        "question-1",
    ]
    indefinite = next(
        item for item in question_body["items"] if item["question_id"] == "question-1"
    )
    assert indefinite["question_text"].startswith("以下哪些是 Python 关键字？")
    assert "A. def" in indefinite["question_text"]
    assert indefinite["reference_answer_text"] == "A、C"
    assert indefinite["course_id"] == "ai-fullstack"
    assert indefinite["course_title"] == "AI 全栈"
    assert indefinite["student_id"] == STUDENT_ID

    deprecated = await client.get(
        "/api/v1/admin/questions",
        headers=admin_headers,
        params={"status": "deprecated"},
    )
    assert [item["question_id"] for item in deprecated.json()["items"]] == ["question-2"]
    by_type = await client.get(
        "/api/v1/admin/questions",
        headers=admin_headers,
        params={"question_type": "indefinite"},
    )
    assert [item["question_id"] for item in by_type.json()["items"]] == ["question-1"]

    documents = await client.get("/api/v1/admin/documents", headers=admin_headers)
    assert documents.status_code == 200
    document_body = documents.json()
    assert document_body["total"] == 2
    assert [item["document_id"] for item in document_body["items"]] == [
        DOCUMENT_FAILED,
        DOCUMENT_READY,
    ]
    failed_doc = document_body["items"][0]
    assert failed_doc["status"] == "failed"
    assert failed_doc["error_message"] == "向量化超时"
    ready_doc = document_body["items"][1]
    assert ready_doc["chunk_count"] == 5
    assert ready_doc["indexed_at"].endswith("Z")
    filtered_documents = await client.get(
        "/api/v1/admin/documents",
        headers=admin_headers,
        params={"course_id": "data", "status": "failed"},
    )
    assert filtered_documents.json()["total"] == 1

    sessions = await client.get("/api/v1/admin/practice-sessions", headers=admin_headers)
    assert sessions.status_code == 200
    session_body = sessions.json()
    assert session_body["total"] == 2
    assert [item["practice_id"] for item in session_body["items"]] == [
        PRACTICE_IN_PROGRESS,
        PRACTICE_SUBMITTED,
    ]
    submitted = next(
        item for item in session_body["items"] if item["practice_id"] == PRACTICE_SUBMITTED
    )
    assert submitted["answered_count"] == 2
    assert submitted["correct_count"] == 1
    assert submitted["total_score"] == 2.0
    in_progress = session_body["items"][0]
    assert in_progress["status"] == "in_progress"
    assert in_progress["answered_count"] == 0
    assert in_progress["submitted_at"] is None
    exam_sessions = await client.get(
        "/api/v1/admin/practice-sessions",
        headers=admin_headers,
        params={"session_type": "chapter_exam", "course_id": "data"},
    )
    assert exam_sessions.json()["total"] == 1
    student_sessions = await client.get(
        "/api/v1/admin/practice-sessions",
        headers=admin_headers,
        params={"student_id": STUDENT_ID},
    )
    assert student_sessions.json()["total"] == 2

    answers = await client.get(
        f"/api/v1/admin/practice-sessions/{PRACTICE_SUBMITTED}/answers",
        headers=admin_headers,
    )
    assert answers.status_code == 200
    answer_body = answers.json()
    assert [item["question_id"] for item in answer_body] == ["question-1", "question-2"]
    assert answer_body[0]["is_correct"] is True
    assert answer_body[0]["score"] == 2.0
    assert answer_body[0]["grading_status"] == "graded"
    assert answer_body[1]["is_correct"] is False
    assert answer_body[1]["feedback"] == "要点不完整"
    assert answer_body[0]["answered_at"].endswith("Z")

    invalid_page = await client.get(
        "/api/v1/admin/questions", headers=admin_headers, params={"page_size": 0}
    )
    assert invalid_page.status_code == 422


# ---------------------------------------------------------------- 课件与知识库
async def test_document_upload_rebuild_status_and_indexing(env, admin_headers):
    client = env.client
    base = "/api/v1/admin/documents"

    uploaded = await client.post(
        f"{base}/upload",
        headers=admin_headers,
        files={"file": ("lesson.md", b"# Lesson\n\nknowledge body", "text/markdown")},
        data={"course_id": "ai-fullstack", "title": "新课件", "force": "false"},
    )
    assert uploaded.status_code == 200, uploaded.text
    upload_body = uploaded.json()
    assert upload_body["course_id"] == "ai-fullstack"
    assert upload_body["title"] == "新课件"
    assert upload_body["file_path"] == "ai-fullstack/lesson.md"
    assert upload_body["file_type"] == "md"
    assert upload_body["size_bytes"] == len(b"# Lesson\n\nknowledge body")
    assert upload_body["rebuild"]["processed"] == 1
    assert upload_body["rebuild"]["total_chunks"] == 3
    stored = env.docs_dir / "ai-fullstack" / "lesson.md"
    assert stored.read_bytes() == b"# Lesson\n\nknowledge body"
    rebuild_call = env.fake_kb.rebuild_calls[-1]
    assert rebuild_call["course_id"] == "ai-fullstack"
    assert rebuild_call["force"] is False
    assert rebuild_call["targets"][0]["file_path"] == "ai-fullstack/lesson.md"

    audit = await client.get(
        "/api/v1/admin/audit-logs",
        headers=admin_headers,
        params={"action": "document.upload"},
    )
    assert audit.json()["total"] == 1
    assert audit.json()["items"][0]["target_type"] == "knowledge_document"
    assert audit.json()["items"][0]["operator_name"] == "管理员"

    pdf = await client.post(
        f"{base}/upload",
        headers=admin_headers,
        files={"file": ("lesson.pdf", b"%PDF", "application/pdf")},
        data={"course_id": "ai-fullstack"},
    )
    empty = await client.post(
        f"{base}/upload",
        headers=admin_headers,
        files={"file": ("empty.md", b"", "text/markdown")},
        data={"course_id": "ai-fullstack"},
    )
    missing_course = await client.post(
        f"{base}/upload",
        headers=admin_headers,
        files={"file": ("lesson.md", b"# x", "text/markdown")},
    )
    assert pdf.status_code == 422
    assert empty.status_code == 422
    assert missing_course.status_code == 422

    rebuilt = await client.post(
        f"{base}/rebuild",
        headers=admin_headers,
        json={"course_id": "ai-fullstack", "force": True},
    )
    assert rebuilt.status_code == 200, rebuilt.text
    assert rebuilt.json()["processed"] == 1
    assert rebuilt.json()["total_chunks"] == 3
    assert env.fake_kb.rebuild_calls[-1] == {
        "course_id": "ai-fullstack",
        "targets": None,
        "force": True,
    }
    rebuild_all = await client.post(f"{base}/rebuild", headers=admin_headers, json={})
    assert rebuild_all.status_code == 200
    assert env.fake_kb.rebuild_calls[-1]["course_id"] is None

    status = await client.get(
        f"{base}/kb-status",
        headers=admin_headers,
        params={"course_id": "ai-fullstack"},
    )
    assert status.status_code == 200, status.text
    status_body = status.json()
    assert status_body["source_available"] is True
    assert status_body["is_rebuilding"] is False
    assert status_body["total_documents"] == 2
    assert status_body["ready_documents"] == 1
    assert status_body["failed_documents"] == 1
    assert status_body["total_chunks"] == 7
    assert len(status_body["documents"]) == 2
    assert env.fake_kb.status_calls[-1] == "ai-fullstack"

    env.fake_kb.fail_status = True
    degraded = await client.get(f"{base}/kb-status", headers=admin_headers)
    assert degraded.status_code == 502
    assert degraded.json()["code"] == "UPSTREAM_ERROR"
    env.fake_kb.fail_status = False

    # 旧的向量化触发端口当前未装配：真实行为是 502，而不是假装成功。
    single = await client.post(
        f"{base}/{DOCUMENT_READY}/index", headers=admin_headers
    )
    assert single.status_code == 502
    assert single.json()["code"] == "UPSTREAM_ERROR"
    missing_document = await client.post(
        f"{base}/missing-document/index", headers=admin_headers
    )
    assert missing_document.status_code == 404
    all_documents = await client.post(f"{base}/reindex", headers=admin_headers)
    assert all_documents.status_code == 502


# ---------------------------------------------------------------- 用户管理
async def test_users_crud_status_roles_reset_and_delete(env, admin_headers):
    client = env.client
    base = "/api/v1/admin/users"

    listing = await client.get(base, headers=admin_headers)
    assert listing.status_code == 200, listing.text
    listing_body = listing.json()
    assert listing_body["total"] == 5
    assert {item["user_id"] for item in listing_body["items"]} == {
        ADMIN_ID,
        SALES_ID,
        STUDENT_ID,
        DISABLED_ID,
        LEAD_VIEWER_ID,
    }
    assert "13800000000" not in listing.text
    admin_item = next(item for item in listing_body["items"] if item["user_id"] == ADMIN_ID)
    assert admin_item["phone_masked"] == "138****0000"
    assert admin_item["role_codes"] == ["admin"]

    disabled_only = await client.get(
        base, headers=admin_headers, params={"status": "disabled"}
    )
    assert [item["user_id"] for item in disabled_only.json()["items"]] == [DISABLED_ID]
    keyword = await client.get(base, headers=admin_headers, params={"keyword": "测试"})
    assert [item["user_id"] for item in keyword.json()["items"]] == [STUDENT_ID]
    invalid_query = await client.get(
        base, headers=admin_headers, params={"status": "banned"}
    )
    assert invalid_query.status_code == 422

    created = await client.post(
        base,
        headers=admin_headers,
        json={
            "username": "qa_user",
            "password": "QaPerson@123",
            "display_name": "质检账号",
            "phone": "13511112222",
            "status": "active",
            "role_codes": ["sales"],
        },
    )
    assert created.status_code == 201, created.text
    created_body = created.json()
    user_id = created_body["user_id"]
    assert created_body["username"] == "qa_user"
    assert created_body["display_name"] == "质检账号"
    assert created_body["phone_masked"] == "135****2222"
    assert created_body["status"] == "active"
    assert created_body["role_codes"] == ["sales"]
    assert "13511112222" not in created.text

    duplicate = await client.post(
        base,
        headers=admin_headers,
        json={"username": "qa_user", "password": "QaPerson@123"},
    )
    unknown_role = await client.post(
        base,
        headers=admin_headers,
        json={
            "username": "qa_other",
            "password": "QaPerson@123",
            "role_codes": ["ghost"],
        },
    )
    bad_username = await client.post(
        base,
        headers=admin_headers,
        json={"username": "has space", "password": "QaPerson@123"},
    )
    short_password = await client.post(
        base,
        headers=admin_headers,
        json={"username": "qa_short", "password": "short"},
    )
    assert duplicate.status_code == 422
    assert unknown_role.status_code == 422
    assert bad_username.status_code == 422
    assert short_password.status_code == 422

    updated = await client.put(
        f"{base}/{user_id}",
        headers=admin_headers,
        json={
            "username": "qa_user2",
            "display_name": "质检账号二",
            "phone": "13633334444",
        },
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["username"] == "qa_user2"
    assert updated.json()["display_name"] == "质检账号二"
    assert updated.json()["phone_masked"] == "136****4444"
    assert "13633334444" not in updated.text
    update_duplicate = await client.put(
        f"{base}/{user_id}", headers=admin_headers, json={"username": "student1"}
    )
    update_missing = await client.put(
        f"{base}/missing-user", headers=admin_headers, json={"display_name": "x"}
    )
    assert update_duplicate.status_code == 422
    assert update_missing.status_code == 404

    disabled = await client.patch(
        f"{base}/{user_id}/status", headers=admin_headers, json={"status": "disabled"}
    )
    assert disabled.status_code == 200
    assert disabled.json()["status"] == "disabled"
    assert (await client.post(
        "/api/v1/auth/login", json=_login("qa_user2", "QaPerson@123")
    )).status_code == 401
    enabled = await client.patch(
        f"{base}/{user_id}/status", headers=admin_headers, json={"status": "active"}
    )
    assert enabled.status_code == 200
    assert enabled.json()["status"] == "active"
    assert (await client.post(
        "/api/v1/auth/login", json=_login("qa_user2", "QaPerson@123")
    )).status_code == 200
    bad_status = await client.patch(
        f"{base}/{user_id}/status", headers=admin_headers, json={"status": "banned"}
    )
    status_missing = await client.patch(
        f"{base}/missing-user/status", headers=admin_headers, json={"status": "disabled"}
    )
    assert bad_status.status_code == 422
    assert status_missing.status_code == 404

    roles = await client.put(
        f"{base}/{user_id}/roles",
        headers=admin_headers,
        json={"role_codes": ["teacher", "kb_admin"]},
    )
    assert roles.status_code == 200, roles.text
    assert roles.json()["role_codes"] == ["kb_admin", "teacher"]
    roles_unknown = await client.put(
        f"{base}/{user_id}/roles", headers=admin_headers, json={"role_codes": ["ghost"]}
    )
    roles_cleared = await client.put(
        f"{base}/{user_id}/roles", headers=admin_headers, json={"role_codes": []}
    )
    roles_missing = await client.put(
        f"{base}/missing-user/roles", headers=admin_headers, json={"role_codes": []}
    )
    assert roles_unknown.status_code == 422
    assert roles_cleared.json()["role_codes"] == []
    assert roles_missing.status_code == 404

    reset = await client.post(
        f"{base}/{user_id}/reset-password",
        headers=admin_headers,
        json={"password": "Reset@12345"},
    )
    assert reset.status_code == 200
    assert reset.json() == {"user_id": user_id, "reset": True}
    assert (await client.post(
        "/api/v1/auth/login", json=_login("qa_user2", "QaPerson@123")
    )).status_code == 401
    assert (await client.post(
        "/api/v1/auth/login", json=_login("qa_user2", "Reset@12345")
    )).status_code == 200
    reset_short = await client.post(
        f"{base}/{user_id}/reset-password",
        headers=admin_headers,
        json={"password": "short"},
    )
    reset_missing = await client.post(
        f"{base}/missing-user/reset-password",
        headers=admin_headers,
        json={"password": "Reset@12345"},
    )
    assert reset_short.status_code == 422
    assert reset_missing.status_code == 404

    self_delete = await client.delete(f"{base}/{ADMIN_ID}", headers=admin_headers)
    assert self_delete.status_code == 422
    referenced_delete = await client.delete(f"{base}/{STUDENT_ID}", headers=admin_headers)
    assert referenced_delete.status_code == 409, referenced_delete.text
    assert referenced_delete.json()["code"] == "CONFLICT"
    still_there = await client.get(
        base, headers=admin_headers, params={"keyword": "student1"}
    )
    assert still_there.json()["total"] == 1
    deleted = await client.delete(f"{base}/{user_id}", headers=admin_headers)
    assert deleted.status_code == 204
    gone = await client.get(base, headers=admin_headers, params={"keyword": "qa_user2"})
    assert gone.json()["total"] == 0
    deleted_again = await client.delete(f"{base}/{user_id}", headers=admin_headers)
    assert deleted_again.status_code == 404

    actions = {
        "user.create",
        "user.update",
        "user.status.update",
        "user.roles.replace",
        "user.reset_password",
        "user.delete",
    }
    for action in actions:
        response = await client.get(
            "/api/v1/admin/audit-logs",
            headers=admin_headers,
            params={"action": action},
        )
        assert response.status_code == 200
        assert response.json()["items"], action
        assert response.json()["items"][0]["operator_id"] == ADMIN_ID


# ---------------------------------------------------------------- 角色与权限
async def test_roles_and_permissions_crud_and_guards(env, admin_headers):
    client = env.client
    roles_url = "/api/v1/admin/roles"
    permissions_url = "/api/v1/admin/permissions"
    users_url = "/api/v1/admin/users"

    roles = await client.get(roles_url, headers=admin_headers)
    assert roles.status_code == 200, roles.text
    role_by_code = {item["role_code"]: item for item in roles.json()}
    assert {"admin", "teacher", "sales", "student", "kb_admin", "lead_viewer"} <= set(
        role_by_code
    )
    assert set(role_by_code["admin"]["permissions"]) == set(ALL_ADMIN_PERMISSIONS)
    assert role_by_code["sales"]["permissions"] == ["admin:lead:follow", "admin:lead:read"]

    matrix = await client.get(f"{roles_url}/matrix", headers=admin_headers)
    assert matrix.status_code == 200
    matrix_by_code = {item["role_code"]: item for item in matrix.json()}
    assert matrix_by_code["admin"]["user_count"] == 1
    assert matrix_by_code["student"]["user_count"] == 2
    assert matrix_by_code["lead_viewer"]["user_count"] == 1

    permissions = await client.get(permissions_url, headers=admin_headers)
    assert permissions.status_code == 200
    permission_rows = permissions.json()
    assert len(permission_rows) == 17
    assert {row["code"] for row in permission_rows} == set(ALL_ADMIN_PERMISSIONS)
    assert set(permission_rows[0]) == {"code", "label", "group"}

    tree = await client.get(f"{permissions_url}/tree", headers=admin_headers)
    assert tree.status_code == 200
    tree_body = tree.json()
    assert tree_body["key"] == "root"
    assert tree_body["level"] == "module"
    leaf_nodes = [
        leaf
        for group in tree_body["children"]
        for leaf in group["children"]
    ]
    assert len(leaf_nodes) == 17
    assert all(leaf["level"] == "resource" and leaf["key"] == leaf["code"] for leaf in leaf_nodes)
    assert {leaf["code"] for leaf in leaf_nodes} == set(ALL_ADMIN_PERMISSIONS)

    created_role = await client.post(
        roles_url,
        headers=admin_headers,
        json={"role_code": "qa_role", "role_name": "质检角色"},
    )
    assert created_role.status_code == 201, created_role.text
    role_id = created_role.json()["role_id"]
    assert created_role.json()["role_code"] == "qa_role"
    duplicate_role = await client.post(
        roles_url,
        headers=admin_headers,
        json={"role_code": "qa_role", "role_name": "重复"},
    )
    bad_role_code = await client.post(
        roles_url,
        headers=admin_headers,
        json={"role_code": "QA", "role_name": "非法编码"},
    )
    missing_role_name = await client.post(
        roles_url,
        headers=admin_headers,
        json={"role_code": "qa_missing"},
    )
    assert duplicate_role.status_code == 422
    assert bad_role_code.status_code == 422
    assert missing_role_name.status_code == 422

    updated_role = await client.put(
        f"{roles_url}/{role_id}",
        headers=admin_headers,
        json={"role_code": "qa_role_v2", "role_name": "质检角色二"},
    )
    assert updated_role.status_code == 200, updated_role.text
    assert updated_role.json()["role_code"] == "qa_role_v2"
    assert updated_role.json()["role_name"] == "质检角色二"
    duplicate_update = await client.put(
        f"{roles_url}/{role_id}",
        headers=admin_headers,
        json={"role_code": "sales", "role_name": "冲突角色"},
    )
    unknown_update = await client.put(
        f"{roles_url}/missing-role",
        headers=admin_headers,
        json={"role_code": "qa_missing", "role_name": "不存在"},
    )
    assert duplicate_update.status_code == 422
    assert unknown_update.status_code == 404

    bind = await client.put(
        f"{users_url}/{LEAD_VIEWER_ID}/roles",
        headers=admin_headers,
        json={"role_codes": ["qa_role_v2"]},
    )
    assert bind.status_code == 200
    assert bind.json()["role_codes"] == ["qa_role_v2"]
    bound_delete = await client.delete(f"{roles_url}/{role_id}", headers=admin_headers)
    assert bound_delete.status_code == 422

    created_permission = await client.post(
        permissions_url,
        headers=admin_headers,
        json={"code": "admin:qa:manage", "label": "质检管理", "group": "质检"},
    )
    assert created_permission.status_code == 201, created_permission.text
    assert created_permission.json() == {
        "code": "admin:qa:manage",
        "label": "质检管理",
        "group": "质检",
    }
    duplicate_permission = await client.post(
        permissions_url,
        headers=admin_headers,
        json={"code": "admin:qa:manage", "label": "重复", "group": "质检"},
    )
    bad_permission = await client.post(
        permissions_url,
        headers=admin_headers,
        json={"code": "not-a-code", "label": "非法", "group": "质检"},
    )
    assert duplicate_permission.status_code == 422
    assert bad_permission.status_code == 422

    permission_after_create = (await client.get(permissions_url, headers=admin_headers)).json()
    custom = next(row for row in permission_after_create if row["code"] == "admin:qa:manage")
    assert custom["label"] == "质检管理"
    assert custom["group"] == "质检"

    updated_permission = await client.put(
        f"{permissions_url}/admin:qa:manage",
        headers=admin_headers,
        json={"label": "质检管理二", "group": "质检二"},
    )
    assert updated_permission.status_code == 200
    assert updated_permission.json()["label"] == "质检管理二"
    assert updated_permission.json()["group"] == "质检二"
    missing_permission = await client.put(
        f"{permissions_url}/admin:no:such",
        headers=admin_headers,
        json={"label": "不存在"},
    )
    assert missing_permission.status_code == 404

    replace = await client.put(
        f"{roles_url}/{role_id}/permissions",
        headers=admin_headers,
        json={"permission_codes": ["admin:qa:manage", "admin:question:read"]},
    )
    assert replace.status_code == 200, replace.text
    assert set(replace.json()["permissions"]) == {
        "admin:qa:manage",
        "admin:question:read",
    }
    replaced_again = await client.put(
        f"{roles_url}/{role_id}/permissions",
        headers=admin_headers,
        json={"permission_codes": ["admin:question:read"]},
    )
    assert replaced_again.status_code == 200
    assert replaced_again.json()["permissions"] == ["admin:question:read"]
    unknown_permission_replace = await client.put(
        f"{roles_url}/{role_id}/permissions",
        headers=admin_headers,
        json={"permission_codes": ["not-a-permission"]},
    )
    missing_role_replace = await client.put(
        f"{roles_url}/missing-role/permissions",
        headers=admin_headers,
        json={"permission_codes": []},
    )
    admin_lockout = await client.put(
        f"{roles_url}/{role_by_code['admin']['role_id']}/permissions",
        headers=admin_headers,
        json={"permission_codes": ["admin:question:read"]},
    )
    assert unknown_permission_replace.status_code == 422
    assert missing_role_replace.status_code == 404
    assert admin_lockout.status_code == 422

    assigned_before_delete = await client.put(
        f"{roles_url}/{role_id}/permissions",
        headers=admin_headers,
        json={"permission_codes": ["admin:qa:manage", "admin:question:read"]},
    )
    assert assigned_before_delete.status_code == 200
    delete_permission = await client.delete(
        f"{permissions_url}/admin:qa:manage", headers=admin_headers
    )
    assert delete_permission.status_code == 204
    remaining_permissions = (
        await client.get(permissions_url, headers=admin_headers)
    ).json()
    assert "admin:qa:manage" not in {row["code"] for row in remaining_permissions}
    after_permission_delete = await client.get(roles_url, headers=admin_headers)
    role_row = next(
        item for item in after_permission_delete.json() if item["role_id"] == role_id
    )
    assert role_row["permissions"] == ["admin:question:read"]

    unbind = await client.put(
        f"{users_url}/{LEAD_VIEWER_ID}/roles",
        headers=admin_headers,
        json={"role_codes": []},
    )
    assert unbind.status_code == 200
    deleted_role = await client.delete(f"{roles_url}/{role_id}", headers=admin_headers)
    assert deleted_role.status_code == 204
    roles_after_delete = await client.get(roles_url, headers=admin_headers)
    assert role_id not in {item["role_id"] for item in roles_after_delete.json()}


# ---------------------------------------------------------------- FAQ
async def test_faq_crud_publish_and_status(env, admin_headers):
    client = env.client
    base = "/api/v1/admin/faqs"
    expected_faq_id = hashlib.sha256("service|可以试听吗？".encode()).hexdigest()[:12]

    initial = await client.get(base, headers=admin_headers)
    assert initial.status_code == 200
    assert initial.json()["total"] == 0
    assert initial.json()["source_available"] is True

    categories = await client.get(f"{base}/categories", headers=admin_headers)
    assert categories.status_code == 200
    category_codes = {item["code"] for item in categories.json()}
    assert {"enrollment", "study", "career", "industry", "service"} <= category_codes

    created = await client.post(
        base,
        headers=admin_headers,
        json={
            "category": "service",
            "question": "可以试听吗？",
            "answer": "可以，联系老师安排。",
            "keywords": "试听、体验",
        },
    )
    assert created.status_code == 201, created.text
    created_body = created.json()
    assert created_body["faq_id"] == expected_faq_id
    assert len(created_body["faq_id"]) == 12
    assert created_body["status"] == "active"
    assert created_body["published_rev"] == 0

    duplicate = await client.post(
        base,
        headers=admin_headers,
        json={
            "category": "service",
            "question": "可以试听吗？",
            "answer": "重复问题",
        },
    )
    invalid_category = await client.get(
        base, headers=admin_headers, params={"status": "archived"}
    )
    assert duplicate.status_code == 422
    assert invalid_category.status_code == 422

    listing = await client.get(
        base,
        headers=admin_headers,
        params={"category": "service", "keyword": "试听", "status": "active"},
    )
    assert listing.status_code == 200, listing.text
    assert listing.json()["total"] == 1
    assert listing.json()["items"][0]["faq_id"] == expected_faq_id
    assert listing.json()["source_available"] is True

    detail = await client.get(f"{base}/{expected_faq_id}", headers=admin_headers)
    assert detail.status_code == 200
    assert detail.json()["question"] == "可以试听吗？"
    assert (await client.get(f"{base}/missing-faq", headers=admin_headers)).status_code == 404

    updated = await client.put(
        f"{base}/{expected_faq_id}",
        headers=admin_headers,
        json={
            "answer": "可以，先安排一次免费试听。",
            "keywords": "试听",
            "category": "study",
        },
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["answer"] == "可以，先安排一次免费试听。"
    assert updated.json()["keywords"] == "试听"
    assert updated.json()["category"] == "study"
    update_missing = await client.put(
        f"{base}/missing-faq",
        headers=admin_headers,
        json={"answer": "不存在", "keywords": ""},
    )
    assert update_missing.status_code == 404

    rebuild = await client.post(f"{base}/rebuild", headers=admin_headers)
    assert rebuild.status_code == 200, rebuild.text
    rebuild_body = rebuild.json()
    assert rebuild_body["published"] == 1
    assert rebuild_body["disabled"] == 0
    assert rebuild_body["total_chars"] > 0
    assert rebuild_body["target_path"] == str(env.faq_path)
    published_text = env.faq_path.read_text(encoding="utf-8")
    assert "### 可以试听吗？" in published_text
    assert "关键词：试听" in published_text
    assert "先安排一次免费试听" in published_text
    assert (env.faq_path.parent / "faq.md.state.json").is_file()

    kb_status = await client.get(f"{base}/kb-status", headers=admin_headers)
    assert kb_status.status_code == 200
    status_body = kb_status.json()
    assert status_body["is_rebuilding"] is False
    assert status_body["total_faqs"] == 1
    assert status_body["pending_faqs"] == 0
    assert status_body["published_rev"] > 0
    assert status_body["published_at"]
    assert status_body["target_path"] == str(env.faq_path)
    assert status_body["total_chars"] > 0

    removed = await client.delete(f"{base}/{expected_faq_id}", headers=admin_headers)
    assert removed.status_code == 204
    assert (await client.get(f"{base}/{expected_faq_id}", headers=admin_headers)).status_code == 404
    assert (await client.delete(f"{base}/{expected_faq_id}", headers=admin_headers)).status_code == 404
    assert (await client.get(base, headers=admin_headers)).json()["total"] == 0

    for action in ("faq.create", "faq.update", "faq.rebuild", "faq.delete"):
        logs = await client.get(
            "/api/v1/admin/audit-logs",
            headers=admin_headers,
            params={"action": action},
        )
        assert logs.status_code == 200
        assert logs.json()["items"], action


# ---------------------------------------------------------------- 审计与配置
async def test_audit_logs_filters_and_actions(env, admin_headers):
    client = env.client
    base = "/api/v1/admin/audit-logs"

    seeded = await client.get(base, headers=admin_headers, params={"action": "seed.audit"})
    assert seeded.status_code == 200, seeded.text
    seeded_body = seeded.json()
    assert seeded_body["total"] == 1
    item = seeded_body["items"][0]
    assert item["audit_id"] == AUDIT_ID
    assert item["operator_id"] == ADMIN_ID
    assert item["operator_name"] == "管理员"
    assert item["target_type"] == "seed_target"
    assert item["target_id"] == "target-1"
    assert item["before"] == {"value": 1}
    assert item["after"] == {"value": 2}
    assert item["created_at"] == "2026-12-01T17:00:00Z"

    by_operator = await client.get(
        base, headers=admin_headers, params={"operator_id": ADMIN_ID}
    )
    assert by_operator.json()["total"] == 1
    by_target_type = await client.get(
        base, headers=admin_headers, params={"target_type": "seed_target"}
    )
    assert by_target_type.json()["total"] == 1
    by_date = await client.get(
        base,
        headers=admin_headers,
        params={
            "date_from": (BASE_TIME + timedelta(hours=8)).isoformat(),
            "date_to": (BASE_TIME + timedelta(hours=10)).isoformat(),
        },
    )
    assert by_date.json()["total"] == 1
    outside_date = await client.get(
        base,
        headers=admin_headers,
        params={"date_from": (BASE_TIME + timedelta(days=2)).isoformat()},
    )
    assert outside_date.json()["total"] == 0
    invalid_date = await client.get(
        base, headers=admin_headers, params={"date_from": "not-a-date"}
    )
    assert invalid_date.status_code == 422
    pagination = await client.get(base, headers=admin_headers, params={"page_size": 1})
    assert pagination.json()["page_size"] == 1
    assert len(pagination.json()["items"]) == 1

    actions = await client.get(f"{base}/actions", headers=admin_headers)
    assert actions.status_code == 200
    assert actions.json() == ["seed.audit"]


async def test_runtime_config_read_update_and_validation(env, admin_headers):
    client = env.client
    base = "/api/v1/admin/config"

    current = await client.get(base, headers=admin_headers)
    assert current.status_code == 200, current.text
    current_body = current.json()
    assert current_body["override_file"] == str(env.runtime_file)
    editable = {item["key"]: item for item in current_body["editable"]}
    assert set(editable) == {"admin.max_upload_bytes", "admin.rebuild_timeout_s"}
    assert all(item["editable"] is True for item in editable.values())
    assert all(item["value"] is not None for item in editable.values())
    readonly = current_body["readonly"]
    assert readonly
    assert all(item["key"] and item["key"] == item["key"].upper() for item in readonly)
    assert all(item["description"] for item in readonly)
    readonly_keys = {item["key"] for item in readonly}
    assert {"LLM_MODEL", "EMBEDDING_MODEL", "API_PREFIX"} <= readonly_keys

    updated = await client.put(
        base,
        headers=admin_headers,
        json={
            "values": {
                "admin.max_upload_bytes": 1048576,
                "admin.rebuild_timeout_s": 60,
            }
        },
    )
    assert updated.status_code == 200, updated.text
    editable_after = {item["key"]: item for item in updated.json()["editable"]}
    assert editable_after["admin.max_upload_bytes"]["value"] == 1048576
    assert editable_after["admin.rebuild_timeout_s"]["value"] == 60
    assert env.runtime_file.is_file()
    assert "1048576" in env.runtime_file.read_text(encoding="utf-8")
    reread = await client.get(base, headers=admin_headers)
    assert {item["key"]: item["value"] for item in reread.json()["editable"]}[
        "admin.rebuild_timeout_s"
    ] == 60

    unknown_key = await client.put(
        base,
        headers=admin_headers,
        json={"values": {"not.allowed": 1}},
    )
    too_low = await client.put(
        base,
        headers=admin_headers,
        json={"values": {"admin.rebuild_timeout_s": 1}},
    )
    too_high = await client.put(
        base,
        headers=admin_headers,
        json={"values": {"admin.max_upload_bytes": 10**12}},
    )
    empty = await client.put(base, headers=admin_headers, json={"values": {}})
    bad_type = await client.put(
        base,
        headers=admin_headers,
        json={"values": {"admin.rebuild_timeout_s": "soon"}},
    )
    assert unknown_key.status_code == 422
    assert too_low.status_code == 422
    assert too_high.status_code == 422
    assert empty.status_code == 422
    assert bad_type.status_code == 422

    audit = await client.get(
        "/api/v1/admin/audit-logs",
        headers=admin_headers,
        params={"action": "config.update"},
    )
    assert audit.json()["total"] == 1
    assert audit.json()["items"][0]["target_type"] == "admin_config"
    assert audit.json()["items"][0]["operator_name"] == "管理员"


# ---------------------------------------------------------------- 运行监控
async def test_monitor_health_tasks_and_token_usage(env, admin_headers):
    client = env.client

    health = await client.get("/api/v1/admin/monitor/health", headers=admin_headers)
    assert health.status_code == 200, health.text
    health_body = health.json()
    assert health_body["all_ok"] is True
    checks = {item["name"]: item for item in health_body["checks"]}
    assert set(checks) == {"数据库", "缓存", "助教知识库", "销售 FAQ 数据源"}
    assert all(item["ok"] is True for item in checks.values())
    assert all(item["detail"] for item in checks.values())
    assert all(isinstance(item["latency_ms"], int) for item in checks.values())
    assert health_body["checked_at"].endswith("Z")

    env.fake_kb.fail_status = True
    degraded = await client.get("/api/v1/admin/monitor/health", headers=admin_headers)
    assert degraded.status_code == 200
    degraded_body = degraded.json()
    assert degraded_body["all_ok"] is False
    kb_check = next(
        item for item in degraded_body["checks"] if item["name"] == "助教知识库"
    )
    assert kb_check["ok"] is False
    assert "TeachingKbUnavailableError" in kb_check["detail"]
    env.fake_kb.fail_status = False

    tasks = await client.get("/api/v1/admin/monitor/kb-tasks", headers=admin_headers)
    assert tasks.status_code == 200
    tasks_body = tasks.json()
    assert tasks_body["source_available"] is True
    assert tasks_body["total_documents"] == 2
    assert tasks_body["ready_documents"] == 1
    assert tasks_body["failed_documents"] == 1
    assert len(tasks_body["tasks"]) == 2

    env.fake_kb.fail_status = True
    tasks_unavailable = await client.get(
        "/api/v1/admin/monitor/kb-tasks", headers=admin_headers
    )
    assert tasks_unavailable.status_code == 200
    assert tasks_unavailable.json()["source_available"] is False
    assert tasks_unavailable.json()["tasks"] == []
    env.fake_kb.fail_status = False

    usage = await client.get(
        "/api/v1/admin/monitor/token-usage",
        headers=admin_headers,
        params={"days": 7},
    )
    assert usage.status_code == 200, usage.text
    usage_body = usage.json()
    assert usage_body["available"] is True
    assert usage_body["reason"] is None
    rows = usage_body["data"]
    assert len(rows) == 2
    assert sum(row["tokens"] for row in rows) == 220
    assert sum(row["calls"] for row in rows) == 3
    assert [row["date"] for row in rows] == sorted(row["date"] for row in rows)
    today = datetime.now(timezone.utc).date().isoformat()
    today_row = next(row for row in rows if row["date"] == today)
    assert today_row == {"date": today, "tokens": 150, "calls": 2}

    zero_days = await client.get(
        "/api/v1/admin/monitor/token-usage", headers=admin_headers, params={"days": 0}
    )
    too_many_days = await client.get(
        "/api/v1/admin/monitor/token-usage", headers=admin_headers, params={"days": 91}
    )
    assert zero_days.status_code == 422
    assert too_many_days.status_code == 422


# ---------------------------------------------------------------- 学情分析（后台页面）
async def test_admin_can_read_student_analytics(env, admin_headers, student_headers):
    client = env.client
    base = f"/api/v1/analytics/students/{STUDENT_ID}"

    profile = await client.get(f"{base}/profile", headers=admin_headers)
    assert profile.status_code == 200, profile.text
    profile_body = profile.json()
    assert profile_body["student_id"] == STUDENT_ID
    assert profile_body["accuracy"] == 0.5
    assert profile_body["subjective_avg"] == 1.0
    assert profile_body["last_active_at"] == "2026-12-01T13:02:00Z"
    chapter = profile_body["chapters"][0]
    assert chapter["chapter_id"] == "ch-1"
    assert chapter["chapter_title"] is None
    assert chapter["judged_total"] == 2
    assert chapter["judged_correct"] == 1
    assert chapter["accuracy"] == 0.5

    trend = await client.get(f"{base}/trend", headers=admin_headers)
    assert trend.status_code == 200, trend.text
    trend_body = trend.json()
    assert trend_body["student_id"] == STUDENT_ID
    assert trend_body["points"]
    assert trend_body["dates"]
    assert trend_body["series"][0]["chapter_id"] == "ch-1"
    point = trend_body["points"][0]
    assert set(point) == {
        "chapter_id",
        "chapter_title",
        "stat_date",
        "accuracy",
        "sample",
    }

    weaknesses = await client.get(f"{base}/weaknesses", headers=admin_headers)
    assert weaknesses.status_code == 200, weaknesses.text
    weakness_body = weaknesses.json()
    assert weakness_body["student_id"] == STUDENT_ID
    assert weakness_body["items"]
    weak = weakness_body["items"][0]
    assert weak["chapter_id"] == "ch-1"
    assert weak["accuracy"] == 0.5
    assert weak["source"] == "fallback"
    assert weak["reason"]
    assert weak["actions"]
    assert all(action["type"] in {"practice", "review"} for action in weak["actions"])
    assert "请说明注意力的作用。" in weak["wrong_questions"]

    self_profile = await client.get(f"{base}/profile", headers=student_headers)
    assert self_profile.status_code == 200
    other_profile = await client.get(
        f"/api/v1/analytics/students/{ADMIN_ID}/profile",
        headers=student_headers,
    )
    assert other_profile.status_code == 403
    anonymous = await client.get(f"{base}/profile")
    assert anonymous.status_code == 401

    none_headers = await _auth_headers(client, "lead_viewer")
    no_permission = await client.get(f"{base}/profile", headers=none_headers)
    assert no_permission.status_code == 403


async def _seed_rest(app, now) -> None:
    """第二个事务：写入会话、练习、文档、审计与 token 用量。"""
    async with app.state.session_factory() as db, transaction(db):
        db.add_all(
            [
                ConversationMessage(
                    message_id="msg-sales-1",
                    conversation_id=CONVERSATION_SALES,
                    user_id=STUDENT_ID,
                    source="sales",
                    role="user",
                    message="想了解一下 AI 全栈课程",
                    sequence_no=1,
                    create_time=BASE_TIME + timedelta(hours=3),
                ),
                ConversationMessage(
                    message_id="msg-sales-2",
                    conversation_id=CONVERSATION_SALES,
                    user_id=STUDENT_ID,
                    source="sales",
                    role="assistant",
                    message="课程包含 Python、数据结构和项目实战。",
                    course_id="ai-fullstack",
                    source_refs=[{"title": "课程大纲"}],
                    sequence_no=2,
                    create_time=BASE_TIME + timedelta(hours=3, minutes=5),
                ),
                ConversationMessage(
                    message_id="msg-teaching-1",
                    conversation_id=CONVERSATION_TEACHING,
                    visitor_id="33333333-3333-3333-3333-333333333333",
                    source="teaching",
                    role="user",
                    message="注意力机制是什么？",
                    sequence_no=1,
                    create_time=BASE_TIME + timedelta(hours=4),
                ),
                ConversationMessage(
                    message_id="msg-teaching-2",
                    conversation_id=CONVERSATION_TEACHING,
                    visitor_id="33333333-3333-3333-3333-333333333333",
                    source="teaching",
                    role="assistant",
                    message="它让模型对相关位置分配更高权重。",
                    sequence_no=2,
                    create_time=BASE_TIME + timedelta(hours=4, minutes=10),
                ),
            ]
        )

        db.add_all(
            [
                PracticeSession(
                    practice_id=PRACTICE_SUBMITTED,
                    student_id=STUDENT_ID,
                    course_id="ai-fullstack",
                    course_title="AI 全栈",
                    video_ids=["v1"],
                    session_type="practice",
                    status="submitted",
                    started_at=BASE_TIME + timedelta(hours=5),
                    submitted_at=BASE_TIME + timedelta(hours=5, minutes=30),
                    total_score=2.0,
                    full_score=4.0,
                ),
                PracticeSession(
                    practice_id=PRACTICE_IN_PROGRESS,
                    student_id=STUDENT_ID,
                    course_id="data",
                    course_title="数据分析",
                    video_ids=["v2"],
                    session_type="chapter_exam",
                    status="in_progress",
                    started_at=BASE_TIME + timedelta(hours=6),
                    full_score=10.0,
                ),
            ]
        )
        await db.flush()
        db.add_all(
            [
                PracticeQuestion(
                    question_id="question-1",
                    practice_id=PRACTICE_SUBMITTED,
                    video_id="v1",
                    chapter_id="ch-1",
                    question_type="indefinite",
                    content={
                        "stem": "以下哪些是 Python 关键字？",
                        "options": ["def", "list", "class", "dict"],
                    },
                    reference_answer={"correct_options": [0, 2]},
                    explanation="def 和 class 是关键字。",
                    status="active",
                    full_score=2.0,
                    sort_order=1,
                    created_at=BASE_TIME + timedelta(hours=5),
                ),
                PracticeQuestion(
                    question_id="question-2",
                    practice_id=PRACTICE_SUBMITTED,
                    video_id="v1",
                    chapter_id="ch-1",
                    question_type="essay",
                    content={"stem": "请说明注意力的作用。"},
                    reference_answer={
                        "reference": "让模型关注相关位置。",
                        "key_points": ["并行计算", "建立关联"],
                    },
                    explanation="从注意力机制定义回答。",
                    status="deprecated",
                    full_score=2.0,
                    sort_order=2,
                    created_at=BASE_TIME + timedelta(hours=5, seconds=1),
                ),
            ]
        )
        await db.flush()
        db.add_all(
            [
                PracticeAnswer(
                    answer_id="answer-1",
                    practice_id=PRACTICE_SUBMITTED,
                    question_id="question-1",
                    student_id=STUDENT_ID,
                    answer_content={"selected": [0, 2]},
                    is_correct=True,
                    score=2.0,
                    feedback="回答正确",
                    grading_status="graded",
                    answered_at=BASE_TIME + timedelta(hours=5, minutes=1),
                ),
                PracticeAnswer(
                    answer_id="answer-2",
                    practice_id=PRACTICE_SUBMITTED,
                    question_id="question-2",
                    student_id=STUDENT_ID,
                    answer_content={"text": "注意力用于加权。"},
                    is_correct=False,
                    score=1.0,
                    feedback="要点不完整",
                    grading_status="graded",
                    answered_at=BASE_TIME + timedelta(hours=5, minutes=2),
                ),
            ]
        )

        db.add_all(
            [
                KnowledgeDocument(
                    document_id=DOCUMENT_READY,
                    course_id="ai-fullstack",
                    title="AI 全栈第一章",
                    file_path="ai-fullstack/ch1.md",
                    file_type="md",
                    version=2,
                    status="ready",
                    indexed_at=BASE_TIME + timedelta(hours=7),
                    file_hash="a" * 64,
                    chunk_count=5,
                    created_at=BASE_TIME,
                    updated_at=BASE_TIME + timedelta(hours=7),
                ),
                KnowledgeDocument(
                    document_id=DOCUMENT_FAILED,
                    course_id="data",
                    title="数据分析第二章",
                    file_path="data/ch2.md",
                    file_type="md",
                    version=1,
                    status="failed",
                    error_message="向量化超时",
                    file_hash="b" * 64,
                    chunk_count=0,
                    created_at=BASE_TIME,
                    updated_at=BASE_TIME + timedelta(hours=8),
                ),
            ]
        )

        db.add(
            OperationLog(
                audit_id=AUDIT_ID,
                operator_id=ADMIN_ID,
                action="seed.audit",
                target_type="seed_target",
                target_id="target-1",
                before={"value": 1},
                after={"value": 2},
                created_at=BASE_TIME + timedelta(hours=9),
            )
        )

        today = now.date()  # token 用量按 UTC 自然日聚合，种子必须落在“今天/昨天”
        db.add_all(
            [
                LlmTokenUsage(
                    usage_id="usage-1",
                    model="test-model",
                    source="qa",
                    kind="chat",
                    prompt_tokens=60,
                    completion_tokens=40,
                    total_tokens=100,
                    created_at=now,
                ),
                LlmTokenUsage(
                    usage_id="usage-2",
                    model="test-model",
                    source="qa",
                    kind="chat",
                    prompt_tokens=30,
                    completion_tokens=20,
                    total_tokens=50,
                    created_at=now,
                ),
                LlmTokenUsage(
                    usage_id="usage-3",
                    model="test-model",
                    source="qa",
                    kind="chat",
                    prompt_tokens=40,
                    completion_tokens=30,
                    total_tokens=70,
                    created_at=datetime(
                        today.year,
                        today.month,
                        today.day,
                        tzinfo=timezone.utc,
                    )
                    - timedelta(days=1),
                ),
            ]
        )
