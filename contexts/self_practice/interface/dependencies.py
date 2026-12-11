"""self_practice 接口层依赖。

本文件属于 interface 层：从当前应用状态取由 api 装配的 PracticeService，并从验签
Token 取学生身份。未装配时抛 503 明确提示，不静默降级、不在模块内复制公共装配。
"""

from typing import Annotated

from fastapi import Depends, Request

from contexts.self_practice.application.service import PracticeService
from contexts.self_practice.domain.errors import PracticeUnavailableError
from shared.infrastructure.conversation import ConversationIdentity
from shared.infrastructure.web.dependencies import get_current_user


def get_practice_service(request: Request) -> PracticeService:
    """从 app.state 取公共装配注入的 PracticeService。

    参数:
        request: FastAPI 请求对象。

    返回:
        PracticeService: 已装配的服务实例。

    异常:
        PracticeUnavailableError: 尚未由 api 装配，返回 503（协调项 C1）。
    """
    service = getattr(request.app.state, "practice_service", None)
    if service is None:
        raise PracticeUnavailableError()
    return service


async def get_student_id(
    identity: Annotated[ConversationIdentity, Depends(get_current_user)],
) -> str:
    """从验签 Token 取本地学生 ID，拒绝访客与无效用户。

    参数:
        identity: 公共 get_current_user 返回的已验签身份。

    返回:
        str: sys_user.user_id。

    说明:
        请求体不接收 student_id，避免前端自报身份越权。
    """
    return str(identity.user_id)
