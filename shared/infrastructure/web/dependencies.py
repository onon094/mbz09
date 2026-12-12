"""Context 可复用的公共依赖；从当前应用状态取资源，不反向导入 api。"""

from typing import Annotated

from fastapi import Depends, Request, Response

from shared.infrastructure.cache.store import create_cache
from shared.infrastructure.memory.factory import create_memory


def get_settings_dependency(request: Request):
    return request.app.state.settings


def get_llm(request: Request):
    return request.app.state.llm


def get_cache(request: Request):
    return request.app.state.cache


def get_memory(request: Request):
    return request.app.state.memory


def get_http_client(request: Request):
    return request.app.state.http


def get_tool_registry(request: Request):
    return request.app.state.tools


async def get_db(request: Request):
    async with request.app.state.session_factory() as session:
        try:
            yield session
        except BaseException:
            await session.rollback()
            raise


def cache_dependency(module: str):
    async def dependency(request: Request):
        state = request.app.state
        if module not in state.caches:
            state.caches[module] = create_cache(state.settings, state.redis, module=module)
        return state.caches[module]

    return dependency


def memory_dependency(module: str):
    async def dependency(request: Request):
        state = request.app.state
        if module not in state.memories:
            state.memories[module] = create_memory(state.settings, state.redis, module=module)
        return state.memories[module]

    return dependency


def get_conversation_store(request: Request):
    return request.app.state.conversations


def get_vectorstore(request: Request):
    return request.app.state.vectorstore


async def get_current_identity(
    request: Request, response: Response, db: Annotated[object, Depends(get_db)]
):
    """登录用户严格验签；sales匿名例外只接受UUID访客标识，不接受自报user_id。"""
    from shared.common.exception.errors import AuthenticationError
    from shared.infrastructure.db.models import SysUser
    from shared.infrastructure.security.identity import identity_from_token

    authorization = request.headers.get("Authorization", "")
    scheme, _, token = authorization.partition(" ")
    if (
        not authorization
        and request.app.state.settings.anonymous_sales_enabled
        and (
            request.url.path == request.app.state.settings.api_prefix + "/sales"
            or request.url.path.startswith(request.app.state.settings.api_prefix + "/sales/")
        )
    ):
        from shared.common.exception.errors import RateLimitError, ValidationError
        from shared.common.util.ids import new_uuid
        from shared.infrastructure.conversation import ConversationIdentity

        cache = request.app.state.cache
        peer = request.client.host if request.client else "unknown"
        key = "anonymous:" + peer
        count = await cache.increment(key)
        if count == 1:
            await cache.expire(key, 60)
        if count > request.app.state.settings.anonymous_rate_limit:
            raise RateLimitError()
        visitor = (
            request.headers.get("X-Visitor-Id")
            or request.cookies.get("mbz_visitor_id")
            or new_uuid()
        )
        try:
            identity = ConversationIdentity(visitor_id=visitor)
        except ValidationError as exc:
            raise AuthenticationError("访客标识无效") from exc
        request.state.anonymous_visitor_id = identity.visitor_id
        response.set_cookie(
            "mbz_visitor_id",
            identity.visitor_id,
            httponly=True,
            secure=request.url.scheme == "https",
            samesite="lax",
            max_age=86400,
        )
        response.headers["X-Visitor-Id"] = identity.visitor_id
        return identity
    if scheme.lower() != "bearer" or not token:
        raise AuthenticationError()
    try:
        identity = identity_from_token(token, request.app.state.settings)
    except ValueError as exc:
        raise AuthenticationError("身份认证配置不可用") from exc
    if identity.user_id:
        user = await db.get(SysUser, identity.user_id)
        if user is None or user.status != "active":
            raise AuthenticationError()
    return identity


def get_course_http_client(request: Request):
    return request.app.state.course_http


async def get_current_user(identity: Annotated[object, Depends(get_current_identity)]):
    """仅登录用户；访客凭证不能作为后台/学员身份，具体权限由业务检查。"""
    from shared.common.exception.errors import AuthenticationError

    if identity.user_id is None:
        raise AuthenticationError()
    return identity
