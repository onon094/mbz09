"""interface 依赖装配：把 SalesService 及它需要的端口、LLM、缓存、会话仓储组装起来（组合根）。"""

import logging
from functools import partial
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import select

from contexts.sales_assistant.application.faq_kb_service import FaqKnowledgeService
from contexts.sales_assistant.application.service import SalesService
from contexts.sales_assistant.infrastructure.conversation_repository import ConversationRepository
from contexts.sales_assistant.infrastructure.course_adapter import (
    CachedCourseCatalog,
    CourseApiAdapter,
    MockCourseCatalogAdapter,
)
from contexts.sales_assistant.infrastructure.embedding_adapter import (
    OpenAICompatibleEmbeddingAdapter,
)
from contexts.sales_assistant.infrastructure.faq_retriever import FaqFileSource, LocalFaqRetriever
from contexts.sales_assistant.infrastructure.faq_vector_store import MilvusFaqStore
from contexts.sales_assistant.infrastructure.lead_repository import CrmLeadRepository
from contexts.sales_assistant.infrastructure.vector_faq_retriever import (
    AsyncLocalFaqRetriever,
    VectorFaqRetriever,
)
from contexts.sales_assistant.infrastructure.vip_reporter import FakeVipReporter
from shared.common.exception.errors import ForbiddenError
from shared.infrastructure.db.models import SysRolePermission, SysUserRole
from shared.infrastructure.web.dependencies import (
    cache_dependency,
    get_conversation_store,
    get_course_http_client,
    get_current_identity,
    get_current_user,
    get_llm,
    get_settings_dependency,
    get_vectorstore,
)

# 课程数据源开关：
#   True  = 用本地假数据（MockCourseCatalogAdapter，读 data/mock_courses.json，开发/演示用）
#   False = 调真实外部接口（CourseApiAdapter，联调/上线用，需接口负责人先确认参数）
USE_FAKE_COURSE_API = False

# FAQ 检索开关：
#   True  = 向量检索（VectorFaqRetriever：embedding + Milvus sales_faq；缺配置/失败时自动降级）
#   False = 本地字符串检索（LocalFaqRetriever，纯确定性代码，不联网）
USE_VECTOR_FAQ = True


def get_session_factory(request: Request):
    """从当前应用状态取 session_factory（给线索仓储自己开事务用）。"""
    return request.app.state.session_factory


# A-4：FAQ 运维接口的权限码，直接复用后台 admin_console 的 FAQ 权限约定
# （见 contexts/admin_console/application/authorize.py：admin:faq:read / admin:faq:write）。
# 这样“能在后台发布 FAQ 的管理员”一定拥有 admin:faq:write，不会被误挡；
# 学员角色没有这两个权限，会被 403 拒绝。
_PERM_FAQ_READ = "admin:faq:read"
_PERM_FAQ_WRITE = "admin:faq:write"


async def _user_has_permission(session_factory, user_id: str | None, permission: str) -> bool:
    """只读查询 RBAC：这个用户是否拥有某个权限码。"""
    if not user_id:
        return False
    async with session_factory() as session:
        found = await session.scalar(
            select(SysRolePermission.permission_code)
            .join(SysUserRole, SysUserRole.role_id == SysRolePermission.role_id)
            .where(
                SysUserRole.user_id == user_id,
                SysRolePermission.permission_code == permission,
            )
            .limit(1)
        )
    return found is not None


async def _ensure_faq_permission(request: Request, principal, permissions: tuple[str, ...]):
    """A-4：校验当前用户是否有 FAQ 运维权限；没有就 403（默认拒绝）。"""
    user_id = getattr(principal, "user_id", None)
    session_factory = request.app.state.session_factory
    try:
        for permission in permissions:
            if await _user_has_permission(session_factory, user_id, permission):
                return principal
    except Exception:  # noqa: BLE001 - 查权限失败时按“无权限”处理（默认拒绝）
        logging.getLogger(__name__).warning("faq_admin_permission_check_failed")
        raise ForbiddenError("仅管理员可执行 FAQ 运维操作") from None
    raise ForbiddenError("仅管理员可执行 FAQ 运维操作")


async def require_faq_write(
    request: Request,
    principal: Annotated[object, Depends(get_current_user)],
) -> object:
    """A-4：FAQ 重建接口的权限校验（需要 admin:faq:write）。"""
    return await _ensure_faq_permission(request, principal, (_PERM_FAQ_WRITE,))


async def require_faq_read(
    request: Request,
    principal: Annotated[object, Depends(get_current_user)],
) -> object:
    """A-4：FAQ 状态接口的权限校验（需要 admin:faq:read 或 admin:faq:write）。"""
    return await _ensure_faq_permission(
        request, principal, (_PERM_FAQ_READ, _PERM_FAQ_WRITE)
    )


def get_sales_runtime(
    request: Request,
    course_http: Annotated[object, Depends(get_course_http_client)],
    cache: Annotated[object, Depends(cache_dependency("sales"))],
    settings: Annotated[object, Depends(get_settings_dependency)],
    vectorstore: Annotated[object, Depends(get_vectorstore)],
):
    """B-4：缓存“不随请求变化”的对象，整个进程共用一份（放在 app.state 上）。

    为什么要缓存：
    - CachedCourseCatalog 里有一把防击穿的锁，每个请求新建一把锁就没意义了；
    - LocalFaqRetriever 构造时会同步读 faq.md（发生在事件循环上）；
    - MilvusFaqStore 的“集合已就绪”标记共用一份，避免每次对话都去探测 Milvus。

    做法参照 get_faq_kb_service：第一次请求时创建，之后一直复用。
    """
    state = request.app.state
    runtime = getattr(state, "sales_runtime", None)
    if runtime is None:
        # 按开关选课程数据源：假数据（开发/演示）还是真实接口（联调/上线）
        if USE_FAKE_COURSE_API:
            course_catalog = MockCourseCatalogAdapter()
        else:
            # N-01：把 Settings.course_api_base_url 注入真实接口适配器（没配时适配器会退回默认地址）
            course_catalog = CachedCourseCatalog(
                CourseApiAdapter(course_http, base_url=settings.course_api_base_url), cache
            )
        runtime = {
            "course_catalog": course_catalog,
            # FAQ 检索器（含 embedding 适配器、Milvus 仓储、本地关键词兜底）
            "faq_retriever": _build_faq_retriever(settings, vectorstore),
        }
        state.sales_runtime = runtime
    return runtime


def get_sales_service(
    runtime: Annotated[dict, Depends(get_sales_runtime)],
    llm: Annotated[object, Depends(get_llm)],
    conversations: Annotated[object, Depends(get_conversation_store)],
    identity: Annotated[object, Depends(get_current_identity)],
    cache: Annotated[object, Depends(cache_dependency("sales"))],
    session_factory: Annotated[object, Depends(get_session_factory)],
) -> SalesService:
    """组装一个 SalesService（组合根）。

    说明：
    - 课程目录、FAQ 检索器来自 app.state 上的 runtime（B-4：整个进程共用一份）。
    - 会话状态用模块隔离的缓存（cache_dependency("sales")）。
    - 会话仓储/线索仓储按请求创建（都依赖当前请求的身份 identity）。
    - VIP 用假上报（真实接口待确认）。
    """
    return SalesService(
        # 固定来源标记，后台 token 用量里就能把销售对话与其他模块分开统计。
        llm=partial(llm.ainvoke, source="sales"),
        course_catalog=runtime["course_catalog"],
        faq_retriever=runtime["faq_retriever"],
        vip_report=FakeVipReporter(),
        # B-6：把身份传给线索仓储，登录用户留资时会写入 crm_lead.user_id
        lead_repository=CrmLeadRepository(session_factory, identity),
        conversation_repository=ConversationRepository(conversations, identity),
        state_store=cache,
    )


def _build_embedding_adapter(settings):
    """按配置构建 Embedding 适配器；配置不全时返回 None（上层会自动降级本地检索）。"""
    api_key = settings.embedding_api_key.get_secret_value() if settings.embedding_api_key else ""
    if not api_key or not settings.embedding_model or not settings.embedding_base_url:
        return None
    return OpenAICompatibleEmbeddingAdapter(
        api_key=api_key,
        base_url=settings.embedding_base_url,
        model=settings.embedding_model,
        dimensions=settings.embedding_dim,
        timeout=settings.embedding_timeout,
    )


def _build_faq_retriever(settings, vectorstore):
    """按开关 + 配置可用性构建 FAQ 检索器（组合根内部工具）。

    - USE_VECTOR_FAQ 关闭 -> 本地字符串检索（异步包装）。
    - 打开但缺 embedding 配置（api_key / model / base_url 任一为空）-> 同样回退本地，
      并记一条 info，避免运行时才报错。
    - 打开且配置齐全 -> VectorFaqRetriever（embedding + Milvus sales_faq，失败自动回退本地）。
    """
    if not USE_VECTOR_FAQ:
        return AsyncLocalFaqRetriever(LocalFaqRetriever())

    embedder = _build_embedding_adapter(settings)
    if embedder is None:
        logging.getLogger(__name__).info(
            "vector_faq_disabled_no_embedding_config", extra={"reason": "embedding 配置不全"}
        )
        return AsyncLocalFaqRetriever(LocalFaqRetriever())

    store = MilvusFaqStore(vectorstore, embedding_dim=settings.embedding_dim)
    return VectorFaqRetriever(embedder, store)


def get_faq_kb_service(
    request: Request,
    settings: Annotated[object, Depends(get_settings_dependency)],
    vectorstore: Annotated[object, Depends(get_vectorstore)],
) -> FaqKnowledgeService:
    """FR-032：FAQ 向量库服务（重建 sales_faq + 查看集合状态）。

    没有配 Embedding 时 embedder 为 None：
    - status() 仍可查集合状态；
    - rebuild() 会明确报错（提示先配置 EMBEDDING_*），不会假装成功。

    ⚠️ 为什么把 service 缓存在 app.state 上（和 shared 的 cache_dependency 一个做法）：
    service 里有 asyncio.Lock()，用来防止两个人同时点“重建”把同一集合写乱。
    FastAPI 的 Depends 默认是“每个请求新建一次”依赖结果；如果每个请求都 new 一个
    FaqKnowledgeService，那每个请求都会拿到自己的锁，锁就形同虚设。
    放到 app.state 上之后，整个进程共用同一个 service（同一个锁），并发重建才会排队。
    """
    state = request.app.state
    service = getattr(state, "sales_faq_kb_service", None)
    if service is None:
        store = MilvusFaqStore(vectorstore, embedding_dim=settings.embedding_dim)
        # ZG-08：把「读 faq.md」作为端口实现注入，应用层不再直接 import 基础设施解析函数。
        service = FaqKnowledgeService(
            _build_embedding_adapter(settings),
            store,
            source=FaqFileSource(),
        )
        state.sales_faq_kb_service = service
    return service
