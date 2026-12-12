"""ManageUsers 用例：用户列表 / 改状态 / 分配角色 / 角色列表。

依据 admin_console/README.md 的「用户与权限」职责，以及
docs/数据表调用说明_v0.5.md §1（sys_* 四表写入归组员4）。

状态值限定 active / disabled（与 SysUser.status 的既有取值保持一致）。
"""

from __future__ import annotations

from ..domain.error import InvalidFilterError, NotFoundError
from ..domain.models import AdminUserSummary, PageResult, RoleSummary
from ..domain.ports import UserAdminPort
from .authorize import PERM_USER_READ, PERM_USER_WRITE, ensure_permission
from .config import DEFAULT_CONFIG, AdminConfig

ALLOWED_USER_STATUS = ("active", "disabled")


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

    def __init__(self, repository: UserAdminPort) -> None:
        self._repository = repository

    async def execute(
        self, *, granted: frozenset[str], user_id: str, status: str
    ) -> AdminUserSummary:
        ensure_permission(granted, PERM_USER_WRITE)
        if status not in ALLOWED_USER_STATUS:
            raise InvalidFilterError("status 只能是 active 或 disabled")
        if await self._repository.get_user(user_id) is None:
            raise NotFoundError("用户不存在")
        await self._repository.update_status(user_id, status)
        user = await self._repository.get_user(user_id)
        assert user is not None
        return user


class AssignUserRoles:
    """整份替换用户角色（幂等）。"""

    def __init__(self, repository: UserAdminPort) -> None:
        self._repository = repository

    async def execute(
        self, *, granted: frozenset[str], user_id: str, role_codes: list[str]
    ) -> AdminUserSummary:
        ensure_permission(granted, PERM_USER_WRITE)
        if await self._repository.get_user(user_id) is None:
            raise NotFoundError("用户不存在")

        known = await self._repository.known_role_codes()
        unknown = [c for c in role_codes if c not in known]
        if unknown:
            raise InvalidFilterError(f"角色不存在：{', '.join(sorted(unknown))}")

        await self._repository.replace_roles(user_id, role_codes)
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
