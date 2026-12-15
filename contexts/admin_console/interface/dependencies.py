"""模块私有依赖：仓储/端口装配 + 权限装载 + Bearer token 透传。

不修改全局 app、不改公共依赖。
"""

from __future__ import annotations

from dataclasses import replace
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
from ..infrastructure.practice_quota_repository import SqlPracticeQuotaResetRepository
from ..infrastructure.practice_repository import SqlPracticeReadRepository
from ..infrastructure.question_repository import SqlQuestionReadRepository
from ..infrastructure.rbac_repository import SqlRbacAdminRepository
from ..infrastructure.repository import SqlLeadReadRepository, SqlPermissionRepository
from ..infrastructure.runtime_store import STORE, RuntimeStore
from ..infrastructure.sales_faq_http import HttpSalesFaqRebuildAdapter
from ..infrastructure.teaching_kb_http import HttpTeachingKbAdapter
from ..infrastructure.uow import SqlUnitOfWork
from ..infrastructure.usage_repository import SqlTokenUsageRepository
from ..infrastructure.user_repository import SqlUserAdminRepository


def get_admin_config() -> AdminConfig:
    """合并运行期白名单覆盖值；让后台的“运行参数”保存后真正生效。"""
    overrides = STORE.items()
    changes: dict[str, int | float] = {}
    if overrides.get("admin.max_upload_bytes") is not None:
        changes["max_upload_bytes"] = int(overrides["admin.max_upload_bytes"])
    if overrides.get("admin.rebuild_timeout_s") is not None:
        changes["rebuild_timeout_s"] = float(overrides["admin.rebuild_timeout_s"])
    return replace(DEFAULT_CONFIG, **changes) if changes else DEFAULT_CONFIG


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


async def get_practice_quota_repository(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> SqlPracticeQuotaResetRepository:
    return SqlPracticeQuotaResetRepository(session)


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


async def get_rbac_repository(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> SqlRbacAdminRepository:
    return SqlRbacAdminRepository(session)


async def get_usage_repository(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> SqlTokenUsageRepository:
    return SqlTokenUsageRepository(session)


def get_runtime_store() -> RuntimeStore:
    """运行期可改项的 JSON 存储（进程内单例）。"""
    return STORE


def get_settings(request: Request):
    """公共 Settings（配置中心只读取展示，不写回）。"""
    return request.app.state.settings


def get_cache(request: Request):
    """公共缓存（Redis，缺省为内存实现）。

    必须是带注解的具名函数：写成 `Depends(lambda request: ...)` 时 FastAPI 拿不到
    参数类型，会把 request 当成必填 query 参数，导致监控页 422。
    """
    return request.app.state.cache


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


async def get_faq_publisher(
    config: ConfigDep,
    http: Annotated[object, Depends(get_http_client)],
    token: Annotated[str, Depends(get_bearer_token)],
) -> MarkdownFaqPublisher:
    """FAQ 发布器：写 faq.md 后调用销售助手重建 sales_faq 向量库。

    重建使用当前管理员请求的 Bearer token；sales 接口只校验登录，
    管理员的 admin:faq:write 权限由后台本接口的 granted 依赖保证。
    """
    return MarkdownFaqPublisher(
        config.sales_faq_path,
        vector_rebuild=HttpSalesFaqRebuildAdapter(
            http,
            base_url=config.sales_base_url,
            token=token,
            timeout_s=config.rebuild_timeout_s,
        ),
    )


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
PracticeQuotaResetRepoDep = Annotated[
    SqlPracticeQuotaResetRepository, Depends(get_practice_quota_repository)
]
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
RbacRepoDep = Annotated[SqlRbacAdminRepository, Depends(get_rbac_repository)]
UsageRepoDep = Annotated[SqlTokenUsageRepository, Depends(get_usage_repository)]
RuntimeStoreDep = Annotated[RuntimeStore, Depends(get_runtime_store)]
SettingsDep = Annotated[object, Depends(get_settings)]
DbSessionDep = Annotated[AsyncSession, Depends(get_db)]
CacheDep = Annotated[object, Depends(get_cache)]
