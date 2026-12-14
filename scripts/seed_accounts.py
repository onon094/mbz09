"""创建本地演示账号（幂等）。

为什么需要：老师平台账号体系与本站账号体系并存，但本地开发/评测环境没有平台
账号，登录页就「无法登录、后台全 403」。此脚本创建三类演示账号并绑定角色：

| 账号 | 角色 | 用途 |
|---|---|---|
| admin   | admin   | 后台全部权限（12 码），可触发知识库重建 |
| teacher | teacher | 题目/课件/练习只读 |
| student | student | 学员端：练习、答疑 |

口令来源优先级：`--password` > 环境变量 `SEED_PASSWORD` > 交互输入。
**不写死默认口令**，避免「演示账号=弱口令」被打包进生产。

用法：
    python -m scripts.seed_accounts --password 'Mbz@Dev2026!'
    python -m scripts.seed_accounts --dry-run
"""

import argparse
import asyncio
import getpass
import os

from sqlalchemy import select

from shared.infrastructure.db import SessionLocal, transaction
from shared.infrastructure.db.models import SysRole, SysUser, SysUserRole
from shared.infrastructure.db.session import dispose_engine
from shared.infrastructure.security.tokens import hash_password

ACCOUNTS: tuple[tuple[str, str, str], ...] = (
    ("admin", "平台管理员", "admin"),
    ("teacher", "演示教师", "teacher"),
    ("student", "演示学员", "student"),
)

MIN_PASSWORD_LEN = 12


async def seed_accounts(password: str, *, dry_run: bool = False) -> list[str]:
    messages: list[str] = []
    async with SessionLocal() as session, transaction(session):
        for username, display_name, role_code in ACCOUNTS:
            role = await session.scalar(select(SysRole).where(SysRole.role_code == role_code))
            if role is None:
                messages.append(f"跳过 {username}：角色 {role_code} 不存在（先跑 seed_rbac）")
                continue
            user = await session.scalar(select(SysUser).where(SysUser.username == username))
            action = "已存在"
            if user is None:
                if dry_run:
                    messages.append(f"[dry-run] 将创建 {username}({role_code})")
                    continue
                user = SysUser(
                    username=username,
                    display_name=display_name,
                    password_hash=hash_password(password),
                    status="active",
                )
                session.add(user)
                await session.flush()
                action = "已创建"
            else:
                # 已存在则只补齐角色与状态，不覆盖已有口令（避免破坏他人账号）
                if user.status != "active":
                    user.status = "active"
                    action = "已启用"
                if user.external_user_id:
                    messages.append(f"跳过 {username}：与平台外部账号同名")
                    continue
            if not dry_run and await session.get(SysUserRole, (user.user_id, role.role_id)) is None:
                session.add(SysUserRole(user_id=user.user_id, role_id=role.role_id))
            messages.append(f"{username}({role_code}) {action}")
    return messages


def main():
    parser = argparse.ArgumentParser(description="创建本地演示账号")
    parser.add_argument("--password", default=os.getenv("SEED_PASSWORD"))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    password = args.password
    if password is None:
        password = getpass.getpass("演示账号口令（不回显，至少 12 位）：")
    if len(password) < MIN_PASSWORD_LEN:
        raise SystemExit(f"口令至少 {MIN_PASSWORD_LEN} 位")

    async def execute():
        try:
            for line in await seed_accounts(password, dry_run=args.dry_run):
                print(line)
        finally:
            await dispose_engine()

    asyncio.run(execute())


if __name__ == "__main__":
    main()
