"""混合检索 RRF 融合、阈值拒答护栏、引用编号校验与真实出处拼装。"""

import re
from collections.abc import Sequence

from contexts.teaching_assistant.domain.models import RetrievedChunk, SourceRef

_CITATION_RE = re.compile(r"\[(\d+)\]")


def fuse_rrf(
    vector_hits: Sequence[RetrievedChunk],
    keyword_hits: Sequence[RetrievedChunk],
    *,
    k: int = 60,
    top_k: int = 12,
) -> list[RetrievedChunk]:
    """使用 Reciprocal Rank Fusion 合并向量检索与关键词检索结果。"""
    merged: dict[str, dict[str, object]] = {}

    for rank, item in enumerate(vector_hits, start=1):
        cid = item.chunk.chunk_id
        entry = merged.setdefault(
            cid,
            {
                "chunk": item.chunk,
                "vector_score": item.vector_score,
                "bm25_score": 0.0,
                "rrf_score": 0.0,
            },
        )
        entry["vector_score"] = max(float(entry["vector_score"]), item.vector_score)
        entry["rrf_score"] = float(entry["rrf_score"]) + 1.0 / (k + rank)

    for rank, item in enumerate(keyword_hits, start=1):
        cid = item.chunk.chunk_id
        entry = merged.setdefault(
            cid,
            {
                "chunk": item.chunk,
                "vector_score": 0.0,
                "bm25_score": item.bm25_score,
                "rrf_score": 0.0,
            },
        )
        entry["bm25_score"] = max(float(entry["bm25_score"]), item.bm25_score)
        entry["rrf_score"] = float(entry["rrf_score"]) + 1.0 / (k + rank)

    ordered = sorted(
        merged.values(),
        key=lambda e: (float(e["rrf_score"]), float(e["vector_score"]), float(e["bm25_score"])),
        reverse=True,
    )
    return [
        RetrievedChunk(
            chunk=e["chunk"],  # type: ignore[arg-type]
            vector_score=float(e["vector_score"]),
            bm25_score=float(e["bm25_score"]),
            rrf_score=float(e["rrf_score"]),
        )
        for e in ordered[:top_k]
    ]


def has_sufficient_evidence(
    candidates: Sequence[RetrievedChunk],
    *,
    min_score: float,
) -> bool:
    """校验检索证据是否达到拒答阈值（使用 Rerank 或归一化语义分，不用 RRF 分）。"""
    if not candidates:
        return False
    best_score = max(item.evidence_score for item in candidates)
    return best_score >= min_score


def extract_valid_citation_indices(answer_text: str, max_index: int) -> list[int]:
    """提取回答中合法且不越界的 [n] 引用编号（保持出现顺序并去重）。"""
    seen: set[int] = set()
    indices: list[int] = []
    for match in _CITATION_RE.finditer(answer_text):
        idx = int(match.group(1))
        if 1 <= idx <= max_index and idx not in seen:
            seen.add(idx)
            indices.append(idx)
    return indices


def strip_invalid_citations(answer_text: str, max_index: int) -> str:
    """剔除超出候选片段范围的越界引用标记，避免前端展示死链角标。"""

    def _replace(match: re.Match[str]) -> str:
        idx = int(match.group(1))
        return match.group(0) if 1 <= idx <= max_index else ""

    cleaned = _CITATION_RE.sub(_replace, answer_text)
    return re.sub(r"[ \t]{2,}", " ", cleaned).strip()


def _make_quote(content: str, max_chars: int) -> str:
    single_line = re.sub(r"\s+", " ", content).strip()
    if len(single_line) <= max_chars:
        return single_line
    return single_line[: max(1, max_chars - 1)].rstrip() + "…"


def build_source_refs(
    candidates: Sequence[RetrievedChunk],
    cited_indices: Sequence[int],
    *,
    max_quote_chars: int = 240,
) -> tuple[SourceRef, ...]:
    """由后端代码根据真实检索片段拼装结构化 SourceRef。"""
    refs: list[SourceRef] = []
    for idx in cited_indices:
        if not (1 <= idx <= len(candidates)):
            continue
        chunk = candidates[idx - 1].chunk
        refs.append(
            SourceRef(
                ref_index=idx,
                document_id=chunk.document_id,
                document_title=chunk.document_title,
                document_version=chunk.document_version,
                course_id=chunk.course_id,
                chunk_id=chunk.chunk_id,
                heading_path=chunk.heading_path,
                reader_anchor=chunk.reader_anchor,
                page_number=chunk.page_number,
                quote=_make_quote(chunk.content, max_quote_chars),
            )
        )
    return tuple(refs)


def build_degraded_sources(
    candidates: Sequence[RetrievedChunk],
    *,
    limit: int = 3,
    max_quote_chars: int = 240,
) -> tuple[SourceRef, ...]:
    """模型故障降级时返回 Top-K 真实检索片段作为参考出处。"""
    indices = list(range(1, min(limit, len(candidates)) + 1))
    return build_source_refs(candidates, indices, max_quote_chars=max_quote_chars)
