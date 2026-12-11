"""Liveness never calls dependencies. Readiness never calls an LLM."""

import asyncio

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from shared.infrastructure.db.session import check_database, create_engine
from shared.infrastructure.redis.client import check_redis, create_redis

router = APIRouter(tags=["health"])


@router.get("/health", summary="存活探针")
async def health(request: Request) -> dict:
    s = request.app.state.settings
    return {"status": "ok", "app": s.app_name, "version": s.app_version, "env": s.app_env}


@router.get("/health/ready", summary="就绪探针")
async def ready(request: Request):
    state = request.app.state
    s = state.settings
    engine = state.engine
    owned = engine is None
    redis = None
    try:
        if owned:
            engine = create_engine(s)
            redis = create_redis(s)
        else:
            redis = state.redis
        try:
            db_ok, redis_ok = await asyncio.wait_for(
                asyncio.gather(check_database(engine), check_redis(redis)),
                timeout=max(s.db_pool_timeout, s.redis_socket_timeout) + 1,
            )
        except (asyncio.TimeoutError, OSError):
            db_ok, redis_ok = False, False
        checks = {
            "db": "ok" if db_ok else "unavailable",
            "redis": ("ok" if redis_ok else "unavailable") if s.redis_enabled else "disabled",
        }
        ready = db_ok and redis_ok
        return JSONResponse(
            status_code=200 if ready else 503,
            content={"status": "ready" if ready else "not_ready", "checks": checks},
        )
    finally:
        if owned:
            if redis is not None:
                await redis.aclose()
            if engine is not None:
                await engine.dispose()
