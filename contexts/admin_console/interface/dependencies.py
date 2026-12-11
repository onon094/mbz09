"""模块私有依赖：仓储/端口装配 + 权限装载。不修改全局 app。"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from shared.infrastructure.web.dependencies import get_current_user, get_db

from ..infrastructure.lead_write_local import LocalCrmLeadWriteAdapter
from ..infrastructure.repository import SqlLeadReadRepository, SqlPermissionRepository
from ..infrastructure.uow import SqlUnitOfWork


# ---------------------------------------------------------------- 数据访问
async def get_session_dep(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> AsyncSession:
    return session


async def get_lead_repository(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> SqlLeadReadRepository:
    return SqlLeadReadRepository(session)


async def get_unit_of_work(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> SqlUnitOfWork:
    return SqlUnitOfWork(session)


async def get_lead_writer(
    session: Annotated[AsyncSession, Depends(get_db)],
):
    """线索写入适配器。

    当前注入临时实现 LocalCrmLeadWriteAdapter（直接写 crm_lead），
    原因是 sales_assistant 尚未提供管理端口。
    sales 端口就绪后，把这里换成对应适配器即可，用例无需改动。
    已在 PR 待裁决项 #1 中申请授权。
    """
    return LocalCrmLeadWriteAdapter(session)


# ---------------------------------------------------------------- 身份与权限
async def get_granted_permissions(
    session: Annotated[AsyncSession, Depends(get_db)],
    identity: Annotated[object, Depends(get_current_user)],
) -> "frozenset[str]":
    user_id = getattr(identity, "user_id", None)
    if not user_id:
        return frozenset()
    return await SqlPermissionRepository(session).permissions_of(user_id)


async def get_operator_id(identity: Annotated[object, Depends(get_current_user)]) -> str:
    return getattr(identity, "user_id", None) or ""


LeadRepoDep = Annotated[SqlLeadReadRepository, Depends(get_lead_repository)]
LeadWriterDep = Annotated[LocalCrmLeadWriteAdapter, Depends(get_lead_writer)]
UowDep = Annotated[SqlUnitOfWork, Depends(get_unit_of_work)]
PermissionsDep = Annotated["frozenset[str]", Depends(get_granted_permissions)]
OperatorDep = Annotated[str, Depends(get_operator_id)]
