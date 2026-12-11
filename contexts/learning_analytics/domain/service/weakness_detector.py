"""FR-024 薄弱点检测。

规则（§8.4.4）：
- 正确率阈值 60%，严格小于才算薄弱
- 按正确率升序取前 3
- 无样本的章节不参与判定
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from ..model.accuracy import Accuracy
from ..model.rows import ChapterSessionStat
from .scoring import ScoringConfig, group_by_chapter, weighted_accuracy

DEFAULT_THRESHOLD = Decimal("0.6")
DEFAULT_LIMIT = 3


@dataclass(frozen=True)
class ChapterAccuracy:
    """章节级加权正确率（薄弱点判定的输入）。"""

    chapter_id: str
    chapter_title: str | None
    accuracy: Accuracy


def compute_chapter_accuracy(
    stats: "list[ChapterSessionStat]", config: ScoringConfig
) -> "list[ChapterAccuracy]":
    """把各会话类型的汇总，按章节合成加权正确率。"""
    result: list[ChapterAccuracy] = []
    for chapter_id, group in group_by_chapter(stats).items():
        title = next((item.chapter_title for item in group if item.chapter_title), None)
        result.append(
            ChapterAccuracy(
                chapter_id=chapter_id,
                chapter_title=title,
                accuracy=weighted_accuracy(group, config),
            )
        )
    return result


def detect_weaknesses(
    chapters: "list[ChapterAccuracy]",
    *,
    threshold: Decimal = DEFAULT_THRESHOLD,
    limit: int = DEFAULT_LIMIT,
) -> "list[ChapterAccuracy]":
    """筛出薄弱章节并排序截断。

    返回顺序即「最差在前」，同正确率时按 chapter_id 稳定排序。
    """
    if limit <= 0:
        return []
    weak = [c for c in chapters if c.accuracy.is_below(threshold)]
    weak.sort(key=lambda c: (c.accuracy.value, c.chapter_id))  # type: ignore[arg-type]
    return weak[:limit]
