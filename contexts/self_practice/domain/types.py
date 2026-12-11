"""self_practice 领域类型。

本文件属于 domain 层，只放纯 dataclass 与类型别名，不导入 FastAPI、SQLAlchemy、
Redis 或模型 SDK。应用层用这些对象在用例内部传递数据，基础设施层负责把它们映射到
v0.5 的 practice_session / practice_question / practice_answer 三张表。
"""

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

# 冻结的题型枚举，顺序与设计说明书 §10.2 一致。
QuestionType = Literal["indefinite", "essay", "code", "scenario"]
# 冻结的会话类型：自主练习或章节考试。
SessionType = Literal["practice", "chapter_exam"]
# 判分状态：待判、已判、转人工复核。
GradingStatus = Literal["pending", "graded", "manual_review"]

QUESTION_TYPES: tuple[QuestionType, ...] = ("indefinite", "essay", "code", "scenario")
SESSION_TYPES: tuple[SessionType, ...] = ("practice", "chapter_exam")


@dataclass(frozen=True)
class ContentItem:
    """出题素材条目（内容不落库，仅用于合并上下文与溯源）。

    属性：
        video_id: 外部视频 ID，落 practice_session.video_ids 与 practice_question.video_id。
        chapter_id: 外部章节 ID，可空；落 practice_question.chapter_id。
        title: 视频标题，仅用于分节，不落库。
        content: 知识点正文（可能为空字符串）。
        summary: 知识点摘要（可能为空字符串）。
        duration_seconds: 视频时长（秒），仅前端准入使用，后端不校验。
    """

    video_id: str
    chapter_id: str | None
    title: str
    content: str
    summary: str
    duration_seconds: float | None = None


@dataclass(frozen=True)
class CountPlan:
    """题量计划；各题型数量之和必须等于 total。"""

    indefinite: int
    essay: int
    code: int
    scenario: int

    @property
    def total(self) -> int:
        """返回四类题量之和。

        返回:
            int: 计划生成的题目总数。
        """
        return self.indefinite + self.essay + self.code + self.scenario


@dataclass(frozen=True)
class GeneratedQuestion:
    """出题生产者返回、尚未落库的题目（含参考答案，禁止直接返回前端）。"""

    question_type: QuestionType
    content: dict[str, Any]
    reference_answer: dict[str, Any]
    explanation: str | None
    video_id: str | None
    chapter_id: str | None
    full_score: Decimal
    question_id: str = ""
    sort_order: int = 0


@dataclass(frozen=True)
class QuestionView:
    """脱敏题面：创建会话与未提交详情只允许返回这些字段。"""

    question_id: str
    sort_order: int
    question_type: QuestionType
    content: dict[str, Any]
    full_score: Decimal


@dataclass(frozen=True)
class GradeItem:
    """判分请求中的一道题；reference_answer 只在后端与判分进程之间传递。"""

    question_id: str
    question_type: QuestionType
    content: dict[str, Any]
    reference_answer: dict[str, Any]
    full_score: Decimal


@dataclass(frozen=True)
class StudentAnswer:
    """学生提交的一道作答；answer_content 已完成形状校验与归一化。"""

    question_id: str
    answer_content: Any


@dataclass(frozen=True)
class GradeResult:
    """判分生产者返回的单题结果；manual_review 时 score/is_correct 必须为 None。"""

    question_id: str
    is_correct: bool | None
    score: Decimal | None
    feedback: str | None
    grading_status: GradingStatus


@dataclass(frozen=True)
class SessionSummary:
    """历史/未完成列表的一行；question_count 与 correct_count 由聚合查询得出。"""

    practice_id: str
    session_type: SessionType
    course_id: str
    course_title: str
    question_count: int
    correct_count: int
    total_score: Decimal | None
    full_score: Decimal
    started_at: datetime
    submitted_at: datetime | None
    status: str


@dataclass(frozen=True)
class StoredSession:
    """已落库会话的只读快照，供应用层做归属与状态判断。"""

    practice_id: str
    student_id: str
    course_id: str
    course_title: str
    video_ids: list[str]
    session_type: SessionType
    status: str
    started_at: datetime
    submitted_at: datetime | None
    total_score: Decimal | None
    full_score: Decimal


@dataclass(frozen=True)
class StoredQuestion:
    """已落库题目的只读快照（含参考答案，不能在未提交时返回前端）。"""

    question_id: str
    practice_id: str
    video_id: str | None
    chapter_id: str | None
    question_type: QuestionType
    content: dict[str, Any]
    reference_answer: dict[str, Any]
    explanation: str | None
    full_score: Decimal
    sort_order: int
    status: str


@dataclass(frozen=True)
class StoredAnswer:
    """已落库作答的只读快照。"""

    answer_id: str
    practice_id: str
    question_id: str
    student_id: str
    answer_content: Any
    is_correct: bool | None
    score: Decimal | None
    feedback: str | None
    grading_status: GradingStatus
    answered_at: datetime


@dataclass(frozen=True)
class NewSession:
    """待插入 practice_session 的字段集合；practice_id 由应用层生成。"""

    practice_id: str
    student_id: str
    course_id: str
    course_title: str
    video_ids: list[str]
    session_type: SessionType
    full_score: Decimal
    started_at: datetime
    status: str = "in_progress"


@dataclass(frozen=True)
class NewQuestion:
    """待插入 practice_question 的字段集合；sort_order 从 1 连续递增。"""

    question_id: str
    practice_id: str
    video_id: str | None
    chapter_id: str | None
    question_type: QuestionType
    content: dict[str, Any]
    reference_answer: dict[str, Any]
    explanation: str | None
    full_score: Decimal
    sort_order: int
    status: str = "active"


@dataclass(frozen=True)
class NewAnswer:
    """待插入 practice_answer 的字段集合；同一学生同一题只有一条记录。"""

    answer_id: str
    practice_id: str
    question_id: str
    student_id: str
    answer_content: Any
    is_correct: bool | None
    score: Decimal | None
    feedback: str | None
    grading_status: GradingStatus
    answered_at: datetime


@dataclass(frozen=True)
class QuestionResult:
    """提交作答后返回的单题结果（含答案与解析，仅提交后可见）。"""

    question_id: str
    question_type: QuestionType
    is_correct: bool | None
    score: Decimal | None
    full_score: Decimal
    grading_status: GradingStatus
    feedback: str | None
    reference_answer: dict[str, Any]
    explanation: str | None


@dataclass(frozen=True)
class CreateSessionResult:
    """创建会话用例的返回值，router 再映射为响应模型。"""

    session: StoredSession
    questions: list[QuestionView]
    warnings: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class SubmitResult:
    """提交作答用例的返回值。"""

    practice_id: str
    total_score: Decimal | None
    full_score: Decimal
    question_count: int
    correct_count: int
    results: list[QuestionResult]


@dataclass(frozen=True)
class SessionDetail:
    """会话详情：未提交只给脱敏题面，已提交追加作答与判分字段。"""

    session: StoredSession
    questions: list[StoredQuestion]
    answers: list[StoredAnswer]
    question_count: int
    correct_count: int
