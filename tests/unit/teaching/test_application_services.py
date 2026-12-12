from datetime import datetime, timezone
from uuid import uuid4

import pytest

from contexts.teaching_assistant.application.ask_service import AskConfig, AskService
from contexts.teaching_assistant.application.document_service import DocumentService
from contexts.teaching_assistant.application.kb_service import KnowledgeBaseService, RebuildTarget
from contexts.teaching_assistant.domain.models import (
    DocumentChunk,
    DocumentRecord,
    RetrievedChunk,
)
from shared.common.exception.errors import ForbiddenError


class FakeCoursePermission:
    def __init__(self, allowed=True, fail=False):
        self.allowed = allowed
        self.fail = fail

    async def has_course_access(self, user_id, course_id, *, auth_context=None):
        if self.fail:
            raise RuntimeError("course api timeout")
        return self.allowed


class FakeLLM:
    def __init__(self, reply="这是答案 [1]。", fail=False, stream_chunks=None):
        self.reply = reply
        self.fail = fail
        self.stream_chunks = stream_chunks or ["这是", "答案 [1]。"]
        self.calls = []

    async def generate(self, messages, *, temperature=None):
        self.calls.append(messages)
        if self.fail:
            raise RuntimeError("llm error")
        return self.reply

    async def stream(self, messages, *, temperature=None):
        self.calls.append(messages)
        if self.fail:
            raise RuntimeError("llm stream error")
        for item in self.stream_chunks:
            yield item


class FakeEmbedding:
    async def embed_texts(self, texts):
        return [[0.1, 0.2] for _ in texts]

    async def embed_query(self, text):
        return [0.1, 0.2]


class FakeRerank:
    def __init__(self, score=0.9, fail=False):
        self.score = score
        self.fail = fail

    async def rerank(self, query, candidates, *, top_k):
        if self.fail:
            raise RuntimeError("rerank down")
        return [
            RetrievedChunk(
                chunk=c.chunk,
                vector_score=c.vector_score,
                bm25_score=c.bm25_score,
                rrf_score=c.rrf_score,
                rerank_score=self.score,
            )
            for c in candidates[:top_k]
        ]


class FakeVectorStore:
    def __init__(self, chunks=None, score=0.8):
        self.chunks = chunks or []
        self.score = score
        self.upserted = []

    async def upsert_chunks(self, chunks, embeddings):
        self.upserted.extend(chunks)

    async def delete_document_version(self, document_id, version):
        return None

    async def search(self, query_embedding, *, course_id, published_versions, top_k):
        return [
            RetrievedChunk(chunk=c, vector_score=self.score)
            for c in self.chunks
            if c.course_id == course_id and published_versions.get(c.document_id) == c.document_version
        ][:top_k]


class FakeKeywordRetriever:
    def __init__(self, chunks=None):
        self.chunks = chunks or []

    async def search(self, query, *, course_id, published_versions, top_k):
        return [
            RetrievedChunk(chunk=c, bm25_score=5.0)
            for c in self.chunks
            if c.course_id == course_id and published_versions.get(c.document_id) == c.document_version
        ][:top_k]


class FakeCache:
    def __init__(self, fail_get=False):
        self.data = {}
        self.fail_get = fail_get

    async def get_answer(self, key):
        if self.fail_get:
            raise RuntimeError("redis down")
        return self.data.get(key)

    async def set_answer(self, key, value, *, ttl_seconds):
        self.data[key] = value


class FakeDocRepo:
    def __init__(self, docs=None):
        self.docs = {d.document_id: d for d in (docs or [])}

    async def list_ready_by_course(self, course_id):
        return [d for d in self.docs.values() if d.course_id == course_id and d.status == "ready"]

    async def get_by_id(self, document_id):
        return self.docs.get(document_id)

    async def list_all(self, *, course_id=None):
        return [d for d in self.docs.values() if course_id is None or d.course_id == course_id]

    async def upsert_pending(self, *, course_id, title, file_path, file_type, file_hash):
        for doc in self.docs.values():
            if doc.course_id == course_id and doc.file_path == file_path:
                return doc
        doc_id = str(uuid4())
        doc = DocumentRecord(
            document_id=doc_id,
            course_id=course_id,
            title=title,
            file_path=file_path,
            file_type=file_type,
            version=1,
            status="pending",
            file_hash=file_hash,
        )
        self.docs[doc_id] = doc
        return doc

    async def mark_indexing(self, document_id):
        doc = self.docs[document_id]
        self.docs[document_id] = DocumentRecord(**{**doc.__dict__, "status": "indexing", "error_message": None})

    async def mark_ready(self, document_id, *, version, chunk_count, file_hash=None, title=None):
        doc = self.docs[document_id]
        self.docs[document_id] = DocumentRecord(
            **{
                **doc.__dict__,
                "status": "ready",
                "version": version,
                "chunk_count": chunk_count,
                "file_hash": file_hash if file_hash is not None else doc.file_hash,
                "title": title if title is not None else doc.title,
                "indexed_at": datetime.now(timezone.utc),
            }
        )
        return self.docs[document_id]

    async def mark_failed(self, document_id, *, error_message):
        doc = self.docs[document_id]
        self.docs[document_id] = DocumentRecord(
            **{**doc.__dict__, "status": "failed", "error_message": error_message}
        )


class FakeHistory:
    def __init__(self, recent=None):
        self.recent = recent or []
        self.appended = []

    async def append_exchange(
        self, *, user_id, course_id, conversation_id, user_message, assistant_message, answer_type, source_refs
    ):
        cid = conversation_id or str(uuid4())
        mid = str(uuid4())
        self.appended.append(
            {
                "conversation_id": cid,
                "message_id": mid,
                "user_message": user_message,
                "assistant_message": assistant_message,
                "answer_type": answer_type,
                "source_refs": source_refs,
            }
        )
        return cid, mid

    async def list_recent_turns(self, *, user_id, conversation_id, limit=6):
        return self.recent

    async def list_conversations(self, *, user_id, page, page_size):
        return []

    async def list_messages(self, *, user_id, conversation_id, limit, after_sequence):
        return []


class FakeContentPort:
    def __init__(self, contents):
        self.contents = contents

    async def read_markdown(self, file_path):
        return self.contents[file_path]


def _sample_setup():
    doc = DocumentRecord(
        document_id="doc-1",
        course_id="c-1",
        title="Transformer讲义",
        file_path="transformer.md",
        file_type="md",
        version=1,
        status="ready",
        chunk_count=1,
    )
    chunk = DocumentChunk(
        chunk_id="chunk-1",
        document_id="doc-1",
        document_title="Transformer讲义",
        document_version=1,
        course_id="c-1",
        chapter_id="",
        content="Transformer 使用多头自注意力机制。",
        heading_path=("第1章", "1.1 自注意力"),
        reader_anchor="第1章-1-1-自注意力",
        page_number=5,
    )
    return doc, chunk


async def test_ask_fail_closed_on_permission_error_or_denied():
    doc, chunk = _sample_setup()
    for perm in (FakeCoursePermission(allowed=False), FakeCoursePermission(fail=True)):
        svc = AskService(
            course_permission=perm,
            llm=FakeLLM(),
            embedding=FakeEmbedding(),
            rerank=FakeRerank(),
            vector_store=FakeVectorStore([chunk]),
            keyword_retriever=FakeKeywordRetriever([chunk]),
            cache=FakeCache(),
            document_repo=FakeDocRepo([doc]),
            conversation_history=FakeHistory(),
        )
        with pytest.raises(ForbiddenError):
            await svc.ask(user_id="u-1", course_id="c-1", question="Transformer 是什么？")


async def test_ask_rag_populates_l0_cache_and_cache_hit_still_persists_history():
    doc, chunk = _sample_setup()
    llm = FakeLLM(reply="Transformer 基于自注意力机制 [1]。")
    cache = FakeCache()
    history = FakeHistory()
    svc = AskService(
        course_permission=FakeCoursePermission(),
        llm=llm,
        embedding=FakeEmbedding(),
        rerank=FakeRerank(score=0.88),
        vector_store=FakeVectorStore([chunk]),
        keyword_retriever=FakeKeywordRetriever([chunk]),
        cache=cache,
        document_repo=FakeDocRepo([doc]),
        conversation_history=history,
    )

    res1 = await svc.ask(user_id="u-1", course_id="c-1", question="Transformer 是什么？")
    assert res1.answer_type == "grounded"
    assert res1.from_cache is False
    assert len(res1.source_refs) == 1
    assert res1.source_refs[0].reader_anchor == "第1章-1-1-自注意力"
    assert len(llm.calls) == 1
    assert len(cache.data) == 1

    # 空白与全半角差异命中 L0 精确缓存，不再调用 LLM，但仍然写入对话历史
    res2 = await svc.ask(user_id="u-1", course_id="c-1", question="  Transformer\u3000是什么?")
    assert res2.from_cache is True
    assert res2.answer == res1.answer
    assert res2.source_refs == res1.source_refs
    assert len(llm.calls) == 1
    assert len(history.appended) == 2


async def test_ask_not_found_and_degraded_never_write_cache():
    doc, chunk = _sample_setup()
    cache = FakeCache(fail_get=True)  # Redis 异常旁路
    history = FakeHistory()
    llm = FakeLLM()
    svc_not_found = AskService(
        course_permission=FakeCoursePermission(),
        llm=llm,
        embedding=FakeEmbedding(),
        rerank=FakeRerank(score=0.2),
        vector_store=FakeVectorStore([chunk], score=0.2),
        keyword_retriever=FakeKeywordRetriever([chunk]),
        cache=cache,
        document_repo=FakeDocRepo([doc]),
        conversation_history=history,
        config=AskConfig(min_evidence_score=0.5),
    )
    res_nf = await svc_not_found.ask(user_id="u-1", course_id="c-1", question="量子纠缠怎么写？")
    assert res_nf.answer_type == "not_found"
    assert res_nf.source_refs == ()
    assert len(llm.calls) == 0
    assert len(cache.data) == 0

    svc_degraded = AskService(
        course_permission=FakeCoursePermission(),
        llm=FakeLLM(fail=True),
        embedding=FakeEmbedding(),
        rerank=FakeRerank(score=0.9),
        vector_store=FakeVectorStore([chunk]),
        keyword_retriever=FakeKeywordRetriever([chunk]),
        cache=FakeCache(),
        document_repo=FakeDocRepo([doc]),
        conversation_history=history,
    )
    res_deg = await svc_degraded.ask(user_id="u-1", course_id="c-1", question="Transformer 是什么？")
    assert res_deg.answer_type == "degraded"
    assert len(res_deg.source_refs) == 1
    assert len(cache.data) == 0


async def test_ask_ambiguous_followup_triggers_rewrite_and_stream_emits_events():
    doc, chunk = _sample_setup()
    llm = FakeLLM(reply="Transformer 的自注意力复杂度说明 [1]。", stream_chunks=["自注意力", "讲解 [1]。"])
    history = FakeHistory(recent=[{"role": "user", "message": "讲一下 Transformer"}])
    svc = AskService(
        course_permission=FakeCoursePermission(),
        llm=llm,
        embedding=FakeEmbedding(),
        rerank=FakeRerank(score=0.9),
        vector_store=FakeVectorStore([chunk]),
        keyword_retriever=FakeKeywordRetriever([chunk]),
        cache=FakeCache(),
        document_repo=FakeDocRepo([doc]),
        conversation_history=history,
    )
    events = [
        ev
        async for ev in svc.ask_stream(
            user_id="u-1",
            course_id="c-1",
            question="那它的原理呢？",
            conversation_id="conv-1",
        )
    ]
    assert len(llm.calls) == 2  # 1 次改写 + 1 次流式生成
    assert events[0]["event"] == "delta"
    assert events[-1]["event"] == "done"
    assert events[-1]["data"]["answer_type"] == "grounded"
    assert events[-1]["data"]["source_refs"][0]["document_id"] == "doc-1"


async def test_document_service_and_kb_rebuild_lifecycle():
    md = "<!-- page: 4 -->\n# Transformer\n## 训练原理\n反向传播内容。"
    repo = FakeDocRepo()
    content = FakeContentPort({"transformer.md": md})
    vs = FakeVectorStore()
    kb = KnowledgeBaseService(
        document_repo=repo,
        document_content=content,
        embedding=FakeEmbedding(),
        vector_store=vs,
    )
    out1 = await kb.rebuild([RebuildTarget(course_id="c-1", title="讲义", file_path="transformer.md")])
    assert out1["processed"] == 1
    assert out1["total_chunks"] == 1

    # 同一 hash 再次重建应跳过
    out2 = await kb.rebuild([RebuildTarget(course_id="c-1", title="讲义", file_path="transformer.md")])
    assert out2["skipped"] == 1

    doc_id = next(iter(repo.docs))
    doc_svc = DocumentService(
        course_permission=FakeCoursePermission(),
        document_repo=repo,
        document_content=content,
    )
    doc_res = await doc_svc.get_document_content(user_id="u-1", document_id=doc_id)
    assert doc_res["document_title"] == "讲义"
    assert len(doc_res["anchors"]) == 2
    assert doc_res["anchors"][1]["page_number"] == 4
