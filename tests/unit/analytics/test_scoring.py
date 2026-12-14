"""加权策略：考试 2.0、练习 1.0、考试样本 < 3 不参与。"""

from __future__ import annotations

from decimal import Decimal

from contexts.learning_analytics.domain.model.rows import ChapterSessionStat
from contexts.learning_analytics.domain.service.scoring import (
    EXAM_SESSION,
    PRACTICE_SESSION,
    ScoringConfig,
    effective_weight,
    group_by_chapter,
    weighted_accuracy,
)

CONFIG = ScoringConfig()


def test_practice_weight_is_one() -> None:
    assert effective_weight(PRACTICE_SESSION, 100, CONFIG) == Decimal("1.0")


def test_exam_weight_is_two_when_enough_samples() -> None:
    assert effective_weight(EXAM_SESSION, 3, CONFIG) == Decimal("2.0")


def test_exam_weight_drops_to_zero_below_min_sample() -> None:
    """考试只有 2 题时不参与加权，只用练习。"""
    assert effective_weight(EXAM_SESSION, 2, CONFIG) == Decimal("0")


def test_weighted_accuracy_combines_practice_and_exam() -> None:
    stats = [
        ChapterSessionStat("c1", "递归", PRACTICE_SESSION, 100, 60),
        ChapterSessionStat("c1", "递归", EXAM_SESSION, 5, 2),
    ]
    assert weighted_accuracy(stats, CONFIG).value == Decimal("0.58")  # D07：2 位


def test_small_exam_does_not_move_the_needle() -> None:
    """考试 2 题（全错）不应拉低结论。"""
    stats = [
        ChapterSessionStat("c1", "递归", PRACTICE_SESSION, 100, 60),
        ChapterSessionStat("c1", "递归", EXAM_SESSION, 2, 0),
    ]
    assert weighted_accuracy(stats, CONFIG).value == Decimal("0.6000")


def test_empty_stats_is_empty_accuracy() -> None:
    assert weighted_accuracy([], CONFIG).is_empty


def test_group_by_chapter_keeps_all_rows() -> None:
    stats = [
        ChapterSessionStat("c1", None, PRACTICE_SESSION, 1, 1),
        ChapterSessionStat("c2", None, PRACTICE_SESSION, 1, 0),
        ChapterSessionStat("c1", None, EXAM_SESSION, 3, 1),
    ]
    grouped = group_by_chapter(stats)
    assert set(grouped) == {"c1", "c2"}
    assert len(grouped["c1"]) == 2
