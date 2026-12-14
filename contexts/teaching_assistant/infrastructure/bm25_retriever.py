"""轻量纯 Python BM25 关键词检索器（零额外第三方依赖，按已发布版本过滤）。"""

import math
import re
from collections import Counter

from contexts.teaching_assistant.domain.chunking import split_markdown_to_chunks
from contexts.teaching_assistant.domain.models import DocumentChunk, RetrievedChunk
from contexts.teaching_assistant.domain.ports import DocumentContentPort, DocumentRepositoryPort

_ALNUM_TOKEN_RE = re.compile(r"[a-zA-Z0-9_]+")
_CJK_SEQ_RE = re.compile(r"[\u4e00-\u9fff]+")


def tokenize_for_bm25(text: str) -> list[str]:
    """中英文混合分词：英文/代码按标识符切分，中文按**二元组**切分。

    刻意不再输出单字：中文单字（"的""是""天""气"）在 1600+ 切片里几乎处处命中，
    IDF 被拉平后 BM25 分数失去区分度——实测「今天天气怎么样」得分 69，
    比真正相关的「过拟合是什么」还高，导致拒答阈值完全失效。
    只有一个汉字的片段（如单独一个"熵"）仍保留该字，避免短查询零召回。
    """
    tokens = [tok.lower() for tok in _ALNUM_TOKEN_RE.findall(text)]
    for seq in _CJK_SEQ_RE.findall(text):
        if len(seq) == 1:
            tokens.append(seq)
            continue
        tokens.extend(seq[i : i + 2] for i in range(len(seq) - 1))
    return tokens


class LocalBM25KeywordRetriever:
    """针对课程已发布文档切块执行 BM25 评分并按版本键缓存内存分词索引。"""

    def __init__(
        self,
        *,
        document_repo: DocumentRepositoryPort,
        document_content: DocumentContentPort,
        max_chunk_chars: int = 700,
        overlap_chars: int = 80,
    ) -> None:
        self._document_repo = document_repo
        self._document_content = document_content
        self._max_chunk_chars = max_chunk_chars
        self._overlap_chars = overlap_chars
        self._doc_chunks_cache: dict[tuple[str, int], list[tuple[DocumentChunk, Counter[str], int]]] = {}

    async def _load_course_chunks(
        self,
        course_id: str | None,
        published_versions: dict[str, int],
    ) -> list[tuple[DocumentChunk, Counter[str], int]]:
        # course_id 为 None：全知识库语料（助教取消选课后的默认行为）。
        # 注意：这里必须真的走全库，否则 BM25 通道恒为 0 命中，混合检索退化成纯向量。
        if course_id is None:
            list_ready_all = getattr(self._document_repo, "list_ready_all", None)
            if list_ready_all is not None:
                docs = await list_ready_all()
            else:
                docs = [
                    doc
                    for doc in await self._document_repo.list_all()
                    if doc.indexed_at is not None and (doc.chunk_count or 0) > 0
                ]
        else:
            docs = await self._document_repo.list_ready_by_course(course_id)
        entries: list[tuple[DocumentChunk, Counter[str], int]] = []
        for doc in docs:
            expected_ver = published_versions.get(doc.document_id)
            if expected_ver is None:
                continue
            key = (doc.document_id, expected_ver)
            cached = self._doc_chunks_cache.get(key)
            if cached is None:
                text = await self._document_content.read_markdown(doc.file_path)
                chunks = split_markdown_to_chunks(
                    text,
                    document_id=doc.document_id,
                    document_title=doc.title,
                    document_version=expected_ver,
                    course_id=doc.course_id,
                    max_chars=self._max_chunk_chars,
                    overlap_chars=self._overlap_chars,
                )
                cached = []
                for chunk in chunks:
                    header = " ".join(chunk.heading_path)
                    toks = tokenize_for_bm25(f"{chunk.document_title} {header} {chunk.content}")
                    cached.append((chunk, Counter(toks), len(toks)))
                self._doc_chunks_cache[key] = cached
            entries.extend(cached)
        return entries

    async def search(
        self,
        query: str,
        *,
        course_id: str | None,
        published_versions: dict[str, int],
        top_k: int,
    ) -> list[RetrievedChunk]:
        if not published_versions:
            return []
        query_tokens = tokenize_for_bm25(query)
        if not query_tokens:
            return []
        corpus = await self._load_course_chunks(course_id, published_versions)
        if not corpus:
            return []

        n_docs = len(corpus)
        avg_dl = sum(dl for _, _, dl in corpus) / max(1, n_docs)
        doc_freq: dict[str, int] = {}
        unique_q = set(query_tokens)
        for q_tok in unique_q:
            doc_freq[q_tok] = sum(1 for _, tf_map, _ in corpus if q_tok in tf_map)

        k1 = 1.5
        b = 0.75
        scored: list[RetrievedChunk] = []
        for chunk, tf_map, dl in corpus:
            score = 0.0
            for q_tok in query_tokens:
                tf = tf_map.get(q_tok, 0)
                if tf == 0:
                    continue
                df = doc_freq.get(q_tok, 0)
                idf = math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))
                denom = tf + k1 * (1.0 - b + b * (dl / max(1.0, avg_dl)))
                score += idf * (tf * (k1 + 1.0)) / max(1e-9, denom)
            if score > 0:
                scored.append(RetrievedChunk(chunk=chunk, bm25_score=score))

        scored.sort(key=lambda item: item.bm25_score, reverse=True)
        return scored[:top_k]
