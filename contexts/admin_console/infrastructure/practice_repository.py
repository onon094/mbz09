"""practice_session / practice_answer / practice_question 只读仓储（FR-033 读部分）。

用于后台查看练习记录与作答明细。只读投影，不写入。
"""

from __future__ import annotations

from sqlalchemy import Integer, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from shared.infrastructure.db.models import (
    PracticeAnswer,
    PracticeQuestion,
    PracticeSession,
)

from ..domain.models import AnswerDetail, PracticeSessionSummary


class SqlPracticeReadRepository:
    """练习记录与作答明细只读查询。"""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_sessions(
        self,
        *,
        student_id: str | None,
        course_id: str | None,
        session_type: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[PracticeSessionSummary], int]:
        conditions = []
        if student_id:
            conditions.append(PracticeSession.student_id == student_id)
        if course_id:
            conditions.append(PracticeSession.course_id == course_id)
        if session_type:
            conditions.append(PracticeSession.session_type == session_type)

        total = (
            await self._session.execute(
                select(func.count(PracticeSession.practice_id)).where(*conditions)
            )
        ).scalar_one()

        stmt = (
            select(PracticeSession)
            .where(*conditions)
            .order_by(PracticeSession.started_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        sessions = (await self._session.execute(stmt)).scalars().all()
        if not sessions:
            return [], int(total or 0)

        # 一次查出这些练习的作答统计，避免 N+1
        ids = [s.practice_id for s in sessions]
        stat_rows = (
            await self._session.execute(
                select(
                    PracticeAnswer.practice_id,
                    func.count(PracticeAnswer.answer_id),
                    func.coalesce(
                        func.sum(func.cast(PracticeAnswer.is_correct, Integer)), 0
                    ),
                )
                .where(PracticeAnswer.practice_id.in_(ids))
                .group_by(PracticeAnswer.practice_id)
            )
        ).all()
        stats = {row[0]: (int(row[1] or 0), int(row[2] or 0)) for row in stat_rows}

        items = []
        for s in sessions:
            answered, correct = stats.get(s.practice_id, (0, 0))
            items.append(
                PracticeSessionSummary(
                    practice_id=s.practice_id,
                    student_id=s.student_id,
                    course_id=s.course_id,
                    course_title=s.course_title,
                    session_type=s.session_type,
                    status=s.status,
                    started_at=s.started_at,
                    submitted_at=s.submitted_at,
                    total_score=float(s.total_score) if s.total_score is not None else None,
                    full_score=float(s.full_score),
                    answered_count=answered,
                    correct_count=correct,
                )
            )
        return items, int(total or 0)

    async def get_session_answers(self, practice_id: str) -> list[AnswerDetail]:
        stmt = (
            select(
                PracticeAnswer.question_id,
                PracticeQuestion.question_type,
                PracticeQuestion.chapter_id,
                PracticeQuestion.full_score,
                PracticeAnswer.is_correct,
                PracticeAnswer.score,
                PracticeAnswer.grading_status,
                PracticeAnswer.feedback,
                PracticeAnswer.answered_at,
            )
            .join(
                PracticeQuestion,
                PracticeQuestion.question_id == PracticeAnswer.question_id,
            )
            .where(PracticeAnswer.practice_id == practice_id)
            .order_by(PracticeQuestion.sort_order)
        )
        rows = (await self._session.execute(stmt)).all()
        return [
            AnswerDetail(
                question_id=row[0],
                question_type=row[1],
                chapter_id=row[2],
                full_score=float(row[3]),
                is_correct=row[4],
                score=float(row[5]) if row[5] is not None else None,
                grading_status=row[6],
                feedback=row[7],
                answered_at=row[8],
            )
            for row in rows
        ]
