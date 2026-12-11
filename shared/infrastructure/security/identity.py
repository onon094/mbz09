"""签名身份技术组件，不实现登录、外部身份映射或 RBAC。"""

from shared.common.exception.errors import AuthenticationError, ValidationError
from shared.common.util.ids import new_uuid
from shared.infrastructure.conversation import ConversationIdentity
from shared.infrastructure.security.tokens import TokenService


def identity_from_token(token, settings):
    claims = TokenService(settings).verify(token)
    kind = claims.get("identity_type", "user")
    try:
        if kind == "user":
            return ConversationIdentity(user_id=claims["sub"])
        if kind == "visitor":
            return ConversationIdentity(visitor_id=claims["sub"])
    except (ValueError, ValidationError) as exc:
        raise AuthenticationError() from exc
    raise AuthenticationError()


def issue_visitor_token(settings) -> tuple[str, str]:
    """可信后端创建随机访客身份，再把签名凭证交给访客；不接受客户端指定 ID。"""
    visitor_id = new_uuid()
    return visitor_id, TokenService(settings).issue(visitor_id, claims={"identity_type": "visitor"})
