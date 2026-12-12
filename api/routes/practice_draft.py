"""公共集成补齐草稿入口，不新增草稿表，不调用模型判分。"""

from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import delete, select, update

from shared.common.exception.errors import ConflictError, NotFoundError, ValidationError
from shared.infrastructure.db.models import PracticeAnswer, PracticeQuestion, PracticeSession
from shared.infrastructure.web.dependencies import get_current_user, get_db

router = APIRouter(prefix="/practice", tags=["practice"])


class DraftAnswer(BaseModel):
    question_id: str
    answer_content: Any


class DraftBody(BaseModel):
    answers: list[DraftAnswer] = Field(max_length=200)


@router.put("/sessions/{practice_id}/draft", operation_id="practice_save_draft")
async def save_draft(
    practice_id: str,
    body: DraftBody,
    identity: Annotated[object, Depends(get_current_user)],
    db: Annotated[object, Depends(get_db)],
):
    try:
        result = await db.execute(
            update(PracticeSession)
            .where(
                PracticeSession.practice_id == practice_id,
                PracticeSession.student_id == identity.user_id,
                PracticeSession.status == "in_progress",
            )
            .values(status="in_progress")
        )
        if result.rowcount != 1:
            raise ConflictError("练习不存在、不属于当前用户或已提交")
        questions = set(
            (
                await db.scalars(
                    select(PracticeQuestion.question_id).where(
                        PracticeQuestion.practice_id == practice_id
                    )
                )
            ).all()
        )
        ids = [item.question_id for item in body.answers]
        if len(ids) != len(set(ids)) or not set(ids) <= questions:
            raise ValidationError("题目重复或不属于当前练习")
        await db.execute(
            delete(PracticeAnswer).where(
                PracticeAnswer.practice_id == practice_id,
                PracticeAnswer.student_id == identity.user_id,
                PracticeAnswer.grading_status == "pending",
            )
        )
        db.add_all(
            [
                PracticeAnswer(
                    practice_id=practice_id,
                    student_id=identity.user_id,
                    question_id=item.question_id,
                    answer_content=item.answer_content,
                    grading_status="pending",
                )
                for item in body.answers
            ]
        )
        await db.commit()
    except BaseException:
        await db.rollback()
        raise
    return {"practice_id": practice_id, "saved": len(body.answers), "status": "draft"}


@router.get("/sessions/{practice_id}/draft", operation_id="practice_read_draft")
async def read_draft(
    practice_id: str,
    identity: Annotated[object, Depends(get_current_user)],
    db: Annotated[object, Depends(get_db)],
):
    session = await db.get(PracticeSession, practice_id)
    if session is None or session.student_id != identity.user_id:
        raise NotFoundError()
    if session.status != "in_progress":
        raise ConflictError("已提交的练习没有可编辑草稿")
    rows = (
        await db.scalars(
            select(PracticeAnswer)
            .where(
                PracticeAnswer.practice_id == practice_id,
                PracticeAnswer.student_id == identity.user_id,
                PracticeAnswer.grading_status == "pending",
            )
            .order_by(PracticeAnswer.question_id)
        )
    ).all()
    return {
        "practice_id": practice_id,
        "answers": [
            {"question_id": row.question_id, "answer_content": row.answer_content} for row in rows
        ],
    }
