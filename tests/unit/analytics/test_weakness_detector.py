"""薄弱点检测：阈值严格小于、升序、最多 3 个。"""

from __future__ import annotations

from decimal import Decimal

from contexts.learning_analytics.domain.model.accuracy import Accuracy
from contexts.learning_analytics.domain.model.rows import ChapterSessionStat
from contexts.learning_analytics.domain.service.scoring import PRACTICE_SESSION, ScoringConfig
from contexts.learning_analytics.domain.service.weakness_detector import (
    ChapterAccuracy,
    compute_chapter_accuracy,
    detect_weaknesses,
)

CONFIG = ScoringConfig()


def _chapter(chapter_id: str, correct: int, total: int) -> ChapterAccuracy:
    return ChapterAccuracy(chapter_id, None, Accuracy.of(correct, total))


def test_detects_only_below_threshold() -> None:
    chapters = [_chapter("c1", 2, 5), _chapter("c2", 3, 5), _chapter("c3", 1, 5)]
    weak = detect_weaknesses(chapters)
    assert [c.chapter_id for c in weak] == ["c3", "c1"]


def test_exactly_sixty_percent_is_not_weak() -> None:
    assert detect_weaknesses([_chapter("c1", 3, 5)]) == []


def test_limited_to_three_worst() -> None:
    chapters = [
        _chapter("c1", 1, 10),
        _chapter("c2", 2, 10),
        _chapter("c3", 3, 10),
        _chapter("c4", 4, 10),
    ]
    weak = detect_weaknesses(chapters, limit=3)
    assert len(weak) == 3
    assert [c.chapter_id for c in weak] == ["c1", "c2", "c3"]


def test_ties_are_ordered_by_chapter_id() -> None:
    chapters = [_chapter("c9", 1, 5), _chapter("c2", 1, 5)]
    assert [c.chapter_id for c in detect_weaknesses(chapters)] == ["c2", "c9"]


def test_empty_accuracy_is_skipped() -> None:
    chapters = [ChapterAccuracy("c1", None, Accuracy.of(0, 0))]
    assert detect_weaknesses(chapters) == []


def test_limit_zero_returns_nothing() -> None:
    assert detect_weaknesses([_chapter("c1", 0, 5)], limit=0) == []


def test_compute_chapter_accuracy_uses_weighting() -> None:
    stats = [
        ChapterSessionStat("c1", "递归", PRACTICE_SESSION, 100, 60),
        ChapterSessionStat("c1", "递归", "chapter_exam", 5, 2),
    ]
    chapters = compute_chapter_accuracy(stats, CONFIG)
    assert len(chapters) == 1
    assert chapters[0].chapter_title == "递归"
    assert chapters[0].accuracy.value == Decimal("0.58")  # D07：2 位
