"""显式初始化管理员，不使用默认密码，不自动在应用启动执行。"""

import argparse
import asyncio
import getpass

from sqlalchemy import select

from shared.infrastructure.db import SessionLocal, transaction
from shared.infrastructure.db.models import SysRole, SysRolePermission, SysUser, SysUserRole
from shared.infrastructure.db.session import dispose_engine
from shared.infrastructure.security.tokens import hash_password

PERMISSIONS = ("admin:lead:read", "admin:lead:follow", "admin:conversation:read")


async def seed(username, password):
    if len(password) < 12:
        raise ValueError("管理员口令至少12位")
    async with SessionLocal() as session, transaction(session):
        role = await session.scalar(select(SysRole).where(SysRole.role_code == "admin"))
        if role is None:
            role = SysRole(role_code="admin", role_name="管理员")
            session.add(role)
            await session.flush()
        for code in PERMISSIONS:
            if await session.get(SysRolePermission, (role.role_id, code)) is None:
                session.add(SysRolePermission(role_id=role.role_id, permission_code=code))
        user = await session.scalar(select(SysUser).where(SysUser.username == username))
        if user is None:
            user = SysUser(username=username, password_hash=hash_password(password))
            session.add(user)
            await session.flush()
        if user.external_user_id or not user.password_hash or user.status != "active":
            raise ValueError("不能将外部或停用账号自动提升为管理员")
        from shared.infrastructure.security.tokens import verify_password

        if not verify_password(password, user.password_hash):
            raise ValueError("已有账号密码校验失败，未修改权限")
        if await session.get(SysUserRole, (user.user_id, role.role_id)) is None:
            session.add(SysUserRole(user_id=user.user_id, role_id=role.role_id))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--username", required=True)
    args = parser.parse_args()
    password = getpass.getpass("管理员口令（不回显）：")

    async def execute():
        try:
            await seed(args.username, password)
        finally:
            await dispose_engine()

    asyncio.run(execute())


if __name__ == "__main__":
    main()
