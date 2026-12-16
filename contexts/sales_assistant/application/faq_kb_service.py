"""FR-032：售前 FAQ 向量库（Milvus sales_faq）的重建 + 状态查看。

分工（已和组长/需求确认）：
- FAQ 内容的编辑 + 发布到 faq.md：由管理后台（admin_console）负责，sales 不重复实现；
- 本模块只负责：把 faq.md 里的每条 FAQ 向量化写入 Milvus 的 sales_faq 集合（重建），
  以及报告这个集合的状态（chunk 数、最近构建时间）。

“重建后即时生效”：检索是直接查 Milvus 的 sales_faq 集合（见 vector_faq_retriever），
重建把新数据写进集合后，下一次检索马上就能查到新内容，不需要重启服务。

零基础说明：
- “chunk” = faq.md 里一个 ### 标题下面的那一整条问答；
- “重建” = 把 faq.md 重新读一遍、算向量、把“问题+关键词+答案”写进 sales_faq 集合；
- faq_id 用问题的 sha256 算出来，所以同一条问题每次重建 id 都一样，重建是幂等的。
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
from datetime import datetime, timezone

# ZG-08：应用层只依赖领域（domain），不 import 基础设施（infrastructure）或 shared。
# 所以「读 FAQ 文件」通过端口 FaqSourcePort 注入；「重建失败」用领域异常 FaqRebuildError 表示。
from contexts.sales_assistant.domain.exceptions import FaqRebuildError
from contexts.sales_assistant.domain.ports import (
    EmbeddingPort,
    FaqChunk,
    FaqKbStatus,
    FaqRebuildResult,
    FaqSourcePort,
    FaqVectorStorePort,
)

logger = logging.getLogger(__name__)

# 集合名固定 sales_faq（FR-032 的名字，不要改）。
_COLLECTION_NAME = "sales_faq"

# 国内兼容 embedding 接口单次最多 10 条，这里按 10 条一批向量化。
# 一批失败只算这一批 failed，不会拖垮整次重建。
_EMBED_BATCH_SIZE = 10


def make_faq_id(question: str) -> str:
    """按问题算 faq_id：\"f\" + sha256(问题)[:12]。

    为什么用问题算：faq.md 里一条 FAQ 的“身份”就是它的问题；
    同一条问题每次重建都会得到同一个 id，方便覆盖旧条目、删除已删条目。
    """
    digest = hashlib.sha256(question.strip().encode("utf-8")).hexdigest()[:12]
    return f"f{digest}"


def _chunk_text(chunk: FaqChunk) -> str:
    """喂给 Embedding 的文字：问题 + 关键词 + 答案。

    把关键词也放进去，是因为用户常问的说法可能和标准问题不一样（如“能自学吗”
    对应“跟自学一样啊”）——关键词能提高语义命中率。
    """
    parts = [chunk.question]
    if chunk.keywords:
        parts.append(f"关键词：{chunk.keywords}")
    parts.append(chunk.answer)
    return "\n".join(parts)


def _now_utc_iso() -> str:
    """当前 UTC 时间，ISO 格式（如 2026-12-15T09:30:00Z）。"""
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


class FaqKnowledgeService:
    """FR-032 的两个用例：重建 sales_faq、查看集合状态。"""

    def __init__(
        self,
        embedder: EmbeddingPort | None,
        store: FaqVectorStorePort,
        *,
        source: FaqSourcePort,
        collection_name: str = _COLLECTION_NAME,
    ) -> None:
        self._embedder = embedder
        self._store = store
        self._source = source  # FAQ 内容源（读 faq.md 解析成条目），实现由外部注入
        self._collection_name = collection_name
        # 同一时刻只允许一个重建任务，防止两人同时点重建写出“半新半旧”的数据。
        self._rebuild_lock = asyncio.Lock()

    async def rebuild(self) -> FaqRebuildResult:
        """重建：读 faq.md -> 切块 -> embedding -> 写回 sales_faq -> 清理旧条目。

        返回的 processed / skipped / failed / total_chunks / built_at 就是 FR-032
        要求的“sales_faq 重建结果”。
        """
        if self._embedder is None:
            raise FaqRebuildError("尚未配置 Embedding（EMBEDDING_API_KEY / MODEL / BASE_URL）")

        async with self._rebuild_lock:
            # 第 1 步：读 faq.md，按 ### 切成一条条 FAQ（解析规则由端口 FaqSourcePort 提供）。
            try:
                pairs = self._source.load()
            except Exception as exc:  # noqa: BLE001 - 读文件失败转成明确的业务错误
                raise FaqRebuildError("读取 faq.md 失败") from exc

            # 第 2 步：把每条 FAQ 变成 FaqChunk（问题或答案为空 -> 跳过并计数）。
            chunks: list[FaqChunk] = []
            skipped = 0
            for entry, keywords in pairs:
                question = entry.question.strip()
                answer = entry.answer.strip()
                if not question or not answer:
                    skipped += 1
                    continue
                chunks.append(
                    FaqChunk(
                        faq_id=make_faq_id(question),
                        question=question,
                        keywords=keywords.strip(),
                        answer=answer,
                    )
                )

            # faq.md 里一条有效内容都没有（空文件 / 格式全错）时，直接取消重建：
            # 否则 current_ids 是空集合，下面会把向量库里的旧条目全部删光。
            if not chunks:
                raise FaqRebuildError("faq.md 未解析出有效条目，已取消重建")

            built_at = _now_utc_iso()
            processed = 0
            failed = 0
            # 这次重建里所有 FAQ 的 id；用来挑出“faq.md 里已经没有、要删掉”的旧条目。
            current_ids = {chunk.faq_id for chunk in chunks}

            # 第 3 步：按批做 embedding + 写 Milvus。某批失败只记 failed，继续下一批。
            for start in range(0, len(chunks), _EMBED_BATCH_SIZE):
                batch = chunks[start : start + _EMBED_BATCH_SIZE]
                try:
                    vectors = await self._embedder.embed_texts([_chunk_text(c) for c in batch])
                except Exception:  # noqa: BLE001
                    logger.warning("faq_rebuild_embedding_failed batch_start=%s", start)
                    failed += len(batch)
                    continue
                if len(vectors) != len(batch):
                    logger.warning("faq_rebuild_embedding_count_mismatch batch_start=%s", start)
                    failed += len(batch)
                    continue
                try:
                    await self._store.upsert(batch, vectors, built_at=built_at)
                except Exception:  # noqa: BLE001
                    logger.warning("faq_rebuild_upsert_failed batch_start=%s", start)
                    failed += len(batch)
                    continue
                processed += len(batch)

            # 第 4 步：清理旧条目（faq.md 里删掉的 FAQ，从 sales_faq 集合里也删掉）。
            # 注意：即使这一步失败，也不影响本次已写入的数据，只记日志。
            try:
                old_ids = await self._store.existing_ids()
                stale = [faq_id for faq_id in old_ids if faq_id not in current_ids]
                if stale:
                    await self._store.delete_ids(stale)
            except Exception:  # noqa: BLE001
                logger.warning("faq_rebuild_cleanup_failed")

            # 第 5 步：取集合里当前总数；拿不到就退回“本次成功数”（仍然能返回结果）。
            try:
                total_chunks = await self._store.count()
            except Exception:  # noqa: BLE001
                total_chunks = processed

            return FaqRebuildResult(
                collection=self._collection_name,
                processed=processed,
                skipped=skipped,
                failed=failed,
                total_chunks=total_chunks,
                built_at=built_at,
            )

    async def status(self) -> FaqKbStatus:
        """查看 sales_faq 集合状态：chunk 数 + 最近构建时间。"""
        try:
            chunk_count = await self._store.count()
            last_built_at = await self._store.last_built_at()
        except Exception:  # noqa: BLE001 - 查不到状态就如实报 unavailable，接口不 500
            logger.warning("faq_kb_status_failed")
            return FaqKbStatus(
                collection=self._collection_name,
                chunk_count=0,
                last_built_at=None,
                status="unavailable",
            )

        return FaqKbStatus(
            collection=self._collection_name,
            chunk_count=chunk_count,
            last_built_at=last_built_at,
            status="ready" if chunk_count > 0 else "empty",
        )
