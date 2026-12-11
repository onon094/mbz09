"""领域规则：脱敏、跟进结构、状态取值、历史追加与解析。"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from contexts.admin_console.domain.error import (
    InvalidFollowUpError,
    InvalidLeadStatusError,
)
from contexts.admin_console.domain.rules import (
    MAX_CONTENT_LEN,
    append_history,
    build_follow_up,
    mask_phone,
    normalize_status,
    parse_history,
)

NOW = datetime(2026, 12, 11, 8, 0, tzinfo=timezone.utc)


# ---------------------------------------------------------------- 状态
def test_valid_statuses_pass() -> None:
    for status in ("new", "contacted", "converted", "closed"):
        assert normalize_status(status) == status


def test_none_status_means_unchanged() -> None:
    assert normalize_status(None) is None


def test_invalid_status_is_rejected() -> None:
    with pytest.raises(InvalidLeadStatusError):
        normalize_status("archived")


# ---------------------------------------------------------------- 脱敏
@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("13812345678", "138****5678"),
        ("+8613812345678", "+86*******5678"),
        (None, None),
        ("", None),
        ("12345", "*****"),
    ],
)
def test_mask_phone(raw, expected) -> None:
    assert mask_phone(raw) == expected


def test_mask_never_returns_original() -> None:
    raw = "13812345678"
    assert mask_phone(raw) != raw


# ---------------------------------------------------------------- 跟进结构
def test_follow_up_uses_frozen_structure() -> None:
    """v0.5 冻结结构：follow_up_id / sales_user_id / content / created_at。"""
    entry = build_follow_up(
        follow_up_id="f001",
        sales_user_id="u002",
        content="已联系客户",
        created_at=NOW,
    )
    payload = entry.to_dict()
    assert set(payload) == {"follow_up_id", "sales_user_id", "content", "created_at"}
    assert payload["created_at"] == "2026-12-11T08:00:00Z"


def test_content_is_required() -> None:
    with pytest.raises(InvalidFollowUpError):
        build_follow_up(
            follow_up_id="f1", sales_user_id="u1", content="   ", created_at=NOW
        )


def test_content_length_is_limited() -> None:
    with pytest.raises(InvalidFollowUpError):
        build_follow_up(
            follow_up_id="f1",
            sales_user_id="u1",
            content="啊" * (MAX_CONTENT_LEN + 1),
            created_at=NOW,
        )


def test_operator_is_required() -> None:
    with pytest.raises(InvalidFollowUpError):
        build_follow_up(
            follow_up_id="f1", sales_user_id="", content="备注", created_at=NOW
        )


# ---------------------------------------------------------------- 历史
def test_append_does_not_mutate_original() -> None:
    original = [{"follow_up_id": "old", "sales_user_id": "u0", "content": "旧的",
                 "created_at": "2026-12-01T00:00:00Z"}]
    entry = build_follow_up(
        follow_up_id="new", sales_user_id="u1", content="新的", created_at=NOW
    )
    merged = append_history(original, entry)
    assert len(original) == 1
    assert len(merged) == 2


def test_parse_history_sorts_desc_and_skips_dirty() -> None:
    history = [
        {"follow_up_id": "a", "sales_user_id": "u1", "content": "第一次",
         "created_at": "2026-12-01T00:00:00Z"},
        {"follow_up_id": "b", "sales_user_id": "u2", "content": "第二次",
         "created_at": "2026-12-05T00:00:00Z"},
        {"broken": True},
    ]
    entries = parse_history(history)
    assert [e.follow_up_id for e in entries] == ["b", "a"]


def test_parse_history_handles_empty() -> None:
    assert parse_history(None) == ()
    assert parse_history([]) == ()
