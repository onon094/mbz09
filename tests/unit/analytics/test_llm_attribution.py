"""LLM 归因解析：固定枚举与非法输出拒绝。"""

from __future__ import annotations

import pytest

from contexts.learning_analytics.domain.error import InvalidActionTypeError
from contexts.learning_analytics.infrastructure.llm_attribution import LlmAttribution


def _parser() -> LlmAttribution:
    return LlmAttribution(llm=None)


def test_parses_valid_json() -> None:
    raw = (
        '{"reason": "失分集中在代码填空。", "actions": ['
        '{"type": "practice", "target": "c1", "description": "再练 10 道代码题"},'
        '{"type": "review", "target": "c1", "description": "重做错题"}]}'
    )
    result = _parser()._parse(raw, "c1")
    assert result.reason == "失分集中在代码填空。"
    assert [a.type for a in result.actions] == ["practice", "review"]


def test_strips_markdown_code_fence() -> None:
    raw = '```json\n{"reason": "ok", "actions": []}\n```'
    assert _parser()._parse(raw, "c1").reason == "ok"


def test_rejects_non_json_output() -> None:
    with pytest.raises(ValueError):
        _parser()._parse("我觉得这章掌握得不好", "c1")


def test_rejects_empty_output() -> None:
    with pytest.raises(ValueError):
        _parser()._parse("   ", "c1")


def test_rejects_missing_reason() -> None:
    with pytest.raises(ValueError):
        _parser()._parse('{"actions": []}', "c1")


def test_rejects_invalid_action_type() -> None:
    """视频已取消，review_video 必须被拒。"""
    raw = (
        '{"reason": "ok", "actions": ['
        '{"type": "review_video", "target": "c1", "description": "看视频"}]}'
    )
    with pytest.raises(InvalidActionTypeError):
        _parser()._parse(raw, "c1")


def test_truncates_to_max_actions() -> None:
    raw = (
        '{"reason": "ok", "actions": ['
        '{"type": "practice", "target": "c1", "description": "a"},'
        '{"type": "review", "target": "c1", "description": "b"},'
        '{"type": "practice", "target": "c1", "description": "c"}]}'
    )
    assert len(_parser()._parse(raw, "c1").actions) == 2


def test_target_defaults_to_chapter_id() -> None:
    raw = '{"reason": "ok", "actions": [{"type": "practice", "description": "a"}]}'
    assert _parser()._parse(raw, "ch_09").actions[0].target == "ch_09"
