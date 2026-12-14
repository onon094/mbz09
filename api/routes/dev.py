"""开发环境专用会话端点（生产不挂载）。

前端练习模块在拿到「练习 Token」前需要一次身份交换。当前正式方案（平台登录换
练习 Token）尚未定稿，因此这里提供**仅 dev** 的演示端点：签发一枚与主站同源、
但 subject 为演示账号的 JWT，供练习/助教本地联调。

安全约束：
- 只在 `app_env == "dev"` 时由 main.create_app 挂载，test/staging/prod 均不存在；
- 不返回密码、不打印 token；
- 复用 sys_user / sys_user_role，不建新表；演示账号不存在时按需创建。
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select

from shared.infrastructure.db.models import SysRole, SysUser, SysUserRole
from shared.infrastructure.security.tokens import TokenService
from shared.infrastructure.web.dependencies import get_db

router = APIRouter(prefix="/dev", tags=["dev"])

DEMO_ROLE = "student"


@router.post("/session", summary="签发演示账号 JWT（仅 dev）")
async def dev_session(
    request: Request,
    db: Annotated[object, Depends(get_db)],
    role: str = Query(default=DEMO_ROLE, description="演示角色：student/teacher/admin"),
):
    settings = request.app.state.settings
    # 优先沿用调用方已经登录的本站 JWT：这样练习数据落在真实账号下，
    # 而不是所有人共用一个 demo_student。没有 JWT 时才退化为演示账号。
    authorization = request.headers.get("Authorization", "")
    scheme, _, bearer = authorization.partition(" ")
    if scheme.lower() == "bearer" and bearer:
        try:
            claims = TokenService(settings).verify(bearer)
            existing = await db.get(SysUser, claims["sub"])
            if existing is not None and existing.status == "active":
                return {
                    "access_token": TokenService(settings).issue(existing.user_id),
                    "token_type": "bearer",
                    "expires_in": settings.access_token_expire_minutes * 60,
                    "user_id": existing.user_id,
                    "role": role,
                }
        except Exception:
            pass  # 无效 JWT 回退演示账号

    username = f"demo_{role}"
    user = await db.scalar(select(SysUser).where(SysUser.username == username))
    if user is None:
        user = SysUser(username=username, display_name=f"演示{role}", status="active")
        db.add(user)
        await db.flush()
        db_role = await db.scalar(select(SysRole).where(SysRole.role_code == role))
        if db_role is not None:
            db.add(SysUserRole(user_id=user.user_id, role_id=db_role.role_id))
    elif user.status != "active":
        user.status = "active"
    await db.commit()

    return {
        "access_token": TokenService(settings).issue(user.user_id),
        "token_type": "bearer",
        "expires_in": settings.access_token_expire_minutes * 60,
        "user_id": user.user_id,
        "role": role,
    }
