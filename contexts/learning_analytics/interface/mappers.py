"""领域对象 → DTO（字段 snake_case；时间 Z 由 DTO 的序列化器处理）。"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from ..domain.model.profile import StudentProfile
from ..domain.model.trend import MasteryTrend
from ..domain.model.weakness import Weakness, WeaknessReport
from .schemas import (
    ActionOut,
    ChapterMasteryOut,
    ProfileOut,
    TrendOut,
    TrendPointOut,
    TrendSeriesOut,
    TrendSeriesPointOut,
    WeaknessListOut,
    WeaknessOut,
)


def _ratio(value: Decimal | None) -> float | None:
    """比率统一 2 位小数（D07/D09），None 原样保留。"""
    if value is None:
        return None
    return float(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def to_profile_dto(profile: StudentProfile) -> ProfileOut:
    return ProfileOut(
        student_id=profile.student_id,
        accuracy=_ratio(profile.accuracy.value),
        subjective_avg=_ratio(profile.subjective_avg),
        last_active_at=profile.last_active_at,
        chapters=[
            ChapterMasteryOut(
                chapter_id=item.chapter_id,
                chapter_title=item.chapter_title,
                judged_total=item.judged_total,
                judged_correct=item.judged_correct,
                accuracy=_ratio(item.accuracy.value),
            )
            for item in profile.chapters
        ],
    )


def to_trend_dto(trend: MasteryTrend) -> TrendOut:
    points = [
        TrendPointOut(
            chapter_id=point.chapter_id,
            chapter_title=point.chapter_title,
            stat_date=point.stat_date,
            accuracy=float(point.accuracy.value or 0),
            sample=point.sample,
        )
        for point in trend.points
    ]

    # 全量日期轴 + 按章节分组（D05）。日期只含有作答的日期：断点图靠
    # 「前端把缺失日期补 null」+ connectNulls:false 成立，后端不补 0、不补 null。
    dates = sorted({point.stat_date for point in trend.points})
    grouped: dict[str, list[TrendPointOut]] = {}
    titles: dict[str, str | None] = {}
    for point in points:
        grouped.setdefault(point.chapter_id, []).append(point)
        titles.setdefault(point.chapter_id, point.chapter_title)

    series = [
        TrendSeriesOut(
            chapter_id=chapter_id,
            chapter_title=titles.get(chapter_id),
            points=[
                TrendSeriesPointOut(
                    stat_date=p.stat_date, accuracy=p.accuracy, sample=p.sample
                )
                for p in sorted(items, key=lambda p: p.stat_date)
            ],
        )
        for chapter_id, items in sorted(grouped.items())
    ]

    return TrendOut(student_id=trend.student_id, points=points, dates=dates, series=series)


def to_weakness_dto(weakness: Weakness) -> WeaknessOut:
    return WeaknessOut(
        chapter_id=weakness.chapter_id,
        chapter_title=weakness.chapter_title,
        accuracy=float(weakness.accuracy.value or 0),
        reason=weakness.reason,
        actions=[
            ActionOut(type=a.type, target=a.target, description=a.description)
            for a in weakness.actions
        ],
        source=weakness.source,
        wrong_questions=list(weakness.wrong_questions),
    )


def to_weakness_list_dto(report: WeaknessReport) -> WeaknessListOut:
    return WeaknessListOut(
        student_id=report.student_id,
        items=[to_weakness_dto(item) for item in report.items],
    )
