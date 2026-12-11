"""DTO 映射：对外字段必须是 camelCase、空值必须是 null。

不依赖 FastAPI，可在任何环境运行。
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

import pytest

try:  # 见 tests/integration/analytics 的同类说明：本机 fastapi/starlette 版本不匹配
    from contexts.learning_analytics.interface.mappers import (
        to_profile_dto,
        to_trend_dto,
        to_weakness_list_dto,
    )
except TypeError as exc:  # pragma: no cover - 环境不匹配时跳过
    pytest.skip(f"fastapi/starlette 版本不匹配，跳过 DTO 测试: {exc}", allow_module_level=True)

from contexts.learning_analytics.domain.model.accuracy import Accuracy
from contexts.learning_analytics.domain.model.action import Action
from contexts.learning_analytics.domain.model.profile import StudentProfile
from contexts.learning_analytics.domain.model.trend import MasteryTrend, TrendPoint
from contexts.learning_analytics.domain.model.weakness import Weakness, WeaknessReport


def test_profile_dto_uses_camel_case_and_floats() -> None:
    dto = to_profile_dto(
        StudentProfile(
            student_id="stu_1",
            accuracy=Accuracy(Decimal("0.6250")),
            subjective_avg=Decimal("8.0"),
            last_active_at=datetime(2026, 12, 1, 10, 0),
        )
    )
    payload = dto.model_dump(by_alias=True)
    assert set(payload) == {"studentId", "accuracy", "subjectiveAvg", "lastActiveAt"}
    assert payload["accuracy"] == 0.625
    assert payload["subjectiveAvg"] == 8.0


def test_profile_dto_null_fields() -> None:
    dto = to_profile_dto(
        StudentProfile(
            student_id="stu_empty",
            accuracy=Accuracy(None),
            subjective_avg=None,
            last_active_at=None,
        )
    )
    payload = dto.model_dump(by_alias=True)
    assert payload["accuracy"] is None
    assert payload["subjectiveAvg"] is None
    assert payload["lastActiveAt"] is None


def test_trend_dto_carries_sample_and_nullable_title() -> None:
    trend = MasteryTrend(
        student_id="stu_1",
        points=(
            TrendPoint("c1", None, date(2026, 12, 1), Accuracy(Decimal("0.5")), 4),
        ),
    )
    payload = to_trend_dto(trend).model_dump(by_alias=True)
    point = payload["points"][0]
    assert set(point) == {"chapterId", "chapterTitle", "statDate", "accuracy", "sample"}
    assert point["chapterTitle"] is None
    assert point["sample"] == 4
    assert point["statDate"] == "2026-12-01"


def test_weakness_dto_includes_actions_and_source() -> None:
    report = WeaknessReport(
        student_id="stu_1",
        items=(
            Weakness(
                chapter_id="c1",
                chapter_title=None,
                accuracy=Accuracy(Decimal("0.4")),
                reason="失分集中在代码填空。",
                actions=(Action("practice", "c1", "再练一组题"),),
                source="fallback",
            ),
        ),
    )
    payload = to_weakness_list_dto(report).model_dump(by_alias=True)
    item = payload["items"][0]
    assert item["chapterId"] == "c1"
    assert item["accuracy"] == 0.4
    assert item["source"] == "fallback"
    assert item["actions"] == [
        {"type": "practice", "target": "c1", "description": "再练一组题"}
    ]
