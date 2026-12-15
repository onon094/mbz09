"""v0.5 练习三表。限额、判分、幂等业务由 practice 负责人实现。"""

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import mapped_column

from shared.common.util.data import utc_now
from shared.common.util.ids import new_uuid
from shared.infrastructure.db.base import Base
from shared.infrastructure.db.types import UTCDateTime


class PracticeSession(Base):
    __tablename__ = "practice_session"
    practice_id = mapped_column(String(36), primary_key=True, default=new_uuid)
    student_id = mapped_column(String(36), ForeignKey("sys_user.user_id"), nullable=False)
    course_id = mapped_column(String(128), nullable=False)
    course_title = mapped_column(String(200), nullable=False)
    video_ids = mapped_column(JSON(none_as_null=True), nullable=False)
    session_type = mapped_column(String(20), nullable=False)
    status = mapped_column(String(20), nullable=False, default="in_progress")
    started_at = mapped_column(UTCDateTime(), nullable=False, default=utc_now)
    submitted_at = mapped_column(UTCDateTime(), nullable=True)
    total_score = mapped_column(Numeric(8, 2), nullable=True)
    full_score = mapped_column(Numeric(8, 2), nullable=False)
    __table_args__ = (
        Index(
            "ix_practice_session_student_type_started", "student_id", "session_type", "started_at"
        ),
        CheckConstraint("session_type IN ('practice','chapter_exam')", name="session_type"),
        CheckConstraint("status IN ('in_progress','submitted')", name="status"),
    )


class PracticeQuestion(Base):
    __tablename__ = "practice_question"
    question_id = mapped_column(String(36), primary_key=True, default=new_uuid)
    practice_id = mapped_column(
        String(36), ForeignKey("practice_session.practice_id"), nullable=False
    )
    video_id = mapped_column(String(128), nullable=True)
    chapter_id = mapped_column(String(128), nullable=True)
    question_type = mapped_column(String(20), nullable=False)
    content = mapped_column(JSON(none_as_null=True), nullable=False)
    reference_answer = mapped_column(JSON(none_as_null=True), nullable=False)
    explanation = mapped_column(Text, nullable=True)
    status = mapped_column(String(20), nullable=False, default="active")
    full_score = mapped_column(Numeric(8, 2), nullable=False)
    sort_order = mapped_column(Integer, nullable=False)
    created_at = mapped_column(UTCDateTime(), nullable=False, default=utc_now)
    __table_args__ = (
        UniqueConstraint("practice_id", "sort_order"),
        CheckConstraint(
            "question_type IN ('indefinite','essay','code','scenario')", name="question_type"
        ),
        CheckConstraint("status IN ('active','deprecated')", name="status"),
        CheckConstraint("sort_order >= 1", name="sort_order"),
    )


class PracticeAnswer(Base):
    __tablename__ = "practice_answer"
    answer_id = mapped_column(String(36), primary_key=True, default=new_uuid)
    practice_id = mapped_column(
        String(36), ForeignKey("practice_session.practice_id"), nullable=False
    )
    question_id = mapped_column(
        String(36), ForeignKey("practice_question.question_id"), nullable=False
    )
    student_id = mapped_column(String(36), ForeignKey("sys_user.user_id"), nullable=False)
    answer_content = mapped_column(JSON(none_as_null=True), nullable=False)
    is_correct = mapped_column(Boolean, nullable=True)
    score = mapped_column(Numeric(8, 2), nullable=True)
    feedback = mapped_column(Text, nullable=True)
    grading_status = mapped_column(String(20), nullable=False, default="pending")
    answered_at = mapped_column(UTCDateTime(), nullable=False, default=utc_now)
    __table_args__ = (
        UniqueConstraint("practice_id", "question_id", "student_id"),
        CheckConstraint(
            "grading_status IN ('pending','graded','manual_review')", name="grading_status"
        ),
    )


class PracticeQuotaReset(Base):
    """学员某天、某类型的限额已用次数被管理员清零的记录。

    额度仍按 `practice_session` 的自然日条数计算；这里只保存本次重置时刻。
    `self_practice` 统计额度时只计入 `started_at >= reset_at` 的会话，
    因此重置不会删除或篡改历史题目、作答和练习记录。
    """

    __tablename__ = "practice_quota_reset"
    #: 学员用户 ID，来自 sys_user.user_id（重置对象）。
    student_id = mapped_column(
        String(36), ForeignKey("sys_user.user_id"), primary_key=True
    )
    #: practice（自主练习）或 chapter_exam（章节考试）。
    session_type = mapped_column(String(20), primary_key=True)
    #: 限额自然日，按 Asia/Shanghai 计算，格式 YYYY-MM-DD。
    quota_date = mapped_column(String(10), primary_key=True)
    #: 本次重置时刻（UTC）；该时刻之前的会话不再计入当日限额。
    reset_at = mapped_column(UTCDateTime(), nullable=False, default=utc_now)
    __table_args__ = (
        CheckConstraint(
            "session_type IN ('practice','chapter_exam')",
            name="ck_practice_quota_reset_session_type",
        ),
    )
