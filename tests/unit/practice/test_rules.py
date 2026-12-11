"""self_practice 领域规则测试：日界、作答映射、截断、汇总、结构校验。"""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from contexts.self_practice.domain import rules
from contexts.self_practice.domain.types import ContentItem
from shared.common.exception.errors import ValidationError


def item(video_id="v1", content="正文", summary="摘要", title="标题"):
    return ContentItem(
        video_id=video_id,
        chapter_id="c1",
        title=title,
        content=content,
        summary=summary,
        duration_seconds=10.0,
    )


def test_quota_window_uses_shanghai_natural_day():
    before_midnight = datetime(2026, 12, 10, 15, 59, tzinfo=timezone.utc)
    after_midnight = datetime(2026, 12, 10, 16, 0, tzinfo=timezone.utc)
    start_before, end_before = rules.quota_window(before_midnight)
    start_after, end_after = rules.quota_window(after_midnight)
    assert start_before == datetime(2026, 12, 9, 16, 0, tzinfo=timezone.utc)
    assert start_after == datetime(2026, 12, 10, 16, 0, tzinfo=timezone.utc)
    assert end_before == start_after
    assert end_after - start_after == timedelta(days=1)


def test_quota_limits_and_naive_time_rejected():
    assert rules.quota_limit("practice") == 2
    assert rules.quota_limit("chapter_exam") == 1
    with pytest.raises(ValueError):
        rules.quota_limit("quiz")
    with pytest.raises(ValueError):
        rules.quota_window(datetime(2026, 12, 11))


def test_normalize_indefinite_dedupes_and_sorts():
    assert rules.normalize_answer_content("indefinite", [3, 0, 3, 1]) == [0, 1, 3]
    for invalid in (["0"], [4], [True], "0", 0):
        with pytest.raises(ValidationError):
            rules.normalize_answer_content("indefinite", invalid)


def test_normalize_code_and_essay_shapes():
    assert rules.normalize_answer_content("code", [" len(arr) ", "x"]) == ["len(arr)", "x"]
    assert rules.normalize_answer_content("essay", "  原文  ") == "  原文  "
    assert rules.normalize_answer_content("scenario", "文本") == "文本"
    with pytest.raises(ValidationError):
        rules.normalize_answer_content("code", "len(arr)")
    with pytest.raises(ValidationError):
        rules.normalize_answer_content("essay", ["not", "text"])


def test_empty_answer_detection():
    assert rules.is_empty_answer("indefinite", []) is True
    assert rules.is_empty_answer("indefinite", [0]) is False
    assert rules.is_empty_answer("code", ["", "  "]) is True
    assert rules.is_empty_answer("essay", "   ") is True
    assert rules.is_empty_answer("scenario", "内容") is False


def test_prepare_items_drops_empty_and_truncates_practice():
    prepared, warnings = rules.prepare_items(
        [item(content="正文" * 10), item("v2", content="", summary=""), item("v3", summary="摘要")],
        "practice",
        practice_item_max_chars=12,
    )
    assert [entry.video_id for entry in prepared] == ["v1", "v3"]
    assert prepared[0].content == "正文" * 6
    assert "item_skipped: v2" in warnings
    assert "item_truncated: v1" in warnings


def test_prepare_items_requires_one_valid_practice_item():
    prepared, warnings = rules.prepare_items(
        [item(content="a"), item("v2", content="", summary="")],
        "practice",
    )
    assert [entry.video_id for entry in prepared] == ["v1"]
    assert "item_skipped: v2" in warnings

    with pytest.raises(ValidationError):
        rules.prepare_items(
            [item("v1", content="", summary=""), item("v2", content="", summary="")],
            "practice",
        )


def test_practice_item_count_allows_more_than_five_but_requires_one():
    rules.validate_item_count("practice", 1)
    rules.validate_item_count("practice", 6)
    with pytest.raises(ValidationError):
        rules.validate_item_count("practice", 0)
    with pytest.raises(ValidationError):
        rules.validate_item_count("practice", 101)


def test_prepare_items_exam_uses_summary_and_falls_back_to_content():
    prepared, _ = rules.prepare_items(
        [
            item("v1", content="很长的正文" * 100, summary=""),
            item("v2", content="正文", summary="摘要"),
        ],
        "chapter_exam",
        exam_summary_max_chars=800,
    )
    assert prepared[0].summary == ("很长的正文" * 100)[:800]
    assert prepared[1].summary == "摘要"


def test_merge_context_format_and_total_cap():
    merged = rules.merge_context([item("v1", content="甲"), item("v2", content="乙")], "practice")
    assert merged == "## 标题\n甲\n\n## 标题\n乙"
    capped, warnings = rules.prepare_items(
        [item(content="甲" * 200), item("v2", content="乙" * 200)],
        "practice",
        max_context_chars=250,
    )
    assert "context_truncated" in warnings
    assert sum(len(entry.content) for entry in capped) <= 250
    assert len(rules.merge_context(capped, "practice")) <= 250


def test_sum_scores_ignores_manual_review():
    assert rules.sum_scores([Decimal("10.00"), None, Decimal("0.50")]) == Decimal("10.50")
    assert rules.sum_scores([None, None]) is None


def test_validate_generated_question_structures():
    assert rules.validate_generated_question(
        "indefinite",
        {"stem": "题干", "options": ["A", "B", "C", "D"]},
        {"correct_options": [0, 2]},
    )
    assert not rules.validate_generated_question(
        "indefinite",
        {"stem": "题干", "options": ["A", "B", "C"]},
        {"correct_options": [0]},
    )
    assert not rules.validate_generated_question(
        "indefinite",
        {"stem": "题干", "options": ["A", "B", "C", "D"]},
        {"correct_options": [0, 0]},
    )
    assert rules.validate_generated_question(
        "essay", {"stem": "题干"}, {"reference": "参考", "key_points": ["一", "二", "三"]}
    )
    assert not rules.validate_generated_question(
        "essay", {"stem": "题干"}, {"reference": "参考", "key_points": ["一", "二"]}
    )
    assert rules.validate_generated_question(
        "code",
        {"stem": "题干", "code": "x = ___(1)___", "blanks": 1},
        {"blanks": ["1"]},
    )
    assert not rules.validate_generated_question(
        "code",
        {"stem": "题干", "code": "x = ___(1)___", "blanks": 2},
        {"blanks": ["1"]},
    )
