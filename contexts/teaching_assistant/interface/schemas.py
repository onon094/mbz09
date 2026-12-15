"""智能助教接口层 Pydantic DTO（统一 snake_case）。"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class SourceRefSchema(BaseModel):
    ref_index: int
    document_id: str
    document_title: str
    document_version: int
    course_id: str
    chunk_id: str
    heading_path: list[str]
    reader_anchor: str
    page_number: int
    quote: str


class AskRequest(BaseModel):
    #: 不传 = 检索知识库全部课件（产品口径：助教不要求选课）
    course_id: str | None = Field(default=None, max_length=128)
    question: str = Field(..., min_length=1, max_length=2000)
    conversation_id: str | None = Field(default=None, min_length=1, max_length=64)


class AskResponse(BaseModel):
    conversation_id: str
    message_id: str
    answer: str
    answer_type: Literal["grounded", "not_found", "degraded"]
    from_cache: bool
    source_refs: list[SourceRefSchema]
    created_at: datetime
    #: 实际检索用的知识库课程；None = 全知识库（助教默认不选课）
    kb_course_id: str | None = None
    #: all（全库，默认）| course（限定课程）| fallback（课程无课件退回全库）| empty（知识库为空）
    kb_scope: str = "all"


class AnchorItemSchema(BaseModel):
    heading_path: list[str]
    reader_anchor: str
    page_number: int


class DocumentContentResponse(BaseModel):
    document_id: str
    document_title: str
    document_version: int
    course_id: str
    content_md: str
    anchors: list[AnchorItemSchema]


class ConversationSummarySchema(BaseModel):
    conversation_id: str
    last_message_time: str | None = None
    message_count: int


class ConversationListResponse(BaseModel):
    items: list[ConversationSummarySchema]
    page: int
    page_size: int


class DeleteConversationResponse(BaseModel):
    deleted: bool
    conversation_id: str


class ConversationMessageSchema(BaseModel):
    message_id: str
    conversation_id: str
    role: str
    message: str
    course_id: str | None = None
    answer_type: str | None = None
    source_refs: list[dict] = Field(default_factory=list)
    sequence_no: int
    create_time: str


class ConversationMessagesResponse(BaseModel):
    conversation_id: str
    items: list[ConversationMessageSchema]
    limit: int
    after_sequence: int


class FeedbackRequest(BaseModel):
    conversation_id: str = Field(..., min_length=1, max_length=64)
    message_id: str = Field(..., min_length=1, max_length=64)
    rating: Literal["up", "down"]
    reason: str | None = Field(default=None, max_length=500)


class FeedbackResponse(BaseModel):
    accepted: bool
    message_id: str


class RebuildTargetSchema(BaseModel):
    course_id: str = Field(..., min_length=1, max_length=128)
    title: str = Field(..., min_length=1, max_length=200)
    file_path: str = Field(..., min_length=1, max_length=500)
    file_type: str = Field(default="md", min_length=1, max_length=20)


class KbRebuildRequest(BaseModel):
    course_id: str | None = Field(default=None, max_length=128)
    targets: list[RebuildTargetSchema] | None = None
    force: bool = False


class KbRebuildResponse(BaseModel):
    processed: int
    skipped: int
    failed: int
    total_chunks: int
    errors: list[dict[str, str]]


class KbDocumentStatusSchema(BaseModel):
    document_id: str
    course_id: str
    title: str
    version: int
    status: str
    chunk_count: int
    indexed_at: str | None = None
    error_message: str | None = None


class KbStatusResponse(BaseModel):
    is_rebuilding: bool
    total_documents: int
    ready_documents: int
    indexing_documents: int
    failed_documents: int
    pending_documents: int
    total_chunks: int
    documents: list[KbDocumentStatusSchema]
