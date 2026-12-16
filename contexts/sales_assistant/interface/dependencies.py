"""interface 依赖装配：把 SalesService 及它需要的端口、LLM、缓存、会话仓储组装起来（组合根）。"""

import logging
from functools import partial
from typing import Annotated

from fastapi import Depends, Request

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
from shared.infrastructure.web.dependencies import (
    cache_dependency,
    get_conversation_store,
    get_course_http_client,
    get_current_identity,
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


def get_sales_service(
    llm: Annotated[object, Depends(get_llm)],
    course_http: Annotated[object, Depends(get_course_http_client)],
    conversations: Annotated[object, Depends(get_conversation_store)],
    identity: Annotated[object, Depends(get_current_identity)],
    cache: Annotated[object, Depends(cache_dependency("sales"))],
    session_factory: Annotated[object, Depends(get_session_factory)],
    settings: Annotated[object, Depends(get_settings_dependency)],
    vectorstore: Annotated[object, Depends(get_vectorstore)],
) -> SalesService:
    """组装一个 SalesService（组合根）。

    说明：
    - 课程数据源用开关 USE_FAKE_COURSE_API 切换：假数据（开发/演示）或真实接口（联调/上线）。
    - FAQ 检索用开关 USE_VECTOR_FAQ 切换：向量检索（embedding + Milvus sales_faq）或本地字符串检索；
      向量检索在缺 embedding 配置 / 调用失败时都会自动降级回字符串检索，不拖垮对话。
    - VIP 用假上报（真实接口待确认）。
    - 会话仓储复用公共 ConversationStore，身份来自 get_current_identity（登录用户验签 / sales 匿名访客用 X-Visitor-Id）。
    - 会话状态用模块隔离的缓存（cache_dependency("sales")）。
    - 向量库连接用 shared 的 get_vectorstore（MilvusConnection），不自己 new MilvusClient。
    """
    # 按开关选课程数据源：假数据（开发/演示）还是真实接口（联调/上线）
    if USE_FAKE_COURSE_API:
        course_catalog = MockCourseCatalogAdapter()  # 假数据：本地 JSON，不联网
    else:
        # N-01：把 Settings.course_api_base_url 注入真实接口适配器（没配时适配器会退回默认地址）
        course_catalog = CachedCourseCatalog(
            CourseApiAdapter(course_http, base_url=settings.course_api_base_url), cache
        )  # 真实接口：分类树缓存

    faq_retriever = _build_faq_retriever(settings, vectorstore)

    return SalesService(
        # 固定来源标记，后台 token 用量里就能把销售对话与其他模块分开统计。
        llm=partial(llm.ainvoke, source="sales"),
        course_catalog=course_catalog,
        faq_retriever=faq_retriever,
        vip_report=FakeVipReporter(),
        lead_repository=CrmLeadRepository(session_factory),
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
