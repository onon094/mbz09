"""token 用量只读聚合：按 UTC 自然日统计 `llm_token_usage`。"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from shared.infrastructure.db.models.llm_usage import LlmTokenUsage


class SqlTokenUsageRepository:
    """统计表只读，不在这里写数据（写入由 shared LLM 客户端旁路完成）。"""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def daily_totals(
        self, *, days: int, today: date | None = None
    ) -> list[dict[str, object]]:
        """返回最近 `days` 天内有调用的日期，按日期升序。"""
        end = today or datetime.now(timezone.utc).date()
        start = end - timedelta(days=days - 1)
        since = datetime.combine(start, time.min, tzinfo=timezone.utc)
        stmt = (
            select(
                func.date(LlmTokenUsage.created_at),
                func.coalesce(func.sum(LlmTokenUsage.total_tokens), 0),
                func.count(LlmTokenUsage.usage_id),
            )
            .where(LlmTokenUsage.created_at >= since)
            .group_by(func.date(LlmTokenUsage.created_at))
            .order_by(func.date(LlmTokenUsage.created_at))
        )
        rows = (await self._session.execute(stmt)).all()
        # SQLite 的 date() 返回字符串，MySQL 返回 date，统一成 ISO 日期串。
        return [
            {"date": str(row[0])[:10], "tokens": int(row[1] or 0), "calls": int(row[2] or 0)}
            for row in rows
        ]
