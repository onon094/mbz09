"""老师平台登录失败时，本地应急回退不能覆盖平台的真实错误。"""

from __future__ import annotations

import httpx
import pytest

from api.main import create_app
from shared.infrastructure.config.settings import Settings
from shared.infrastructure.db import Base, transaction
from shared.infrastructure.db.models import SysUser
from shared.infrastructure.security.tokens import hash_password

KEY = "test-0123456789-ABCDEFGHIJKLMNOP"
LOCAL_PASSWORD = "local-password"


class FakePlatform:
    """可切换成功、业务失败、不可达三种响应的平台替身。"""

    def __init__(self, *, login_result=None, login_error=None, info_result=None):
        self.login_result = login_result
        self.login_error = login_error
        self.info_result = info_result

    async def post(self, url, **kwargs):
        if self.login_error is not None:
            raise self.login_error
        return self.login_result

    async def get(self, url, **kwargs):
        return self.info_result


@pytest.fixture
async def app():
    app = create_app(
        Settings(
            _env_file=None,
            database_url="sqlite:///:memory:",
            jwt_secret_key=KEY,
            platform_api_base_url="https://platform.test",
            local_login_enabled=True,
        )
    )
    async with app.router.lifespan_context(app):
        async with app.state.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with app.state.session_factory() as db, transaction(db):
            db.add(SysUser(username="admin", password_hash=hash_password(LOCAL_PASSWORD)))
        yield app


async def test_platform_rejection_keeps_platform_message_without_local_account(app):
    app.state.http = FakePlatform(
        login_result={"code": 20001, "message": "密码错误"},
    )
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/api/v1/auth/login",
            json={"mobile": "13800000000", "password": "wrong-platform-password"},
        )

    assert response.status_code == 401
    assert response.json()["message"] == "密码错误"


async def test_platform_member_info_failure_is_not_reported_as_local_password_error(app):
    app.state.http = FakePlatform(
        login_result={"code": 20000, "data": {"token": "platform-token"}},
        info_result={"code": 20000, "data": {"userInfo": None}},
    )
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/api/v1/auth/login",
            json={"mobile": "13800000000", "password": "correct-platform-password"},
        )

    assert response.status_code == 401
    assert response.json()["message"] == "平台登录成功但未取到账号信息"


async def test_platform_unreachable_is_not_reported_as_wrong_password(app):
    app.state.http = FakePlatform(login_error=RuntimeError("platform down"))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/api/v1/auth/login",
            json={"mobile": "13800000000", "password": "correct-platform-password"},
        )

    assert response.status_code == 401
    assert response.json()["message"] == "老师平台暂时不可达，请稍后重试"


async def test_local_emergency_account_can_still_login_when_platform_rejects(app):
    app.state.http = FakePlatform(login_result={"code": 20001, "message": "该用户不存在！"})
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": LOCAL_PASSWORD},
        )

    assert response.status_code == 200
    assert response.json()["user"]["username"] == "admin"
    assert response.json()["access_token"]


async def test_local_emergency_account_wrong_password_still_reports_password_error(app):
    app.state.http = FakePlatform(login_result={"code": 20001, "message": "该用户不存在！"})
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": "wrong-local-password"},
        )

    assert response.status_code == 401
    assert response.json()["message"] == "账号或密码不正确"
