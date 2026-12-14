"""ManageUsers 用例：用户列表 / 改状态 / 分配角色 / 角色列表。

依据 admin_console/README.md 的「用户与权限」职责，以及
docs/数据表调用说明_v0.5.md §1（sys_* 四表写入归组员4）。

状态值限定 active / disabled（与 SysUser.status 的既有取值保持一致）。
"""

from __future__ import annotations

import re

from shared.infrastructure.security.tokens import hash_password

from ..domain.error import InvalidFilterError, NotFoundError
from ..domain.models import AdminUserSummary, PageResult, RoleSummary
from ..domain.ports import AuditLogPort, UserAdminPort
from .authorize import ALL_PERMISSIONS, PERM_USER_READ, PERM_USER_WRITE, ensure_permission
from .config import DEFAULT_CONFIG, AdminConfig

#: 自建权限码格式：`admin:<模块>:<动作>`，沿用内置码的三段风格，
#: `admin:not-exist` 这类两段写法视为手误直接拒绝。
CUSTOM_PERMISSION_PATTERN = re.compile(r"^admin:[a-z0-9_\-]+:[a-z0-9_\-]+$")

ALLOWED_USER_STATUS = ("active", "disabled")
USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_.@-]{3,100}$")
MIN_PASSWORD_LEN = 8


class ListUsers:
    """后台用户列表（不返回任何凭证字段）。"""

    def __init__(
        self, repository: UserAdminPort, config: AdminConfig = DEFAULT_CONFIG
    ) -> None:
        self._repository = repository
        self._config = config

    async def execute(
        self,
        *,
        granted: frozenset[str],
        keyword: str | None = None,
        status: str | None = None,
        page: int = 1,
        page_size: int | None = None,
    ) -> PageResult:
        ensure_permission(granted, PERM_USER_READ)
        if status is not None and status not in ALLOWED_USER_STATUS:
            raise InvalidFilterError("status 只能是 active 或 disabled")

        size = page_size or self._config.default_page_size
        size = max(1, min(size, self._config.max_page_size))
        items, total = await self._repository.list_users(
            keyword=keyword, status=status, page=page, page_size=size
        )
        return PageResult(items=tuple(items), page=page, page_size=size, total=total)


class UpdateUserStatus:
    """启用 / 禁用用户。"""

    def __init__(self, repository: UserAdminPort, audit: AuditLogPort | None = None) -> None:
        self._repository = repository
        self._audit = audit

    async def execute(
        self,
        *,
        granted: frozenset[str],
        user_id: str,
        status: str,
        operator_id: str = "",
    ) -> AdminUserSummary:
        ensure_permission(granted, PERM_USER_WRITE)
        if status not in ALLOWED_USER_STATUS:
            raise InvalidFilterError("status 只能是 active 或 disabled")
        before = await self._repository.get_user(user_id)
        if before is None:
            raise NotFoundError("用户不存在")
        await self._repository.update_status(user_id, status)
        if self._audit is not None and operator_id:
            await self._audit.append(
                operator_id=operator_id,
                action="user.status.update",
                target_type="sys_user",
                target_id=user_id,
                before={"status": before.status},
                after={"status": status},
            )
        user = await self._repository.get_user(user_id)
        assert user is not None
        return user


class AssignUserRoles:
    """整份替换用户角色（幂等）。"""

    def __init__(self, repository: UserAdminPort, audit: AuditLogPort | None = None) -> None:
        self._repository = repository
        self._audit = audit

    async def execute(
        self,
        *,
        granted: frozenset[str],
        user_id: str,
        role_codes: list[str],
        operator_id: str = "",
    ) -> AdminUserSummary:
        ensure_permission(granted, PERM_USER_WRITE)
        before = await self._repository.get_user(user_id)
        if before is None:
            raise NotFoundError("用户不存在")

        known = await self._repository.known_role_codes()
        unknown = [c for c in role_codes if c not in known]
        if unknown:
            raise InvalidFilterError(f"角色不存在：{', '.join(sorted(unknown))}")

        await self._repository.replace_roles(user_id, role_codes)
        if self._audit is not None and operator_id:
            await self._audit.append(
                operator_id=operator_id,
                action="user.roles.replace",
                target_type="sys_user",
                target_id=user_id,
                before={"roles": list(before.role_codes)},
                after={"roles": list(role_codes)},
            )
        user = await self._repository.get_user(user_id)
        assert user is not None
        return user


class ListRoles:
    """角色与权限码列表（供授权页使用）。"""

    def __init__(self, repository: UserAdminPort) -> None:
        self._repository = repository

    async def execute(self, *, granted: frozenset[str]) -> tuple[RoleSummary, ...]:
        ensure_permission(granted, PERM_USER_READ)
        return tuple(await self._repository.list_roles())


class CreateUser:
    """后台创建账号（本地账号体系，不写外部平台）。"""

    def __init__(self, repository: UserAdminPort, audit: AuditLogPort | None = None) -> None:
        self._repository = repository
        self._audit = audit

    async def execute(
        self,
        *,
        granted: frozenset[str],
        operator_id: str,
        username: str,
        password: str,
        display_name: str | None = None,
        role_codes: list[str] | None = None,
        phone: str | None = None,
        status: str = "active",
    ) -> AdminUserSummary:
        ensure_permission(granted, PERM_USER_WRITE)
        username = (username or "").strip()
        if not USERNAME_PATTERN.match(username):
            raise InvalidFilterError("用户名需 3-100 位，仅允许字母/数字/_.@-")
        if len(password or "") < MIN_PASSWORD_LEN:
            raise InvalidFilterError(f"口令至少 {MIN_PASSWORD_LEN} 位")
        if await self._repository.username_exists(username):
            raise InvalidFilterError("用户名已存在")

        role_codes = list(role_codes or [])
        if role_codes:
            known = await self._repository.known_role_codes()
            unknown = [c for c in role_codes if c not in known]
            if unknown:
                raise InvalidFilterError(f"角色不存在：{', '.join(sorted(unknown))}")

        if status not in ALLOWED_USER_STATUS:
            raise InvalidFilterError("status 只能是 active 或 disabled")
        user_id = await self._repository.create_user(
            username=username,
            display_name=(display_name or "").strip() or None,
            password_hash=hash_password(password),
            role_codes=role_codes,
            phone=(phone or "").strip() or None,
            status=status,
        )
        if self._audit is not None:
            await self._audit.append(
                operator_id=operator_id,
                action="user.create",
                target_type="sys_user",
                target_id=user_id,
                before=None,
                after={"username": username, "roles": role_codes},
            )
        user = await self._repository.get_user(user_id)
        assert user is not None
        return user


class DeleteUser:
    """删除账号；禁止删除自己（避免把自己锁在后台之外）。"""

    def __init__(self, repository: UserAdminPort, audit: AuditLogPort | None = None) -> None:
        self._repository = repository
        self._audit = audit

    async def execute(
        self, *, granted: frozenset[str], operator_id: str, user_id: str
    ) -> None:
        ensure_permission(granted, PERM_USER_WRITE)
        if operator_id and operator_id == user_id:
            raise InvalidFilterError("不能删除当前登录账号")
        user = await self._repository.get_user(user_id)
        if user is None:
            raise NotFoundError("用户不存在")
        await self._repository.delete_user(user_id)
        if self._audit is not None:
            await self._audit.append(
                operator_id=operator_id,
                action="user.delete",
                target_type="sys_user",
                target_id=user_id,
                before={"username": user.username, "status": user.status},
                after=None,
            )


class ReplaceRolePermissions:
    """整份替换角色权限码（幂等，PUT 语义）。"""

    def __init__(self, repository: UserAdminPort, audit: AuditLogPort | None = None) -> None:
        self._repository = repository
        self._audit = audit

    async def execute(
        self,
        *,
        granted: frozenset[str],
        operator_id: str,
        role_id: str,
        permission_codes: list[str],
    ) -> RoleSummary:
        ensure_permission(granted, PERM_USER_WRITE)
        role = await self._repository.get_role(role_id)
        if role is None:
            raise NotFoundError("角色不存在")
        # 已知码来自内置字典；自建权限码必须符合 `admin:模块:动作` 三段格式
        # （新后台「权限码管理」允许自建，所以不能只认死字典，也不能放过纯手误）。
        unknown = [
            c
            for c in permission_codes
            if c not in ALL_PERMISSIONS and not CUSTOM_PERMISSION_PATTERN.match(str(c))
        ]
        if unknown:
            raise InvalidFilterError(f"未知权限码：{', '.join(sorted(unknown))}")
        if role.role_code == "admin" and "admin:user:write" not in permission_codes:
            # 防呆：把 admin 的写权限摘掉后再没人能改回来
            raise InvalidFilterError("admin 角色必须保留 admin:user:write")

        await self._repository.replace_role_permissions(role.role_id, permission_codes)
        if self._audit is not None:
            await self._audit.append(
                operator_id=operator_id,
                action="role.permissions.replace",
                target_type="sys_role",
                target_id=role.role_id,
                before={"permissions": list(role.permissions)},
                after={"permissions": list(permission_codes)},
            )
        updated = await self._repository.get_role(role.role_id)
        assert updated is not None
        return updated


class UpdateUser:
    """改账号资料（用户名 / 昵称 / 手机号）。

    不在这里改密码 —— 密码走 `ResetUserPassword`，避免「改资料」顺手把口令重置了。
    """

    def __init__(self, repository: UserAdminPort, audit: AuditLogPort | None = None) -> None:
        self._repository = repository
        self._audit = audit

    async def execute(
        self,
        *,
        granted: frozenset[str],
        operator_id: str,
        user_id: str,
        username: str | None = None,
        display_name: str | None = None,
        phone: str | None = None,
    ) -> AdminUserSummary:
        ensure_permission(granted, PERM_USER_WRITE)
        before = await self._repository.get_user(user_id)
        if before is None:
            raise NotFoundError("用户不存在")

        if username is not None:
            username = username.strip()
            if not USERNAME_PATTERN.match(username):
                raise InvalidFilterError("用户名需 3-100 位，仅允许字母/数字/_.@-")
            if username != before.username and await self._repository.username_exists(username):
                raise InvalidFilterError("用户名已存在")

        clean_display = None
        if display_name is not None:
            clean_display = display_name.strip() or None
        clean_phone = None
        if phone is not None:
            clean_phone = phone.strip() or None

        await self._repository.update_profile(
            user_id,
            username=username,
            display_name=clean_display,
            phone=clean_phone,
        )
        if self._audit is not None:
            await self._audit.append(
                operator_id=operator_id,
                action="user.update",
                target_type="sys_user",
                target_id=user_id,
                before={"username": before.username, "display_name": before.display_name},
                after={"username": username, "display_name": display_name},
            )
        updated = await self._repository.get_user(user_id)
        assert updated is not None
        return updated


class ResetUserPassword:
    """管理员重置口令（只写 hash）。

    二次确认与「重置后通知本人」由前端/流程负责，这里只做最小权限与长度校验。
    """

    def __init__(self, repository: UserAdminPort, audit: AuditLogPort | None = None) -> None:
        self._repository = repository
        self._audit = audit

    async def execute(
        self,
        *,
        granted: frozenset[str],
        operator_id: str,
        user_id: str,
        password: str,
    ) -> None:
        ensure_permission(granted, PERM_USER_WRITE)
        if len(password or "") < MIN_PASSWORD_LEN:
            raise InvalidFilterError(f"口令至少 {MIN_PASSWORD_LEN} 位")
        user = await self._repository.get_user(user_id)
        if user is None:
            raise NotFoundError("用户不存在")
        await self._repository.set_password(user_id, hash_password(password))
        if self._audit is not None:
            await self._audit.append(
                operator_id=operator_id,
                action="user.reset_password",
                target_type="sys_user",
                target_id=user_id,
                before=None,
                after={"username": user.username},
            )
