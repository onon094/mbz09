"""sales 独立路由；业务端点由对应组员添加。"""

from typing import Annotated

from fastapi import APIRouter, Depends

from contexts.sales_assistant.application.service import SalesService
from contexts.sales_assistant.interface.dependencies import get_sales_service
from contexts.sales_assistant.interface.schemas import ChatRequest, ChatResponse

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
