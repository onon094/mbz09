"""self_practice HTTP 请求/响应模型。

本文件属于 interface 层，只做 FastAPI 入参校验与响应序列化，不承载业务规则。
成功响应直接返回业务对象（无 envelope），时间字段由应用层格式化为 ISO 8601 UTC，
金额字段为 JSON number，列表统一 ``{items,page,page_size,total}``。
"""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

# 冻结枚举：题型与会话类型。
QuestionTypeLiteral = Literal["indefinite", "essay", "code", "scenario"]
SessionTypeLiteral = Literal["practice", "chapter_exam"]


class VideoInput(BaseModel):
    """创建会话时的单条视频素材。"""

    model_config = ConfigDict(extra="forbid")

    video_id: str = Field(min_length=1, max_length=128)
    chapter_id: str | None = Field(default=None, max_length=128)
    title: str | None = None
    course_document: str | None = None
    summary: str | None = None
    duration_seconds: float | None = Field(default=None, ge=0)

    @field_validator("video_id")
    @classmethod
    def video_id_not_blank(cls, value: str) -> str:
        """去除首尾空白并拒绝空 video_id。

        参数:
            value: 原始 video_id。

        返回:
            str: 去空白后的 ID。

        异常:
            ValueError: 去空白后为空。
        """
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("video_id 不能为空")
        return cleaned


class CreateSessionRequest(BaseModel):
    """创建练习/考试会话请求，对应设计说明书 §11.2。"""

    model_config = ConfigDict(extra="forbid")

    session_type: SessionTypeLiteral = "practice"
    course_id: str = Field(min_length=1, max_length=128)
    course_title: str = Field(min_length=1, max_length=200)
    chapter_id: str | None = Field(default=None, max_length=128)
    videos: list[VideoInput] = Field(default_factory=list)

    @field_validator("course_id", "course_title")
    @classmethod
    def not_blank(cls, value: str) -> str:
        """去除课程字段首尾空白并拒绝空值。

        参数:
            value: 原始课程 ID 或标题。

        返回:
            str: 去空白后的值。

        异常:
            ValueError: 去空白后为空。
        """
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("课程字段不能为空")
        return cleaned


class AnswerInput(BaseModel):
    """单题作答；形状由领域规则按题型校验。"""

    model_config = ConfigDict(extra="forbid")

    question_id: str = Field(min_length=1)
    answer_content: Any


class SubmitAnswersRequest(BaseModel):
    """提交作答请求，对应设计说明书 §11.3。"""

    model_config = ConfigDict(extra="forbid")

    answers: list[AnswerInput] = Field(default_factory=list)


class CreatedQuestion(BaseModel):
    """创建会话返回的脱敏题面（不含答案/解析）。"""

    question_id: str
    sort_order: int
    question_type: QuestionTypeLiteral
    content: dict[str, Any]
    full_score: float


class CreateSessionResponse(BaseModel):
    """创建会话 201 响应。"""

    practice_id: str
    session_type: SessionTypeLiteral
    question_count: int
    full_score: float
    warnings: list[str]
    questions: list[CreatedQuestion]


class ResultItem(BaseModel):
    """提交后单题结果（含参考答案与解析）。"""

    question_id: str
    question_type: QuestionTypeLiteral
    is_correct: bool | None
    score: float | None
    full_score: float
    grading_status: str
    feedback: str | None
    reference_answer: dict[str, Any]
    explanation: str | None


class SubmitAnswersResponse(BaseModel):
    """提交作答 200 响应。"""

    practice_id: str
    total_score: float | None
    full_score: float
    question_count: int
    correct_count: int
    results: list[ResultItem]


class SessionSummaryResponse(BaseModel):
    """历史/未完成列表的一行。"""

    practice_id: str
    session_type: SessionTypeLiteral
    course_title: str
    question_count: int
    correct_count: int
    total_score: float | None
    full_score: float
    started_at: str
    submitted_at: str | None
    status: str


class SessionListResponse(BaseModel):
    """历史列表响应：{items,page,page_size,total}。"""

    items: list[SessionSummaryResponse]
    page: int
    page_size: int
    total: int


class InProgressListResponse(BaseModel):
    """未完成会话响应：{items,total}（不分页）。"""

    items: list[SessionSummaryResponse]
    total: int


class DetailQuestion(BaseModel):
    """会话详情中的单题；未提交时只设置公开字段。

    使用 ``response_model_exclude_unset=True``，未提交时不会输出答案相关键。
    """

    question_id: str
    sort_order: int
    question_type: QuestionTypeLiteral
    content: dict[str, Any]
    full_score: float
    answer_content: Any | None = None
    is_correct: bool | None = None
    score: float | None = None
    feedback: str | None = None
    grading_status: str | None = None
    reference_answer: dict[str, Any] | None = None
    explanation: str | None = None


class SessionDetailResponse(BaseModel):
    """会话详情响应：元信息 + questions[]。"""

    practice_id: str
    session_type: SessionTypeLiteral
    course_id: str
    course_title: str
    video_ids: list[str]
    status: str
    started_at: str
    submitted_at: str | None
    total_score: float | None
    full_score: float
    question_count: int
    correct_count: int
    questions: list[DetailQuestion]
