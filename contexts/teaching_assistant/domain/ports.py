"""智能助教领域端口定义（Ports & Adapters 依赖倒置边界）。"""

from collections.abc import AsyncIterator
from typing import Any, Protocol, runtime_checkable

from contexts.teaching_assistant.domain.models import (
    AnswerType,
    CachedAnswer,
    DocumentChunk,
    DocumentRecord,
    RetrievedChunk,
)


@runtime_checkable
class CoursePermissionPort(Protocol):
    """校验学员是否有权访问指定课程。"""

    async def has_course_access(
        self,
        user_id: str,
        course_id: str,
        *,
        auth_context: dict[str, Any] | None = None,
    ) -> bool: ...


@runtime_checkable
class LLMTextPort(Protocol):
    """纯文本生成与流式增量端口。"""

    async def generate(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float | None = None,
    ) -> str: ...

    def stream(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float | None = None,
    ) -> AsyncIterator[str]: ...


@runtime_checkable
class EmbeddingPort(Protocol):
    """文本向量化端口。"""

    async def embed_texts(self, texts: list[str]) -> list[list[float]]: ...

    async def embed_query(self, text: str) -> list[float]: ...


@runtime_checkable
class RerankPort(Protocol):
    """候选切片精排端口。"""

    async def rerank(
        self,
        query: str,
        candidates: list[RetrievedChunk],
        *,
        top_k: int,
    ) -> list[RetrievedChunk]: ...


@runtime_checkable
class ChunkVectorStorePort(Protocol):
    """向量库切片读写与检索端口。"""

    async def upsert_chunks(
        self,
        chunks: list[DocumentChunk],
        embeddings: list[list[float]],
    ) -> None: ...

    async def delete_document_version(self, document_id: str, version: int) -> None: ...

    async def search(
        self,
        query_embedding: list[float],
        *,
        course_id: str | None,
        published_versions: dict[str, int],
        top_k: int,
    ) -> list[RetrievedChunk]: ...


@runtime_checkable
class KeywordRetrieverPort(Protocol):
    """关键词检索端口（BM25）。"""

    async def search(
        self,
        query: str,
        *,
        course_id: str | None,
        published_versions: dict[str, int],
        top_k: int,
    ) -> list[RetrievedChunk]: ...


@runtime_checkable
class ExactAnswerCachePort(Protocol):
    """L0 精确问答缓存端口。"""

    async def get_answer(self, key: str) -> CachedAnswer | None: ...

    async def set_answer(
        self,
        key: str,
        value: CachedAnswer,
        *,
        ttl_seconds: int,
    ) -> None: ...


@runtime_checkable
class DocumentRepositoryPort(Protocol):
    """课件文档元数据仓储端口。"""

    async def list_ready_by_course(self, course_id: str) -> list[DocumentRecord]: ...

    async def list_ready_all(self) -> list[DocumentRecord]: ...

    async def get_by_id(self, document_id: str) -> DocumentRecord | None: ...

    async def list_all(self, *, course_id: str | None = None) -> list[DocumentRecord]: ...

    async def upsert_pending(
        self,
        *,
        course_id: str,
        title: str,
        file_path: str,
        file_type: str,
        file_hash: str,
    ) -> DocumentRecord: ...

    async def mark_indexing(self, document_id: str) -> None: ...

    async def mark_ready(
        self,
        document_id: str,
        *,
        version: int,
        chunk_count: int,
        file_hash: str | None = None,
        title: str | None = None,
    ) -> DocumentRecord: ...

    async def mark_failed(self, document_id: str, *, error_message: str) -> None: ...


@runtime_checkable
class DocumentContentPort(Protocol):
    """读取受控目录下 Markdown 课件正文。"""

    async def read_markdown(self, file_path: str) -> str: ...


@runtime_checkable
class ConversationHistoryPort(Protocol):
    """会话消息读写端口。"""

    async def append_exchange(
        self,
        *,
        user_id: str,
        course_id: str | None,
        conversation_id: str | None,
        user_message: str,
        assistant_message: str,
        answer_type: AnswerType,
        source_refs: list[dict[str, Any]],
    ) -> tuple[str, str]: ...

    async def list_recent_turns(
        self,
        *,
        user_id: str,
        conversation_id: str,
        limit: int = 6,
    ) -> list[dict[str, str]]: ...

    async def list_conversations(
        self,
        *,
        user_id: str,
        page: int,
        page_size: int,
    ) -> list[dict[str, Any]]: ...

    async def list_messages(
        self,
        *,
        user_id: str,
        conversation_id: str,
        limit: int,
        after_sequence: int,
    ) -> list[dict[str, Any]]: ...

    async def delete_conversation(
        self,
        *,
        user_id: str,
        conversation_id: str,
    ) -> None: ...


@runtime_checkable
class FeedbackPort(Protocol):
    """回答反馈记录端口。"""

    async def save_feedback(
        self,
        *,
        user_id: str,
        conversation_id: str,
        message_id: str,
        rating: str,
        reason: str | None = None,
    ) -> None: ...
