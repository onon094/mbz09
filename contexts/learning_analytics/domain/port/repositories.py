"""出站端口：只读取数。

本上下文对 shared 表只读（AGENTS.md §4 允许只读查询），不写入任何业务表。
时间条件由调用方给出 UTC 时间点，时区换算在领域层完成。
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime
from decimal import Decimal
from typing import Protocol

from ..model.rows import AnswerRow


class AnalyticsQueryRepository(Protocol):
    """学情分析所需的全部只读查询。

    口径约定（由实现层保证）：
    - 已判分：practice_answer.grading_status = 'graded'
    - 章节归属：practice_question.chapter_id 非空
    - 主观题：question_type IN ('essay','scenario')
    """

    async def overall_stat(self, student_id: str) -> tuple[int, int]:
        """返回 (已判分作答数, 其中答对数)。"""
        ...

    async def subjective_average(self, student_id: str) -> Decimal | None:
        """论述/场景题已评分项的平均分；无数据返回 None。"""
        ...

    async def last_answer_at(self, student_id: str) -> datetime | None:
        """最近一次作答时间（UTC）；无作答返回 None。"""
        ...

    async def answers(
        self, student_id: str, since: date | None = None
    ) -> Sequence[AnswerRow]:
        """已判分作答明细；since 为北京日期下界（含），None 表示全量。

        返回行的 answered_at 必须是 UTC。
        """
        ...
