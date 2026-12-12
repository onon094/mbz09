"""组长批准的后台跟进适配器；同一用例事务内写历史和脱敏审计。"""

from sqlalchemy import select, update

from shared.common.exception.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ValidationError,
)
from shared.common.util.data import iso8601, utc_now
from shared.infrastructure.db.models import (
    CrmLead,
    OperationLog,
    SysRolePermission,
    SysUser,
    SysUserRole,
)


class AuditedLeadWriter:
    def __init__(self, session):
        self.session = session

    async def append_follow_up(self, lead_id, *, entry, status, operator_id, at):
        user = await self.session.get(SysUser, operator_id)
        granted = await self.session.scalar(
            select(SysRolePermission.permission_code)
            .join(SysUserRole, SysUserRole.role_id == SysRolePermission.role_id)
            .where(
                SysUserRole.user_id == operator_id,
                SysRolePermission.permission_code == "admin:lead:follow",
            )
        )
        if user is None or user.status != "active" or not granted:
            raise ForbiddenError()
        if (
            status not in {"new", "contacted", "converted", "closed"}
            or entry.sales_user_id != operator_id
        ):
            raise ValidationError("跟进参数无效")
        row = await self.session.scalar(
            select(CrmLead)
            .where(CrmLead.lead_id == lead_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if row is None:
            raise NotFoundError()
        old = list(row.follow_up_history or [])
        if any(x.get("follow_up_id") == entry.follow_up_id for x in old):
            return
        history = old + [
            {
                "follow_up_id": entry.follow_up_id,
                "sales_user_id": operator_id,
                "content": entry.content,
                "created_at": iso8601(at),
            }
        ]
        before = {"status": row.status, "follow_up_count": len(old)}
        result = await self.session.execute(
            update(CrmLead)
            .where(CrmLead.lead_id == lead_id, CrmLead.follow_up_history == old)
            .values(
                follow_up_history=history,
                sales_user_id=operator_id,
                last_follow_up_at=at,
                status=status,
                updated_at=utc_now(),
            )
            .execution_options(synchronize_session=False)
        )
        if result.rowcount != 1:
            raise ConflictError("跟进发生并发修改，请重试")
        self.session.add(
            OperationLog(
                operator_id=operator_id,
                action="lead.follow_up",
                target_type="crm_lead",
                target_id=lead_id,
                before=before,
                after={
                    "status": status,
                    "follow_up_count": len(history),
                    "follow_up_id": entry.follow_up_id,
                },
            )
        )
        await self.session.flush()
