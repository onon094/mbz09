"""模块私有依赖：装配用例与访问控制。

不修改全局 app、依赖或路由注册（AGENTS.md §3.1）。
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from shared.common.exception.errors import ForbiddenError
from shared.infrastructure.web.dependencies import get_current_user, get_db, get_llm

from ..application.get_profile import GetProfile
from ..application.get_trend import GetTrend
from ..application.get_weaknesses import GetWeaknesses
from ..infrastructure.llm_attribution import LlmAttribution
from ..infrastructure.repository import SqlAnalyticsQueryRepository


async def get_repository(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> SqlAnalyticsQueryRepository:
    return SqlAnalyticsQueryRepository(session)


RepositoryDep = Annotated[SqlAnalyticsQueryRepository, Depends(get_repository)]


async def get_attribution(
    llm: Annotated[object, Depends(get_llm)],
) -> LlmAttribution:
    return LlmAttribution(llm)


AttributionDep = Annotated[LlmAttribution, Depends(get_attribution)]


async def ensure_self_access(
    student_id: str,
    identity: Annotated[object, Depends(get_current_user)],
) -> str:
    """仅允许查看本人学情（§12.2：不信任前端自报身份）。

    教师查看他人学情需要角色体系，本期不实现，留待后续版本。
    """
    if getattr(identity, "user_id", None) != student_id:
        raise ForbiddenError("无权查看该学生的学情")
    return student_id


StudentIdDep = Annotated[str, Depends(ensure_self_access)]


def get_profile_use_case(repository: RepositoryDep) -> GetProfile:
    return GetProfile(repository)


def get_trend_use_case(repository: RepositoryDep) -> GetTrend:
    return GetTrend(repository)


def get_weakness_use_case(
    repository: RepositoryDep, attribution: AttributionDep
) -> GetWeaknesses:
    return GetWeaknesses(repository, attribution)
