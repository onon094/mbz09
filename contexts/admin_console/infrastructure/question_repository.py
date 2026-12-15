"""practice_question 只读仓储（FR-027 读部分）。

依据 docs/shared-agent-integration-v2.md §6：analytics/admin 可做本人只读投影。
状态变更（上架/下架）需 practice 端口，本期不实现。
"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from shared.infrastructure.db.models import PracticeQuestion, PracticeSession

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

        # 题目是按练习逐次生成的，管理端需要课程/练习类型等上下文；
        # 用外连接避免历史脏数据因缺少会话而被列表整体隐藏。
        stmt = (
            select(
                PracticeQuestion,
                PracticeSession.course_id,
                PracticeSession.course_title,
                PracticeSession.student_id,
                PracticeSession.session_type,
                PracticeSession.submitted_at,
            )
            .outerjoin(
                PracticeSession,
                PracticeSession.practice_id == PracticeQuestion.practice_id,
            )
            .where(*conditions)
            .order_by(
                PracticeQuestion.created_at.desc(),
                PracticeQuestion.sort_order.asc(),
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = (await self._session.execute(stmt)).all()
        items = [
            QuestionSummary(
                question_id=question.question_id,
                practice_id=question.practice_id,
                video_id=question.video_id,
                chapter_id=question.chapter_id,
                question_type=question.question_type,
                status=question.status,
                full_score=float(question.full_score),
                created_at=question.created_at,
                sort_order=question.sort_order,
                course_id=course_id,
                course_title=course_title,
                student_id=student_id,
                session_type=session_type,
                submitted_at=submitted_at,
                content=dict(question.content or {}),
                reference_answer=dict(question.reference_answer or {}),
                explanation=question.explanation,
            )
            for (
                question,
                course_id,
                course_title,
                student_id,
                session_type,
                submitted_at,
            ) in rows
        ]
        return items, int(total or 0)
