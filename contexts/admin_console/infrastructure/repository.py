"""只读仓储 + RBAC。

遵循 docs/port-contract.md §2：
- Repository 接收 AsyncSession，返回领域对象
- 只 flush，不 commit（事务由用例通过 UnitOfWork 控制）
"""

from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from shared.infrastructure.db.models import (
    CrmLead,
    SysRolePermission,
    SysUserRole,
)

from ..domain.models import LeadRecord, LeadSummary
from ..domain.rules import mask_phone


class SqlLeadReadRepository:
    """crm_lead 只读（后台按权限访问）。"""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_leads(
        self,
        *,
        status: str | None,
        keyword: str | None,
        page: int,
        page_size: int,
        source: str | None = None,
        category_id: str | None = None,
        vip_registered: bool | None = None,
    ) -> tuple[list[LeadSummary], int]:
        conditions = []
        if status:
            conditions.append(CrmLead.status == status)
        if source:
            conditions.append(CrmLead.source == source)
        if category_id:
            conditions.append(CrmLead.category_id == category_id)
        if vip_registered is not None:
            conditions.append(CrmLead.vip_registered.is_(vip_registered))
        if keyword:
            like = f"%{keyword}%"
            conditions.append(
                or_(
                    CrmLead.name.ilike(like),
                    CrmLead.phone.ilike(like),
                    CrmLead.contact.ilike(like),
                )
            )

        total = (
            await self._session.execute(
                select(func.count(CrmLead.lead_id)).where(*conditions)
            )
        ).scalar_one()

        stmt = (
            select(CrmLead)
            .where(*conditions)
            .order_by(CrmLead.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = (await self._session.execute(stmt)).scalars().all()
        items = [
            LeadSummary(
                lead_id=row.lead_id,
                name=row.name,
                phone_masked=mask_phone(row.phone),
                course_id=row.course_id,
                category_id=row.category_id,
                source=row.source,
                status=row.status,
                vip_registered=row.vip_registered,
                sales_user_id=row.sales_user_id,
                last_follow_up_at=row.last_follow_up_at,
                created_at=row.created_at,
            )
            for row in rows
        ]
        return items, int(total or 0)

    async def get_lead(self, lead_id: str) -> LeadRecord | None:
        row = (
            await self._session.execute(select(CrmLead).where(CrmLead.lead_id == lead_id))
        ).scalar_one_or_none()
        if row is None:
            return None
        return LeadRecord(
            lead_id=row.lead_id,
            name=row.name,
            phone=row.phone,
            contact=row.contact,
            course_id=row.course_id,
            category_id=row.category_id,
            source=row.source,
            status=row.status,
            vip_registered=row.vip_registered,
            remark=row.remark,
            sales_user_id=row.sales_user_id,
            conversation_id=row.conversation_id,
            last_follow_up_at=row.last_follow_up_at,
            created_at=row.created_at,
            updated_at=row.updated_at,
            follow_up_history=list(row.follow_up_history or []),
        )


class SqlPermissionRepository:
    """RBAC：用户 → 角色 → 权限码。"""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def permissions_of(self, user_id: str) -> frozenset[str]:
        stmt = (
            select(SysRolePermission.permission_code)
            .join(SysUserRole, SysUserRole.role_id == SysRolePermission.role_id)
            .where(SysUserRole.user_id == user_id)
        )
        codes = (await self._session.execute(stmt)).scalars().all()
        return frozenset(codes)
