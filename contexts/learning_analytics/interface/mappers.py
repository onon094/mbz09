"""领域对象 → DTO。

Decimal 在这里转成 float（JSON 友好），不做业务判断。
"""

from __future__ import annotations

from decimal import Decimal

from ..domain.model.profile import StudentProfile
from ..domain.model.trend import MasteryTrend
from ..domain.model.weakness import Weakness, WeaknessReport
from .schemas import (
    ActionOut,
    ProfileOut,
    TrendOut,
    TrendPointOut,
    WeaknessListOut,
    WeaknessOut,
)


def _ratio(value: Decimal | None) -> float | None:
    return None if value is None else float(value)


def to_profile_dto(profile: StudentProfile) -> ProfileOut:
    return ProfileOut(
        student_id=profile.student_id,
        accuracy=_ratio(profile.accuracy.value),
        subjective_avg=_ratio(profile.subjective_avg),
        last_active_at=profile.last_active_at,
    )


def to_trend_dto(trend: MasteryTrend) -> TrendOut:
    return TrendOut(
        student_id=trend.student_id,
        points=[
            TrendPointOut(
                chapter_id=point.chapter_id,
                chapter_title=point.chapter_title,
                stat_date=point.stat_date,
                accuracy=float(point.accuracy.value or 0),
                sample=point.sample,
            )
            for point in trend.points
        ],
    )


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
    )


def to_weakness_list_dto(report: WeaknessReport) -> WeaknessListOut:
    return WeaknessListOut(
        student_id=report.student_id,
        items=[to_weakness_dto(item) for item in report.items],
    )
