"""初始化后台角色与权限码（幂等，可 --dry-run 预演）。

背景：`sys_role_permission` 为空时，所有后台接口都返回 403。此脚本负责：
1. 建立 5 个内置角色：admin / teacher / sales / student / kb_admin；
2. 给 admin 授予 12 个权限码（9 个既有 + 3 个三期），与
   `contexts/admin_console/application/authorize.py` 保持单一事实来源；
3. 给只读角色授予最小集合；
4. 可选：把某个已有账号绑定为管理员（`--username` 或 `--user-id`）。

用法：
    python -m scripts.seed_rbac --dry-run
    python -m scripts.seed_rbac --username admin --password 'xxxxxxxxxxxx'
    python -m scripts.seed_rbac --user-id <uuid>

约束：
- 不自动在应用启动时执行；
- 不修改任何外部账号（external_user_id 非空的账号拒绝提升）；
- 已有账号口令校验失败时直接报错退出，不改权限。
"""

import argparse
import asyncio
import getpass

from sqlalchemy import select

from shared.infrastructure.db import SessionLocal, transaction
from shared.infrastructure.db.models import SysRole, SysRolePermission, SysUser, SysUserRole
from shared.infrastructure.db.session import dispose_engine
from shared.infrastructure.security.tokens import hash_password, verify_password

#: 与 contexts/admin_console/application/authorize.py 保持一致（9 个既有权限码）
ADMIN_PERMISSIONS = (
    "admin:lead:read",
    "admin:lead:follow",
    "admin:conversation:read",
    "admin:question:read",
    "admin:document:read",
    "admin:document:index",
    "admin:practice:read",
    "admin:user:read",
    "admin:user:write",
)

#: 三期新增权限码（FAQ 管理 + 审计查询）
PHASE3_PERMISSIONS = (
    "admin:faq:read",
    "admin:faq:write",
    "admin:audit:read",
)

#: 新管理后台新增（学情 / 配置 / 监控 / 数据范围）。
#: 缺这些码时，新后台的「学情分析 / 系统配置 / 系统监控」页会被路由守卫拦到 403。
PHASE4_PERMISSIONS = (
    "admin:lead:read:own",
    "admin:student:read",
    "admin:config:read",
    "admin:config:write",
    "admin:monitor:read",
)

ALL_ADMIN_PERMISSIONS = ADMIN_PERMISSIONS + PHASE3_PERMISSIONS + PHASE4_PERMISSIONS

ROLES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("admin", "管理员", ALL_ADMIN_PERMISSIONS),
    ("kb_admin", "知识库管理员", ("admin:document:read", "admin:document:index")),
    (
        "teacher",
        "教师",
        (
            "admin:question:read",
            "admin:document:read",
            "admin:practice:read",
            "admin:student:read",
        ),
    ),
    ("sales", "课程顾问", ("admin:lead:read", "admin:lead:follow")),
    ("sales_lead", "销售主管", ("admin:lead:read", "admin:lead:read:own", "admin:lead:follow")),
    ("student", "学员", ()),
)

PERMISSIONS = ALL_ADMIN_PERMISSIONS


async def seed_roles(*, dry_run: bool = False) -> dict[str, int]:
    """建立角色与权限码，返回统计。"""
    if dry_run:
        return {
            "roles": len(ROLES),
            "permissions": sum(len(perms) for _, _, perms in ROLES),
            "dry_run": True,
        }

    created = 0
    granted = 0
    async with SessionLocal() as session, transaction(session):
        for role_code, role_name, permissions in ROLES:
            role = await session.scalar(select(SysRole).where(SysRole.role_code == role_code))
            if role is None:
                role = SysRole(role_code=role_code, role_name=role_name)
                session.add(role)
                await session.flush()
                created += 1
            existing = set(
                (
                    await session.scalars(
                        select(SysRolePermission.permission_code).where(
                            SysRolePermission.role_id == role.role_id
                        )
                    )
                ).all()
            )
            for code in permissions:
                if code not in existing:
                    session.add(SysRolePermission(role_id=role.role_id, permission_code=code))
                    granted += 1
    return {"roles_created": created, "permissions_granted": granted}


async def seed(username: str, password: str) -> None:
    """兼容旧入口：创建/校验一个管理员账号并授予全部后台权限。

    集成测试与 `--username` 路径都依赖这个语义：口令不足 12 位、账号已存在但
    口令不符、外部或停用账号，都必须拒绝，不能被静默提升。
    """
    if not password or len(password) < 12:
        raise ValueError("管理员口令至少12位")
    await seed_roles()
    async with SessionLocal() as session, transaction(session):
        role = await session.scalar(select(SysRole).where(SysRole.role_code == "admin"))
        if role is None:
            raise ValueError("admin 角色创建失败")
        user = await session.scalar(select(SysUser).where(SysUser.username == username))
        if user is None:
            user = SysUser(username=username, password_hash=hash_password(password))
            session.add(user)
            await session.flush()
        else:
            if user.external_user_id or not user.password_hash or user.status != "active":
                raise ValueError("不能将外部或停用账号自动提升为管理员")
            if not verify_password(password, user.password_hash):
                raise ValueError("已有账号密码校验失败，未修改权限")
        if await session.get(SysUserRole, (user.user_id, role.role_id)) is None:
            session.add(SysUserRole(user_id=user.user_id, role_id=role.role_id))


async def bind_admin(
    *, username: str | None, user_id: str | None, password: str | None, dry_run: bool
) -> str:
    """把已有账号绑定到 admin 角色（不创建账号）。"""
    async with SessionLocal() as session, transaction(session):
        role = await session.scalar(select(SysRole).where(SysRole.role_code == "admin"))
        if role is None:
            raise SystemExit("admin 角色不存在，请先执行角色种子")
        if user_id:
            user = await session.get(SysUser, user_id)
        else:
            user = await session.scalar(select(SysUser).where(SysUser.username == username))
        if user is None:
            raise SystemExit("目标账号不存在；请改用 scripts.seed_accounts 创建演示账号")
        if user.external_user_id:
            raise SystemExit("不能把平台外部账号直接提升为管理员")
        if user.status != "active":
            raise SystemExit("目标账号已停用")
        if password and user.password_hash and not verify_password(password, user.password_hash):
            raise SystemExit("已有账号口令校验失败，未修改权限")
        if dry_run:
            return f"[dry-run] 将把 {user.username} 绑定为 admin"
        if await session.get(SysUserRole, (user.user_id, role.role_id)) is None:
            session.add(SysUserRole(user_id=user.user_id, role_id=role.role_id))
        return f"已绑定 {user.username}({user.user_id}) → admin"


def main():
    parser = argparse.ArgumentParser(description="初始化角色与权限码")
    parser.add_argument("--username", help="需要提升为管理员的已有账号")
    parser.add_argument("--user-id", help="按 user_id 提升（与 --username 二选一）")
    parser.add_argument("--password", help="非交互模式下的口令（用于校验已有账号）")
    parser.add_argument("--dry-run", action="store_true", help="只打印计划，不写库")
    parser.add_argument("--skip-roles", action="store_true", help="只绑定账号，不重建角色")
    args = parser.parse_args()

    if args.username and args.user_id:
        raise SystemExit("--username 与 --user-id 只能选一个")

    async def execute():
        try:
            if not args.skip_roles:
                print(await seed_roles(dry_run=args.dry_run))
            if args.username or args.user_id:
                password = args.password
                if password is None and not args.dry_run:
                    password = getpass.getpass("目标账号口令（校验用，不回显）：")
                print(
                    await bind_admin(
                        username=args.username,
                        user_id=args.user_id,
                        password=password,
                        dry_run=args.dry_run,
                    )
                )
        finally:
            await dispose_engine()

    asyncio.run(execute())


if __name__ == "__main__":
    main()
