"""FAQ 向量检索（Milvus sales_faq） + 本地关键词兜底。

检索流程（FR-032 的售前 RAG 数据源）：
1. 把用户的问题交给 Embedding 变成查询向量；
2. 去 Milvus 的 sales_faq 集合里找最相似的 FAQ（余弦相似度）；
3. 相似度达到阈值就返回；
4. 任何一步不行（embedding 失败、Milvus 不可用、没命中）就回退到
   LocalFaqRetriever（本地关键词检索），保证 FAQ 问答永不中断。

注意：向量的“重建”在 application/faq_kb_service.py（FR-032 的重建接口），
这个文件只负责“查”。
"""

from __future__ import annotations

import asyncio
import logging

from contexts.sales_assistant.domain.ports import FaqEntry
from contexts.sales_assistant.infrastructure.faq_retriever import LocalFaqRetriever

logger = logging.getLogger(__name__)

# 余弦相似度低于这个阈值视为“没命中”，上层会走兜底话术。
DEFAULT_THRESHOLD = 0.45


class VectorFaqRetriever:
    """用向量（embedding + Milvus sales_faq）召回 FAQ，失败时自动回退本地关键词检索。

    参数：
        embedder: 有 embed_query 的对象（OpenAICompatibleEmbeddingAdapter）
        store: 有 search 的对象（MilvusFaqStore）
        threshold: 命中阈值（低于它不算命中）
        fallback: 本地关键词检索器（默认 LocalFaqRetriever）
    """

    def __init__(
        self,
        embedder,
        store,
        *,
        threshold: float = DEFAULT_THRESHOLD,
        fallback: LocalFaqRetriever | None = None,
    ) -> None:
        self._embedder = embedder
        self._store = store
        self._threshold = threshold
        self._fallback = fallback or LocalFaqRetriever()

    async def search(self, question: str, top_k: int = 3) -> list[FaqEntry]:
        """先走向量检索；没命中或出错就回退本地关键词检索。"""
        try:
            vector = await self._embedder.embed_query(question)
            if vector:
                entries = await self._store.search(vector, top_k=top_k)
                matched = [entry for entry in entries if entry.score >= self._threshold]
                if matched:
                    return matched[:top_k]
        except Exception:  # noqa: BLE001 - 向量查不了就降级，不能影响对话
            logger.warning("faq_vector_search_failed")

        # 兜底：本地字符串检索（纯确定性，不联网）
        return await asyncio.to_thread(self._fallback.search, question, top_k)


class AsyncLocalFaqRetriever:
    """把同步的 LocalFaqRetriever 包成异步端口，方便统一注入。"""

    def __init__(self, retriever: LocalFaqRetriever | None = None) -> None:
        self._retriever = retriever or LocalFaqRetriever()

    async def search(self, question: str, top_k: int = 3) -> list[FaqEntry]:
        return await asyncio.to_thread(self._retriever.search, question, top_k)
