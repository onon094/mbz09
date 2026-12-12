"""interface 依赖装配：把 SalesService 及它需要的端口、LLM、缓存、会话仓储组装起来（组合根）。"""

from typing import Annotated

from fastapi import Depends, Request

from contexts.sales_assistant.application.service import SalesService
from contexts.sales_assistant.infrastructure.conversation_repository import ConversationRepository
from contexts.sales_assistant.infrastructure.course_adapter import (
    CachedCourseCatalog,
    CourseApiAdapter,
    MockCourseCatalogAdapter,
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

# 课程数据源开关：
#   True  = 用本地假数据（MockCourseCatalogAdapter，读 data/mock_courses.json，开发/演示用）
#   False = 调真实外部接口（CourseApiAdapter，联调/上线用，需接口负责人先确认参数）
USE_FAKE_COURSE_API = True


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
    - 课程数据源用开关 USE_FAKE_COURSE_API 切换：假数据（开发/演示）或真实接口（联调/上线）。
    - FAQ 用本地检索、VIP 用假上报（真实接口待确认）。
    - 会话仓储复用公共 ConversationStore，身份来自 get_current_identity（登录用户验签 / sales 匿名访客用 X-Visitor-Id）。
    - 会话状态用模块隔离的缓存（cache_dependency("sales")）。
    """
    # 按开关选课程数据源：假数据（开发/演示）还是真实接口（联调/上线）
    if USE_FAKE_COURSE_API:
        course_catalog = MockCourseCatalogAdapter()  # 假数据：本地 JSON，不联网
    else:
        course_catalog = CachedCourseCatalog(CourseApiAdapter(course_http), cache)  # 真实接口：分类树缓存

    return SalesService(
        llm=llm.ainvoke,  # LLMClient 的异步调用方法，签名和 ainvoke_llm 一致
        course_catalog=course_catalog,
        faq_retriever=LocalFaqRetriever(),
        vip_report=FakeVipReporter(),
        lead_repository=CrmLeadRepository(session_factory),
        conversation_repository=ConversationRepository(conversations, identity),
        state_store=cache,
    )
