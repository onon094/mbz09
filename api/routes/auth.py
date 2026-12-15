"""统一认证入口：本平台**不保存账号**，身份一律来自老师平台。

产品定位（2026-12-14 确认）：本项目是为老师平台开发的智能助手，没有独立注册体系。
因此登录只有一条链路：

    平台账号密码 → 平台 /educenter/member/login 核实
                 → 平台 /educenter/member/getMemberInfo 取资料（昵称/头像/手机号）
                 → 本地建一条**影子用户**（只存 external_user_id 与资料快照，不存口令）
                 → 签发本站 JWT

两个 token 的分工：

- 平台 token：只对 www.mbz-edu.cn 有效（header `token`）。**不写浏览器**，
  登录后由服务端按用户缓存（`platform:token:<user_id>`），用于代取课程/视频；
- 本站 JWT：只对本系统 `/api/v1` 有效（`Authorization: Bearer`），30 分钟。

为什么平台 token 不下发浏览器：它是原平台账号的长期凭证，落到 localStorage 等于把
原平台账号交出去。课程、视频等平台数据统一走本系统的 `/learning/*` 代理。

应急开关：`LOCAL_LOGIN_ENABLED=true` 时，平台拒绝/不可达后可回退本站运维账号
（`sys_user.password_hash` 非空）。默认关闭 —— 默认语义是「平台账号才是账号」。
"""

import hashlib
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, SecretStr
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from shared.common.exception.errors import AuthenticationError, BusinessError, RateLimitError
from shared.infrastructure.db.models import SysRole, SysRolePermission, SysUser, SysUserRole
from shared.infrastructure.security.identity import issue_visitor_token
from shared.infrastructure.security.tokens import TokenService, verify_password
from shared.infrastructure.web.dependencies import get_current_user, get_db

router = APIRouter(prefix="/auth", tags=["auth"])

logger = logging.getLogger(__name__)

#: 平台账号登录后默认获得的角色（最低权限，只用于渲染学员界面）。
DEFAULT_PLATFORM_ROLE = "student"
#: 平台管理员白名单命中时额外授予的角色。
PLATFORM_ADMIN_ROLE = "admin"

TOKEN_CACHE_KEY = "platform:token:{user_id}"
PROFILE_CACHE_KEY = "platform:profile:{user_id}"


async def throttle(request):
    peer = request.client.host if request.client else "unknown"
    key = "auth:" + peer
    cache = request.app.state.cache
    n = await cache.increment(key)
    if n == 1:
        await cache.expire(key, 60)
    if n > 20:
        raise RateLimitError()


class LoginBody(BaseModel):
    """平台账号：`mobile` 必填；`username` 仅为兼容旧前端字段。"""

    username: str | None = None
    mobile: str | None = None
    password: SecretStr


def token_result(settings, user_id):
    return {
        "access_token": TokenService(settings).issue(user_id),
        "token_type": "bearer",
        "expires_in": settings.access_token_expire_minutes * 60,
    }


def profile_of(info: dict | None) -> dict:
    """把平台 userInfo 归一成前端能直接渲染的资料。

    平台字段名在不同接口/版本里出现过 nickname / nickName / name / userName 等写法，
    这里按实测最可能的顺序取值，全部缺失时返回空串（前端再退回手机号）。
    """
    info = info if isinstance(info, dict) else {}
    nickname = (
        info.get("nickname")
        or info.get("nickName")
        or info.get("name")
        or info.get("userName")
        or info.get("username")
        or ""
    )
    avatar = (
        info.get("avatar")
        or info.get("avatarUrl")
        or info.get("headImg")
        or info.get("headImgUrl")
        or ""
    )
    mobile = info.get("mobile") or info.get("phone") or info.get("mobilePhone") or ""
    return {
        "nickname": str(nickname),
        "avatar": str(avatar),
        "mobile": str(mobile),
    }


def mask_mobile(mobile: str) -> str:
    """展示用手机号：保留前三后四，中间打码，避免日志/界面泄露完整号码。"""
    digits = "".join(ch for ch in (mobile or "") if ch.isdigit())
    if len(digits) < 7:
        return mobile or ""
    return f"{digits[:3]}****{digits[-4:]}"


async def _role_codes(db, user_id: str) -> list[str]:
    rows = await db.scalars(
        select(SysRole.role_code)
        .join(SysUserRole, SysRole.role_id == SysUserRole.role_id)
        .where(SysUserRole.user_id == user_id)
    )
    return list(rows.all())


async def _permission_codes(db, user_id: str) -> list[str]:
    rows = await db.scalars(
        select(SysRolePermission.permission_code)
        .join(SysUserRole, SysRolePermission.role_id == SysUserRole.role_id)
        .where(SysUserRole.user_id == user_id)
        .distinct()
    )
    return sorted(rows.all())


async def _grant_role(db, user_id: str, role_code: str) -> None:
    """按角色码授予角色；角色不存在时静默跳过（不因种子缺失阻塞登录）。"""
    role_id = await db.scalar(select(SysRole.role_id).where(SysRole.role_code == role_code))
    if role_id is None:
        return
    if await db.get(SysUserRole, (user_id, role_id)) is None:
        db.add(SysUserRole(user_id=user_id, role_id=role_id))


async def identity_payload(db, user: SysUser, profile: dict | None = None) -> dict:
    """登录与 /auth/me 共用的身份体：前端只认这一份字段。"""
    roles = await _role_codes(db, user.user_id)
    profile = profile or {}
    mobile = profile.get("mobile") or user.phone or ""
    return {
        "user_id": user.user_id,
        "username": user.username,
        "display_name": profile.get("nickname") or user.display_name or mask_mobile(mobile),
        "avatar": profile.get("avatar") or "",
        "mobile": mask_mobile(mobile),
        "roles": roles,
        "permissions": await _permission_codes(db, user.user_id),
        "external": user.external_user_id is not None,
    }


async def map_external(db, info: dict) -> SysUser:
    """按平台身份建立/更新影子用户。

    只存 `external_user_id` 与资料快照，**不存平台口令、不存平台 token**；
    用户名按 external_id 哈希生成，保证同一平台账号稳定映射到同一行。
    """
    external_id = info.get("id") or info.get("memberId") or info.get("userId")
    if external_id is None or not str(external_id).strip():
        raise AuthenticationError("平台没有返回有效身份")
    external_id = str(external_id)
    if len(external_id) > 128:
        raise AuthenticationError()

    profile = profile_of(info)
    user = await db.scalar(select(SysUser).where(SysUser.external_user_id == external_id))
    if user is None:
        user = SysUser(
            external_user_id=external_id,
            username="external_" + hashlib.sha256(external_id.encode()).hexdigest()[:32],
            display_name=profile["nickname"][:100] or None,
            phone=profile["mobile"][:32] or None,
        )
        db.add(user)
        try:
            await db.flush()
        except IntegrityError:
            # 并发首登：另一个请求已插入同一 external_user_id，回读即可。
            await db.rollback()
            user = await db.scalar(select(SysUser).where(SysUser.external_user_id == external_id))
            if user is None:
                raise AuthenticationError() from None
    else:
        # 平台资料变化（改昵称/换头像）时同步快照，避免界面长期显示旧数据。
        if profile["nickname"]:
            user.display_name = profile["nickname"][:100]
        if profile["mobile"]:
            user.phone = profile["mobile"][:32]
    if user.status != "active":
        raise AuthenticationError("账号已被停用")
    return user


async def platform_login(request: Request, body: LoginBody, db) -> tuple[SysUser, str, dict]:
    """经老师平台核实身份，返回 (影子用户, 平台 token, 平台资料)。"""
    settings = request.app.state.settings
    base = settings.platform_api_base_url.rstrip("/")
    result = await request.app.state.http.post(
        base + "/educenter/member/login",
        json={
            "mobile": body.mobile or body.username,
            "password": body.password.get_secret_value(),
        },
    )
    token = (result.get("data") or {}).get("token")
    if result.get("code") != 20000 or not token:
        # 平台会给出可读原因（「该用户不存在！」「密码错误」），原样带出。
        raise AuthenticationError(result.get("message") or "平台账号或密码不正确")

    info_result = await request.app.state.http.get(
        base + "/educenter/member/getMemberInfo", headers={"token": token}
    )
    info = (info_result.get("data") or {}).get("userInfo")
    if info_result.get("code") != 20000:
        raise AuthenticationError(info_result.get("message") or "平台账号信息获取失败")
    if not isinstance(info, dict):
        raise AuthenticationError("平台登录成功但未取到账号信息")
    return await map_external(db, info), str(token), info


async def local_login(body: LoginBody, db) -> SysUser:
    """本站运维账号（应急/离线）。仅在未配置平台或显式开启 LOCAL_LOGIN_ENABLED 时可达。"""
    user = await db.scalar(select(SysUser).where(SysUser.username == (body.username or body.mobile)))
    if (
        user is None
        or user.status != "active"
        or not user.password_hash
        or not verify_password(body.password.get_secret_value(), user.password_hash)
    ):
        raise AuthenticationError("账号或密码不正确")
    return user


async def _has_local_password_account(body: LoginBody, db) -> bool:
    """判断输入标识是否对应一个可用的本站口令账号。

    只有在确实存在本站应急账号时，平台登录失败才尝试本地回退；
    否则必须把平台给出的原始错误（账号不存在、密码错误、平台暂不可达等）
    返回给用户，不能让本地回退再改写成「账号或密码不正确」。
    """
    identifier = body.username or body.mobile
    if not identifier:
        return False
    user = await db.scalar(select(SysUser).where(SysUser.username == identifier))
    return user is not None and user.status == "active" and bool(user.password_hash)


async def _cache_platform_credentials(request: Request, user_id: str, token: str, info: dict):
    """把平台 token 与资料放进服务端缓存（按用户），供 /learning/* 代理使用。"""
    settings = request.app.state.settings
    cache = request.app.state.cache
    ttl = settings.platform_token_ttl_seconds
    await cache.set(TOKEN_CACHE_KEY.format(user_id=user_id), token, ttl)
    await cache.set(PROFILE_CACHE_KEY.format(user_id=user_id), profile_of(info), ttl)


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


@router.post("/login")
async def login(body: LoginBody, request: Request, db: Annotated[object, Depends(get_db)]):
    """登录：**平台账号是唯一入口**，返回本站 JWT 与平台资料快照。

    响应里直接带 `user`，前端不需要再补一次 /auth/me ——
    旧实现先领 token 再请求 /auth/me，而 token 尚未写入存储，导致该请求无
    Authorization，401 后前端把 user 置空，界面显示「已登录但未登录」。
    """
    await throttle(request)
    settings = request.app.state.settings
    identifier = body.mobile or body.username

    if not settings.platform_api_base_url.strip():
        # 未配置平台：只有本站运维账号可用（离线开发/自动化测试）。
        user = await local_login(body, db)
        await db.commit()
        return {**token_result(settings, user.user_id), "user": await identity_payload(db, user)}

    try:
        user, platform_token, info = await platform_login(request, body, db)
    except AuthenticationError as platform_exc:
        if settings.local_login_enabled and await _has_local_password_account(body, db):
            user = await local_login(body, db)
            await db.commit()
            return {**token_result(settings, user.user_id), "user": await identity_payload(db, user)}
        raise platform_exc
    except Exception:
        logger.warning("老师平台登录不可达", exc_info=True)
        if settings.local_login_enabled and await _has_local_password_account(body, db):
            user = await local_login(body, db)
            await db.commit()
            return {**token_result(settings, user.user_id), "user": await identity_payload(db, user)}
        raise AuthenticationError("老师平台暂时不可达，请稍后重试") from None

    # 平台账号默认是学员；命中白名单的再加后台角色。
    await _grant_role(db, user.user_id, DEFAULT_PLATFORM_ROLE)
    mobile = profile_of(info)["mobile"] or identifier or ""
    if mobile in set(settings.platform_admin_mobile_list):
        await _grant_role(db, user.user_id, PLATFORM_ADMIN_ROLE)
    await db.commit()

    await _cache_platform_credentials(request, user.user_id, platform_token, info)
    return {
        **token_result(settings, user.user_id),
        "user": await identity_payload(db, user, profile_of(info)),
    }


@router.get("/me")
async def me(
    request: Request,
    identity: Annotated[object, Depends(get_current_user)],
    db: Annotated[object, Depends(get_db)],
):
    """当前身份 + 平台资料快照（不实时打平台，避免每次刷页面都依赖外网）。"""
    user = await db.get(SysUser, identity.user_id)
    if user is None or user.status != "active":
        raise AuthenticationError()
    profile = await request.app.state.cache.get(PROFILE_CACHE_KEY.format(user_id=user.user_id))
    return await identity_payload(db, user, profile if isinstance(profile, dict) else None)


@router.post("/logout")
async def logout(
    request: Request,
    identity: Annotated[object, Depends(get_current_user)],
):
    """登出：丢弃服务端缓存的平台凭证（首版 JWT 无状态，不做撤销）。"""
    await request.app.state.cache.delete(TOKEN_CACHE_KEY.format(user_id=identity.user_id))
    await request.app.state.cache.delete(PROFILE_CACHE_KEY.format(user_id=identity.user_id))
    return {"logged_out": True, "token_revoked": False}


class PasswordChangeBody(BaseModel):
    """改密：只对本站本地账号（有 password_hash）有效。"""

    old_password: SecretStr
    new_password: SecretStr


@router.post("/password")
async def change_password(
    body: PasswordChangeBody,
    identity: Annotated[object, Depends(get_current_user)],
    db: Annotated[object, Depends(get_db)],
):
    """修改本人登录口令。

    平台影子用户没有本站口令（`password_hash` 为空）：改密必须回老师平台操作，
    这里明确拒绝并给出可执行提示，而不是静默失败。
    """
    from shared.infrastructure.security.tokens import hash_password

    user = await db.get(SysUser, identity.user_id)
    if user is None:
        raise AuthenticationError()
    if not user.password_hash:
        raise BusinessError(
            "平台账号请在老师平台修改密码", code="PASSWORD_MANAGED_BY_PLATFORM"
        )
    # 原口令错误必须是 400 而不是 401：此时 token 有效，返回 401 会被前端拦截器
    # 当成「登录失效」直接清 token 踢回登录页，用户只是输错一次旧密码。
    if not verify_password(body.old_password.get_secret_value(), user.password_hash):
        raise BusinessError("原密码不正确", code="OLD_PASSWORD_MISMATCH")
    if len(body.new_password.get_secret_value()) < 8:
        raise BusinessError("新密码至少 8 位", code="WEAK_PASSWORD")
    user.password_hash = hash_password(body.new_password.get_secret_value())
    await db.commit()
    return {"changed": True}
