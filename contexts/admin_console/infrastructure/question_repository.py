"""practice_question 只读仓储（FR-027 读部分）。

依据 docs/shared-agent-integration-v2.md §6：analytics/admin 可做本人只读投影。
状态变更（上架/下架）需 practice 端口，本期不实现。
"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from shared.infrastructure.db.models import PracticeQuestion

from ..domain.models import QuestionSummary


class SqlQuestionReadRepository:
    """题目只读查询。"""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_questions(
        self,
        *,
        question_type: str | None,
        status: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[QuestionSummary], int]:
        conditions = []
        if question_type:
            conditions.append(PracticeQuestion.question_type == question_type)
        if status:
            conditions.append(PracticeQuestion.status == status)

        total = (
            await self._session.execute(
                select(func.count(PracticeQuestion.question_id)).where(*conditions)
            )
        ).scalar_one()

        stmt = (
            select(PracticeQuestion)
            .where(*conditions)
            .order_by(PracticeQuestion.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = (await self._session.execute(stmt)).scalars().all()
        items = [
            QuestionSummary(
                question_id=row.question_id,
                practice_id=row.practice_id,
                video_id=row.video_id,
                chapter_id=row.chapter_id,
                question_type=row.question_type,
                status=row.status,
                full_score=float(row.full_score),
                created_at=row.created_at,
            )
            for row in rows
        ]
        return items, int(total or 0)
