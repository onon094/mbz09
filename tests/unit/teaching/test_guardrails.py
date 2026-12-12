from contexts.teaching_assistant.domain.guardrails import (
    build_degraded_sources,
    build_source_refs,
    extract_valid_citation_indices,
    fuse_rrf,
    has_sufficient_evidence,
    strip_invalid_citations,
)
from contexts.teaching_assistant.domain.models import DocumentChunk, RetrievedChunk


def _chunk(idx: int) -> DocumentChunk:
    return DocumentChunk(
        chunk_id=f"chunk-{idx}",
        document_id="doc-1",
        document_title="讲义",
        document_version=2,
        course_id="course-1",
        chapter_id="ch-1",
        content=f"这是第 {idx} 段课件正文内容，包含重要原理说明。",
        heading_path=("第1章", f"1.{idx} 小节"),
        reader_anchor=f"第1章-1-{idx}-小节",
        page_number=idx + 1,
    )


def test_rrf_fusion_and_threshold_distinction():
    c1, c2 = _chunk(1), _chunk(2)
    vector_hits = [RetrievedChunk(chunk=c1, vector_score=0.82), RetrievedChunk(chunk=c2, vector_score=0.35)]
    keyword_hits = [RetrievedChunk(chunk=c2, bm25_score=9.5), RetrievedChunk(chunk=c1, bm25_score=2.1)]

    fused = fuse_rrf(vector_hits, keyword_hits, top_k=2)
    assert len(fused) == 2
    assert fused[0].rrf_score < 0.1  # RRF 分数本身很小
    assert has_sufficient_evidence(fused, min_score=0.5) is True

    # rerank_score 存在时应以 rerank_score 为准
    low_rerank = [RetrievedChunk(chunk=c1, vector_score=0.85, rrf_score=0.03, rerank_score=0.18)]
    assert has_sufficient_evidence(low_rerank, min_score=0.4) is False


def test_citation_validation_and_source_assembly():
    c1, c2 = _chunk(1), _chunk(2)
    candidates = [
        RetrievedChunk(chunk=c1, rerank_score=0.9),
        RetrievedChunk(chunk=c2, rerank_score=0.7),
    ]
    raw = "根据课件，结论如下 [2] 且补充如下 [1]，不要看不存在的 [9] 或 [2]。"
    indices = extract_valid_citation_indices(raw, max_index=len(candidates))
    assert indices == [2, 1]

    cleaned = strip_invalid_citations(raw, max_index=len(candidates))
    assert "[9]" not in cleaned
    assert "[2]" in cleaned and "[1]" in cleaned

    refs = build_source_refs(candidates, indices)
    assert [r.ref_index for r in refs] == [2, 1]
    assert refs[0].chunk_id == "chunk-2"
    assert refs[0].page_number == 3
    assert refs[0].document_version == 2

    degraded = build_degraded_sources(candidates, limit=1)
    assert len(degraded) == 1
    assert degraded[0].chunk_id == "chunk-1"
