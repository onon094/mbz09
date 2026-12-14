"""模块私有依赖：仓储/端口装配 + 权限装载 + Bearer token 透传。

不修改全局 app、不改公共依赖。
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from shared.common.exception.errors import UnauthorizedError
from shared.infrastructure.web.dependencies import get_current_user, get_db, get_http_client

from ..application.config import DEFAULT_CONFIG, AdminConfig
from ..infrastructure.audit_log import SqlAuditLogRepository
from ..infrastructure.conversation_repository import SqlConversationReadRepository
from ..infrastructure.document_repository import SqlDocumentReadRepository
from ..infrastructure.document_storage import LocalDocumentStorage
from ..infrastructure.faq_publisher import MarkdownFaqPublisher
from ..infrastructure.faq_repository import SqlFaqRepository
from ..infrastructure.indexing_adapter import UnavailableIndexingAdapter
from ..infrastructure.lead_write_local import UnavailableLeadWriteAdapter
from ..infrastructure.practice_repository import SqlPracticeReadRepository
from ..infrastructure.question_repository import SqlQuestionReadRepository
from ..infrastructure.repository import SqlLeadReadRepository, SqlPermissionRepository
from ..infrastructure.teaching_kb_http import HttpTeachingKbAdapter
from ..infrastructure.uow import SqlUnitOfWork
from ..infrastructure.user_repository import SqlUserAdminRepository


def get_admin_config() -> AdminConfig:
    return DEFAULT_CONFIG


ConfigDep = Annotated[AdminConfig, Depends(get_admin_config)]


# ---------------------------------------------------------------- 数据访问
async def get_lead_repository(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> SqlLeadReadRepository:
    return SqlLeadReadRepository(session)


async def get_conversation_repository(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> SqlConversationReadRepository:
    return SqlConversationReadRepository(session)


async def get_question_repository(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> SqlQuestionReadRepository:
    return SqlQuestionReadRepository(session)


async def get_document_repository(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> SqlDocumentReadRepository:
    return SqlDocumentReadRepository(session)


async def get_practice_repository(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> SqlPracticeReadRepository:
    return SqlPracticeReadRepository(session)


async def get_unit_of_work(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> SqlUnitOfWork:
    return SqlUnitOfWork(session)


async def get_user_repository(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> SqlUserAdminRepository:
    return SqlUserAdminRepository(session)


async def get_faq_repository(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> SqlFaqRepository:
    return SqlFaqRepository(session)


async def get_audit_repository(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> SqlAuditLogRepository:
    return SqlAuditLogRepository(session)


def get_faq_publisher(config: ConfigDep) -> MarkdownFaqPublisher:
    return MarkdownFaqPublisher(config.sales_faq_path)


async def get_lead_writer() -> UnavailableLeadWriteAdapter:
    """线索写入适配器。

    依据 docs/shared-agent-integration-v2.md §4/§6：
    「sales 跟进写入 Port：使用方 Port、sales 实现、组长注入；
      不启用临时直接跨域写入」。
    因此只接 Unavailable：调用返回 503，直到 sales 提供端口。
    """
    return UnavailableLeadWriteAdapter()


async def get_indexing() -> UnavailableIndexingAdapter:
    """进程内向向量化端口（当前未装配，返回 503）。

    实际重建走 HttpTeachingKbAdapter（teaching 已提供 /kb/* 接口）。
    """
    return UnavailableIndexingAdapter()


# ---------------------------------------------------------------- 身份与权限
async def get_granted_permissions(
    session: Annotated[AsyncSession, Depends(get_db)],
    identity: Annotated[object, Depends(get_current_user)],
) -> frozenset[str]:
    user_id = getattr(identity, "user_id", None)
    if not user_id:
        return frozenset()
    return await SqlPermissionRepository(session).permissions_of(user_id)


async def get_operator_id(identity: Annotated[object, Depends(get_current_user)]) -> str:
    return getattr(identity, "user_id", None) or ""


async def get_bearer_token(request: Request) -> str:
    """取原始 Bearer token，用于转发给 teaching（它会自行验签+校验角色）。"""
    authorization = request.headers.get("Authorization", "")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise UnauthorizedError()
    return token


# ---------------------------------------------------------------- 课件与知识库
async def get_document_storage(config: ConfigDep) -> LocalDocumentStorage:
    return LocalDocumentStorage(config.docs_root)


async def get_teaching_kb(
    http: Annotated[object, Depends(get_http_client)],
    token: Annotated[str, Depends(get_bearer_token)],
    config: ConfigDep,
) -> HttpTeachingKbAdapter:
    return HttpTeachingKbAdapter(
        http,
        base_url=config.teaching_base_url,
        token=token,
        timeout_s=config.rebuild_timeout_s,
    )


# ---------------------------------------------------------------- 类型别名
LeadRepoDep = Annotated[SqlLeadReadRepository, Depends(get_lead_repository)]
ConversationRepoDep = Annotated[
    SqlConversationReadRepository, Depends(get_conversation_repository)
]
QuestionRepoDep = Annotated[SqlQuestionReadRepository, Depends(get_question_repository)]
DocumentRepoDep = Annotated[SqlDocumentReadRepository, Depends(get_document_repository)]
PracticeRepoDep = Annotated[SqlPracticeReadRepository, Depends(get_practice_repository)]
LeadWriterDep = Annotated[UnavailableLeadWriteAdapter, Depends(get_lead_writer)]
IndexingDep = Annotated[UnavailableIndexingAdapter, Depends(get_indexing)]
UowDep = Annotated[SqlUnitOfWork, Depends(get_unit_of_work)]
PermissionsDep = Annotated["frozenset[str]", Depends(get_granted_permissions)]
OperatorDep = Annotated[str, Depends(get_operator_id)]
StorageDep = Annotated[LocalDocumentStorage, Depends(get_document_storage)]
TeachingKbDep = Annotated[HttpTeachingKbAdapter, Depends(get_teaching_kb)]
UserRepoDep = Annotated[SqlUserAdminRepository, Depends(get_user_repository)]
FaqRepoDep = Annotated[SqlFaqRepository, Depends(get_faq_repository)]
FaqPublisherDep = Annotated[MarkdownFaqPublisher, Depends(get_faq_publisher)]
AuditRepoDep = Annotated[SqlAuditLogRepository, Depends(get_audit_repository)]
