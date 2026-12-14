"""模块私有依赖：装配用例与访问控制。

不修改全局 app、依赖或路由注册（AGENTS.md §3.1）。
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from shared.common.exception.errors import ForbiddenError
from shared.infrastructure.web.dependencies import (
    get_current_user,
    get_db,
    get_http_client,
    get_llm,
    get_settings_dependency,
)

from ..application.get_profile import GetProfile
from ..application.get_trend import GetTrend
from ..application.get_weaknesses import GetWeaknesses
from ..infrastructure.access_projection import BackofficeStudentReadProjection
from ..infrastructure.chapter_catalog import PlatformChapterCatalog
from ..infrastructure.llm_attribution import LlmAttribution
from ..infrastructure.repository import SqlAnalyticsQueryRepository


async def get_chapter_catalog(
    http: Annotated[object, Depends(get_http_client)],
    settings: Annotated[object, Depends(get_settings_dependency)],
) -> PlatformChapterCatalog:
    """章节名解析器；缓存挂在类上，所以每次新建实例也不会重复打平台。"""
    return PlatformChapterCatalog(http, getattr(settings, "platform_api_base_url", ""))


async def get_repository(
    session: Annotated[AsyncSession, Depends(get_db)],
    chapter_catalog: Annotated[PlatformChapterCatalog, Depends(get_chapter_catalog)],
) -> SqlAnalyticsQueryRepository:
    return SqlAnalyticsQueryRepository(session, chapter_catalog)


RepositoryDep = Annotated[SqlAnalyticsQueryRepository, Depends(get_repository)]


async def get_attribution(
    llm: Annotated[object, Depends(get_llm)],
) -> LlmAttribution:
    return LlmAttribution(llm)


AttributionDep = Annotated[LlmAttribution, Depends(get_attribution)]


async def ensure_self_access(
    student_id: str,
    identity: Annotated[object, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> str:
    """本人可看自己的学情；后台账号持 `admin:student:read` 可看任意学员。

    §12.2：不信任前端自报身份，一律以 token 里的 user_id 为准。
    后台（新管理后台的学员详情页）走只读投影判权限，不让 analytics 反向依赖
    admin_console；普通教师角色仍不放行，教师-学员关系需要授课关系表，后续版本再做。
    """
    user_id = getattr(identity, "user_id", None)
    if user_id and user_id == student_id:
        return student_id
    if user_id and await BackofficeStudentReadProjection(session).can_read_student(user_id):
        return student_id
    raise ForbiddenError("无权查看该学生的学情")


StudentIdDep = Annotated[str, Depends(ensure_self_access)]


def get_profile_use_case(repository: RepositoryDep) -> GetProfile:
    return GetProfile(repository)


def get_trend_use_case(repository: RepositoryDep) -> GetTrend:
    return GetTrend(repository)


def get_weakness_use_case(
    repository: RepositoryDep, attribution: AttributionDep
) -> GetWeaknesses:
    return GetWeaknesses(repository, attribution)
