"""行动项：归因结果的「可执行部分」。

类型固定为枚举，禁止 LLM 自由发挥（用户决定：必须固定，不能瞎回答）。
视频已取消，因此不包含 review_video。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, Literal, get_args

from ..error import InvalidActionTypeError

ActionType = Literal["practice", "review"]

#: 允许的行动类型；新增类型必须同步前端与 PR 契约。
ALLOWED_ACTION_TYPES: Final[tuple[str, ...]] = get_args(ActionType)

_MAX_DESCRIPTION = 60


@dataclass(frozen=True)
class Action:
    """一条可执行建议。type 必须在 ALLOWED_ACTION_TYPES 内。"""

    type: ActionType
    target: str
    description: str

    def __post_init__(self) -> None:
        if self.type not in ALLOWED_ACTION_TYPES:
            raise InvalidActionTypeError(f"非法的行动类型: {self.type!r}")
        if not self.target:
            raise InvalidActionTypeError("行动项 target 不能为空")
        if not self.description or len(self.description) > _MAX_DESCRIPTION:
            raise InvalidActionTypeError(
                f"行动项描述必须为 1~{_MAX_DESCRIPTION} 字"
            )
