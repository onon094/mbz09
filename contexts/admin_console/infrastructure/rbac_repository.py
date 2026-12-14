"""角色与权限码的后台写侧仓储（sys_role / sys_role_permission / sys_user_role）。

职责边界：
- 角色、角色-权限关系写 `sys_role*`（v0.5 冻结的四张身份表之一）；
- 权限码**字典**（中文名、分组）没有对应表，落在 `data/admin_runtime.json`
  （见 infrastructure/runtime_store.py 的限制说明）；
- 删除内置权限码不物理删字典，而是标记 hidden 并从所有角色上摘掉，
  避免历史审计日志里的 code 突然「不存在」。
"""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from shared.infrastructure.db.models import SysRole, SysRolePermission, SysUserRole

from ..application.authorize import ALL_PERMISSIONS, PERMISSION_LABELS
from .runtime_store import STORE


class SqlRbacAdminRepository:
    """角色 / 权限码读写。"""

    def __init__(self, session: AsyncSession, store=STORE) -> None:
        self._session = session
        self._store = store

    # ---------------------------------------------------------------- 角色
    async def list_roles_with_counts(self) -> list[dict]:
        """角色矩阵：角色 + 权限码 + 绑定人数（一次查完，避免 N+1）。"""
        roles = (await self._session.scalars(select(SysRole).order_by(SysRole.role_code))).all()
        perms = (
            await self._session.execute(
                select(SysRolePermission.role_id, SysRolePermission.permission_code)
            )
        ).all()
        counts = dict(
            (
                await self._session.execute(
                    select(SysUserRole.role_id, func.count(SysUserRole.user_id)).group_by(
                        SysUserRole.role_id
                    )
                )
            ).all()
        )

        by_role: dict[str, list[str]] = {}
        for role_id, code in perms:
            by_role.setdefault(role_id, []).append(code)

        return [
            {
                "role_id": role.role_id,
                "role_code": role.role_code,
                "role_name": role.role_name,
                "permissions": sorted(by_role.get(role.role_id, [])),
                "user_count": int(counts.get(role.role_id, 0)),
            }
            for role in roles
        ]

    async def role_by_code(self, role_code: str) -> SysRole | None:
        return await self._session.scalar(
            select(SysRole).where(SysRole.role_code == role_code)
        )

    async def create_role(self, role_code: str, role_name: str) -> str:
        role = SysRole(role_code=role_code, role_name=role_name)
        self._session.add(role)
        await self._session.flush()
        return role.role_id

    async def update_role(
        self, role_id: str, *, role_code: str | None = None, role_name: str | None = None
    ) -> bool:
        role = await self._session.get(SysRole, role_id)
        if role is None:
            return False
        if role_code:
            role.role_code = role_code
        if role_name:
            role.role_name = role_name
        await self._session.flush()
        return True

    async def delete_role(self, role_id: str) -> None:
        await self._session.execute(
            delete(SysRolePermission).where(SysRolePermission.role_id == role_id)
        )
        role = await self._session.get(SysRole, role_id)
        if role is not None:
            await self._session.delete(role)
        await self._session.flush()

    async def role_user_count(self, role_id: str) -> int:
        return int(
            await self._session.scalar(
                select(func.count(SysUserRole.user_id)).where(SysUserRole.role_id == role_id)
            )
            or 0
        )

    # ---------------------------------------------------------------- 权限码字典
    def permission_catalog(self) -> list[dict]:
        """内置权限码 + 自定义权限码 - 隐藏项，按分组排序返回。"""
        state = self._store.permissions()
        overrides = state.get("overrides") if isinstance(state.get("overrides"), dict) else {}
        custom = state.get("custom") if isinstance(state.get("custom"), dict) else {}
        hidden = set(state.get("hidden") or [])

        rows: dict[str, dict] = {}
        for code in ALL_PERMISSIONS:
            label, group = PERMISSION_LABELS.get(code, (code, "其他"))
            rows[code] = {"code": code, "label": label, "group": group, "builtin": True}
        for code, meta in custom.items():
            if not isinstance(meta, dict):
                continue
            rows[code] = {
                "code": code,
                "label": str(meta.get("label") or code),
                "group": str(meta.get("group") or "自定义"),
                "builtin": False,
            }
        for code, meta in overrides.items():
            if code in rows and isinstance(meta, dict):
                rows[code]["label"] = str(meta.get("label") or rows[code]["label"])
                rows[code]["group"] = str(meta.get("group") or rows[code]["group"])

        return sorted(
            (row for code, row in rows.items() if code not in hidden),
            key=lambda row: (row["group"], row["code"]),
        )

    def permission_tree(self) -> dict:
        """把权限码聚成两层的树：分组（module）→ 权限（resource）。

        前端 el-tree 用 `key` 作 node-key，叶子 key 必须是权限码本身，
        否则「已勾选的权限」无法回填。
        """
        groups: dict[str, list[dict]] = {}
        for row in self.permission_catalog():
            groups.setdefault(row["group"], []).append(row)

        children = [
            {
                "key": f"group:{group}",
                "label": group,
                "level": "module",
                "children": [
                    {
                        "key": item["code"],
                        "code": item["code"],
                        "label": item["label"],
                        "level": "resource",
                    }
                    for item in sorted(items, key=lambda entry: entry["code"])
                ],
            }
            for group, items in sorted(groups.items())
        ]
        return {
            "key": "root",
            "label": "全部权限",
            "level": "module",
            "children": children,
        }

    def create_permission(self, code: str, label: str, group: str) -> None:
        state = self._store.permissions()
        custom = state.get("custom") if isinstance(state.get("custom"), dict) else {}
        custom[code] = {"label": label, "group": group}
        state["custom"] = custom
        hidden = [item for item in (state.get("hidden") or []) if item != code]
        state["hidden"] = hidden
        self._store.save_permissions(state)

    def update_permission(self, code: str, *, label: str | None, group: str | None) -> bool:
        state = self._store.permissions()
        known = {row["code"] for row in self.permission_catalog()}
        if code not in known:
            return False
        overrides = state.get("overrides") if isinstance(state.get("overrides"), dict) else {}
        current = overrides.get(code) if isinstance(overrides.get(code), dict) else {}
        if label:
            current["label"] = label
        if group:
            current["group"] = group
        overrides[code] = current
        state["overrides"] = overrides
        self._store.save_permissions(state)
        return True

    async def delete_permission(self, code: str) -> None:
        """删除权限码：从所有角色上摘掉，并标记 hidden（字典不物理删）。"""
        state = self._store.permissions()
        custom = state.get("custom") if isinstance(state.get("custom"), dict) else {}
        custom.pop(code, None)
        state["custom"] = custom
        hidden = set(state.get("hidden") or [])
        hidden.add(code)
        state["hidden"] = sorted(hidden)
        self._store.save_permissions(state)

        await self._session.execute(
            delete(SysRolePermission).where(SysRolePermission.permission_code == code)
        )
        await self._session.flush()

    async def permission_codes_in_use(self) -> Sequence[str]:
        rows = await self._session.scalars(select(SysRolePermission.permission_code).distinct())
        return list(rows.all())
