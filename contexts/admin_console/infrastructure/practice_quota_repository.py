"""后台重置学员每日练习/考试次数（写入 practice_quota_reset）。

跨域约束：重置是管理操作，但只写 practice 领域的限额重置标记，不修改
practice_session / practice_question / practice_answer 等业务事实。
因此历史题目、作答、学情统计全部保留；practice 模块统计当日额度时读取该标记。
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from shared.infrastructure.db.models import (
    PracticeQuotaReset,
    PracticeSession,
    SysUser,
)

from ..domain.error import NotFoundError


class SqlPracticeQuotaResetRepository:
    """保存学员某日某类型的限额重置时刻。"""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def reset_student_quota(
        self,
        *,
        student_id: str,
        session_type: str,
        quota_date: str,
        day_start: datetime,
        day_end: datetime,
        reset_at: datetime,
    ) -> int:
        """写入/更新重置时刻，并返回重置前计入今日限额的会话数。

        参数:
            student_id: 目标学员用户 ID，必须存在于 sys_user。
            session_type: practice 或 chapter_exam。
            quota_date: 北京时间自然日，格式 YYYY-MM-DD。
            day_start: 该自然日的 UTC 起点（含）。
            day_end: 该自然日的 UTC 终点（不含）。
            reset_at: 本次重置时刻（UTC-aware）。

        返回:
            int: 重置前计入额度的会话数。

        异常:
            NotFoundError: 学员不存在。
        """
        user = await self._session.get(SysUser, student_id)
        if user is None:
            raise NotFoundError("学员不存在")

        record = await self._session.get(
            PracticeQuotaReset, (student_id, session_type, quota_date)
        )
        # 同一天可能被多次重置：只统计上一次重置之后的会话，才是当前「已用次数」。
        effective_start = day_start
        if record is not None and record.reset_at > effective_start:
            effective_start = record.reset_at

        used_before = await self._session.scalar(
            select(func.count())
            .select_from(PracticeSession)
            .where(
                PracticeSession.student_id == student_id,
                PracticeSession.session_type == session_type,
                PracticeSession.started_at >= effective_start,
                PracticeSession.started_at < day_end,
            )
        )

        if record is None:
            self._session.add(
                PracticeQuotaReset(
                    student_id=student_id,
                    session_type=session_type,
                    quota_date=quota_date,
                    reset_at=reset_at,
                )
            )
        else:
            record.reset_at = reset_at
        await self._session.flush()
        return int(used_before or 0)
