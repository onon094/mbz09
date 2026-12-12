"""DTO 映射：字段必须 snake_case、时间为 Z 结尾、空值为 null。

不依赖 FastAPI，可在任何环境运行。
"""

from __future__ import annotations

from datetime import date, datetime, timezone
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


def test_profile_dto_uses_snake_case_and_floats() -> None:
    dto = to_profile_dto(
        StudentProfile(
            student_id="stu_1",
            accuracy=Accuracy(Decimal("0.6250")),
            subjective_avg=Decimal("8.0"),
            last_active_at=datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc),
        )
    )
    payload = dto.model_dump(mode="json")
    assert set(payload) == {"student_id", "accuracy", "subjective_avg", "last_active_at"}
    assert payload["accuracy"] == 0.625
    assert payload["subjective_avg"] == 8.0


def test_time_is_serialized_with_z() -> None:
    dto = to_profile_dto(
        StudentProfile(
            student_id="stu_1",
            accuracy=Accuracy(None),
            subjective_avg=None,
            last_active_at=datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc),
        )
    )
    payload = dto.model_dump(mode="json")
    assert payload["last_active_at"] == "2026-12-01T10:00:00Z"


def test_profile_dto_null_fields() -> None:
    dto = to_profile_dto(
        StudentProfile(
            student_id="stu_empty",
            accuracy=Accuracy(None),
            subjective_avg=None,
            last_active_at=None,
        )
    )
    payload = dto.model_dump(mode="json")
    assert payload["accuracy"] is None
    assert payload["subjective_avg"] is None
    assert payload["last_active_at"] is None


def test_trend_dto_carries_sample_and_nullable_title() -> None:
    trend = MasteryTrend(
        student_id="stu_1",
        points=(
            TrendPoint("c1", None, date(2026, 12, 1), Accuracy(Decimal("0.5")), 4),
        ),
    )
    payload = to_trend_dto(trend).model_dump(mode="json")
    point = payload["points"][0]
    assert set(point) == {"chapter_id", "chapter_title", "stat_date", "accuracy", "sample"}
    assert point["chapter_title"] is None
    assert point["sample"] == 4
    assert point["stat_date"] == "2026-12-01"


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
    payload = to_weakness_list_dto(report).model_dump(mode="json")
    item = payload["items"][0]
    assert set(item) == {
        "chapter_id",
        "chapter_title",
        "accuracy",
        "reason",
        "actions",
        "source",
    }
    assert item["chapter_id"] == "c1"
    assert item["accuracy"] == 0.4
    assert item["source"] == "fallback"
    assert item["actions"] == [
        {"type": "practice", "target": "c1", "description": "再练一组题"}
    ]
