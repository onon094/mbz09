"""RBAC 种子脚本（显式授权，不默认管理员）。

依据 docs/shared-agent-integration-v2.md §4/§5：
- 「后台权限码/RBAC seed：三个码为建议候选，当前无正式业务实现/seed；
   由组员4/组长/前端确认，显式种子，不默认管理员」
- 「未批准角色授权矩阵前不批量 seed 全部前端临时码」

因此本脚本：
1. 只写入 3 个已确认候选权限码；
2. 必须显式传 --user-id，不会自动创建管理员或把任意用户设为管理员；
3. 幂等：重复执行不会产生重复行；
4. 不建表、不改表结构。

用法：
    python -m contexts.admin_console.scripts.seed_rbac --user-id <sys_user.user_id>
    python -m contexts.admin_console.scripts.seed_rbac --user-id <uuid> --dry-run

退出码：0 成功 / 2 用户不存在 / 3 参数错误
"""

from __future__ import annotations

import argparse
import asyncio
import sys

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from shared.infrastructure.config.settings import get_settings
from shared.infrastructure.db.models import (
    SysRole,
    SysRolePermission,
    SysUser,
    SysUserRole,
)
from shared.infrastructure.db.session import create_engine

#: 已确认的后台权限码（docs/shared-agent-integration-v2.md §5 建议候选）
PERMISSION_CODES: tuple[str, ...] = (
    "admin:lead:read",
    "admin:lead:follow",
    "admin:conversation:read",
)

ROLE_CODE = "admin"
ROLE_NAME = "管理员"


async def seed(user_id: str, *, dry_run: bool = False) -> int:
    settings = get_settings()
    engine = create_engine(settings)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            user = await session.get(SysUser, user_id)
            if user is None:
                print(f"[FAIL] sys_user 不存在：{user_id}", file=sys.stderr)
                return 2

            role = (
                await session.execute(select(SysRole).where(SysRole.role_code == ROLE_CODE))
            ).scalar_one_or_none()
            if role is None:
                if dry_run:
                    print(f"[dry-run] 将创建角色 {ROLE_CODE}")
                    role_id = None
                else:
                    role = SysRole(role_code=ROLE_CODE, role_name=ROLE_NAME)
                    session.add(role)
                    await session.flush()
                    role_id = role.role_id
                    print(f"[OK] 创建角色 {ROLE_CODE}")
            else:
                role_id = role.role_id
                print(f"[skip] 角色已存在 {ROLE_CODE}")

            if role_id is not None:
                existing = set(
                    (
                        await session.execute(
                            select(SysRolePermission.permission_code).where(
                                SysRolePermission.role_id == role_id
                            )
                        )
                    )
                    .scalars()
                    .all()
                )
                for code in PERMISSION_CODES:
                    if code in existing:
                        print(f"[skip] 权限已存在 {code}")
                        continue
                    if dry_run:
                        print(f"[dry-run] 将授予 {code}")
                        continue
                    session.add(SysRolePermission(role_id=role_id, permission_code=code))
                    print(f"[OK] 授予 {code}")

                bound = (
                    await session.execute(
                        select(SysUserRole).where(
                            SysUserRole.user_id == user_id,
                            SysUserRole.role_id == role_id,
                        )
                    )
                ).scalar_one_or_none()
                if bound is None and not dry_run:
                    session.add(SysUserRole(user_id=user_id, role_id=role_id))
                    print(f"[OK] 绑定用户 {user_id} → {ROLE_CODE}")
                elif dry_run:
                    print(f"[dry-run] 将绑定用户 {user_id} → {ROLE_CODE}")
                else:
                    print(f"[skip] 用户已绑定 {ROLE_CODE}")

            if dry_run:
                print("\n[dry-run] 未提交任何变更")
                return 0

            await session.commit()
            print("\n[OK] 种子写入完成")
            return 0
    finally:
        await engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description="写入后台 RBAC 权限种子（显式指定用户）")
    parser.add_argument("--user-id", required=True, help="sys_user.user_id（必填，不默认管理员）")
    parser.add_argument("--dry-run", action="store_true", help="只打印将执行的操作，不提交")
    args = parser.parse_args()

    if not args.user_id.strip():
        print("--user-id 不能为空", file=sys.stderr)
        return 3
    return asyncio.run(seed(args.user_id.strip(), dry_run=args.dry_run))


if __name__ == "__main__":
    raise SystemExit(main())
