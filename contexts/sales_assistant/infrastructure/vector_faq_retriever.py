"""FAQ 向量检索：把 faq.md 每条「问题」向量化，按余弦相似度召回。

这是对本地字符串检索（LocalFaqRetriever）的升级，两者实现同一个 FaqRetrieverPort，
业务层（application）不用改。与教学助手不同，销售 FAQ 只有几十条，不需要 Milvus，
直接在进程内做余弦相似度即可——零迁移、零额外依赖。

关键设计（避免把对话拖垮）：
- 向量索引在**首次检索时异步懒建**，之后读内存索引，query 向量每条都走 embedding
  （一次调用，成本极低）；索引和 query 向量任何一步失败，都**同步降级**回
  LocalFaqRetriever，保证 FAQ 问答永不中断（失败可用）。
- faq.md 热加载：比对 mtime，变化就重建向量；重建失败保留旧索引兜底。
- 端口改为异步：search 是 async，和教学助手的 bm25/milvus 检索一致；
  LocalFaqRetriever 通过一个轻量同步->异步适配器接入同一端口。
"""

from __future__ import annotations

import asyncio
import logging
import math
from pathlib import Path

from openai import AsyncOpenAI

from contexts.sales_assistant.domain.ports import FaqEntry
from contexts.sales_assistant.infrastructure.faq_retriever import _FAQ_PATH, LocalFaqRetriever
from shared.infrastructure.llm.usage import record_response_usage

logger = logging.getLogger(__name__)

# 余弦相似度低于这个阈值视为「没命中」，业务层走兜底话术（与本地检索的 0.5 阈值语义一致）。
COSINE_THRESHOLD = 0.5


class _EmbeddingClient:
    """极简 OpenAI 兼容 embedding 客户端（销售 FAQ 专用，不依赖教学助手的私有实现）。

    复用 shared 的 openai 依赖与配置字段；batch_size 固定为 10（兼容国内接口上限）。
    """

    def __init__(self, *, api_key: str, base_url: str, model: str, dimensions: int | None, timeout: float) -> None:
        self._api_key = api_key
        self._base_url = base_url
        self._model = model
        self._dimensions = dimensions
        self._timeout = timeout
        self._client: AsyncOpenAI | None = None

    def _get_client(self) -> AsyncOpenAI:
        if self._client is None:
            self._client = AsyncOpenAI(
                api_key=self._api_key,
                base_url=self._base_url or None,
                timeout=self._timeout,
                max_retries=1,
            )
        return self._client

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        client = self._get_client()
        all_vectors: list[list[float]] = []
        # 国内兼容接口（text-embedding-v4）单次 input 上限 10 条，超出会 400。
        # 分批调用，避免 FAQ 条目多时索引构建直接失败。
        for start in range(0, len(texts), 10):
            batch = texts[start : start + 10]
            kwargs: dict[str, object] = {"model": self._model, "input": batch}
            if self._dimensions and self._dimensions > 0:
                kwargs["dimensions"] = self._dimensions
            resp = await client.embeddings.create(**kwargs)
            record_response_usage(resp, model=self._model, source="sales", kind="embedding")
            ordered = sorted(resp.data, key=lambda item: item.index)
            all_vectors.extend(list(item.embedding) for item in ordered)
        return all_vectors

    async def embed_query(self, text: str) -> list[float]:
        vectors = await self.embed_texts([text])
        return vectors[0] if vectors else []


class VectorFaqRetriever:
    """用 embedding 向量做 FAQ 召回，带字符串检索兜底。

    参数：
        embedder: 有 ``embed_texts`` / ``embed_query`` 方法的对象（OpenAICompatibleEmbeddingAdapter）。
        faq_path: faq.md 路径，默认和 LocalFaqRetriever 一致。
        cosine_threshold: 命中阈值。
    """

    def __init__(
        self,
        embedder,
        *,
        faq_path: Path | None = None,
        cosine_threshold: float = COSINE_THRESHOLD,
    ) -> None:
        self._embedder = embedder
        self._path = Path(faq_path or _FAQ_PATH)
        self._cosine_threshold = cosine_threshold
        # 字符串检索兜底：永远可用，向量不可用时回退到这里。
        self._fallback = LocalFaqRetriever(self._path)
        # 向量索引：[(FaqEntry, 归一化向量)]；None 表示还没建好。
        self._index: list[tuple[FaqEntry, list[float]]] | None = None
        self._indexed_mtime: float | None = None
        self._build_lock = asyncio.Lock()

    # ---------- 向量索引 ----------

    def _needs_rebuild(self) -> bool:
        if self._index is None:
            return True
        try:
            mtime = self._path.stat().st_mtime
        except OSError:
            mtime = None
        return self._indexed_mtime != mtime

    async def _ensure_index(self) -> None:
        """懒建向量索引：索引缺失或 faq.md 被改写时重建。"""
        if not self._needs_rebuild():
            return
        async with self._build_lock:
            if not self._needs_rebuild():
                return
            try:
                entries = self._load_all_entries()
                if not entries:
                    self._index = []
                    self._indexed_mtime = self._current_mtime()
                    return
                texts = [entry.question for entry in entries]
                vectors = await self._embedder.embed_texts(texts)
                if len(vectors) != len(entries):
                    logger.warning("vector_faq_embedding_count_mismatch")
                    return
                self._index = [
                    (entry, self._normalize(vector)) for entry, vector in zip(entries, vectors, strict=False)
                ]
                self._indexed_mtime = self._current_mtime()
            except Exception as exc:  # noqa: BLE001 - 向量失败只降级，不影响主流程
                logger.warning(
                    "vector_faq_index_build_failed", extra={"error": type(exc).__name__}
                )
                self._index = None

    def _current_mtime(self) -> float | None:
        try:
            return self._path.stat().st_mtime
        except OSError:
            return None

    def _load_all_entries(self) -> list[FaqEntry]:
        """读 faq.md 全部条目（复用 LocalFaqRetriever 的解析逻辑）。"""
        return [entry for entry, _keywords in self._fallback._load(self._path)]

    @staticmethod
    def _normalize(vector: list[float]) -> list[float]:
        norm = math.sqrt(sum(v * v for v in vector))
        if norm == 0:
            return list(vector)
        return [v / norm for v in vector]

    @staticmethod
    def _cosine(a: list[float], b: list[float]) -> float:
        return sum(x * y for x, y in zip(a, b, strict=False))

    # ---------- 查询 ----------

    async def search(self, question: str, top_k: int = 3) -> list[FaqEntry]:
        """按向量余弦相似度召回；任何一步失败都降级到字符串检索。

        这是异步端口的主路径（和教学助手检索一致）。query 向量每次实时取，
        索引建好后只读内存。
        """
        await self._ensure_index()
        if not self._index:
            # 索引为空（faq.md 无内容）或建失败：回退字符串检索。
            return await self._to_async(self._fallback.search(question, top_k))

        try:
            query_vector = await self._embedder.embed_query(question)
        except Exception:  # noqa: BLE001
            return await self._to_async(self._fallback.search(question, top_k))
        if not query_vector:
            return await self._to_async(self._fallback.search(question, top_k))

        query_vector = self._normalize(query_vector)
        scored: list[tuple[float, FaqEntry]] = []
        for entry, vector in self._index:
            score = self._cosine(query_vector, vector)
            if score >= self._cosine_threshold:
                scored.append(
                    (score, FaqEntry(question=entry.question, answer=entry.answer, score=score))
                )

        scored.sort(key=lambda item: item[0], reverse=True)
        return [entry for _, entry in scored[:top_k]]

    @staticmethod
    async def _to_async(entries: list[FaqEntry]) -> list[FaqEntry]:
        """同步结果包成可 await（占位，保持返回值语义一致）。"""
        return entries


class AsyncLocalFaqRetriever:
    """把同步的 LocalFaqRetriever 包成异步端口，方便统一注入。"""

    def __init__(self, retriever: LocalFaqRetriever | None = None) -> None:
        self._retriever = retriever or LocalFaqRetriever()

    async def search(self, question: str, top_k: int = 3) -> list[FaqEntry]:
        return self._retriever.search(question, top_k)
