"""出站端口。

边界（docs/数据表调用说明_v0.5.md §1、§7）：
- crm_lead 的写入方是「营销客服」；后台「通过各自领域提供的管理能力」访问
- 因此写跟进走 LeadWritePort，不直接写其他领域的 ORM
- 读线索由后台按权限进行（database-contract：crm_lead「后台按权限访问」）
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Protocol

from .models import FollowUpEntry, LeadRecord, LeadSummary


class LeadReadRepository(Protocol):
    """线索只读查询。"""

    async def list_leads(
        self,
        *,
        status: str | None,
        keyword: str | None,
        page: int,
        page_size: int,
    ) -> tuple[Sequence[LeadSummary], int]: ...

    async def get_lead(self, lead_id: str) -> LeadRecord | None:
        """返回线索原始记录（含未解析的 follow_up_history）。"""
        ...


class LeadWritePort(Protocol):
    """线索跟进写入能力（应由 sales 领域提供）。

    约定：实现方在**单个事务内**更新
    follow_up_history、sales_user_id、last_follow_up_at、status、updated_at。
    """

    async def append_follow_up(
        self,
        lead_id: str,
        *,
        entry: FollowUpEntry,
        status: str,
        operator_id: str,
        at: datetime,
    ) -> None: ...


class UnitOfWork(Protocol):
    """事务边界，由用例控制（docs/port-contract.md §2）。"""

    async def commit(self) -> None: ...

    async def rollback(self) -> None: ...


class PermissionRepository(Protocol):
    """RBAC：用户 → 角色 → 权限码。"""

    async def permissions_of(self, user_id: str) -> frozenset[str]: ...
