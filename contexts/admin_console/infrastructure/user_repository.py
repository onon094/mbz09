"""用户与角色管理仓储（ManageUsers）。

写入范围（docs/数据表调用说明_v0.5.md §1）：
sys_user / sys_role / sys_user_role / sys_role_permission 归组员4。
不新增表、不改字段。
"""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from shared.infrastructure.db.models import (
    SysRole,
    SysRolePermission,
    SysUser,
    SysUserRole,
)

from ..domain.error import UserInUseError
from ..domain.models import AdminUserSummary, RoleSummary
from ..domain.rules import mask_phone


class SqlUserAdminRepository:
    """后台用户/角色读写。"""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    # ---------------------------------------------------------------- 读
    async def list_users(
        self,
        *,
        keyword: str | None,
        status: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[AdminUserSummary], int]:
        conditions = []
        if status:
            conditions.append(SysUser.status == status)
        if keyword:
            like = f"%{keyword}%"
            conditions.append(
                or_(
                    SysUser.username.ilike(like),
                    SysUser.display_name.ilike(like),
                )
            )

        total = (
            await self._session.execute(
                select(func.count(SysUser.user_id)).where(*conditions)
            )
        ).scalar_one()

        stmt = (
            select(SysUser)
            .where(*conditions)
            .order_by(SysUser.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        users = (await self._session.execute(stmt)).scalars().all()
        if not users:
            return [], int(total or 0)

        ids = [u.user_id for u in users]
        role_rows = (
            await self._session.execute(
                select(SysUserRole.user_id, SysRole.role_code)
                .join(SysRole, SysRole.role_id == SysUserRole.role_id)
                .where(SysUserRole.user_id.in_(ids))
            )
        ).all()
        roles: dict[str, list[str]] = {}
        for user_id, role_code in role_rows:
            roles.setdefault(user_id, []).append(role_code)

        items = [
            AdminUserSummary(
                user_id=u.user_id,
                username=u.username,
                display_name=u.display_name,
                phone_masked=mask_phone(u.phone),
                status=u.status,
                created_at=u.created_at,
                role_codes=tuple(sorted(roles.get(u.user_id, []))),
            )
            for u in users
        ]
        return items, int(total or 0)

    async def get_user(self, user_id: str) -> AdminUserSummary | None:
        user = await self._session.get(SysUser, user_id)
        if user is None:
            return None
        codes = (
            await self._session.execute(
                select(SysRole.role_code)
                .join(SysUserRole, SysUserRole.role_id == SysRole.role_id)
                .where(SysUserRole.user_id == user_id)
            )
        ).scalars().all()
        return AdminUserSummary(
            user_id=user.user_id,
            username=user.username,
            display_name=user.display_name,
            phone_masked=mask_phone(user.phone),
            status=user.status,
            created_at=user.created_at,
            role_codes=tuple(sorted(codes)),
        )

    async def list_roles(self) -> Sequence[RoleSummary]:
        roles = (await self._session.execute(select(SysRole))).scalars().all()
        perms = (
            await self._session.execute(
                select(SysRolePermission.role_id, SysRolePermission.permission_code)
            )
        ).all()
        grouped: dict[str, list[str]] = {}
        for role_id, code in perms:
            grouped.setdefault(role_id, []).append(code)
        return [
            RoleSummary(
                role_id=r.role_id,
                role_code=r.role_code,
                role_name=r.role_name,
                permissions=tuple(sorted(grouped.get(r.role_id, []))),
            )
            for r in roles
        ]

    async def known_role_codes(self) -> frozenset[str]:
        codes = (await self._session.execute(select(SysRole.role_code))).scalars().all()
        return frozenset(codes)

    async def get_role(self, role_id: str) -> RoleSummary | None:
        role = await self._session.get(SysRole, role_id)
        if role is None:
            # 允许用 role_code 直接定位，便于前端少存一层映射
            role = await self._session.scalar(
                select(SysRole).where(SysRole.role_code == role_id)
            )
        if role is None:
            return None
        perms = (
            await self._session.execute(
                select(SysRolePermission.permission_code).where(
                    SysRolePermission.role_id == role.role_id
                )
            )
        ).scalars().all()
        return RoleSummary(
            role_id=role.role_id,
            role_code=role.role_code,
            role_name=role.role_name,
            permissions=tuple(sorted(perms)),
        )

    async def known_permission_codes(self) -> frozenset[str]:
        from ..application.authorize import ALL_PERMISSIONS

        return frozenset(ALL_PERMISSIONS)

    async def username_exists(self, username: str) -> bool:
        found = await self._session.scalar(
            select(SysUser.user_id).where(SysUser.username == username)
        )
        return found is not None

    # ---------------------------------------------------------------- 写
    async def update_status(self, user_id: str, status: str) -> None:
        await self._session.execute(
            update(SysUser).where(SysUser.user_id == user_id).values(status=status)
        )
        await self._session.flush()

    async def replace_roles(self, user_id: str, role_codes: Sequence[str]) -> None:
        """整份替换用户角色（幂等）。"""
        if not role_codes:
            await self._session.execute(
                delete(SysUserRole).where(SysUserRole.user_id == user_id)
            )
            await self._session.flush()
            return

        role_ids = dict(
            (
                await self._session.execute(
                    select(SysRole.role_code, SysRole.role_id).where(
                        SysRole.role_code.in_(list(role_codes))
                    )
                )
            ).all()
        )

        await self._session.execute(
            delete(SysUserRole).where(SysUserRole.user_id == user_id)
        )
        for code in role_codes:
            role_id = role_ids.get(code)
            if role_id is None:
                continue
            self._session.add(SysUserRole(user_id=user_id, role_id=role_id))
        await self._session.flush()

    async def create_user(
        self,
        *,
        username: str,
        display_name: str | None,
        password_hash: str | None,
        role_codes: Sequence[str],
        phone: str | None = None,
        status: str = "active",
    ) -> str:
        user = SysUser(
            username=username,
            display_name=display_name,
            password_hash=password_hash,
            phone=phone,
            status=status,
        )
        self._session.add(user)
        await self._session.flush()
        if role_codes:
            await self.replace_roles(user.user_id, role_codes)
        return user.user_id

    async def update_profile(
        self,
        user_id: str,
        *,
        username: str | None = None,
        display_name: str | None = None,
        phone: str | None = None,
    ) -> None:
        """改资料（用户名 / 昵称 / 手机号）。password_hash 不在这里改。"""
        values: dict = {}
        if username is not None:
            values["username"] = username
        if display_name is not None:
            values["display_name"] = display_name
        if phone is not None:
            values["phone"] = phone
        if not values:
            return
        await self._session.execute(
            update(SysUser).where(SysUser.user_id == user_id).values(**values)
        )
        await self._session.flush()

    async def set_password(self, user_id: str, password_hash: str) -> None:
        """重置密码：只写 hash，绝不落明文。"""
        await self._session.execute(
            update(SysUser).where(SysUser.user_id == user_id).values(password_hash=password_hash)
        )
        await self._session.flush()

    async def delete_user(self, user_id: str) -> None:
        """物理删除用户及其角色绑定。

        operation_log.operator_id / crm_lead.sales_user_id 有外键约束，
        有历史操作的账号不允许删除（由数据库拒绝），避免审计链断裂。
        """
        try:
            await self._session.execute(
                delete(SysUserRole).where(SysUserRole.user_id == user_id)
            )
            await self._session.execute(delete(SysUser).where(SysUser.user_id == user_id))
            await self._session.flush()
        except IntegrityError as exc:
            # 外键拒绝是正常业务结果：账号已有练习、会话、线索或操作日志。
            # 不能把数据库原始错误抛成 500；路由层收到 AdminError 后会统一 rollback。
            raise UserInUseError("该账号存在业务数据或操作记录，无法删除，请改为禁用") from exc

    async def replace_role_permissions(
        self, role_id: str, permission_codes: Sequence[str]
    ) -> None:
        """整份替换角色权限码（幂等）。"""
        await self._session.execute(
            delete(SysRolePermission).where(SysRolePermission.role_id == role_id)
        )
        for code in permission_codes:
            self._session.add(
                SysRolePermission(role_id=role_id, permission_code=code)
            )
        await self._session.flush()
