"""FR-023 趋势聚合（断点折线图）。

规则（§8.4.3）：
- 按章节 × 日期聚合正确率
- 仅统计有章节归属且已判分的作答（过滤在仓储层完成）
- 按日期排序

断点语义（用户确认）：只输出「有作答记录」的日期，
缺数据的日期既不补 0 也不补 None，交给前端 time 轴 + connectNulls=false 断开。
"""

from __future__ import annotations

from ..model.accuracy import Accuracy
from ..model.rows import ChapterDailyRow
from ..model.trend import MasteryTrend, TrendPoint


def aggregate_trend(
    student_id: str, rows: "list[ChapterDailyRow]"
) -> MasteryTrend:
    """把逐日汇总行转成趋势序列。"""
    points: list[TrendPoint] = []
    for row in rows:
        if row.total <= 0:
            # 没有有效样本的日期不产生点（断点图语义）
            continue
        points.append(
            TrendPoint(
                chapter_id=row.chapter_id,
                chapter_title=row.chapter_title,
                stat_date=row.stat_date,
                accuracy=Accuracy.of(row.correct, row.total),
                sample=row.total,
            )
        )
    # 稳定排序：日期升序，同日按章节 ID
    points.sort(key=lambda p: (p.stat_date, p.chapter_id))
    return MasteryTrend(student_id=student_id, points=tuple(points))
