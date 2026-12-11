"""FR-023 掌握度趋势用例。"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from ..application.config import DEFAULT_CONFIG, AnalyticsConfig
from ..domain.model.trend import MasteryTrend
from ..domain.port.repositories import AnalyticsQueryRepository
from ..domain.service.answer_aggregator import bucket_by_local_date
from ..domain.service.trend_aggregator import aggregate_trend


class GetTrend:
    """按「章节 × 北京日期」输出断点趋势序列。

    窗口由 config.trend_days 决定（默认 90 天）。
    """

    def __init__(
        self,
        repository: AnalyticsQueryRepository,
        config: AnalyticsConfig = DEFAULT_CONFIG,
    ) -> None:
        self._repository = repository
        self._config = config

    async def execute(self, student_id: str, today: date | None = None) -> MasteryTrend:
        today = today or datetime.now(timezone.utc).date()
        since = today - timedelta(days=self._config.trend_days)
        answers = await self._repository.answers(student_id, since=since)
        daily_rows = bucket_by_local_date(list(answers))
        return aggregate_trend(student_id, daily_rows)
