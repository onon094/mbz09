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
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, File, Form, Query, Response, UploadFile

from ..application import (
    AddFollowUp,
    AssignUserRoles,
    CreateFaq,
    CreatePermission,
    CreateRole,
    CreateUser,
    DeleteFaq,
    DeletePermission,
    DeleteRole,
    DeleteUser,
    GetConversation,
    GetFaq,
    GetFaqKbStatus,
    GetKbStatus,
    GetLead,
    GetPracticeAnswers,
    GetRuntimeConfig,
    KbTasks,
    ListAuditLogs,
    ListConversations,
    ListDocuments,
    ListFaqCategories,
    ListFaqs,
    ListLeads,
    ListPermissions,
    ListPracticeSessions,
    ListQuestions,
    ListRoleMatrix,
    ListRoles,
    ListUsers,
    PermissionTree,
    RebuildFaq,
    RebuildKnowledgeBase,
    ReplaceRolePermissions,
    ResetPracticeQuota,
    ResetUserPassword,
    TokenUsage,
    TriggerIndexing,
    UpdateFaq,
    UpdatePermission,
    UpdateRole,
    UpdateRuntimeConfig,
    UpdateUser,
    UpdateUserStatus,
    UploadDocument,
)
from ..application.authorize import ensure_permission
from ..domain.error import AdminError
from .dependencies import (
    AuditRepoDep,
    CacheDep,
    ConfigDep,
    ConversationRepoDep,
    DbSessionDep,
    DocumentRepoDep,
    FaqPublisherDep,
    FaqRepoDep,
    IndexingDep,
    LeadRepoDep,
    LeadWriterDep,
    OperatorDep,
    PermissionsDep,
    PracticeQuotaResetRepoDep,
    PracticeRepoDep,
    QuestionRepoDep,
    RbacRepoDep,
    RuntimeStoreDep,
    SettingsDep,
    StorageDep,
    TeachingKbDep,
    UowDep,
    UsageRepoDep,
    UserRepoDep,
)
from .errors import translate
from .mappers import (
    page_payload,
    to_answer_detail,
    to_audit_log,
    to_conversation_detail,
    to_conversation_item,
    to_document_item,
    to_faq_item,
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
    AuditLogOut,
    ConfigUpdateRequest,
    ConversationDetailOut,
    ConversationItemOut,
    CreateUserRequest,
    DocumentItemOut,
    FaqCategoryOut,
    FaqCreateRequest,
    FaqItemOut,
    FaqKbStatusOut,
    FaqPageOut,
    FaqRebuildOut,
    FaqUpdateRequest,
    FollowUpRequest,
    FollowUpResultOut,
    HealthCheckOut,
    IndexingAcceptedOut,
    KbRebuildOut,
    KbRebuildRequest,
    KbStatusOut,
    KbTasksOut,
    LeadDetailOut,
    LeadItemOut,
    PageOut,
    PermissionCreateRequest,
    PermissionItemOut,
    PermissionNodeOut,
    PermissionUpdateRequest,
    PracticeQuotaResetItemOut,
    PracticeQuotaResetOut,
    PracticeSessionItemOut,
    QuestionItemOut,
    ReplacePermissionsRequest,
    ResetPasswordRequest,
    RoleMatrixItemOut,
    RoleOut,
    RoleUpsertRequest,
    RuntimeConfigOut,
    TokenUsageOut,
    UpdateUserRequest,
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
    source: str | None = Query(default=None, description="来源，如 sales"),
    category_id: str | None = Query(default=None, description="意向方向（二级岗位 id）"),
    vip_registered: bool | None = Query(default=None, description="是否已报 VIP"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict:
    try:
        result = await ListLeads(repo).execute(
            granted=granted,
            status=status,
            keyword=keyword,
            source=source,
            category_id=category_id,
            vip_registered=vip_registered,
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


@router.post(
    "/students/{student_id}/practice-quota/reset",
    response_model=PracticeQuotaResetOut,
    summary="重置学员今日自主练习与章节考试已用次数（保留历史记录）",
)
async def reset_practice_quota(
    student_id: str,
    granted: PermissionsDep,
    operator_id: OperatorDep,
    repo: PracticeQuotaResetRepoDep,
    audit: AuditRepoDep,
    uow: UowDep,
) -> dict:
    """把某学员今日自主练习和章节考试的已用次数清零，不删除历史题目和作答。"""
    try:
        result = await ResetPracticeQuota(repo, audit).execute(
            granted=granted,
            student_id=student_id,
            operator_id=operator_id,
        )
        await uow.commit()
    except AdminError as exc:
        await uow.rollback()
        raise translate(exc) from exc
    return PracticeQuotaResetOut(
        student_id=result.student_id,
        quota_date=result.quota_date,
        reset_at=result.reset_at,
        items=[
            PracticeQuotaResetItemOut(
                session_type=item.session_type,
                used_before=item.used_before,
            )
            for item in result.items
        ],
    ).model_dump()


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
    operator_id: OperatorDep,
    storage: StorageDep,
    kb: TeachingKbDep,
    audit: AuditRepoDep,
    uow: UowDep,
    config: ConfigDep,
    file: Annotated[UploadFile, File(description="仅支持 .md")],
    course_id: Annotated[str, Form(description="外部课程 ID")],
    title: Annotated[str | None, Form()] = None,
    force: Annotated[bool, Form(description="true 会全库重算，费用高")] = False,
) -> dict:
    try:
        content = await file.read()
        uploaded, rebuild = await UploadDocument(storage, kb, config).execute(
            granted=granted,
            course_id=course_id,
            filename=file.filename or "",
            content=content,
            title=title,
            force=force,
        )
        await audit.append(
            operator_id=operator_id,
            action="document.upload",
            target_type="knowledge_document",
            target_id=uploaded.file_path,
            before=None,
            after={
                "course_id": uploaded.course_id,
                "file_path": uploaded.file_path,
                "size_bytes": uploaded.size_bytes,
            },
        )
        await uow.commit()
    except AdminError as exc:
        await uow.rollback()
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
    operator_id: OperatorDep,
    repo: UserRepoDep,
    audit: AuditRepoDep,
    uow: UowDep,
) -> dict:
    try:
        user = await UpdateUserStatus(repo, audit).execute(
            granted=granted, user_id=user_id, status=payload.status, operator_id=operator_id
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
    operator_id: OperatorDep,
    repo: UserRepoDep,
    audit: AuditRepoDep,
    uow: UowDep,
) -> dict:
    try:
        user = await AssignUserRoles(repo, audit).execute(
            granted=granted,
            user_id=user_id,
            role_codes=payload.role_codes,
            operator_id=operator_id,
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

# ---------------------------------------------------------------- 用户增删（三期）
@router.post("/users", response_model=UserItemOut, status_code=201, summary="创建后台账号")
async def create_user(
    payload: CreateUserRequest,
    granted: PermissionsDep,
    operator_id: OperatorDep,
    repo: UserRepoDep,
    audit: AuditRepoDep,
    uow: UowDep,
) -> dict:
    try:
        user = await CreateUser(repo, audit).execute(
            granted=granted,
            operator_id=operator_id,
            username=payload.username,
            password=payload.password,
            display_name=payload.display_name,
            role_codes=payload.role_codes,
            phone=payload.phone,
            status=payload.status,
        )
        await uow.commit()
    except AdminError as exc:
        await uow.rollback()
        raise translate(exc) from exc
    return to_user_item(user).model_dump()


@router.delete("/users/{user_id}", status_code=204, summary="删除后台账号")
async def delete_user(
    user_id: str,
    granted: PermissionsDep,
    operator_id: OperatorDep,
    repo: UserRepoDep,
    audit: AuditRepoDep,
    uow: UowDep,
) -> Response:
    try:
        await DeleteUser(repo, audit).execute(
            granted=granted, operator_id=operator_id, user_id=user_id
        )
        await uow.commit()
    except AdminError as exc:
        await uow.rollback()
        raise translate(exc) from exc
    return Response(status_code=204)


@router.put(
    "/roles/{role_id}/permissions",
    response_model=RoleOut,
    summary="整份替换角色权限码（幂等）",
)
async def replace_role_permissions(
    role_id: str,
    payload: ReplacePermissionsRequest,
    granted: PermissionsDep,
    operator_id: OperatorDep,
    repo: UserRepoDep,
    audit: AuditRepoDep,
    uow: UowDep,
) -> dict:
    try:
        role = await ReplaceRolePermissions(repo, audit).execute(
            granted=granted,
            operator_id=operator_id,
            role_id=role_id,
            permission_codes=payload.permission_codes,
        )
        await uow.commit()
    except AdminError as exc:
        await uow.rollback()
        raise translate(exc) from exc
    return to_role(role).model_dump()


# ---------------------------------------------------------------- 审计查询（ViewAuditLog）
@router.get(
    "/audit-logs",
    response_model=PageOut[AuditLogOut],
    summary="操作审计日志（按操作人/动作/对象/时间筛选）",
)
async def list_audit_logs(
    granted: PermissionsDep,
    repo: AuditRepoDep,
    operator_id: str | None = Query(default=None),
    action: str | None = Query(default=None),
    target_type: str | None = Query(default=None),
    date_from: Annotated[datetime | None, Query(description="起始时间（UTC）")] = None,
    date_to: Annotated[datetime | None, Query(description="结束时间（UTC）")] = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict:
    try:
        result = await ListAuditLogs(repo).execute(
            granted=granted,
            operator_id=operator_id,
            action=action,
            target_type=target_type,
            date_from=date_from,
            date_to=date_to,
            page=page,
            page_size=page_size,
        )
    except AdminError as exc:
        raise translate(exc) from exc
    return page_payload(result, to_audit_log)


# ---------------------------------------------------------------- FAQ（FR-032）
# 注意：静态段（categories / rebuild / kb-status）必须注册在 /faqs/{faq_id} 之前，
# 否则会被当成 faq_id 解析（FastAPI 按注册顺序匹配）。
@router.get(
    "/faqs/categories",
    response_model=list[FaqCategoryOut],
    summary="FAQ 分类枚举",
)
async def list_faq_categories(granted: PermissionsDep, repo: FaqRepoDep) -> list:
    try:
        categories = await ListFaqCategories(repo).execute(granted=granted)
    except AdminError as exc:
        raise translate(exc) from exc
    return [FaqCategoryOut(**item) for item in categories]


@router.post("/faqs/rebuild", response_model=FaqRebuildOut, summary="发布 FAQ 到销售助手")
async def rebuild_faqs(
    granted: PermissionsDep,
    operator_id: OperatorDep,
    repo: FaqRepoDep,
    publisher: FaqPublisherDep,
    audit: AuditRepoDep,
    uow: UowDep,
) -> dict:
    try:
        result = await RebuildFaq(repo, publisher, audit).execute(
            granted=granted, operator_id=operator_id
        )
        await uow.commit()
    except AdminError as exc:
        await uow.rollback()
        raise translate(exc) from exc
    return FaqRebuildOut(
        published=result.published,
        disabled=result.disabled,
        total_chars=result.total_chars,
        target_path=result.target_path,
    ).model_dump()


@router.get("/faqs/kb-status", response_model=FaqKbStatusOut, summary="FAQ 发布状态")
async def get_faq_kb_status(
    granted: PermissionsDep, repo: FaqRepoDep, publisher: FaqPublisherDep
) -> dict:
    try:
        data = await GetFaqKbStatus(repo, publisher).execute(granted=granted)
    except AdminError as exc:
        raise translate(exc) from exc
    return FaqKbStatusOut(**data).model_dump()


@router.get("/faqs", response_model=FaqPageOut, summary="FAQ 列表")
async def list_faqs(
    granted: PermissionsDep,
    repo: FaqRepoDep,
    config: ConfigDep,
    category: str | None = Query(default=None),
    keyword: str | None = Query(default=None),
    status: str | None = Query(default=None, description="active / disabled"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict:
    try:
        result = await ListFaqs(repo).execute(
            granted=granted,
            category=category,
            keyword=keyword,
            status=status,
            page=page,
            page_size=page_size,
        )
    except AdminError as exc:
        raise translate(exc) from exc
    payload = page_payload(result, to_faq_item)
    # FAQ 的「数据源」就是 faq.md 文件本身：文件不在时前端提示而不是报错
    payload["source_available"] = Path(config.sales_faq_path).is_file()
    return payload


@router.get("/faqs/{faq_id}", response_model=FaqItemOut, summary="FAQ 详情")
async def get_faq(faq_id: str, granted: PermissionsDep, repo: FaqRepoDep) -> dict:
    try:
        item = await GetFaq(repo).execute(granted=granted, faq_id=faq_id)
    except AdminError as exc:
        raise translate(exc) from exc
    return to_faq_item(item).model_dump()


@router.post("/faqs", response_model=FaqItemOut, status_code=201, summary="新增 FAQ")
async def create_faq(
    payload: FaqCreateRequest,
    granted: PermissionsDep,
    operator_id: OperatorDep,
    repo: FaqRepoDep,
    audit: AuditRepoDep,
    uow: UowDep,
) -> dict:
    try:
        item = await CreateFaq(repo, audit).execute(
            granted=granted,
            operator_id=operator_id,
            category=payload.category,
            question=payload.question,
            answer=payload.answer,
            keywords=payload.keywords,
        )
        await uow.commit()
    except AdminError as exc:
        await uow.rollback()
        raise translate(exc) from exc
    return to_faq_item(item).model_dump()


@router.put("/faqs/{faq_id}", response_model=FaqItemOut, summary="修改 FAQ（答案/关键词/分类）")
async def update_faq(
    faq_id: str,
    payload: FaqUpdateRequest,
    granted: PermissionsDep,
    operator_id: OperatorDep,
    repo: FaqRepoDep,
    audit: AuditRepoDep,
    uow: UowDep,
) -> dict:
    try:
        item = await UpdateFaq(repo, audit).execute(
            granted=granted,
            operator_id=operator_id,
            faq_id=faq_id,
            answer=payload.answer,
            keywords=payload.keywords,
            category=payload.category,
        )
        await uow.commit()
    except AdminError as exc:
        await uow.rollback()
        raise translate(exc) from exc
    return to_faq_item(item).model_dump()


@router.delete("/faqs/{faq_id}", status_code=204, summary="删除 FAQ")
async def delete_faq(
    faq_id: str,
    granted: PermissionsDep,
    operator_id: OperatorDep,
    repo: FaqRepoDep,
    audit: AuditRepoDep,
    uow: UowDep,
) -> Response:
    try:
        await DeleteFaq(repo, audit).execute(
            granted=granted, operator_id=operator_id, faq_id=faq_id
        )
        await uow.commit()
    except AdminError as exc:
        await uow.rollback()
        raise translate(exc) from exc
    return Response(status_code=204)


# ---------------------------------------------------------------- 用户资料 / 重置口令（新后台）
@router.put("/users/{user_id}", response_model=UserItemOut, summary="修改账号资料（用户名/昵称/手机号）")
async def update_user(
    user_id: str,
    payload: UpdateUserRequest,
    granted: PermissionsDep,
    operator_id: OperatorDep,
    repo: UserRepoDep,
    audit: AuditRepoDep,
    uow: UowDep,
) -> dict:
    try:
        user = await UpdateUser(repo, audit).execute(
            granted=granted,
            operator_id=operator_id,
            user_id=user_id,
            username=payload.username,
            display_name=payload.display_name,
            phone=payload.phone,
        )
        await uow.commit()
    except AdminError as exc:
        await uow.rollback()
        raise translate(exc) from exc
    return to_user_item(user).model_dump()


@router.post("/users/{user_id}/reset-password", summary="重置账号口令")
async def reset_user_password(
    user_id: str,
    payload: ResetPasswordRequest,
    granted: PermissionsDep,
    operator_id: OperatorDep,
    repo: UserRepoDep,
    audit: AuditRepoDep,
    uow: UowDep,
) -> dict:
    try:
        await ResetUserPassword(repo, audit).execute(
            granted=granted,
            operator_id=operator_id,
            user_id=user_id,
            password=payload.password,
        )
        await uow.commit()
    except AdminError as exc:
        await uow.rollback()
        raise translate(exc) from exc
    return {"user_id": user_id, "reset": True}


# ---------------------------------------------------------------- 角色矩阵与 CRUD
@router.get("/roles/matrix", response_model=list[RoleMatrixItemOut], summary="角色矩阵（含绑定人数）")
async def list_role_matrix(granted: PermissionsDep, repo: RbacRepoDep) -> list:
    try:
        rows = await ListRoleMatrix(repo).execute(granted=granted)
    except AdminError as exc:
        raise translate(exc) from exc
    return [RoleMatrixItemOut(**row).model_dump() for row in rows]


@router.post("/roles", status_code=201, summary="新建角色")
async def create_role(
    payload: RoleUpsertRequest,
    granted: PermissionsDep,
    operator_id: OperatorDep,
    repo: RbacRepoDep,
    audit: AuditRepoDep,
    uow: UowDep,
) -> dict:
    try:
        role = await CreateRole(repo, audit).execute(
            granted=granted,
            role_code=payload.role_code,
            role_name=payload.role_name,
            operator_id=operator_id,
        )
        await uow.commit()
    except AdminError as exc:
        await uow.rollback()
        raise translate(exc) from exc
    return role


@router.put("/roles/{role_id}", summary="修改角色")
async def update_role(
    role_id: str,
    payload: RoleUpsertRequest,
    granted: PermissionsDep,
    operator_id: OperatorDep,
    repo: RbacRepoDep,
    audit: AuditRepoDep,
    uow: UowDep,
) -> dict:
    try:
        role = await UpdateRole(repo, audit).execute(
            granted=granted,
            role_id=role_id,
            role_code=payload.role_code,
            role_name=payload.role_name,
            operator_id=operator_id,
        )
        await uow.commit()
    except AdminError as exc:
        await uow.rollback()
        raise translate(exc) from exc
    return role


@router.delete("/roles/{role_id}", status_code=204, summary="删除角色（仍有用户绑定时拒绝）")
async def delete_role(
    role_id: str,
    granted: PermissionsDep,
    operator_id: OperatorDep,
    repo: RbacRepoDep,
    audit: AuditRepoDep,
    uow: UowDep,
) -> Response:
    try:
        await DeleteRole(repo, audit).execute(
            granted=granted, role_id=role_id, operator_id=operator_id
        )
        await uow.commit()
    except AdminError as exc:
        await uow.rollback()
        raise translate(exc) from exc
    return Response(status_code=204)


# ---------------------------------------------------------------- 权限码字典
@router.get("/permissions", response_model=list[PermissionItemOut], summary="权限码列表")
async def list_permissions(granted: PermissionsDep, repo: RbacRepoDep) -> list:
    try:
        rows = await ListPermissions(repo).execute(granted=granted)
    except AdminError as exc:
        raise translate(exc) from exc
    return [PermissionItemOut(**row).model_dump() for row in rows]


@router.get("/permissions/tree", response_model=PermissionNodeOut, summary="权限码树（分组 → 权限）")
async def permission_tree(granted: PermissionsDep, repo: RbacRepoDep) -> dict:
    try:
        return await PermissionTree(repo).execute(granted=granted)
    except AdminError as exc:
        raise translate(exc) from exc


@router.post("/permissions", status_code=201, summary="新增权限码")
async def create_permission(
    payload: PermissionCreateRequest,
    granted: PermissionsDep,
    operator_id: OperatorDep,
    repo: RbacRepoDep,
    audit: AuditRepoDep,
    uow: UowDep,
) -> dict:
    try:
        row = await CreatePermission(repo, audit).execute(
            granted=granted,
            code=payload.code,
            label=payload.label,
            group=payload.group,
            operator_id=operator_id,
        )
        await uow.commit()
    except AdminError as exc:
        await uow.rollback()
        raise translate(exc) from exc
    return row


@router.put("/permissions/{code}", summary="修改权限码说明/分组")
async def update_permission(
    code: str,
    payload: PermissionUpdateRequest,
    granted: PermissionsDep,
    operator_id: OperatorDep,
    repo: RbacRepoDep,
    audit: AuditRepoDep,
    uow: UowDep,
) -> dict:
    try:
        row = await UpdatePermission(repo, audit).execute(
            granted=granted,
            code=code,
            label=payload.label,
            group=payload.group,
            operator_id=operator_id,
        )
        await uow.commit()
    except AdminError as exc:
        await uow.rollback()
        raise translate(exc) from exc
    return row


@router.delete("/permissions/{code}", status_code=204, summary="删除权限码（从所有角色摘除）")
async def delete_permission(
    code: str,
    granted: PermissionsDep,
    operator_id: OperatorDep,
    repo: RbacRepoDep,
    audit: AuditRepoDep,
    uow: UowDep,
) -> Response:
    try:
        await DeletePermission(repo, audit).execute(
            granted=granted, code=code, operator_id=operator_id
        )
        await uow.commit()
    except AdminError as exc:
        await uow.rollback()
        raise translate(exc) from exc
    return Response(status_code=204)


# ---------------------------------------------------------------- 配置中心
@router.get("/config", response_model=RuntimeConfigOut, summary="运行配置（可改项 + 只读项）")
async def get_runtime_config(
    granted: PermissionsDep,
    store: RuntimeStoreDep,
    settings: SettingsDep,
) -> dict:
    view = GetRuntimeConfig(store, settings, _runtime_file())
    try:
        return await view.execute(granted=granted)
    except AdminError as exc:
        raise translate(exc) from exc


@router.put("/config", response_model=RuntimeConfigOut, summary="修改运行参数（白名单校验）")
async def update_runtime_config(
    payload: ConfigUpdateRequest,
    granted: PermissionsDep,
    store: RuntimeStoreDep,
    settings: SettingsDep,
    operator_id: OperatorDep,
    audit: AuditRepoDep,
    uow: UowDep,
) -> dict:
    view = GetRuntimeConfig(store, settings, _runtime_file())
    try:
        updated = await UpdateRuntimeConfig(view).execute(
            granted=granted, values=payload.values
        )
        if operator_id:
            await audit.append(
                operator_id=operator_id,
                action="config.update",
                target_type="admin_config",
                target_id="runtime",
                before=None,
                after=dict(payload.values),
            )
        await uow.commit()
    except AdminError as exc:
        await uow.rollback()
        raise translate(exc) from exc
    return updated


def _runtime_file() -> str:
    from ..infrastructure.runtime_store import STORE  # 局部导入避免与控制层耦合

    return str(STORE._path)  # noqa: SLF001 - 仅用于界面展示覆盖文件路径


# ---------------------------------------------------------------- 运行监控
@router.get("/monitor/health", response_model=HealthCheckOut, summary="健康检查（只看不断言）")
async def monitor_health(
    granted: PermissionsDep,
    session: DbSessionDep,
    cache: CacheDep,
    kb: TeachingKbDep,
    config: ConfigDep,
) -> dict:
    from sqlalchemy import text

    from ..application.runtime import HealthCheck

    async def db_probe() -> str:
        await session.execute(text("SELECT 1"))
        return "数据库连接正常"

    async def cache_probe() -> str:
        await cache.set("admin:health:probe", "1", 10)
        value = await cache.get("admin:health:probe")
        if value in (None, "1", 1):
            return "缓存读写正常"
        return "缓存读回值异常"

    async def kb_probe() -> str:
        status = await kb.status(None)
        total = int(status.get("total_documents") or 0)
        ready = int(status.get("ready_documents") or 0)
        return f"知识库文档 {total} 篇，就绪 {ready} 篇"

    async def faq_probe() -> str:
        # FAQ 数据源路径在后台私有配置里（SALES_FAQ_PATH），不在公共 Settings。
        path = Path(config.sales_faq_path)
        if not path.is_file():
            raise FileNotFoundError(f"FAQ 文件不存在：{path}")
        return f"FAQ 文件 {path.stat().st_size} 字节"

    probes = {
        "数据库": db_probe,
        "缓存": cache_probe,
        "助教知识库": kb_probe,
        "销售 FAQ 数据源": faq_probe,
    }
    try:
        return await HealthCheck(probes).execute(granted=granted)
    except AdminError as exc:
        raise translate(exc) from exc


@router.get("/monitor/kb-tasks", response_model=KbTasksOut, summary="知识库构建任务")
async def monitor_kb_tasks(granted: PermissionsDep, kb: TeachingKbDep) -> dict:
    try:
        return await KbTasks(kb).execute(granted=granted)
    except AdminError as exc:
        raise translate(exc) from exc


@router.get(
    "/monitor/token-usage", response_model=TokenUsageOut, summary="token 用量（近 N 天按天聚合）"
)
async def monitor_token_usage(
    granted: PermissionsDep,
    usage: UsageRepoDep,
    days: int = Query(default=7, ge=1, le=90),
) -> dict:
    try:
        return await TokenUsage(usage).execute(granted=granted, days=days)
    except AdminError as exc:
        raise translate(exc) from exc


# ---------------------------------------------------------------- 审计动作清单
@router.get("/audit-logs/actions", response_model=list[str], summary="审计动作枚举（筛选下拉）")
async def list_audit_actions(granted: PermissionsDep, repo: AuditRepoDep) -> list:
    try:
        ensure_permission(granted, "admin:audit:read")
        return await repo.list_actions()
    except AdminError as exc:
        raise translate(exc) from exc
