"""掌握度趋势（FR-023）。

断点折线图语义：只输出「有作答记录」的日期，缺数据的日期不补 0、不补 None。
每个点携带当天的作答量 sample，供前端按题量调整点的视觉大小。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from .accuracy import Accuracy


@dataclass(frozen=True)
class TrendPoint:
    """一个趋势点：某章节某一天的正确率。"""

    chapter_id: str
    chapter_title: str | None
    stat_date: date
    accuracy: Accuracy
    sample: int

    def __post_init__(self) -> None:
        if self.sample <= 0:
            raise ValueError("趋势点的 sample 必须为正数")


@dataclass(frozen=True)
class MasteryTrend:
    """趋势序列。

    不变量：points 已按 (stat_date, chapter_id) 升序排列，且只含有点的日期。
    """

    student_id: str
    points: tuple[TrendPoint, ...]
