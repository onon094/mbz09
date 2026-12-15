"""teaching 独立路由；业务端点由组员 3 维护，组长已在 api/routes/business.py 挂载。"""

import json
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse

from contexts.teaching_assistant.application.ask_service import AskService
from contexts.teaching_assistant.application.conversation_service import ConversationService
from contexts.teaching_assistant.application.document_service import DocumentService
from contexts.teaching_assistant.application.kb_service import KnowledgeBaseService, RebuildTarget
from contexts.teaching_assistant.interface.dependencies import (
    enforce_ask_rate_limit,
    extract_auth_context,
    get_ask_service,
    get_conversation_service,
    get_document_service,
    get_kb_service,
    require_kb_admin,
)
from contexts.teaching_assistant.interface.schemas import (
    AskRequest,
    AskResponse,
    ConversationListResponse,
    ConversationMessagesResponse,
    DeleteConversationResponse,
    DocumentContentResponse,
    FeedbackRequest,
    FeedbackResponse,
    KbRebuildRequest,
    KbRebuildResponse,
    KbStatusResponse,
    SourceRefSchema,
)
from shared.common.exception.errors import AppError, ValidationError
from shared.infrastructure.web.dependencies import get_current_user

router = APIRouter(prefix="/teaching", tags=["teaching"])


def _format_sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.post("/ask", response_model=AskResponse, operation_id="teaching_ask")
async def ask_question(
    payload: AskRequest,
    request: Request,
    principal: Annotated[object, Depends(get_current_user)],
    service: Annotated[AskService, Depends(get_ask_service)],
    _: Annotated[None, Depends(enforce_ask_rate_limit)],
) -> AskResponse:
    result = await service.ask(
        user_id=principal.user_id,
        course_id=payload.course_id,
        question=payload.question,
        conversation_id=payload.conversation_id,
        auth_context=extract_auth_context(request),
    )
    return AskResponse(
        conversation_id=result.conversation_id,
        message_id=result.message_id,
        answer=result.answer,
        answer_type=result.answer_type,
        from_cache=result.from_cache,
        source_refs=[SourceRefSchema(**ref.to_dict()) for ref in result.source_refs],
        created_at=result.created_at,
        kb_course_id=result.kb_course_id,
        kb_scope=result.kb_scope,
    )


@router.post("/ask/stream", operation_id="teaching_ask_stream")
async def ask_question_stream(
    payload: AskRequest,
    request: Request,
    principal: Annotated[object, Depends(get_current_user)],
    service: Annotated[AskService, Depends(get_ask_service)],
    _: Annotated[None, Depends(enforce_ask_rate_limit)],
) -> StreamingResponse:
    if not payload.question.strip():
        raise ValidationError("问题不能为空")
    auth_ctx = extract_auth_context(request)
    # 预先完成权限校验，拒绝时直接返回标准 403 JSON，不开启 SSE 流
    # 未选课（course_id 为空）时 ensure_course_access 直接放行：全库检索只依赖登录态
    await service.ensure_course_access(principal.user_id, payload.course_id, auth_ctx)

    async def event_stream():
        try:
            async for item in service.ask_stream(
                user_id=principal.user_id,
                course_id=payload.course_id,
                question=payload.question,
                conversation_id=payload.conversation_id,
                auth_context=auth_ctx,
            ):
                yield _format_sse(item["event"], item["data"])
        except AppError as exc:
            yield _format_sse("error", {"code": exc.code, "message": exc.message})
        except Exception:
            yield _format_sse("error", {"code": "INTERNAL_ERROR", "message": "答疑流式输出中断"})

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.get(
    "/conversations",
    response_model=ConversationListResponse,
    operation_id="teaching_list_conversations",
)
async def list_conversations(
    principal: Annotated[object, Depends(get_current_user)],
    service: Annotated[ConversationService, Depends(get_conversation_service)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> ConversationListResponse:
    items = await service.list_conversations(
        user_id=principal.user_id,
        page=page,
        page_size=page_size,
    )
    return ConversationListResponse(items=items, page=page, page_size=page_size)


@router.get(
    "/conversations/{conversation_id}/messages",
    response_model=ConversationMessagesResponse,
    operation_id="teaching_list_messages",
)
async def list_conversation_messages(
    conversation_id: str,
    principal: Annotated[object, Depends(get_current_user)],
    service: Annotated[ConversationService, Depends(get_conversation_service)],
    limit: int = Query(50, ge=1, le=100),
    after_sequence: int = Query(0, ge=0),
) -> ConversationMessagesResponse:
    items = await service.list_messages(
        user_id=principal.user_id,
        conversation_id=conversation_id,
        limit=limit,
        after_sequence=after_sequence,
    )
    return ConversationMessagesResponse(
        conversation_id=conversation_id,
        items=items,
        limit=limit,
        after_sequence=after_sequence,
    )


@router.delete(
    "/conversations/{conversation_id}",
    response_model=DeleteConversationResponse,
    operation_id="teaching_delete_conversation",
)
async def delete_conversation(
    conversation_id: str,
    principal: Annotated[object, Depends(get_current_user)],
    service: Annotated[ConversationService, Depends(get_conversation_service)],
) -> DeleteConversationResponse:
    await service.delete_conversation(
        user_id=principal.user_id,
        conversation_id=conversation_id,
    )
    return DeleteConversationResponse(deleted=True, conversation_id=conversation_id)


@router.get(
    "/documents/{document_id}/content",
    response_model=DocumentContentResponse,
    operation_id="teaching_get_document_content",
)
async def get_document_content(
    document_id: str,
    request: Request,
    principal: Annotated[object, Depends(get_current_user)],
    service: Annotated[DocumentService, Depends(get_document_service)],
) -> DocumentContentResponse:
    data = await service.get_document_content(
        user_id=principal.user_id,
        document_id=document_id,
        auth_context=extract_auth_context(request),
    )
    return DocumentContentResponse(**data)


@router.post(
    "/feedback",
    response_model=FeedbackResponse,
    operation_id="teaching_submit_feedback",
)
async def submit_feedback(
    payload: FeedbackRequest,
    principal: Annotated[object, Depends(get_current_user)],
    service: Annotated[ConversationService, Depends(get_conversation_service)],
) -> FeedbackResponse:
    await service.submit_feedback(
        user_id=principal.user_id,
        conversation_id=payload.conversation_id,
        message_id=payload.message_id,
        rating=payload.rating,
        reason=payload.reason,
    )
    return FeedbackResponse(accepted=True, message_id=payload.message_id)


@router.get(
    "/kb/status",
    response_model=KbStatusResponse,
    operation_id="teaching_kb_status",
)
async def get_kb_status(
    principal: Annotated[object, Depends(require_kb_admin)],
    service: Annotated[KnowledgeBaseService, Depends(get_kb_service)],
    course_id: str | None = Query(default=None),
) -> KbStatusResponse:
    _ = principal
    data = await service.get_status(course_id=course_id)
    return KbStatusResponse(**data)


@router.post(
    "/kb/rebuild",
    response_model=KbRebuildResponse,
    operation_id="teaching_kb_rebuild",
)
async def rebuild_kb(
    principal: Annotated[object, Depends(require_kb_admin)],
    service: Annotated[KnowledgeBaseService, Depends(get_kb_service)],
    payload: KbRebuildRequest | None = None,
) -> KbRebuildResponse:
    _ = principal
    req = payload or KbRebuildRequest()
    targets = (
        [
            RebuildTarget(
                course_id=item.course_id,
                title=item.title,
                file_path=item.file_path,
                file_type=item.file_type,
            )
            for item in req.targets
        ]
        if req.targets is not None
        else None
    )
    data = await service.rebuild(targets, course_id=req.course_id, force=req.force)
    return KbRebuildResponse(**data)
