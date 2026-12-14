"""operation_log 读写（后台审计查询 + 写操作埋点）。

方案选择（对应《后台剩余工作清单》⑥「审计写入放哪」）：
采用**方案 A**——在 admin_console 的 infrastructure 直接写 operation_log。
理由：表与 Base 已在公共层就绪，后台写操作与审计在同一事务内提交，失败一起回滚，
不会出现「业务成功、审计丢失」；不需要等 api 层再次装配。

约束：
- before/after 只存**字段级差量**（如 {"status": "active"}），不写正文、口令、手机号；
- 写入与业务同一 session，由调用方控制 commit；
- append 只 flush 不 commit，保证与业务原子性。
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from shared.infrastructure.db.models import OperationLog, SysUser

from ..domain.models import AuditLogItem


class SqlAuditLogRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def append(
        self,
        *,
        operator_id: str,
        action: str,
        target_type: str,
        target_id: str,
        before: dict | None = None,
        after: dict | None = None,
    ) -> None:
        self._session.add(
            OperationLog(
                operator_id=operator_id,
                action=action,
                target_type=target_type,
                target_id=str(target_id)[:128],
                before=before,
                after=after,
            )
        )
        await self._session.flush()

    async def list_logs(
        self,
        *,
        operator_id: str | None,
        action: str | None,
        target_type: str | None,
        date_from: datetime | None,
        date_to: datetime | None,
        page: int,
        page_size: int,
    ) -> tuple[Sequence[AuditLogItem], int]:
        conditions = []
        if operator_id:
            conditions.append(OperationLog.operator_id == operator_id)
        if action:
            conditions.append(OperationLog.action == action)
        if target_type:
            conditions.append(OperationLog.target_type == target_type)
        if date_from is not None:
            conditions.append(OperationLog.created_at >= date_from)
        if date_to is not None:
            conditions.append(OperationLog.created_at <= date_to)

        total = (
            await self._session.execute(
                select(func.count(OperationLog.audit_id)).where(*conditions)
            )
        ).scalar_one()
        rows = (
            await self._session.execute(
                select(OperationLog, SysUser.display_name)
                .outerjoin(SysUser, SysUser.user_id == OperationLog.operator_id)
                .where(*conditions)
                .order_by(OperationLog.created_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        ).all()
        items = [
            AuditLogItem(
                audit_id=row[0].audit_id,
                operator_id=row[0].operator_id,
                action=row[0].action,
                target_type=row[0].target_type,
                target_id=row[0].target_id,
                before=row[0].before,
                after=row[0].after,
                created_at=row[0].created_at,
                operator_name=row[1],
            )
            for row in rows
        ]
        return items, int(total or 0)

    async def list_actions(self) -> list[str]:
        """出现过的动作清单（给审计页的筛选下拉用，按名字排序）。"""
        rows = await self._session.scalars(
            select(OperationLog.action).distinct().order_by(OperationLog.action)
        )
        return [item for item in rows.all() if item]
