"""基于 shared MilvusConnection 的 teaching_assistant_chunks 向量库适配器。"""

import asyncio
import json
import sys

from contexts.teaching_assistant.domain.models import DocumentChunk, RetrievedChunk
from shared.infrastructure.vectorstore.client import MilvusConnection


def _escape_expr_str(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _fit_utf8(value: str, max_bytes: int) -> str:
    """按 UTF-8 字节上限截断字符串。

    Milvus 的 VARCHAR max_length 按字节校验，直接按字符切片会让中文内容超限。

    参数:
        value: 原始字符串。
        max_bytes: 字段允许的最大字节数。

    返回:
        str: 不超过 max_bytes 字节的字符串；截断时丢弃不完整的多字节尾部。
    """
    encoded = value.encode("utf-8")
    if len(encoded) <= max_bytes:
        return value
    return encoded[:max_bytes].decode("utf-8", errors="ignore")


def _fit_heading_path(parts: tuple[str, ...] | list[str], max_bytes: int = 1000) -> str:
    """序列化标题路径；超过字段字节上限时从最深层标题开始丢弃，保持 JSON 合法。

    参数:
        parts: 标题路径，按从总标题到当前小节的顺序。
        max_bytes: heading_path 字段允许的最大字节数。

    返回:
        str: 合法 JSON 数组字符串，UTF-8 字节数不超过 max_bytes。
    """
    kept = list(parts)
    while kept:
        serialized = json.dumps(kept, ensure_ascii=False)
        if len(serialized.encode("utf-8")) <= max_bytes:
            return serialized
        kept.pop()
    return "[]"


def _build_version_filter(course_id: str | None, published_versions: dict[str, int]) -> str:
    """构造版本过滤表达式。

    `course_id` 为 None 表示「全知识库检索」（助教已取消课程选择），此时不再限制课程。
    """
    if not published_versions:
        return 'document_version < 0'
    clauses = [
        f'(document_id == "{_escape_expr_str(doc_id)}" and document_version == {int(ver)})'
        for doc_id, ver in published_versions.items()
    ]
    version_expr = " or ".join(clauses)
    if course_id is None:
        return f"({version_expr})"
    return f'course_id == "{_escape_expr_str(course_id)}" and ({version_expr})'


class MilvusChunkStore:
    """封装 pymilvus MilvusClient 操作，统一通过 asyncio.to_thread 调用同步 SDK。"""

    def __init__(
        self,
        connection: MilvusConnection,
        *,
        collection_name: str = "teaching_assistant_chunks",
        embedding_dim: int = 1024,
    ) -> None:
        self._connection = connection
        self._collection_name = collection_name
        self._embedding_dim = embedding_dim
        self._collection_ready = False
        self._collection_loaded = False

    def _ensure_collection_sync(self, client, dim: int) -> None:
        if self._collection_ready:
            return
        if client.has_collection(self._collection_name):
            self._collection_ready = True
            return

        from pymilvus import DataType

        schema = client.create_schema(auto_id=False, enable_dynamic_field=False)
        schema.add_field("chunk_id", DataType.VARCHAR, is_primary=True, max_length=64)
        schema.add_field("document_id", DataType.VARCHAR, max_length=64)
        schema.add_field("document_version", DataType.INT64)
        schema.add_field("course_id", DataType.VARCHAR, max_length=128)
        schema.add_field("chapter_id", DataType.VARCHAR, max_length=128)
        schema.add_field("content", DataType.VARCHAR, max_length=8192)
        schema.add_field("document_title", DataType.VARCHAR, max_length=256)
        schema.add_field("heading_path", DataType.VARCHAR, max_length=1024)
        schema.add_field("reader_anchor", DataType.VARCHAR, max_length=256)
        schema.add_field("page_number", DataType.INT64)
        schema.add_field("embedding", DataType.FLOAT_VECTOR, dim=dim)

        # Windows 下 Lite 的 AUTOINDEX 可能在 FAISS 后台建图时崩溃。
        # 小型本地库用精确检索；不修改现有集合或远程索引。
        local_windows = sys.platform == "win32" and not self._connection.settings.milvus_uri.startswith(
            ("http://", "https://")
        )
        index_params = client.prepare_index_params()
        index_params.add_index(
            field_name="embedding",
            index_type="FLAT" if local_windows else "AUTOINDEX",
            metric_type="COSINE",
        )
        client.create_collection(
            collection_name=self._collection_name,
            schema=schema,
            index_params=index_params,
        )
        self._collection_ready = True
        self._collection_loaded = True

    def _ensure_loaded_sync(self, client) -> None:
        if self._collection_loaded:
            return
        if hasattr(client, "get_load_state") and hasattr(client, "load_collection"):
            state_info = client.get_load_state(self._collection_name)
            state_name = str(state_info.get("state", "") if isinstance(state_info, dict) else "").lower()
            if state_name != "loaded":
                client.load_collection(self._collection_name)
        elif hasattr(client, "load_collection"):
            client.load_collection(self._collection_name)
        self._collection_loaded = True

    def _upsert_sync(
        self,
        client,
        chunks: list[DocumentChunk],
        embeddings: list[list[float]],
    ) -> None:
        if not chunks:
            return
        dim = len(embeddings[0]) if embeddings and embeddings[0] else self._embedding_dim
        self._ensure_collection_sync(client, dim)
        rows = [
            {
                "chunk_id": chunk.chunk_id,
                "document_id": chunk.document_id,
                "document_version": int(chunk.document_version),
                "course_id": chunk.course_id,
                "chapter_id": chunk.chapter_id,
                # Milvus VARCHAR 的 max_length 按字节计算，统一用 UTF-8 字节上限截断。
                "content": _fit_utf8(chunk.content, 8000),
                "document_title": _fit_utf8(chunk.document_title, 250),
                "heading_path": _fit_heading_path(chunk.heading_path),
                "reader_anchor": _fit_utf8(chunk.reader_anchor, 250),
                "page_number": int(chunk.page_number),
                "embedding": vec,
            }
            for chunk, vec in zip(chunks, embeddings, strict=True)
        ]
        client.upsert(collection_name=self._collection_name, data=rows)

    async def upsert_chunks(
        self,
        chunks: list[DocumentChunk],
        embeddings: list[list[float]],
    ) -> None:
        if not chunks:
            return
        client = await self._connection.aget_client()
        await asyncio.to_thread(self._upsert_sync, client, chunks, embeddings)

    def _delete_version_sync(self, client, document_id: str, version: int) -> None:
        if not client.has_collection(self._collection_name):
            return
        safe_id = _escape_expr_str(document_id)
        client.delete(
            collection_name=self._collection_name,
            filter=f'document_id == "{safe_id}" and document_version == {int(version)}',
        )

    async def delete_document_version(self, document_id: str, version: int) -> None:
        client = await self._connection.aget_client()
        await asyncio.to_thread(self._delete_version_sync, client, document_id, version)

    def _search_sync(
        self,
        client,
        query_embedding: list[float],
        course_id: str | None,
        published_versions: dict[str, int],
        top_k: int,
    ) -> list[RetrievedChunk]:
        if not published_versions or not client.has_collection(self._collection_name):
            return []
        self._ensure_loaded_sync(client)
        expr = _build_version_filter(course_id, published_versions)
        output_fields = [
            "chunk_id",
            "document_id",
            "document_version",
            "course_id",
            "chapter_id",
            "content",
            "document_title",
            "heading_path",
            "reader_anchor",
            "page_number",
        ]
        hits_batch = client.search(
            collection_name=self._collection_name,
            data=[query_embedding],
            filter=expr,
            limit=top_k,
            output_fields=output_fields,
        )
        raw_hits = hits_batch[0] if hits_batch else []
        results: list[RetrievedChunk] = []
        for hit in raw_hits:
            entity = hit.get("entity", hit)
            raw_heading = entity.get("heading_path", "[]")
            try:
                heading_tuple = tuple(str(x) for x in json.loads(raw_heading))
            except Exception:
                heading_tuple = ()
            distance = float(hit.get("distance", 0.0))
            similarity = max(0.0, min(1.0, distance))
            chunk = DocumentChunk(
                chunk_id=str(entity["chunk_id"]),
                document_id=str(entity["document_id"]),
                document_title=str(entity["document_title"]),
                document_version=int(entity["document_version"]),
                course_id=str(entity["course_id"]),
                chapter_id=str(entity.get("chapter_id", "")),
                content=str(entity["content"]),
                heading_path=heading_tuple,
                reader_anchor=str(entity.get("reader_anchor", "")),
                page_number=int(entity.get("page_number", 0)),
            )
            results.append(RetrievedChunk(chunk=chunk, vector_score=similarity))
        return results

    async def search(
        self,
        query_embedding: list[float],
        *,
        course_id: str | None,
        published_versions: dict[str, int],
        top_k: int,
    ) -> list[RetrievedChunk]:
        client = await self._connection.aget_client()
        return await asyncio.to_thread(
            self._search_sync,
            client,
            query_embedding,
            course_id,
            published_versions,
            top_k,
        )
