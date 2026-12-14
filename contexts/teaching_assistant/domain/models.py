"""智能助教核心领域对象（纯 Python，不依赖 ORM / Web / SDK）。"""

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal

AnswerType = Literal["grounded", "not_found", "degraded"]


@dataclass(frozen=True)
class AnchorItem:
    """Markdown 文档中的章节定位锚点。"""

    heading_path: tuple[str, ...]
    reader_anchor: str
    page_number: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "heading_path": list(self.heading_path),
            "reader_anchor": self.reader_anchor,
            "page_number": self.page_number,
        }


@dataclass(frozen=True)
class DocumentChunk:
    """可检索的课件切片与真实溯源元数据。"""

    chunk_id: str
    document_id: str
    document_title: str
    document_version: int
    course_id: str
    chapter_id: str
    content: str
    heading_path: tuple[str, ...]
    reader_anchor: str
    page_number: int = 0


@dataclass(frozen=True)
class RetrievedChunk:
    """检索/精排阶段的候选片段及其分数。"""

    chunk: DocumentChunk
    vector_score: float = 0.0
    bm25_score: float = 0.0
    rrf_score: float = 0.0
    rerank_score: float | None = None

    @property
    def evidence_score(self) -> float:
        """用于拒答阈值判定的校准相关性分数（绝不使用 RRF 排名分）。"""
        if self.rerank_score is not None:
            return self.rerank_score
        return self.vector_score


@dataclass(frozen=True)
class SourceRef:
    """返回给前端并落库/缓存的结构化课件出处快照。"""

    ref_index: int
    document_id: str
    document_title: str
    document_version: int
    course_id: str
    chunk_id: str
    heading_path: tuple[str, ...]
    reader_anchor: str
    page_number: int
    quote: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "ref_index": self.ref_index,
            "document_id": self.document_id,
            "document_title": self.document_title,
            "document_version": self.document_version,
            "course_id": self.course_id,
            "chunk_id": self.chunk_id,
            "heading_path": list(self.heading_path),
            "reader_anchor": self.reader_anchor,
            "page_number": self.page_number,
            "quote": self.quote,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SourceRef":
        return cls(
            ref_index=int(data["ref_index"]),
            document_id=str(data["document_id"]),
            document_title=str(data["document_title"]),
            document_version=int(data.get("document_version", 1)),
            course_id=str(data["course_id"]),
            chunk_id=str(data["chunk_id"]),
            heading_path=tuple(str(item) for item in data.get("heading_path", [])),
            reader_anchor=str(data.get("reader_anchor", "")),
            page_number=int(data.get("page_number", 0)),
            quote=str(data.get("quote", "")),
        )


@dataclass(frozen=True)
class CachedAnswer:
    """L0 精确缓存记录。"""

    question_norm: str
    answer: str
    source_refs: tuple[SourceRef, ...]
    course_id: str
    kb_version: str
    prompt_version: str
    created_at: datetime

    def to_dict(self) -> dict[str, Any]:
        return {
            "question_norm": self.question_norm,
            "answer": self.answer,
            "source_refs": [ref.to_dict() for ref in self.source_refs],
            "course_id": self.course_id,
            "kb_version": self.kb_version,
            "prompt_version": self.prompt_version,
            "created_at": self.created_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CachedAnswer":
        return cls(
            question_norm=str(data["question_norm"]),
            answer=str(data["answer"]),
            source_refs=tuple(SourceRef.from_dict(item) for item in data.get("source_refs", [])),
            course_id=str(data["course_id"]),
            kb_version=str(data["kb_version"]),
            prompt_version=str(data["prompt_version"]),
            created_at=datetime.fromisoformat(str(data["created_at"])),
        )


@dataclass(frozen=True)
class DocumentRecord:
    """课件文档元数据领域对象。"""

    document_id: str
    course_id: str
    title: str
    file_path: str
    file_type: str
    version: int
    status: str
    file_hash: str | None = None
    chunk_count: int = 0
    error_message: str | None = None
    indexed_at: datetime | None = None


@dataclass(frozen=True)
class AskResult:
    """智能助教一次答疑的领域返回结果。

    `kb_course_id` / `kb_scope` 说明「答案实际依据的知识库范围」：
    平台课程 ID（雪花号）与知识库课件目录名（如 `ai-fullstack`）不是同一套编号，
    因此必须回传给前端，让界面能如实标注依据来源，而不是假装答案是本课程原文。
    """

    conversation_id: str
    message_id: str
    answer: str
    answer_type: AnswerType
    from_cache: bool
    source_refs: tuple[SourceRef, ...]
    created_at: datetime
    #: 实际检索用的知识库课程 ID；None = 全知识库检索（助教默认不选课）
    kb_course_id: str | None = None
    #: all=全库（默认）| course=限定课程 | fallback=课程无课件退回全库 | empty=知识库为空
    kb_scope: str = "all"
