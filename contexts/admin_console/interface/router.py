"""管理后台路由（仅实现已有表 + 已有领域能力支撑的部分）。

路径（router 已由组长按 /admin 注册，全局前缀来自 Settings.api_prefix）：
    GET  /api/v1/admin/leads
    GET  /api/v1/admin/leads/{lead_id}
    POST /api/v1/admin/leads/{lead_id}/follow-ups
    GET  /api/v1/admin/conversations
    GET  /api/v1/admin/conversations/{conversation_id}

响应遵循 docs/api-contract.md：
    成功直接返回业务对象；列表为 {items, page, page_size, total}；
    错误由公共处理器输出 {code, message, details, request_id}。

未实现（缺端口或契约未冻结，见 PR 待裁决项）：
    管理端登录 / 课程管理 / 题目上下架 / 文档运维 / 配置与监控
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, File, Form, Query, UploadFile

from ..application import (
    AddFollowUp,
    AssignUserRoles,
    GetConversation,
    GetKbStatus,
    GetLead,
    GetPracticeAnswers,
    ListConversations,
    ListDocuments,
    ListLeads,
    ListPracticeSessions,
    ListQuestions,
    ListRoles,
    ListUsers,
    RebuildKnowledgeBase,
    TriggerIndexing,
    UpdateUserStatus,
    UploadDocument,
)
from ..domain.error import AdminError
from .dependencies import (
    ConversationRepoDep,
    DocumentRepoDep,
    IndexingDep,
    LeadRepoDep,
    LeadWriterDep,
    OperatorDep,
    PermissionsDep,
    PracticeRepoDep,
    QuestionRepoDep,
    StorageDep,
    TeachingKbDep,
    UowDep,
    UserRepoDep,
)
from .errors import translate
from .mappers import (
    page_payload,
    to_answer_detail,
    to_conversation_detail,
    to_conversation_item,
    to_document_item,
    to_follow_up_entry,
    to_lead_detail,
    to_lead_item,
    to_practice_session_item,
    to_question_item,
    to_role,
    to_user_item,
)
from .schemas import (
    AnswerDetailOut,
    AssignRolesRequest,
    ConversationDetailOut,
    ConversationItemOut,
    DocumentItemOut,
    FollowUpRequest,
    FollowUpResultOut,
    IndexingAcceptedOut,
    KbRebuildOut,
    KbRebuildRequest,
    KbStatusOut,
    LeadDetailOut,
    LeadItemOut,
    PageOut,
    PracticeSessionItemOut,
    QuestionItemOut,
    RoleOut,
    UpdateUserStatusRequest,
    UploadResultOut,
    UserItemOut,
)

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/leads", response_model=PageOut[LeadItemOut], summary="线索列表（电话脱敏）")
async def list_leads(
    granted: PermissionsDep,
    repo: LeadRepoDep,
    status: str | None = Query(default=None, description="new/contacted/converted/closed"),
    keyword: str | None = Query(default=None, description="姓名/电话/联系方式模糊匹配"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict:
    try:
        result = await ListLeads(repo).execute(
            granted=granted,
            status=status,
            keyword=keyword,
            page=page,
            page_size=page_size,
        )
    except AdminError as exc:
        raise translate(exc) from exc
    return page_payload(result, to_lead_item)


@router.get("/leads/{lead_id}", response_model=LeadDetailOut, summary="线索详情（含跟进历史）")
async def get_lead(lead_id: str, granted: PermissionsDep, repo: LeadRepoDep) -> dict:
    try:
        detail = await GetLead(repo).execute(granted=granted, lead_id=lead_id)
    except AdminError as exc:
        raise translate(exc) from exc
    return to_lead_detail(detail).model_dump()


@router.post(
    "/leads/{lead_id}/follow-ups",
    response_model=FollowUpResultOut,
    summary="意向跟进（追加记录，可同步状态）",
)
async def add_follow_up(
    lead_id: str,
    payload: FollowUpRequest,
    granted: PermissionsDep,
    operator_id: OperatorDep,
    repo: LeadRepoDep,
    writer: LeadWriterDep,
    uow: UowDep,
) -> dict:
    try:
        result = await AddFollowUp(repo, writer, uow).execute(
            granted=granted,
            lead_id=lead_id,
            content=payload.content,
            operator_id=operator_id,
            status=payload.status,
        )
    except AdminError as exc:
        raise translate(exc) from exc
    return FollowUpResultOut(
        lead_id=result.lead_id,
        status=result.status,
        sales_user_id=result.sales_user_id,
        last_follow_up_at=result.last_follow_up_at,
        entry=to_follow_up_entry(result.entry),
    ).model_dump()


@router.get(
    "/conversations",
    response_model=PageOut[ConversationItemOut],
    summary="会话列表（按 conversation_id 归组）",
)
async def list_conversations(
    granted: PermissionsDep,
    repo: ConversationRepoDep,
    source: str | None = Query(default=None, description="sales / teaching"),
    user_id: str | None = Query(default=None, description="按学员筛选"),
    date_from: Annotated[datetime | None, Query(description="起始时间（UTC）")] = None,
    date_to: Annotated[datetime | None, Query(description="结束时间（UTC）")] = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict:
    try:
        result = await ListConversations(repo).execute(
            granted=granted,
            source=source,
            user_id=user_id,
            date_from=date_from,
            date_to=date_to,
            page=page,
            page_size=page_size,
        )
    except AdminError as exc:
        raise translate(exc) from exc
    return page_payload(result, to_conversation_item)


@router.get(
    "/conversations/{conversation_id}",
    response_model=ConversationDetailOut,
    summary="会话详情（全部消息，按序号升序）",
)
async def get_conversation(
    conversation_id: str, granted: PermissionsDep, repo: ConversationRepoDep
) -> dict:
    try:
        detail = await GetConversation(repo).execute(
            granted=granted, conversation_id=conversation_id
        )
    except AdminError as exc:
        raise translate(exc) from exc
    return to_conversation_detail(detail).model_dump()


@router.get("/questions", response_model=PageOut[QuestionItemOut], summary="题目列表（只读）")
async def list_questions(
    granted: PermissionsDep,
    repo: QuestionRepoDep,
    question_type: str | None = Query(default=None, description="indefinite/essay/code/scenario"),
    status: str | None = Query(default=None, description="active / deprecated"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict:
    try:
        result = await ListQuestions(repo).execute(
            granted=granted,
            question_type=question_type,
            status=status,
            page=page,
            page_size=page_size,
        )
    except AdminError as exc:
        raise translate(exc) from exc
    return page_payload(result, to_question_item)


@router.get(
    "/documents",
    response_model=PageOut[DocumentItemOut],
    summary="课件文档列表（FR-030，只读）",
)
async def list_documents(
    granted: PermissionsDep,
    repo: DocumentRepoDep,
    course_id: str | None = Query(default=None, description="按课程筛选"),
    status: str | None = Query(default=None, description="pending/indexing/ready/failed"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict:
    try:
        result = await ListDocuments(repo).execute(
            granted=granted,
            course_id=course_id,
            status=status,
            page=page,
            page_size=page_size,
        )
    except AdminError as exc:
        raise translate(exc) from exc
    return page_payload(result, to_document_item)


@router.get(
    "/practice-sessions",
    response_model=PageOut[PracticeSessionItemOut],
    summary="练习/考试记录（FR-033，只读）",
)
async def list_practice_sessions(
    granted: PermissionsDep,
    repo: PracticeRepoDep,
    student_id: str | None = Query(default=None),
    course_id: str | None = Query(default=None),
    session_type: str | None = Query(default=None, description="practice / chapter_exam"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict:
    try:
        result = await ListPracticeSessions(repo).execute(
            granted=granted,
            student_id=student_id,
            course_id=course_id,
            session_type=session_type,
            page=page,
            page_size=page_size,
        )
    except AdminError as exc:
        raise translate(exc) from exc
    return page_payload(result, to_practice_session_item)


@router.get(
    "/practice-sessions/{practice_id}/answers",
    response_model=list[AnswerDetailOut],
    summary="某次练习的逐题作答明细（FR-033，只读）",
)
async def get_practice_answers(
    practice_id: str, granted: PermissionsDep, repo: PracticeRepoDep
) -> list:
    try:
        answers = await GetPracticeAnswers(repo).execute(
            granted=granted, practice_id=practice_id
        )
    except AdminError as exc:
        raise translate(exc) from exc
    return [to_answer_detail(a) for a in answers]


@router.post(
    "/documents/{document_id}/index",
    response_model=IndexingAcceptedOut,
    summary="触发单个课件向量化（FR-031，需 teaching 端口）",
)
async def trigger_document_indexing(
    document_id: str,
    granted: PermissionsDep,
    repo: DocumentRepoDep,
    indexing: IndexingDep,
) -> dict:
    try:
        await TriggerIndexing(repo, indexing).execute(
            granted=granted, document_id=document_id
        )
    except AdminError as exc:
        raise translate(exc) from exc
    return IndexingAcceptedOut(
        scope="document", document_id=document_id, status="triggered"
    ).model_dump()


@router.post(
    "/documents/reindex",
    response_model=IndexingAcceptedOut,
    summary="触发全量课件向量化（FR-031，需 teaching 端口）",
)
async def trigger_all_indexing(
    granted: PermissionsDep,
    repo: DocumentRepoDep,
    indexing: IndexingDep,
) -> dict:
    try:
        await TriggerIndexing(repo, indexing).execute(granted=granted, document_id=None)
    except AdminError as exc:
        raise translate(exc) from exc
    return IndexingAcceptedOut(
        scope="all", document_id=None, status="triggered"
    ).model_dump()
@router.post(
    "/documents/upload",
    response_model=UploadResultOut,
    summary="上传课件并触发增量重建（FR-030/031）",
)
async def upload_document(
    granted: PermissionsDep,
    storage: StorageDep,
    kb: TeachingKbDep,
    file: Annotated[UploadFile, File(description="仅支持 .md")],
    course_id: Annotated[str, Form(description="外部课程 ID")],
    title: Annotated[str | None, Form()] = None,
    force: Annotated[bool, Form(description="true 会全库重算，费用高")] = False,
) -> dict:
    try:
        content = await file.read()
        uploaded, rebuild = await UploadDocument(storage, kb).execute(
            granted=granted,
            course_id=course_id,
            filename=file.filename or "",
            content=content,
            title=title,
            force=force,
        )
    except AdminError as exc:
        raise translate(exc) from exc
    return UploadResultOut(
        course_id=uploaded.course_id,
        title=uploaded.title,
        file_path=uploaded.file_path,
        file_type=uploaded.file_type,
        size_bytes=uploaded.size_bytes,
        rebuild=KbRebuildOut(
            processed=rebuild.processed,
            skipped=rebuild.skipped,
            failed=rebuild.failed,
            total_chunks=rebuild.total_chunks,
            errors=list(rebuild.errors),
        ),
    ).model_dump()


@router.post(
    "/documents/rebuild",
    response_model=KbRebuildOut,
    summary="手动触发知识库重建（FR-031）",
)
async def rebuild_knowledge_base(
    payload: KbRebuildRequest,
    granted: PermissionsDep,
    kb: TeachingKbDep,
) -> dict:
    try:
        result = await RebuildKnowledgeBase(kb).execute(
            granted=granted, course_id=payload.course_id, force=payload.force
        )
    except AdminError as exc:
        raise translate(exc) from exc
    return KbRebuildOut(
        processed=result.processed,
        skipped=result.skipped,
        failed=result.failed,
        total_chunks=result.total_chunks,
        errors=list(result.errors),
    ).model_dump()


@router.get(
    "/documents/kb-status",
    response_model=KbStatusOut,
    summary="知识库状态（代理 teaching /kb/status）",
)
async def get_kb_status(
    granted: PermissionsDep,
    kb: TeachingKbDep,
    course_id: str | None = Query(default=None, description="不传=全部课程"),
) -> dict:
    try:
        status = await GetKbStatus(kb).execute(granted=granted, course_id=course_id)
    except AdminError as exc:
        raise translate(exc) from exc
    return KbStatusOut(
        is_rebuilding=status.is_rebuilding,
        total_documents=status.total_documents,
        ready_documents=status.ready_documents,
        indexing_documents=status.indexing_documents,
        failed_documents=status.failed_documents,
        pending_documents=status.pending_documents,
        total_chunks=status.total_chunks,
        documents=list(status.documents),
    ).model_dump()
@router.get("/users", response_model=PageOut[UserItemOut], summary="后台用户列表（ManageUsers）")
async def list_users(
    granted: PermissionsDep,
    repo: UserRepoDep,
    keyword: str | None = Query(default=None, description="用户名/昵称模糊匹配"),
    status: str | None = Query(default=None, description="active / disabled"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict:
    try:
        result = await ListUsers(repo).execute(
            granted=granted,
            keyword=keyword,
            status=status,
            page=page,
            page_size=page_size,
        )
    except AdminError as exc:
        raise translate(exc) from exc
    return page_payload(result, to_user_item)


@router.patch(
    "/users/{user_id}/status",
    response_model=UserItemOut,
    summary="启用/禁用用户",
)
async def update_user_status(
    user_id: str,
    payload: UpdateUserStatusRequest,
    granted: PermissionsDep,
    repo: UserRepoDep,
    uow: UowDep,
) -> dict:
    try:
        user = await UpdateUserStatus(repo).execute(
            granted=granted, user_id=user_id, status=payload.status
        )
        await uow.commit()
    except AdminError as exc:
        await uow.rollback()
        raise translate(exc) from exc
    return to_user_item(user).model_dump()


@router.put(
    "/users/{user_id}/roles",
    response_model=UserItemOut,
    summary="整份替换用户角色",
)
async def assign_user_roles(
    user_id: str,
    payload: AssignRolesRequest,
    granted: PermissionsDep,
    repo: UserRepoDep,
    uow: UowDep,
) -> dict:
    try:
        user = await AssignUserRoles(repo).execute(
            granted=granted, user_id=user_id, role_codes=payload.role_codes
        )
        await uow.commit()
    except AdminError as exc:
        await uow.rollback()
        raise translate(exc) from exc
    return to_user_item(user).model_dump()


@router.get("/roles", response_model=list[RoleOut], summary="角色与权限码列表")
async def list_roles(granted: PermissionsDep, repo: UserRepoDep) -> list:
    try:
        roles = await ListRoles(repo).execute(granted=granted)
    except AdminError as exc:
        raise translate(exc) from exc
    return [to_role(r).model_dump() for r in roles]