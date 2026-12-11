"""时区测试。

要验证的三件事：
1. shared 的 UTCDateTime 到底怎么存、怎么读（这是我全部假设的依据）
2. 领域层的「北京日期」换算对不对（跨零点边界）
3. 仓储层给数据库的时间条件是否合法（必须是带时区的 UTC）
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from shared.infrastructure.db.types import UTCDateTime

from contexts.learning_analytics.domain.service.answer_aggregator import local_date
from contexts.learning_analytics.infrastructure.repository import (
    SqlAnalyticsQueryRepository,
    beijing_day_start_utc,
)


# ---------------------------------------------------------------- 1. 存储行为
def test_column_stores_naive_utc() -> None:
    """写入带时区的时间，库里存的是「naive UTC」（tzinfo 被去掉）。"""
    stored = UTCDateTime().process_bind_param(
        datetime(2026, 12, 1, 16, 30, tzinfo=timezone.utc), None
    )
    assert stored == datetime(2026, 12, 1, 16, 30)
    assert stored.tzinfo is None


def test_column_rejects_naive_datetime() -> None:
    """传不带时区的时间会被拒绝——这正是我原来仓储里的 bug 来源。"""
    with pytest.raises(ValueError, match="timezone-aware"):
        UTCDateTime().process_bind_param(datetime(2026, 12, 1, 16, 0), None)


def test_column_reads_back_as_aware_utc() -> None:
    """读回来是带 UTC 时区的时间。"""
    read_back = UTCDateTime().process_result_value(datetime(2026, 12, 1, 16, 30), None)
    assert read_back.tzinfo is timezone.utc


# ---------------------------------------------------------------- 2. 北京日期
def test_beijing_boundary_after_midnight() -> None:
    """UTC 16:30 = 北京次日 00:30，必须算到第二天。"""
    assert local_date(datetime(2026, 12, 1, 16, 30, tzinfo=timezone.utc)) == date(2026, 12, 2)


def test_beijing_boundary_before_midnight() -> None:
    """UTC 15:30 = 北京当日 23:30，仍算当天。"""
    assert local_date(datetime(2026, 12, 1, 15, 30, tzinfo=timezone.utc)) == date(2026, 12, 1)


def test_naive_value_is_treated_as_utc() -> None:
    """万一读到 naive（不同驱动），按 UTC 处理，结果与 aware 一致。"""
    aware = local_date(datetime(2026, 12, 1, 16, 30, tzinfo=timezone.utc))
    naive = local_date(datetime(2026, 12, 1, 16, 30))
    assert aware == naive == date(2026, 12, 2)


# ---------------------------------------------------------------- 3. 查询条件
def test_query_lower_bound_is_aware_utc() -> None:
    """给数据库的条件必须是带时区的 UTC，否则 UTCDateTime 会拒绝。"""
    bound = beijing_day_start_utc(date(2026, 12, 2))
    assert bound.tzinfo is not None, "必须是 timezone-aware，否则写库会抛 ValueError"
    assert bound.utcoffset().total_seconds() == 0, "必须是 UTC 偏移 0"
    # 北京 12-02 00:00 == UTC 12-01 16:00
    assert bound == datetime(2026, 12, 1, 16, 0, tzinfo=timezone.utc)


def test_query_lower_bound_can_be_bound_by_column_type() -> None:
    """直接喂给 UTCDateTime 不能抛错（原实现是 naive，会抛）。"""
    bound = beijing_day_start_utc(date(2026, 12, 2))
    assert UTCDateTime().process_bind_param(bound, None) == datetime(2026, 12, 1, 16, 0)


def test_repository_class_is_reachable() -> None:
    assert hasattr(SqlAnalyticsQueryRepository, "answers")
