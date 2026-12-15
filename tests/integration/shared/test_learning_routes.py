"""课程代理路由的鉴权边界（2026-12-14 修正后的回归测试）。

背景：`/learning` 与落地页都是**游客可见**页面，前端导航里游客也有「课程」入口。
若 catalog 要求本站登录，游客一点课程就 401，页面还会把 401 误描述成「平台不可达」。

因此锁定三条契约：

1. `/learning/catalog` 匿名可访问（平台 getFrontCourseList 本身就是公开接口）；
2. `/learning/courses`（我的已授权课程）必须登录；
3. 平台 token 缺失/过期抛 `PLATFORM_SESSION_EXPIRED`，而不是 `UNAUTHORIZED` ——
   否则前端会清掉本站会话，把下游失败升级成整站登出。
"""

import sys

import httpx

from api.main import create_app
from shared.infrastructure.config.settings import Settings
from shared.infrastructure.db import Base, transaction
from shared.infrastructure.db.models import SysUser
from shared.infrastructure.security.tokens import TokenService

KEY = "testing-0123456789-ABCDEFGHIJKLMN"

CATALOG_ITEM = {
    "id": "1947866074820304898",
    "title": "公开课程",
    "cover": "https://cdn.test/cover.jpg",
    "description": "<p>简介</p>",
    "duration": 3600,
    "lessonNum": 8,
    "subjectId": 1,
    "price": 0,
}


class _FakePlatform:
    """只回包、不发网络请求，避免测试依赖真实老师平台。"""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []

    async def post(self, url: str, **kwargs) -> dict:
        self.calls.append((url, kwargs))
        return {
            "code": 20000,
            "data": {
                "items": [CATALOG_ITEM],
                "total": 1,
                "current": 1,
                "size": 12,
                "pages": 1,
                "hasNext": False,
            },
        }


def _settings() -> Settings:
    return Settings(
        _env_file=None,
        database_url="sqlite+aiosqlite:///:memory:",
        jwt_secret_key=KEY,
        platform_api_base_url="https://platform.test",
    )


async def test_catalog_is_public_but_authorized_courses_require_login():
    settings = _settings()
    app = create_app(settings)

    async with app.router.lifespan_context(app):
        async with app.state.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        platform = _FakePlatform()
        app.state.http = platform

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app), base_url="http://test"
        ) as client:
            # 1) 游客可读公开课程目录
            catalog = await client.get("/api/v1/learning/catalog")
            assert catalog.status_code == 200
            body = catalog.json()
            assert body["source"] == "platform"
            assert body["items"][0]["title"] == "公开课程"
            # catalog 保留平台原始字段名，前端 adaptCourse 负责去 HTML；
            # 这里只锁定「原样透传、不做二次编造」
            assert body["items"][0]["description"] == "<p>简介</p>"
            assert body["items"][0]["id"] == "1947866074820304898"
            assert "getFrontCourseList" in platform.calls[0][0]

            # 2) 已授权课程属于个性化数据，未登录必须 401
            mine = await client.get("/api/v1/learning/courses")
            assert mine.status_code == 401
            assert mine.json()["code"] == "UNAUTHORIZED"


async def test_platform_token_missing_reports_platform_session_expired():
    """本站 JWT 有效、但服务端没有平台 token 时，错误码必须是 PLATFORM_SESSION_EXPIRED。"""
    settings = _settings()
    app = create_app(settings)

    async with app.router.lifespan_context(app):
        async with app.state.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with app.state.session_factory() as session, transaction(session):
            user = SysUser(username="course-reader")
            session.add(user)
            await session.flush()
            user_id = user.user_id

        app.state.http = _FakePlatform()
        token = TokenService(settings).issue(user_id)

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app), base_url="http://test"
        ) as client:
            response = await client.get(
                "/api/v1/learning/courses", headers={"Authorization": f"Bearer {token}"}
            )

    assert response.status_code == 401
    payload = response.json()
    assert payload["code"] == "PLATFORM_SESSION_EXPIRED"
    # 文案要能直接展示给用户，说明「平台」而不是本站会话
    assert "平台" in payload["message"]


async def test_platform_login_and_courses_are_scoped_to_the_current_account():
    class Platform:
        response = None

        async def get(self, url, *, headers):
            assert url.endswith("/getMemberInfo")
            return {"code": 20000, "data": {"userInfo": {"id": headers["token"][-1]}}}

        async def post(self, url, *, json, headers=None):
            if url.endswith("/member/login"):
                return {"code": 20000, "data": {"token": "platform-" + json["mobile"]}}
            assert url.endswith("/getUsersCourseList/1/12")
            if self.response:
                return self.response
            if headers["token"] == "platform-b":
                return {"code": 20000, "data": {"items": [], "total": 0}}
            assert headers["token"] == "platform-a"
            return {"code": 20000, "data": {
                "items": [{"id": "relation", "courseId": 1947866074820304898, "title": "A"}],
                "current": 1, "size": 12, "total": 13,
            }}

    app = create_app(_settings())
    async with app.router.lifespan_context(app):
        async with app.state.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        app.state.http = platform = Platform()
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app), base_url="http://test/api/v1/"
        ) as client:
            sessions = {}
            for name in ("a", "b"):
                login = await client.post("auth/login", json={"mobile": name, "password": "test"})
                assert login.status_code == 200
                assert "platform-" not in login.text
                sessions[name] = {"Authorization": "Bearer " + login.json()["access_token"]}

            path = "learning/courses?page_size=12"
            first = await client.get(path, headers=sessions["a"])
            assert first.status_code == 200
            assert first.json()["items"][0]["id"] == "1947866074820304898"
            assert first.json()["pages"] == 2
            second = await client.get(path, headers=sessions["b"])
            assert second.json()["items"] == [] and second.json()["total"] == 0
            platform.response = {"code": 20000, "data": {"unknown": []}}
            assert (await client.get(path, headers=sessions["a"])).status_code == 502
            platform.response = {"code": 20081}
            expired = await client.get(path, headers=sessions["a"])
            assert expired.status_code == 401
            assert expired.json()["code"] == "PLATFORM_SESSION_EXPIRED"
            assert (await client.get("auth/me", headers=sessions["a"])).status_code == 200


async def test_platform_token_survives_api_restart_when_redis_cache_is_enabled(tmp_path, monkeypatch):
    """Redis 缓存必须跨 API 进程重建保留平台凭证，否则发布一次就要全员重新登录。"""
    import fakeredis
    import fakeredis.aioredis

    import api.main as main

    redis_server = fakeredis.FakeServer()

    def create_redis_client(_settings):
        # 同一个 FakeServer 模拟同一台 Redis；每个 API 进程各自持有客户端。
        return fakeredis.aioredis.FakeRedis(server=redis_server, decode_responses=True)

    monkeypatch.setattr(main, "create_redis", create_redis_client)

    class Platform:
        def __init__(self) -> None:
            self.course_tokens: list[str] = []

        async def get(self, url, *, headers):
            assert url.endswith("/getMemberInfo")
            assert headers["token"] == "platform-restart"
            return {
                "code": 20000,
                "data": {
                    "userInfo": {
                        "id": "restart-user",
                        "nickname": "重启测试用户",
                        "mobile": "13900000000",
                    }
                },
            }

        async def post(self, url, *, headers=None, json=None):
            if url.endswith("/member/login"):
                return {"code": 20000, "data": {"token": "platform-restart"}}
            assert "/getUsersCourseList/" in url
            self.course_tokens.append(headers["token"])
            return {
                "code": 20000,
                "data": {
                    "items": [{"courseId": "restart-course", "title": "重启后仍可读的课程"}],
                    "current": 1,
                    "size": 12,
                    "total": 1,
                },
            }

    database_url = f"sqlite+aiosqlite:///{(tmp_path / 'platform-token.db').as_posix()}"
    settings = Settings(
        _env_file=None,
        database_url=database_url,
        jwt_secret_key=KEY,
        platform_api_base_url="https://platform.test",
        redis_enabled=True,
        cache_backend="redis",
    )

    first_app = create_app(settings)
    async with first_app.router.lifespan_context(first_app):
        async with first_app.state.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        first_app.state.http = Platform()
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=first_app), base_url="http://test"
        ) as client:
            login = await client.post(
                "/api/v1/auth/login",
                json={"mobile": "13900000000", "password": "platform-password"},
            )
            assert login.status_code == 200
            assert "platform-restart" not in login.text
            access_token = login.json()["access_token"]

    second_app = create_app(settings)
    second_platform = Platform()
    async with second_app.router.lifespan_context(second_app):
        second_app.state.http = second_platform
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=second_app), base_url="http://test"
        ) as client:
            courses = await client.get(
                "/api/v1/learning/courses",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            assert courses.status_code == 200
            assert courses.json()["items"][0]["id"] == "restart-course"

    assert second_platform.course_tokens == ["platform-restart"]


def test_platform_direct_origin_is_only_for_windows_dev_without_explicit_proxy(monkeypatch):
    for key in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"):
        monkeypatch.delenv(key, raising=False)
    settings = _settings().model_copy(update={"app_env": "dev", "platform_use_system_proxy": False})
    monkeypatch.setattr(sys, "platform", "win32")
    assert settings.platform_direct_origin == "https://platform.test"
    assert not settings.model_copy(update={"app_env": "prod"}).platform_direct_origin
    assert not settings.model_copy(update={"platform_use_system_proxy": True}).platform_direct_origin
    monkeypatch.setenv("HTTPS_PROXY", "http://proxy.test")
    assert not settings.platform_direct_origin
