"""全局测试夹具。"""

import os

import pytest
from httpx import ASGITransport, AsyncClient

# 测试环境默认值（优先使用 CI/本地已有环境变量）
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("LLM_API_KEY", "dummy")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
async def client() -> AsyncClient:
    """不启动真实服务的 HTTP 客户端，直接走 ASGI。"""
    from api.main import create_app
    from shared.infrastructure.config.settings import Settings

    # 公共 API 冒烟不访问开发者/CI 传入的真实数据库或 Redis。
    app = create_app(
        Settings(
            _env_file=None,
            app_env="test",
            database_url="sqlite+aiosqlite:///:memory:",
            redis_enabled=False,
            cache_backend="memory",
            memory_backend="memory",
        )
    )
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac,
    ):
        yield ac
