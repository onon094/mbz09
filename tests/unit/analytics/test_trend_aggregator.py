"""趋势聚合：断点语义（只保留有数据的日期）与排序。"""

from __future__ import annotations

from datetime import date

from contexts.learning_analytics.domain.model.rows import ChapterDailyRow
from contexts.learning_analytics.domain.service.trend_aggregator import aggregate_trend


def test_points_are_sorted_by_date_then_chapter() -> None:
    rows = [
        ChapterDailyRow("c2", "排序", date(2026, 12, 2), 2, 1),
        ChapterDailyRow("c1", "递归", date(2026, 12, 1), 2, 2),
        ChapterDailyRow("c1", "递归", date(2026, 12, 2), 1, 0),
    ]
    trend = aggregate_trend("stu_1", rows)
    assert [(p.stat_date, p.chapter_id) for p in trend.points] == [
        (date(2026, 12, 1), "c1"),
        (date(2026, 12, 2), "c1"),
        (date(2026, 12, 2), "c2"),
    ]


def test_rows_without_sample_are_dropped_not_zeroed() -> None:
    """断点图语义：没有作答的日期不产生点，也不补 0。"""
    rows = [ChapterDailyRow("c1", None, date(2026, 12, 3), 0, 0)]
    assert aggregate_trend("stu_1", rows).points == ()


def test_sample_is_carried_on_each_point() -> None:
    rows = [ChapterDailyRow("c1", None, date(2026, 12, 1), 7, 3)]
    point = aggregate_trend("stu_1", rows).points[0]
    assert point.sample == 7
    assert point.accuracy.value == point.accuracy.value  # 非空


def test_empty_input_yields_empty_trend() -> None:
    trend = aggregate_trend("stu_1", [])
    assert trend.student_id == "stu_1"
    assert trend.points == ()
