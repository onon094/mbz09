"""知识库状态查询与课件切块向量化重建编排。"""

import asyncio
import contextlib
import hashlib
from dataclasses import dataclass
from typing import Any

from contexts.teaching_assistant.domain.chunking import (
    format_chunk_for_embedding,
    split_markdown_to_chunks,
)
from contexts.teaching_assistant.domain.ports import (
    ChunkVectorStorePort,
    DocumentContentPort,
    DocumentRepositoryPort,
    EmbeddingPort,
)
from shared.common.exception.errors import ConflictError


@dataclass(frozen=True)
class RebuildTarget:
    course_id: str
    title: str
    file_path: str
    file_type: str = "md"


class KnowledgeBaseService:
    """管理课件登记、切分、向量化入库与版本切换。"""

    def __init__(
        self,
        *,
        document_repo: DocumentRepositoryPort,
        document_content: DocumentContentPort,
        embedding: EmbeddingPort,
        vector_store: ChunkVectorStorePort,
        max_chunk_chars: int = 700,
        overlap_chars: int = 80,
    ) -> None:
        self._document_repo = document_repo
        self._document_content = document_content
        self._embedding = embedding
        self._vector_store = vector_store
        self._max_chunk_chars = max_chunk_chars
        self._overlap_chars = overlap_chars
        self._rebuild_lock = asyncio.Lock()

    async def get_status(self, *, course_id: str | None = None) -> dict[str, Any]:
        docs = await self._document_repo.list_all(course_id=course_id)
        counts = {"pending": 0, "indexing": 0, "ready": 0, "failed": 0}
        total_chunks = 0
        items: list[dict[str, Any]] = []
        for doc in docs:
            if doc.status in counts:
                counts[doc.status] += 1
            if doc.chunk_count > 0 and (doc.status == "ready" or doc.indexed_at is not None):
                total_chunks += doc.chunk_count
            items.append(
                {
                    "document_id": doc.document_id,
                    "course_id": doc.course_id,
                    "title": doc.title,
                    "version": doc.version,
                    "status": doc.status,
                    "chunk_count": doc.chunk_count,
                    "indexed_at": doc.indexed_at.isoformat() if doc.indexed_at else None,
                    "error_message": doc.error_message,
                }
            )
        return {
            "is_rebuilding": self._rebuild_lock.locked(),
            "total_documents": len(docs),
            "ready_documents": counts["ready"],
            "indexing_documents": counts["indexing"],
            "failed_documents": counts["failed"],
            "pending_documents": counts["pending"],
            "total_chunks": total_chunks,
            "documents": items,
        }

    async def rebuild(
        self,
        targets: list[RebuildTarget] | None = None,
        *,
        course_id: str | None = None,
        force: bool = False,
    ) -> dict[str, Any]:
        if self._rebuild_lock.locked():
            raise ConflictError("知识库重建正在执行中，请勿重复触发")

        async with self._rebuild_lock:
            resolved_targets = targets
            if resolved_targets is None:
                existing = await self._document_repo.list_all(course_id=course_id)
                resolved_targets = [
                    RebuildTarget(
                        course_id=doc.course_id,
                        title=doc.title,
                        file_path=doc.file_path,
                        file_type=doc.file_type,
                    )
                    for doc in existing
                ]

            processed = 0
            skipped = 0
            failed = 0
            total_chunks = 0
            errors: list[dict[str, str]] = []

            for target in resolved_targets:
                doc = None
                try:
                    content_md = await self._document_content.read_markdown(target.file_path)
                    file_hash = hashlib.sha256(content_md.encode("utf-8")).hexdigest()
                    doc = await self._document_repo.upsert_pending(
                        course_id=target.course_id,
                        title=target.title,
                        file_path=target.file_path,
                        file_type=target.file_type,
                        file_hash=file_hash,
                    )
                    if (
                        not force
                        and doc.status == "ready"
                        and doc.file_hash == file_hash
                        and doc.chunk_count > 0
                    ):
                        skipped += 1
                        continue

                    has_published = doc.indexed_at is not None and doc.chunk_count > 0
                    next_version = doc.version + 1 if has_published else doc.version
                    await self._document_repo.mark_indexing(doc.document_id)

                    chunks = split_markdown_to_chunks(
                        content_md,
                        document_id=doc.document_id,
                        document_title=target.title,
                        document_version=next_version,
                        course_id=doc.course_id,
                        max_chars=self._max_chunk_chars,
                        overlap_chars=self._overlap_chars,
                    )
                    if not chunks:
                        raise ValueError("文档切块结果为空")

                    texts = [format_chunk_for_embedding(c) for c in chunks]
                    embeddings = await self._embedding.embed_texts(texts)
                    if len(embeddings) != len(chunks):
                        raise ValueError("向量数量与切片数量不一致")

                    await self._vector_store.upsert_chunks(chunks, embeddings)
                    await self._document_repo.mark_ready(
                        doc.document_id,
                        version=next_version,
                        chunk_count=len(chunks),
                        file_hash=file_hash,
                        title=target.title,
                    )
                    if has_published and next_version != doc.version:
                        with contextlib.suppress(Exception):
                            await self._vector_store.delete_document_version(
                                doc.document_id, doc.version
                            )
                    processed += 1
                    total_chunks += len(chunks)
                except Exception as exc:
                    failed += 1
                    err_msg = str(exc)[:300] or type(exc).__name__
                    errors.append({"file_path": target.file_path, "error": err_msg})
                    if doc is not None:
                        await self._document_repo.mark_failed(
                            doc.document_id, error_message=err_msg
                        )

            return {
                "processed": processed,
                "skipped": skipped,
                "failed": failed,
                "total_chunks": total_chunks,
                "errors": errors,
            }
