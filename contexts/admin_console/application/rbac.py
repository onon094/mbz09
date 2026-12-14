"""角色与权限码管理用例（新管理后台「权限管理」页）。

设计取舍：
- 角色读写走 `sys_role*` 真实表；
- 权限码字典没有表（数据字典 v0.6 未含 sys_permission），用 `data/admin_runtime.json`
  登记中文名/分组，内置码的默认值来自 `application.authorize.PERMISSION_LABELS`；
- 删除权限码 = 从所有角色摘掉 + 字典标记 hidden，不物理删除（审计日志还要可读）。
"""

from __future__ import annotations

import re

from ..domain.error import InvalidFilterError, NotFoundError
from ..domain.ports import AuditLogPort
from .authorize import PERM_USER_READ, PERM_USER_WRITE, ensure_permission

#: 角色编码规则：小写字母开头，可含小写字母/数字/下划线
ROLE_CODE_PATTERN = re.compile(r"^[a-z][a-z0-9_]{1,49}$")
#: 权限码规则：`admin:模块:动作`，允许末段再带 `:own`
PERMISSION_CODE_PATTERN = re.compile(r"^admin:[a-z][a-z0-9_]*(:[a-z][a-z0-9_]*){1,2}$")


class ListRoleMatrix:
    """角色矩阵：角色 + 权限码 + 绑定人数。"""

    def __init__(self, repository) -> None:
        self._repository = repository

    async def execute(self, *, granted: frozenset[str]) -> list[dict]:
        ensure_permission(granted, PERM_USER_READ)
        return await self._repository.list_roles_with_counts()


class CreateRole:
    def __init__(self, repository, audit: AuditLogPort | None = None) -> None:
        self._repository = repository
        self._audit = audit

    async def execute(
        self, *, granted: frozenset[str], role_code: str, role_name: str, operator_id: str = ""
    ) -> dict:
        ensure_permission(granted, PERM_USER_WRITE)
        code = (role_code or "").strip()
        name = (role_name or "").strip()
        if not ROLE_CODE_PATTERN.match(code):
            raise InvalidFilterError("角色编码需小写字母开头，只含小写字母/数字/下划线")
        if not name:
            raise InvalidFilterError("角色名称不能为空")
        if await self._repository.role_by_code(code) is not None:
            raise InvalidFilterError("角色编码已存在")
        role_id = await self._repository.create_role(code, name[:100])
        if self._audit is not None and operator_id:
            await self._audit.append(
                operator_id=operator_id,
                action="role.create",
                target_type="sys_role",
                target_id=role_id,
                before=None,
                after={"role_code": code, "role_name": name},
            )
        return {"role_id": role_id, "role_code": code, "role_name": name}


class UpdateRole:
    def __init__(self, repository, audit: AuditLogPort | None = None) -> None:
        self._repository = repository
        self._audit = audit

    async def execute(
        self,
        *,
        granted: frozenset[str],
        role_id: str,
        role_code: str | None = None,
        role_name: str | None = None,
        operator_id: str = "",
    ) -> dict:
        ensure_permission(granted, PERM_USER_WRITE)
        if role_code is not None:
            role_code = role_code.strip()
            if not ROLE_CODE_PATTERN.match(role_code):
                raise InvalidFilterError("角色编码需小写字母开头，只含小写字母/数字/下划线")
            exists = await self._repository.role_by_code(role_code)
            if exists is not None and exists.role_id != role_id:
                raise InvalidFilterError("角色编码已被占用")
        if role_name is not None:
            role_name = role_name.strip()
            if not role_name:
                raise InvalidFilterError("角色名称不能为空")

        ok = await self._repository.update_role(
            role_id, role_code=role_code, role_name=(role_name or None)
        )
        if not ok:
            raise NotFoundError("角色不存在")
        if self._audit is not None and operator_id:
            await self._audit.append(
                operator_id=operator_id,
                action="role.update",
                target_type="sys_role",
                target_id=role_id,
                before=None,
                after={"role_code": role_code, "role_name": role_name},
            )
        return {"role_id": role_id, "role_code": role_code, "role_name": role_name}


class DeleteRole:
    """删除角色：仍被用户绑定时拒绝（避免把人变成「无角色」却没人发现）。"""

    def __init__(self, repository, audit: AuditLogPort | None = None) -> None:
        self._repository = repository
        self._audit = audit

    async def execute(
        self, *, granted: frozenset[str], role_id: str, operator_id: str = ""
    ) -> None:
        ensure_permission(granted, PERM_USER_WRITE)
        if await self._repository.role_user_count(role_id) > 0:
            raise InvalidFilterError("该角色下仍有用户，请先解绑后再删除")
        await self._repository.delete_role(role_id)
        if self._audit is not None and operator_id:
            await self._audit.append(
                operator_id=operator_id,
                action="role.delete",
                target_type="sys_role",
                target_id=role_id,
                before=None,
                after=None,
            )


class ListPermissions:
    def __init__(self, repository) -> None:
        self._repository = repository

    async def execute(self, *, granted: frozenset[str]) -> list[dict]:
        ensure_permission(granted, PERM_USER_READ)
        return self._repository.permission_catalog()


class PermissionTree:
    def __init__(self, repository) -> None:
        self._repository = repository

    async def execute(self, *, granted: frozenset[str]) -> dict:
        ensure_permission(granted, PERM_USER_READ)
        return self._repository.permission_tree()


class CreatePermission:
    def __init__(self, repository, audit: AuditLogPort | None = None) -> None:
        self._repository = repository
        self._audit = audit

    async def execute(
        self,
        *,
        granted: frozenset[str],
        code: str,
        label: str,
        group: str,
        operator_id: str = "",
    ) -> dict:
        ensure_permission(granted, PERM_USER_WRITE)
        code = (code or "").strip()
        if not PERMISSION_CODE_PATTERN.match(code):
            raise InvalidFilterError("权限码格式应为 admin:模块:动作（可带 :own）")
        if code in {row["code"] for row in self._repository.permission_catalog()}:
            raise InvalidFilterError("权限码已存在")
        self._repository.create_permission(code, (label or code).strip()[:100], (group or "自定义").strip()[:50])
        if self._audit is not None and operator_id:
            await self._audit.append(
                operator_id=operator_id,
                action="permission.create",
                target_type="permission",
                target_id=code,
                before=None,
                after={"label": label, "group": group},
            )
        return {"code": code, "label": label, "group": group}


class UpdatePermission:
    def __init__(self, repository, audit: AuditLogPort | None = None) -> None:
        self._repository = repository
        self._audit = audit

    async def execute(
        self,
        *,
        granted: frozenset[str],
        code: str,
        label: str | None = None,
        group: str | None = None,
        operator_id: str = "",
    ) -> dict:
        ensure_permission(granted, PERM_USER_WRITE)
        ok = self._repository.update_permission(
            code,
            label=(label or "").strip() or None,
            group=(group or "").strip() or None,
        )
        if not ok:
            raise NotFoundError("权限码不存在")
        if self._audit is not None and operator_id:
            await self._audit.append(
                operator_id=operator_id,
                action="permission.update",
                target_type="permission",
                target_id=code,
                before=None,
                after={"label": label, "group": group},
            )
        return {"code": code, "label": label, "group": group}


class DeletePermission:
    def __init__(self, repository, audit: AuditLogPort | None = None) -> None:
        self._repository = repository
        self._audit = audit

    async def execute(
        self, *, granted: frozenset[str], code: str, operator_id: str = ""
    ) -> None:
        ensure_permission(granted, PERM_USER_WRITE)
        if not code.startswith("admin:"):
            raise InvalidFilterError("只能删除 admin: 前缀的权限码")
        await self._repository.delete_permission(code)
        if self._audit is not None and operator_id:
            await self._audit.append(
                operator_id=operator_id,
                action="permission.delete",
                target_type="permission",
                target_id=code,
                before=None,
                after=None,
            )
