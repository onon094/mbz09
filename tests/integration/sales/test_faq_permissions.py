"""测试：A-4 FAQ 运维权限校验（RBAC 权限码 admin:faq:write / admin:faq:read）。"""

from types import SimpleNamespace

import pytest

from contexts.sales_assistant.interface.dependencies import require_faq_read, require_faq_write
from shared.common.exception.errors import ForbiddenError
from shared.infrastructure.db.models import (
    SysRole,
    SysRolePermission,
    SysUser,
    SysUserRole,
)


async def _seed_user(factory, *, user_id: str, permission_codes=()) -> None:
    """造一个用户 + 角色 + 权限码，模拟线上 RBAC 数据。"""
    role_id = f"role-{user_id}"
    async with factory() as session:
        session.add(SysUser(user_id=user_id, username=f"user-{user_id}"))
        session.add(SysRole(role_id=role_id, role_code=role_id, role_name="测试角色"))
        await session.flush()
        session.add(SysUserRole(user_id=user_id, role_id=role_id))
        for code in permission_codes:
            session.add(SysRolePermission(role_id=role_id, permission_code=code))
        await session.commit()


def _request(session_factory):
    return SimpleNamespace(
        app=SimpleNamespace(state=SimpleNamespace(session_factory=session_factory))
    )


async def test_admin_with_faq_permissions_can_rebuild_and_view(sales_session_factory):
    """有 admin:faq:write（以及 read）的管理员，重建和查看状态都放行。"""
    await _seed_user(
        sales_session_factory,
        user_id="admin-1",
        permission_codes=("admin:faq:read", "admin:faq:write"),
    )
    request = _request(sales_session_factory)
    principal = SimpleNamespace(user_id="admin-1")

    assert await require_faq_write(request, principal) is principal
    assert await require_faq_read(request, principal) is principal


async def test_student_without_faq_permission_is_forbidden(sales_session_factory):
    """学员（没有任何 FAQ 权限）重建和查看状态都被 403 拒绝。"""
    await _seed_user(sales_session_factory, user_id="student-1")
    request = _request(sales_session_factory)
    principal = SimpleNamespace(user_id="student-1")

    with pytest.raises(ForbiddenError):
        await require_faq_write(request, principal)
    with pytest.raises(ForbiddenError):
        await require_faq_read(request, principal)


async def test_read_only_admin_cannot_rebuild(sales_session_factory):
    """只有 admin:faq:read 的账号可以看状态，但不能触发重建。"""
    await _seed_user(
        sales_session_factory, user_id="viewer-1", permission_codes=("admin:faq:read",)
    )
    request = _request(sales_session_factory)
    principal = SimpleNamespace(user_id="viewer-1")

    assert await require_faq_read(request, principal) is principal
    with pytest.raises(ForbiddenError):
        await require_faq_write(request, principal)


async def test_user_without_any_role_is_forbidden(sales_session_factory):
    """没有任何角色的用户一律 403（默认拒绝）。"""
    async with sales_session_factory() as session:
        session.add(SysUser(user_id="noroles-1", username="user-noroles-1"))
        await session.commit()

    with pytest.raises(ForbiddenError):
        await require_faq_write(_request(sales_session_factory), SimpleNamespace(user_id="noroles-1"))


async def test_permission_check_failure_denies_by_default():
    """查权限的数据库出错时按“无权限”处理（默认拒绝），不放过请求。"""

    class _BrokenSessionFactory:
        def __call__(self):
            raise RuntimeError("db down")

    request = _request(_BrokenSessionFactory())
    with pytest.raises(ForbiddenError):
        await require_faq_write(request, SimpleNamespace(user_id="admin-1"))
