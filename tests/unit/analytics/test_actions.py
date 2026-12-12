"""行动项：固定枚举，非法值必须被拒绝（LLM 不能瞎回答）。"""

from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest

from contexts.learning_analytics.domain.error import InvalidActionTypeError
from contexts.learning_analytics.domain.model.action import (
    ALLOWED_ACTION_TYPES,
    Action,
)


def test_allowed_types_are_practice_and_review() -> None:
    """视频已取消，不包含 review_video。"""
    assert ALLOWED_ACTION_TYPES == ("practice", "review")


def test_valid_action_is_created() -> None:
    action = Action(type="practice", target="c1", description="再练一组题")
    assert action.type == "practice"


@pytest.mark.parametrize("bad_type", ["review_video", "PRACTICE", "", "watch"])
def test_invalid_type_is_rejected(bad_type: str) -> None:
    with pytest.raises(InvalidActionTypeError):
        Action(type=bad_type, target="c1", description="非法")  # type: ignore[arg-type]


def test_empty_target_is_rejected() -> None:
    with pytest.raises(InvalidActionTypeError):
        Action(type="practice", target="", description="再练一组题")


def test_too_long_description_is_rejected() -> None:
    with pytest.raises(InvalidActionTypeError):
        Action(type="practice", target="c1", description="超" * 61)


def test_action_is_immutable() -> None:
    action = Action(type="review", target="c1", description="重做错题")
    with pytest.raises(FrozenInstanceError):
        action.type = "practice"  # type: ignore[misc]
