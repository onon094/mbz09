"""公共资源生命周期与五个独立 Router 的统一装配入口。"""

from contextlib import AsyncExitStack, asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import async_sessionmaker

from api.handlers import register_exception_handlers
from api.routes import auth, health, learning, practice_draft
from api.routes.business import BUSINESS_ROUTERS
from shared.infrastructure.cache.store import create_cache
from shared.infrastructure.config.settings import Settings, get_settings
from shared.infrastructure.conversation import ConversationStore
from shared.infrastructure.db.session import create_engine
from shared.infrastructure.http.client import HTTPClient
from shared.infrastructure.llm.client import LLMClient, close_llm_client
from shared.infrastructure.memory.factory import create_memory
from shared.infrastructure.observability.logging import configure_logging
from shared.infrastructure.redis.client import create_redis
from shared.infrastructure.tool_registry import ToolRegistry
from shared.infrastructure.vectorstore import MilvusConnection
from shared.infrastructure.web.middleware import RequestContextMiddleware


@asynccontextmanager
async def lifespan(app: FastAPI):
    s = app.state.settings
    configure_logging(
        s.log_level,
        s.log_format,
        secrets=(
            s.llm_api_key.get_secret_value(),
            s.jwt_secret_key.get_secret_value(),
            s.database_url,
            s.redis_url,
            s.milvus_token.get_secret_value(),
            s.embedding_api_key.get_secret_value(),
            s.rerank_api_key.get_secret_value(),
        ),
    )
    async with AsyncExitStack() as stack:
        engine = create_engine(s)
        stack.push_async_callback(engine.dispose)
        app.state.engine = engine
        app.state.session_factory = async_sessionmaker(engine, expire_on_commit=False)
        app.state.conversations = ConversationStore(app.state.session_factory)
        app.state.vectorstore = MilvusConnection(s)
        stack.push_async_callback(app.state.vectorstore.aclose)
        redis = create_redis(s)
        if redis is not None:
            stack.push_async_callback(redis.aclose)
        app.state.redis = redis
        llm = LLMClient(settings=s)
        stack.push_async_callback(llm.aclose)
        # 模块级 invoke/ainvoke 入口也可能在业务中使用，关闭时一并清理。
        stack.push_async_callback(close_llm_client)
        app.state.llm = llm
        app.state.http = HTTPClient(
            timeout=s.http_timeout, max_retries=s.http_max_retries,
            direct_origin=s.platform_direct_origin,
        )
        stack.push_async_callback(app.state.http.aclose)
        app.state.course_http = HTTPClient(
            base_url=s.course_api_base_url,
            timeout=s.course_api_timeout,
            max_retries=s.http_max_retries,
        )
        stack.push_async_callback(app.state.course_http.aclose)
        from api.assembly import assemble_business

        assemble_business(app)
        # Per-module shared instances survive requests but remain isolated within this app.
        app.state.caches = {}
        app.state.memories = {}
        app.state.cache = create_cache(s, redis)
        app.state.memory = create_memory(s, redis)
        app.state.tools = ToolRegistry()
        try:
            yield
        finally:
            app.state.caches.clear()
            app.state.memories.clear()
    app.state.engine = None


def create_app(settings: Settings | None = None, *, module: str | None = None) -> FastAPI:
    s = settings or get_settings()
    prod = s.app_env in {"prod", "production"}
    app = FastAPI(
        title=s.app_name,
        version=s.app_version,
        debug=False,
        docs_url=None if prod else f"{s.api_prefix}/docs",
        redoc_url=None if prod else f"{s.api_prefix}/redoc",
        openapi_url=None if prod else f"{s.api_prefix}/openapi.json",
        lifespan=lifespan,
    )
    app.state.settings = s
    app.state.engine = None
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=s.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-Id", "X-Visitor-Id"],
    )
    app.include_router(health.router, prefix=s.api_prefix)
    app.include_router(auth.router, prefix=s.api_prefix)
    app.include_router(learning.router, prefix=s.api_prefix)
    if s.app_env == "dev":
        # 仅开发环境暴露演示会话端点，正式环境不注册该路由。
        from api.routes import dev

        app.include_router(dev.router, prefix=s.api_prefix)
    app.state.module = module
    if module is not None and module not in BUSINESS_ROUTERS:
        raise ValueError("Unknown module")
    routers = BUSINESS_ROUTERS.values() if module is None else [BUSINESS_ROUTERS[module]]
    for router in routers:
        app.include_router(router, prefix=s.api_prefix)
    if module in (None, "practice"):
        # 模块未来自带草稿时优先保留业务实现，避免重复(method,path)。
        existing = {
            (route.path, method)
            for route in app.routes
            if hasattr(route, "methods")
            for method in route.methods
        }
        for route in practice_draft.router.routes:
            if not any((s.api_prefix + route.path, method) in existing for method in route.methods):
                app.add_api_route(
                    s.api_prefix + route.path,
                    route.endpoint,
                    methods=list(route.methods),
                    operation_id=route.operation_id,
                    tags=["practice"],
                )
    register_exception_handlers(app)
    return app


app = create_app()
