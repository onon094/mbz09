"""统一认证HTTP入口；外部身份仅经服务端核实后映射本地用户。"""

import hashlib
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, SecretStr
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from shared.common.exception.errors import AuthenticationError, RateLimitError
from shared.infrastructure.db.models import SysRole, SysRolePermission, SysUser, SysUserRole
from shared.infrastructure.security.identity import issue_visitor_token
from shared.infrastructure.security.tokens import TokenService, verify_password
from shared.infrastructure.web.dependencies import get_current_user, get_db

router = APIRouter(prefix="/auth", tags=["auth"])


async def throttle(request):
    peer = request.client.host if request.client else "unknown"
    key = "auth:" + peer
    cache = request.app.state.cache
    n = await cache.increment(key)
    if n == 1:
        await cache.expire(key, 60)
    if n > 20:
        raise RateLimitError()


def token_result(settings, user_id):
    return {
        "access_token": TokenService(settings).issue(user_id),
        "token_type": "bearer",
        "expires_in": settings.access_token_expire_minutes * 60,
    }


class LoginBody(BaseModel):
    username: str | None = None
    mobile: str | None = None
    password: SecretStr


@router.post("/visitor")
async def visitor(request: Request):
    await throttle(request)
    visitor_id, token = issue_visitor_token(request.app.state.settings)
    return {
        "visitor_id": visitor_id,
        "access_token": token,
        "token_type": "bearer",
        "expires_in": request.app.state.settings.access_token_expire_minutes * 60,
    }


async def map_external(db, info):
    external_id = info.get("id") or info.get("memberId") or info.get("userId")
    if external_id is None or not str(external_id).strip():
        raise AuthenticationError("平台没有返回有效身份")
    external_id = str(external_id)
    if len(external_id) > 128:
        raise AuthenticationError()
    user = await db.scalar(select(SysUser).where(SysUser.external_user_id == external_id))
    if user is None:
        user = SysUser(
            external_user_id=external_id,
            username="external_" + hashlib.sha256(external_id.encode()).hexdigest()[:32],
            display_name=str(info.get("nickname") or info.get("name") or "")[:100] or None,
        )
        db.add(user)
        try:
            await db.flush()
        except IntegrityError:
            await db.rollback()
            user = await db.scalar(select(SysUser).where(SysUser.external_user_id == external_id))
            if user is None:
                raise AuthenticationError() from None
    if user.status != "active":
        raise AuthenticationError()
    await db.commit()
    return user


@router.post("/login")
async def login(body: LoginBody, request: Request, db: Annotated[object, Depends(get_db)]):
    await throttle(request)
    settings = request.app.state.settings
    base = settings.platform_api_base_url.rstrip("/")
    if base:
        result = await request.app.state.http.post(
            base + "/educenter/member/login",
            json={
                "mobile": body.mobile or body.username,
                "password": body.password.get_secret_value(),
            },
        )
        token = result.get("data", {}).get("token")
        if result.get("code") != 20000 or not token:
            raise AuthenticationError()
        result = await request.app.state.http.get(
            base + "/educenter/member/getMemberInfo", headers={"token": token}
        )
        info = result.get("data", {}).get("userInfo")
        if result.get("code") != 20000 or not isinstance(info, dict):
            raise AuthenticationError()
        user = await map_external(db, info)
    else:
        user = await db.scalar(
            select(SysUser).where(SysUser.username == (body.username or body.mobile))
        )
        if (
            user is None
            or user.status != "active"
            or not user.password_hash
            or not verify_password(body.password.get_secret_value(), user.password_hash)
        ):
            raise AuthenticationError()
    return token_result(settings, user.user_id)


@router.get("/me")
async def me(
    identity: Annotated[object, Depends(get_current_user)], db: Annotated[object, Depends(get_db)]
):
    user = await db.get(SysUser, identity.user_id)
    roles = list(
        (
            await db.scalars(
                select(SysRole.role_code)
                .join(SysUserRole, SysRole.role_id == SysUserRole.role_id)
                .where(SysUserRole.user_id == user.user_id)
            )
        ).all()
    )
    permissions = list(
        (
            await db.scalars(
                select(SysRolePermission.permission_code)
                .join(SysUserRole, SysRolePermission.role_id == SysUserRole.role_id)
                .where(SysUserRole.user_id == user.user_id)
                .distinct()
            )
        ).all()
    )
    return {
        "user_id": user.user_id,
        "username": user.username,
        "display_name": user.display_name,
        "roles": roles,
        "permissions": permissions,
    }


@router.post("/logout")
async def logout(identity: Annotated[object, Depends(get_current_user)]):
    # 首版无refresh/服务端撤销；客户端必须删除持有的JWT。
    return {"logged_out": True, "token_revoked": False}
