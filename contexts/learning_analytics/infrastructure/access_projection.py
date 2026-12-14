"""后台读取学情的只读投影（ACL）。

为什么需要它：学情接口原本是「只能看本人」（`ensure_self_access`），但新管理后台的
学员详情页会按 `admin:student:read` 查看任意学员的画像/趋势/薄弱点。跨域读取不让
analytics 反向依赖 admin_console，所以这里只做一件事：**只读**查 sys_* 四表判断
该账号是否持有该权限码。

约定：
- 只读，不写任何表；写入归 admin_console。
- 权限码字面量与 `contexts/admin_console/application/authorize.py` 的
  `PERM_STUDENT_READ` 保持一致，改名要两边同步。
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from shared.infrastructure.db.models import SysRolePermission, SysUserRole

#: 后台「查看学员学情分析」权限码（与 admin_console.authorize.PERM_STUDENT_READ 同值）。
BACKOFFICE_STUDENT_READ = "admin:student:read"


class BackofficeStudentReadProjection:
    """判断某账号是否持有后台「查看学员学情」权限。"""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def can_read_student(self, user_id: str) -> bool:
        # 没有会话（部分测试/离线装配）按「无权限」处理：fail-closed，绝不放宽。
        if not user_id or self._session is None:
            return False
        stmt = (
            select(SysRolePermission.permission_code)
            .join(SysUserRole, SysUserRole.role_id == SysRolePermission.role_id)
            .where(
                SysUserRole.user_id == user_id,
                SysRolePermission.permission_code == BACKOFFICE_STUDENT_READ,
            )
            .limit(1)
        )
        return (await self._session.execute(stmt)).first() is not None
