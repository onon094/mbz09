"""interface 依赖装配：把 SalesService 及它需要的端口、LLM、缓存、会话仓储组装起来（组合根）。"""

from typing import Annotated

from fastapi import Depends, Request

from contexts.sales_assistant.application.service import SalesService
from contexts.sales_assistant.infrastructure.conversation_repository import ConversationRepository
from contexts.sales_assistant.infrastructure.course_adapter import (
    CachedCourseCatalog,
    CourseApiAdapter,
)
from contexts.sales_assistant.infrastructure.faq_retriever import LocalFaqRetriever
from contexts.sales_assistant.infrastructure.lead_repository import CrmLeadRepository
from contexts.sales_assistant.infrastructure.vip_reporter import FakeVipReporter
from shared.infrastructure.web.dependencies import (
    cache_dependency,
    get_conversation_store,
    get_course_http_client,
    get_current_identity,
    get_llm,
)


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
) -> SalesService:
    """组装一个 SalesService（组合根）。

    说明：
    - 课程适配器用 CourseApiAdapter（真实接口待确认，先回落内置兜底树）。
    - FAQ 用本地检索、VIP 用假上报（真实接口待确认）。
    - 会话仓储复用公共 ConversationStore，身份来自已验签的 get_current_identity。
    - 会话状态用模块隔离的缓存（cache_dependency("sales")）。
    """
    return SalesService(
        llm=llm.ainvoke,  # LLMClient 的异步调用方法，签名和 ainvoke_llm 一致
        course_catalog=CachedCourseCatalog(CourseApiAdapter(course_http), cache),  # 分类树缓存
        faq_retriever=LocalFaqRetriever(),
        vip_report=FakeVipReporter(),
        lead_repository=CrmLeadRepository(session_factory),
        conversation_repository=ConversationRepository(conversations, identity),
        state_store=cache,
    )
