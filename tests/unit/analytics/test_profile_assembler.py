"""画像组装：无数据置空、口径按需求原文。"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from contexts.learning_analytics.domain.model.accuracy import Accuracy
from contexts.learning_analytics.domain.model.attribution import ChapterEvidence
from contexts.learning_analytics.domain.service.fallback_attribution import (
    FallbackAttribution,
)
from contexts.learning_analytics.domain.service.profile_assembler import assemble_profile


def test_profile_with_data() -> None:
    profile = assemble_profile(
        "stu_1",
        judged_total=10,
        judged_correct=6,
        subjective_avg=Decimal("8.0"),
        last_answer_at=datetime(2026, 12, 1, 10, 0),
    )
    assert profile.accuracy.value == Decimal("0.6000")
    assert profile.subjective_avg == Decimal("8.0")
    assert profile.last_active_at is not None


def test_profile_without_any_data_is_empty() -> None:
    profile = assemble_profile(
        "stu_empty",
        judged_total=0,
        judged_correct=0,
        subjective_avg=None,
        last_answer_at=None,
    )
    assert profile.accuracy.is_empty
    assert profile.subjective_avg is None
    assert profile.last_active_at is None


def test_fallback_attribution_text_uses_chapter_and_percent() -> None:
    evidence = ChapterEvidence(
        chapter_id="c1",
        chapter_title="递归",
        accuracy=Accuracy.of(2, 5),
        by_question_type={},
        by_session_type={},
    )
    result = FallbackAttribution().build(evidence)
    assert "递归" in result.reason
    assert "40%" in result.reason
    assert len(result.actions) == 2
    assert {a.type for a in result.actions} == {"practice", "review"}


def test_fallback_hides_chapter_id_when_title_missing() -> None:
    """章节名解析不到时降级为「未命名章节」——不把雪花编号丢给老师看。"""
    evidence = ChapterEvidence(
        chapter_id="ch_02",
        chapter_title=None,
        accuracy=Accuracy.of(1, 4),
        by_question_type={},
        by_session_type={},
    )
    result = FallbackAttribution().build(evidence)
    assert "未命名章节" in result.reason
    assert "ch_02" not in result.reason


def test_fallback_respects_max_actions() -> None:
    evidence = ChapterEvidence("c1", "递归", Accuracy.of(1, 4), {}, {})
    assert len(FallbackAttribution().build(evidence, max_actions=1).actions) == 1
