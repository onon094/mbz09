"""销售助手 FAQ 向量库适配器：只操作 Milvus 的 sales_faq 集合。

职责：把 FAQ 块（问题+关键词+答案+向量）写进 Milvus，并支持搜索、计数、查最近构建时间。

约定（和组员3 对齐，多模块防冲突）：
- 只通过 shared 提供的 MilvusConnection 拿客户端（不自己 new MilvusClient）；
- 只操作 sales_faq 这一个集合，不碰别的模块的集合；
- pymilvus 是同步库，所有同步 SDK 调用都包在 asyncio.to_thread 里，
  避免卡住 FastAPI 的事件循环；
- 搜索前先确保集合已 load。

零基础说明：
- “集合”可以理解成 Milvus 里的一张表，一行 = 一条 FAQ（问题+关键词+答案+向量）。
- “chunk”就是这一条 FAQ 块，这里一条 FAQ 一个 chunk。
"""

import asyncio
import logging
import sys

from contexts.sales_assistant.domain.ports import FaqChunk, FaqEntry
from shared.infrastructure.vectorstore.client import MilvusConnection

logger = logging.getLogger(__name__)

# 集合名：需求文档 FR-032 里写的就是 sales_faq（只这一个集合，别改）。
COLLECTION_NAME = "sales_faq"

# 各个 VARCHAR 字段允许的最大字节数（Milvus 的 max_length 按 UTF-8 字节算，
# 直接按“字数”截断会让中文超限；所以统一按字节截断）。
_MAX_FAQ_ID_BYTES = 64
_MAX_QUESTION_BYTES = 2048
_MAX_KEYWORDS_BYTES = 1024
_MAX_ANSWER_BYTES = 8192
_MAX_BUILT_AT_BYTES = 64

# 一次 query/删除最多处理多少条（FAQ 只有几十条，这个数远远够用）。
_QUERY_LIMIT = 16384
_DELETE_BATCH = 100


def _escape_expr_str(value: str) -> str:
    """把字符串转义后放进 Milvus 的过滤表达式（防止引号把表达式弄坏）。"""
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _fit_utf8(value: str, max_bytes: int) -> str:
    """按 UTF-8 字节上限截断字符串（中文一个字可能占 3 字节）。"""
    text = str(value or "")
    encoded = text.encode("utf-8")
    if len(encoded) <= max_bytes:
        return text
    return encoded[:max_bytes].decode("utf-8", errors="ignore")


class MilvusFaqStore:
    """Milvus sales_faq 集合的读写包装。

    参数：
        connection: shared 的 MilvusConnection（由 FastAPI 依赖 get_vectorstore 注入）
        collection_name: 集合名，固定 sales_faq
        embedding_dim: 向量维度（默认 1024，和 Settings.embedding_dim 一致）
    """

    def __init__(
        self,
        connection: MilvusConnection,
        *,
        collection_name: str = COLLECTION_NAME,
        embedding_dim: int = 1024,
    ) -> None:
        self._connection = connection
        self._collection_name = collection_name
        self._embedding_dim = embedding_dim
        # 两个缓存标记：集合建没建好、集合 load 没 load 好，避免每次都问 Milvus 一遍。
        self._collection_ready = False
        self._collection_loaded = False

    # ---------- 同步 SDK 部分（下面这些都会放到 to_thread 里跑） ----------

    def _ensure_collection_sync(self, client, dim: int) -> None:
        """集合不存在就建集合 + 索引；存在就直接标记为“就绪”。"""
        if self._collection_ready:
            return
        if client.has_collection(self._collection_name):
            self._collection_ready = True
            return

        # 只有真要建集合时才导入 DataType，减少启动时的依赖负担。
        from pymilvus import DataType

        schema = client.create_schema(auto_id=False, enable_dynamic_field=False)
        schema.add_field("faq_id", DataType.VARCHAR, is_primary=True, max_length=_MAX_FAQ_ID_BYTES)
        schema.add_field("question", DataType.VARCHAR, max_length=_MAX_QUESTION_BYTES)
        schema.add_field("keywords", DataType.VARCHAR, max_length=_MAX_KEYWORDS_BYTES)
        schema.add_field("answer", DataType.VARCHAR, max_length=_MAX_ANSWER_BYTES)
        # built_at：这条 FAQ 是哪次重建写进来的时间（用来算集合的“最近构建时间”）。
        schema.add_field("built_at", DataType.VARCHAR, max_length=_MAX_BUILT_AT_BYTES)
        schema.add_field("embedding", DataType.FLOAT_VECTOR, dim=dim)

        # 本地 Windows 的 Milvus Lite 用 AUTOINDEX 可能在建图时崩（教学模块踩过坑），
        # 所以本地 Lite 用精确检索 FLAT；远程 Milvus / 其它环境用 AUTOINDEX。
        milvus_uri = str(getattr(self._connection.settings, "milvus_uri", ""))
        local_windows = sys.platform == "win32" and not milvus_uri.startswith(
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
        """搜索前保证集合已经加载到内存（Milvus 必须 load 后才能查）。"""
        if self._collection_loaded:
            return
        if hasattr(client, "get_load_state") and hasattr(client, "load_collection"):
            state_info = client.get_load_state(self._collection_name)
            state_name = str(
                state_info.get("state", "") if isinstance(state_info, dict) else ""
            ).lower()
            if state_name != "loaded":
                client.load_collection(self._collection_name)
        elif hasattr(client, "load_collection"):
            client.load_collection(self._collection_name)
        self._collection_loaded = True

    def _upsert_sync(
        self, client, chunks: list[FaqChunk], vectors: list[list[float]], built_at: str
    ) -> None:
        """把 FAQ 块 + 向量写进集合（同一个 faq_id 会覆盖旧的那行）。"""
        if not chunks:
            return
        dim = len(vectors[0]) if vectors and vectors[0] else self._embedding_dim
        self._ensure_collection_sync(client, dim)
        # 服务重启后：集合存在但处于 released 状态，写之前也先确保 load 好（避免 query/delete 报 101）。
        self._ensure_loaded_sync(client)
        rows = [
            {
                "faq_id": _fit_utf8(chunk.faq_id, _MAX_FAQ_ID_BYTES),
                "question": _fit_utf8(chunk.question, _MAX_QUESTION_BYTES),
                "keywords": _fit_utf8(chunk.keywords, _MAX_KEYWORDS_BYTES),
                "answer": _fit_utf8(chunk.answer, _MAX_ANSWER_BYTES),
                "built_at": _fit_utf8(built_at, _MAX_BUILT_AT_BYTES),
                "embedding": vector,
            }
            for chunk, vector in zip(chunks, vectors, strict=True)
        ]
        client.upsert(collection_name=self._collection_name, data=rows)

    def _existing_ids_sync(self, client) -> list[str]:
        """查询集合里现在有哪些 faq_id（重建时用来找“已删除的旧条目”）。"""
        if not client.has_collection(self._collection_name):
            return []
        self._ensure_loaded_sync(client)
        rows = client.query(
            collection_name=self._collection_name,
            filter='faq_id != ""',
            output_fields=["faq_id"],
            limit=_QUERY_LIMIT,
        )
        return [str(row.get("faq_id", "")) for row in rows if row.get("faq_id")]

    def _delete_ids_sync(self, client, ids: list[str]) -> None:
        """按 faq_id 删除若干条（faq.md 里已经没有的旧 FAQ）。"""
        if not ids or not client.has_collection(self._collection_name):
            return
        self._ensure_loaded_sync(client)
        # 分小批删，避免表达式太长。
        for start in range(0, len(ids), _DELETE_BATCH):
            batch = ids[start : start + _DELETE_BATCH]
            quoted = ", ".join(f'"{_escape_expr_str(item)}"' for item in batch)
            client.delete(
                collection_name=self._collection_name,
                filter=f"faq_id in [{quoted}]",
            )

    def _search_sync(self, client, vector: list[float], top_k: int) -> list[FaqEntry]:
        """按查询向量做相似度搜索（COSINE 越大越相似）。"""
        if not client.has_collection(self._collection_name):
            return []
        def _do_search():
            return client.search(
                collection_name=self._collection_name,
                data=[vector],
                limit=top_k,
                output_fields=["faq_id", "question", "keywords", "answer"],
            )

        self._ensure_loaded_sync(client)
        try:
            hits_batch = _do_search()
        except Exception:
            # Milvus 重启后集合会回到 released；第一次 search 报错时把“已加载”标记复位，
            # 重新 load 一次再搜。仍失败就把异常抛给上层（VectorFaqRetriever 会退回本地检索）。
            self._collection_loaded = False
            self._ensure_loaded_sync(client)
            hits_batch = _do_search()
        raw_hits = hits_batch[0] if hits_batch else []
        results: list[FaqEntry] = []
        for hit in raw_hits:
            entity = hit.get("entity", hit)
            distance = float(hit.get("distance", 0.0))
            # 没做归一化时余弦可能是负数；这里把分数限制在 0~1 之间。
            similarity = max(0.0, min(1.0, distance))
            results.append(
                FaqEntry(
                    question=str(entity.get("question", "")),
                    answer=str(entity.get("answer", "")),
                    score=similarity,
                )
            )
        return results

    def _count_sync(self, client) -> int:
        """集合里一共有多少行（= chunk 数）。"""
        if not client.has_collection(self._collection_name):
            return 0
        # 重启后集合是 released 状态；先确保 load，避免查询/统计报错。
        self._ensure_loaded_sync(client)
        stats = client.get_collection_stats(self._collection_name)
        try:
            return int(stats.get("row_count", 0))
        except (TypeError, ValueError):
            return 0

    def _last_built_at_sync(self, client) -> str | None:
        """集合里最大的 built_at（= 最近一次重建时间）。"""
        if not client.has_collection(self._collection_name):
            return None
        # 重启后集合是 released 状态；不 load 就 query 会报 MilvusException 101。
        self._ensure_loaded_sync(client)
        rows = client.query(
            collection_name=self._collection_name,
            filter='faq_id != ""',
            output_fields=["built_at"],
            limit=_QUERY_LIMIT,
        )
        values = [str(row.get("built_at") or "") for row in rows]
        values = [value for value in values if value]
        return max(values) if values else None

    # ---------- 异步方法（给 application 层调用） ----------

    async def upsert(
        self, chunks: list[FaqChunk], vectors: list[list[float]], *, built_at: str
    ) -> None:
        client = await self._connection.aget_client()
        await asyncio.to_thread(self._upsert_sync, client, chunks, vectors, built_at)

    async def existing_ids(self) -> list[str]:
        client = await self._connection.aget_client()
        return await asyncio.to_thread(self._existing_ids_sync, client)

    async def delete_ids(self, ids: list[str]) -> None:
        client = await self._connection.aget_client()
        await asyncio.to_thread(self._delete_ids_sync, client, ids)

    async def search(self, vector: list[float], top_k: int = 3) -> list[FaqEntry]:
        client = await self._connection.aget_client()
        return await asyncio.to_thread(self._search_sync, client, vector, top_k)

    async def count(self) -> int:
        client = await self._connection.aget_client()
        return await asyncio.to_thread(self._count_sync, client)

    async def last_built_at(self) -> str | None:
        client = await self._connection.aget_client()
        return await asyncio.to_thread(self._last_built_at_sync, client)
