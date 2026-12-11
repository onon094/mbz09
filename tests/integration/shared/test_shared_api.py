import asyncio
from typing import Annotated, Any
from unittest.mock import AsyncMock

import httpx
from fastapi import Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import text

from api.dependencies import (
    cache_dependency,
    get_db,
    get_http_client,
    get_llm,
    get_memory,
    memory_dependency,
)
from api.main import create_app
from shared.common.exception.errors import ConflictError
from shared.infrastructure.config.settings import Settings
from shared.infrastructure.observability.context import get_request_id


def make_app():
    return create_app(
        Settings(
            _env_file=None,
            database_url="sqlite+aiosqlite:///:memory:",
            redis_enabled=False,
            cache_backend="memory",
            memory_backend="memory",
        )
    )


async def test_lifecycle_health_and_shared_dependencies():
    app = make_app()
    ids = []

    @app.get("/test")
    async def test(
        llm: Annotated[Any, Depends(get_llm)],
        memory: Annotated[Any, Depends(get_memory)],
        cache: Annotated[Any, Depends(cache_dependency("shared_test"))],
        http: Annotated[Any, Depends(get_http_client)],
        db: Annotated[Any, Depends(get_db)],
    ):
        ids.append(id(cache))
        await cache.increment("visits")
        assert await db.scalar(text("SELECT 1")) == 1
        assert http is app.state.http
        assert memory is app.state.memory
        assert llm is app.state.llm
        return {"value": await cache.get("visits")}

    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://test") as client,
    ):
        assert (await client.get("/api/v1/health")).json()["status"] == "ok"
        ready = await client.get("/api/v1/health/ready")
        assert ready.status_code == 200
        assert ready.json()["checks"] == {"db": "ok", "redis": "disabled"}
        assert (await client.get("/test")).json()["value"] == 1
        assert (await client.get("/test")).json()["value"] == 2
        assert ids[0] == ids[1]
        app.state.redis = AsyncMock()
        app.state.redis.ping.return_value = False
        # Redis is optional when disabled.
        assert (await client.get("/api/v1/health")).status_code == 200
        app.state.redis = None
    assert app.state.engine is None
    assert app.state.http.client.is_closed


async def test_api_errors_safe_and_correct_status():
    app = make_app()

    class Input(BaseModel):
        count: int

    @app.post("/validate")
    async def validate(body: Input):
        return body

    @app.get("/conflict")
    async def conflict():
        raise ConflictError(details={"field": "version"})

    @app.get("/http")
    async def http_error():
        raise HTTPException(
            status_code=401, detail="private", headers={"WWW-Authenticate": "Bearer"}
        )

    @app.get("/unexpected")
    async def unexpected():
        raise RuntimeError("private database password")

    transport = httpx.ASGITransport(app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        conflict = await client.get("/conflict")
        assert conflict.status_code == 409
        assert conflict.json()["details"] == {"field": "version"}
        for path, status in [("/missing", 404), ("/http", 401), ("/unexpected", 500)]:
            result = await client.get(path)
            assert result.status_code == status
            assert "private" not in result.text
            assert result.json()["request_id"] == result.headers["x-request-id"]
        result = await client.post("/validate", json={"count": "private-input"})
        assert result.status_code == 422
        assert "private-input" not in result.text
        assert "input" not in result.json()["details"][0]


async def test_trace_isolation_and_cleanup():
    app = make_app()

    @app.get("/trace")
    async def trace():
        before = get_request_id()
        await asyncio.sleep(0.01)
        assert before == get_request_id()
        return {"id": before}

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app), base_url="http://test"
    ) as client:
        results = await asyncio.gather(
            *(client.get("/trace", headers={"X-Request-Id": f"request-{i}"}) for i in range(10))
        )
        assert [r.json()["id"] for r in results] == [f"request-{i}" for i in range(10)]
        for invalid in ["a" * 100, "invalid trace"]:
            result = await client.get("/trace", headers={"X-Request-Id": invalid})
            assert result.json()["id"] != invalid
    assert get_request_id() is None


async def test_readiness_unavailable(monkeypatch):
    import api.routes.health as health

    app = make_app()
    monkeypatch.setattr(health, "check_database", AsyncMock(return_value=False))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app), base_url="http://test"
    ) as client:
        response = await client.get("/api/v1/health/ready")
        assert response.status_code == 503
        assert "unavailable" in response.text
        assert "sqlite" not in response.text


async def test_module_memory_instances():
    app = make_app()
    async with app.router.lifespan_context(app):
        from starlette.requests import Request

        request = Request({"type": "http", "app": app})
        a = memory_dependency("sales")
        b = memory_dependency("teaching")
        assert await a(request) is await a(request)
        assert await a(request) is not await b(request)


async def test_redis_enabled_readiness_and_cleanup(monkeypatch):
    import fakeredis
    import fakeredis.aioredis

    import api.main as main

    server = fakeredis.FakeServer()
    redis = fakeredis.aioredis.FakeRedis(server=server, decode_responses=True)
    close = AsyncMock(wraps=redis.aclose)
    monkeypatch.setattr(redis, "aclose", close)
    monkeypatch.setattr(main, "create_redis", lambda settings: redis)
    app = create_app(
        Settings(
            _env_file=None,
            database_url="sqlite+aiosqlite:///:memory:",
            redis_enabled=True,
            cache_backend="redis",
            memory_backend="redis",
        )
    )
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://test") as client,
    ):
        await app.state.cache.set("test", {"value": 1})
        assert await app.state.cache.get("test") == {"value": 1}
        assert (await client.get("/api/v1/health/ready")).status_code == 200
        server.connected = False
        assert (await client.get("/api/v1/health/ready")).status_code == 503
        assert (await client.get("/api/v1/health")).status_code == 200
    close.assert_awaited_once()


async def test_startup_failure_releases_partial_resources(monkeypatch):
    import api.main as main
    from shared.infrastructure.db.session import create_engine

    app = make_app()
    engine = create_engine(app.state.settings)
    disposed = []
    original = type(engine).dispose
    async def dispose(instance):
        disposed.append(instance)
        await original(instance)
    monkeypatch.setattr(type(engine), "dispose", dispose)
    monkeypatch.setattr(main, "create_engine", lambda settings: engine)

    def fail(*, settings):
        raise RuntimeError("initialization failure")

    monkeypatch.setattr(main, "LLMClient", fail)
    import pytest

    with pytest.raises(RuntimeError):
        async with app.router.lifespan_context(app):
            raise AssertionError("must not yield")
    assert disposed == [engine]
