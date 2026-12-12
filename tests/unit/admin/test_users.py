"""ManageUsers 用例测试（用户列表 / 改状态 / 分配角色 / 角色列表）。"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

import pytest

from contexts.admin_console.application.authorize import PERM_USER_READ, PERM_USER_WRITE
from contexts.admin_console.application.users import (
    AssignUserRoles,
    ListRoles,
    ListUsers,
    UpdateUserStatus,
)
from contexts.admin_console.domain.error import (
    InvalidFilterError,
    NotFoundError,
    PermissionDeniedError,
)
from contexts.admin_console.domain.models import AdminUserSummary, RoleSummary

NOW = datetime(2026, 12, 12, 8, 0, tzinfo=timezone.utc)


def _user(status: str = "active", roles: tuple[str, ...] = ()) -> AdminUserSummary:
    return AdminUserSummary(
        user_id="u1",
        username="admin",
        display_name="管理员",
        phone_masked="138****0000",
        status=status,
        created_at=NOW,
        role_codes=roles,
    )


class FakeUserRepo:
    def __init__(self) -> None:
        self.status_calls: list[tuple] = []
        self.role_calls: list[tuple] = []
        self._roles = frozenset({"admin", "kb_admin"})

    async def list_users(self, *, keyword, status, page, page_size):
        return [_user()], 1

    async def get_user(self, user_id):
        return _user() if user_id == "u1" else None

    async def update_status(self, user_id, status):
        self.status_calls.append((user_id, status))

    async def replace_roles(self, user_id, role_codes):
        self.role_calls.append((user_id, list(role_codes)))

    async def list_roles(self):
        return [
            RoleSummary(
                role_id="r1",
                role_code="admin",
                role_name="管理员",
                permissions=("admin:lead:read",),
            )
        ]

    async def known_role_codes(self):
        return self._roles


# ---------------------------------------------------------------- 列表
def test_list_users_requires_permission() -> None:
    with pytest.raises(PermissionDeniedError):
        asyncio.run(ListUsers(FakeUserRepo()).execute(granted=frozenset()))


def test_list_users_ok() -> None:
    page = asyncio.run(
        ListUsers(FakeUserRepo()).execute(granted=frozenset({PERM_USER_READ}))
    )
    assert page.total == 1
    assert page.items[0].username == "admin"


def test_list_users_rejects_unknown_status() -> None:
    with pytest.raises(InvalidFilterError):
        asyncio.run(
            ListUsers(FakeUserRepo()).execute(
                granted=frozenset({PERM_USER_READ}), status="banned"
            )
        )


# ---------------------------------------------------------------- 改状态
def test_update_status_requires_permission() -> None:
    with pytest.raises(PermissionDeniedError):
        asyncio.run(
            UpdateUserStatus(FakeUserRepo()).execute(
                granted=frozenset(), user_id="u1", status="disabled"
            )
        )


def test_update_status_writes() -> None:
    repo = FakeUserRepo()
    asyncio.run(
        UpdateUserStatus(repo).execute(
            granted=frozenset({PERM_USER_WRITE}), user_id="u1", status="disabled"
        )
    )
    assert repo.status_calls == [("u1", "disabled")]


def test_update_status_unknown_user() -> None:
    with pytest.raises(NotFoundError):
        asyncio.run(
            UpdateUserStatus(FakeUserRepo()).execute(
                granted=frozenset({PERM_USER_WRITE}), user_id="nope", status="active"
            )
        )


def test_update_status_rejects_unknown_value() -> None:
    with pytest.raises(InvalidFilterError):
        asyncio.run(
            UpdateUserStatus(FakeUserRepo()).execute(
                granted=frozenset({PERM_USER_WRITE}), user_id="u1", status="banned"
            )
        )


# ---------------------------------------------------------------- 分配角色
def test_assign_roles_requires_permission() -> None:
    with pytest.raises(PermissionDeniedError):
        asyncio.run(
            AssignUserRoles(FakeUserRepo()).execute(
                granted=frozenset(), user_id="u1", role_codes=["admin"]
            )
        )


def test_assign_roles_replaces() -> None:
    repo = FakeUserRepo()
    asyncio.run(
        AssignUserRoles(repo).execute(
            granted=frozenset({PERM_USER_WRITE}), user_id="u1", role_codes=["admin"]
        )
    )
    assert repo.role_calls == [("u1", ["admin"])]


def test_assign_roles_rejects_unknown_code() -> None:
    with pytest.raises(InvalidFilterError):
        asyncio.run(
            AssignUserRoles(FakeUserRepo()).execute(
                granted=frozenset({PERM_USER_WRITE}), user_id="u1", role_codes=["ghost"]
            )
        )


def test_assign_roles_unknown_user() -> None:
    with pytest.raises(NotFoundError):
        asyncio.run(
            AssignUserRoles(FakeUserRepo()).execute(
                granted=frozenset({PERM_USER_WRITE}), user_id="nope", role_codes=["admin"]
            )
        )


# ---------------------------------------------------------------- 角色
def test_list_roles_requires_permission() -> None:
    with pytest.raises(PermissionDeniedError):
        asyncio.run(ListRoles(FakeUserRepo()).execute(granted=frozenset()))


def test_list_roles_ok() -> None:
    roles = asyncio.run(
        ListRoles(FakeUserRepo()).execute(granted=frozenset({PERM_USER_READ}))
    )
    assert roles[0].role_code == "admin"
    assert "admin:lead:read" in roles[0].permissions
