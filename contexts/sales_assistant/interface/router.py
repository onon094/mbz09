"""sales 独立路由；业务端点由对应组员添加。"""

from typing import Annotated

from fastapi import APIRouter, Depends

from contexts.sales_assistant.application.faq_kb_service import FaqKnowledgeService
from contexts.sales_assistant.application.service import SalesService
from contexts.sales_assistant.domain.exceptions import FaqRebuildError
from contexts.sales_assistant.interface.dependencies import (
    get_faq_kb_service,
    get_sales_service,
)
from contexts.sales_assistant.interface.schemas import (
    ChatRequest,
    ChatResponse,
    FaqKbStatusResponse,
    FaqRebuildResponse,
)

# ZG-01：重建/状态接口要登录才能调（匿名访客只允许用售前查询接口 /chat）。
# get_current_user 来自 shared，只是「使用」它做鉴权，不改 shared。
from shared.common.exception.errors import UpstreamError
from shared.infrastructure.web.dependencies import get_current_user

router = APIRouter(prefix="/sales", tags=["sales"])


@router.post("/chat", response_model=ChatResponse)
async def chat(body: ChatRequest, service: Annotated[SalesService, Depends(get_sales_service)]):
    """销售对话入口：一句话进来，返回本轮回复（多轮都走这里）。"""
    reply = await service.chat(body.message, body.conversation_id)
    return ChatResponse(
        reply=reply.reply,
        intent=reply.intent,
        options=reply.options,
        courses=reply.courses,
        state=reply.state,
        lead_saved=reply.lead_saved,
        contact_masked=reply.contact_masked,
        form=reply.form,
        recorded=reply.recorded,
        message_id=reply.message_id,
        vip_registered=reply.vip_registered,
    )


@router.post("/faqs/rebuild", response_model=FaqRebuildResponse)
async def rebuild_faqs(
    service: Annotated[FaqKnowledgeService, Depends(get_faq_kb_service)],
    _user: Annotated[object, Depends(get_current_user)],
):
    """FR-032：按当前 faq.md 重建 sales_faq 向量库（重建后即时生效）。

    ZG-01：本接口要登录才能调（Depends(get_current_user)），匿名访客会被 401 拒绝，
    避免任何人随便触发重建（重建要调用 embedding，烧 token）。
    """
    # ZG-08：应用层抛的是领域异常 FaqRebuildError；这里翻译成公共 502（UPSTREAM_ERROR）。
    try:
        result = await service.rebuild()
    except FaqRebuildError as exc:
        raise UpstreamError(str(exc)) from exc
    return FaqRebuildResponse(
        collection=result.collection,
        processed=result.processed,
        skipped=result.skipped,
        failed=result.failed,
        total_chunks=result.total_chunks,
        built_at=result.built_at,
    )


@router.get("/faqs/kb-status", response_model=FaqKbStatusResponse)
async def faq_kb_status(
    service: Annotated[FaqKnowledgeService, Depends(get_faq_kb_service)],
    _user: Annotated[object, Depends(get_current_user)],
):
    """FR-032：查看 sales_faq 集合状态（chunk 数、最近构建时间）。

    ZG-01：本接口同样要登录才能调，匿名访客会被 401 拒绝。
    """
    status = await service.status()
    return FaqKbStatusResponse(
        collection=status.collection,
        chunk_count=status.chunk_count,
        last_built_at=status.last_built_at,
        status=status.status,
    )
