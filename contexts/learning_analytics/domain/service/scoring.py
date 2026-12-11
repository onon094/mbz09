"""加权策略。

用户已确认口径（A 方案）：
- 练习权重 1.0
- 考试权重 2.0
- 考试样本 < 3 题时不参与加权（只用练习）

注意：权重必须打在分子分母上，不能「先算两个正确率再取平均」。
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal

from ..model.accuracy import Accuracy, WeightedPart
from ..model.rows import ChapterSessionStat

PRACTICE_SESSION = "practice"
EXAM_SESSION = "chapter_exam"


@dataclass(frozen=True)
class ScoringConfig:
    practice_weight: Decimal = Decimal("1.0")
    exam_weight: Decimal = Decimal("2.0")
    min_exam_sample: int = 3


def effective_weight(session_type: str, total: int, config: ScoringConfig) -> Decimal:
    """单组作答的有效权重。考试样本不足时权重归零。"""
    if session_type == EXAM_SESSION:
        return config.exam_weight if total >= config.min_exam_sample else Decimal("0")
    return config.practice_weight


def weighted_accuracy(
    stats: "list[ChapterSessionStat]", config: ScoringConfig
) -> Accuracy:
    """把一个章节的各会话类型汇总成加权正确率。

    无任何有效样本（总权重为 0）时返回无样本。
    """
    if not stats:
        return Accuracy(None)
    parts = [
        WeightedPart(
            correct=stat.correct,
            total=stat.total,
            weight=effective_weight(stat.session_type, stat.total, config),
        )
        for stat in stats
    ]
    return Accuracy.weighted(parts)


def group_by_chapter(
    stats: "list[ChapterSessionStat]",
) -> "dict[str, list[ChapterSessionStat]]":
    """按章节分组，保持输入顺序稳定。"""
    grouped: "defaultdict[str, list[ChapterSessionStat]]" = defaultdict(list)
    for stat in stats:
        grouped[stat.chapter_id].append(stat)
    return dict(grouped)
