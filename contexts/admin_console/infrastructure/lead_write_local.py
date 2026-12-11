"""线索跟进写入适配器。

契约要求（docs/数据表调用说明_v0.5.md §1、§7）：
    后台的跨领域修改通过「已有业务服务或组长装配的适配器」完成，
    后台题目/线索/会话/文档「通过各自领域提供的管理能力和公共会话查询」。

因此长期方向是：由 sales_assistant 提供写入端口，后台只做适配。

当前状态：sales_assistant 仅有 README 与空 Router，尚无该能力。
这里提供两个适配器：

1. `UnavailableLeadWriteAdapter` —— 契约理想态。sales 未实现时调用会抛
   LeadWriteUnavailableError，接口返回 503 UPSTREAM_ERROR。
2. `LocalCrmLeadWriteAdapter` —— **临时**实现，直接写 crm_lead。
   仅用于联调演示，已在 PR 待裁决项 #1 中申请授权；sales 端口就绪后应删除。

装配位置：interface/dependencies.py，改为注入哪个适配器只需一行。
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from shared.infrastructure.db.models import CrmLead

from ..domain.error import LeadWriteUnavailableError
from ..domain.models import FollowUpEntry
from ..domain.rules import append_history


class UnavailableLeadWriteAdapter:
    """sales 领域尚未提供写入能力时的占位实现（符合契约）。"""

    async def append_follow_up(
        self,
        lead_id: str,
        *,
        entry: FollowUpEntry,
        status: str,
        operator_id: str,
        at: datetime,
    ) -> None:
        raise LeadWriteUnavailableError(
            "线索写入能力尚未接入：需 sales_assistant 提供管理端口"
        )


class LocalCrmLeadWriteAdapter:
    """临时适配器：在单个事务内写 crm_lead。

    更新字段（docs/数据表调用说明_v0.5.md §4）：
    follow_up_history、sales_user_id、last_follow_up_at、status、updated_at。

    并发保护：行锁重新读取后再追加，避免覆盖他人历史。
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def append_follow_up(
        self,
        lead_id: str,
        *,
        entry: FollowUpEntry,
        status: str,
        operator_id: str,
        at: datetime,
    ) -> None:
        row = (
            await self._session.execute(
                select(CrmLead).where(CrmLead.lead_id == lead_id).with_for_update()
            )
        ).scalar_one_or_none()
        if row is None:
            return

        history = append_history(list(row.follow_up_history or []), entry)
        await self._session.execute(
            update(CrmLead)
            .where(CrmLead.lead_id == lead_id)
            .values(
                follow_up_history=history,
                sales_user_id=operator_id,
                last_follow_up_at=at,
                status=status,
                updated_at=datetime.now(timezone.utc),
            )
        )
        await self._session.flush()
