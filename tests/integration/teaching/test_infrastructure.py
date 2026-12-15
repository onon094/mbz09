from pathlib import Path

import fakeredis.aioredis
import httpx
import pytest
from sqlalchemy.pool import StaticPool

from contexts.teaching_assistant.application.kb_service import KnowledgeBaseService, RebuildTarget
from contexts.teaching_assistant.domain.models import (
    CachedAnswer,
    DocumentChunk,
    RetrievedChunk,
    SourceRef,
)
from contexts.teaching_assistant.infrastructure.bm25_retriever import LocalBM25KeywordRetriever
from contexts.teaching_assistant.infrastructure.cache_adapter import SharedExactCacheAdapter
from contexts.teaching_assistant.infrastructure.conversation_adapter import (
    CacheFeedbackAdapter,
    SharedConversationAdapter,
)
from contexts.teaching_assistant.infrastructure.course_permission_adapter import (
    MbzCoursePermissionAdapter,
)
from contexts.teaching_assistant.infrastructure.document_repository import SqlDocumentRepository
from contexts.teaching_assistant.infrastructure.markdown_loader import LocalMarkdownContentStore
from contexts.teaching_assistant.infrastructure.milvus_chunk_store import MilvusChunkStore
from contexts.teaching_assistant.infrastructure.rerank_adapter import HttpRerankAdapter
from shared.common.exception.errors import ForbiddenError, NotFoundError
from shared.common.util.data import utc_now
from shared.infrastructure.cache.store import RedisCacheAdapter
from shared.infrastructure.config.settings import Settings
from shared.infrastructure.conversation import ConversationStore
from shared.infrastructure.db import Base, transaction
from shared.infrastructure.db.models import SysUser
from shared.infrastructure.http.client import HTTPClient
from shared.infrastructure.vectorstore.client import MilvusConnection


@pytest.fixture
async def sqlite_session_factory():
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        yield factory
    finally:
        await engine.dispose()


async def test_sql_document_repository_preserves_previous_published_index_on_failure(sqlite_session_factory):
    repo = SqlDocumentRepository(sqlite_session_factory)
    doc = await repo.upsert_pending(
        course_id="course-1",
        title="Transformer",
        file_path="01.md",
        file_type="md",
        file_hash="abc123",
    )
    assert doc.status == "pending"
    await repo.mark_indexing(doc.document_id)
    ready = await repo.mark_ready(doc.document_id, version=1, chunk_count=8)
    assert ready.status == "ready"
    assert ready.indexed_at is not None

    # 模拟后续新版本入库失败：旧成功版本的 version、chunk_count、indexed_at 必须保留且仍可检索
    await repo.mark_indexing(doc.document_id)
    await repo.mark_failed(doc.document_id, error_message="embedding timeout")
    ready_list = await repo.list_ready_by_course("course-1")
    assert len(ready_list) == 1
    assert ready_list[0].version == 1
    assert ready_list[0].chunk_count == 8
    assert ready_list[0].status == "failed"


async def test_shared_conversation_and_feedback_adapters(sqlite_session_factory):
    async with sqlite_session_factory() as s, transaction(s):
        user = SysUser(username="student1")
        s.add(user)
        await s.flush()
        user_id = user.user_id

    store = ConversationStore(sqlite_session_factory)
    adapter = SharedConversationAdapter(store)
    conv_id, msg_id = await adapter.append_exchange(
        user_id=user_id,
        course_id="course-1",
        conversation_id=None,
        user_message="什么是自注意力？",
        assistant_message="自注意力通过 QKV 计算权重 [1]。",
        answer_type="grounded",
        source_refs=[{"ref_index": 1, "document_id": "doc-1", "quote": "QKV"}],
    )
    turns = await adapter.list_recent_turns(user_id=user_id, conversation_id=conv_id)
    assert [t["role"] for t in turns] == ["user", "assistant"]
    messages = await adapter.list_messages(
        user_id=user_id, conversation_id=conv_id, limit=20, after_sequence=0
    )
    assert len(messages) == 2
    assert messages[1]["answer_type"] == "grounded"
    assert messages[1]["source_refs"][0]["document_id"] == "doc-1"

    # 验证 v0.6 answer_type 真实持久化读回（含带出处降级 degraded 与无依据 not_found）
    await adapter.append_exchange(
        user_id=user_id,
        course_id="course-1",
        conversation_id=conv_id,
        user_message="解释一下位置编码",
        assistant_message="讲解服务暂时繁忙，附相关课件片段：",
        answer_type="degraded",
        source_refs=[{"ref_index": 1, "document_id": "doc-1", "quote": "PE"}],
    )
    await adapter.append_exchange(
        user_id=user_id,
        course_id="course-1",
        conversation_id=conv_id,
        user_message="红烧肉怎么做？",
        assistant_message="课件中未找到相关内容。",
        answer_type="not_found",
        source_refs=[],
    )
    all_msgs = await adapter.list_messages(
        user_id=user_id, conversation_id=conv_id, limit=20, after_sequence=0
    )
    assert len(all_msgs) == 6
    assert [all_msgs[1]["answer_type"], all_msgs[3]["answer_type"], all_msgs[5]["answer_type"]] == [
        "grounded",
        "degraded",
        "not_found",
    ]

    fake_redis = fakeredis.aioredis.FakeRedis(decode_responses=True)
    redis_cache = RedisCacheAdapter(fake_redis, module="teaching")
    feedback = CacheFeedbackAdapter(redis_cache)
    await feedback.save_feedback(
        user_id=user_id,
        conversation_id=conv_id,
        message_id=msg_id,
        rating="up",
    )
    assert await redis_cache.exists(f"teaching:feedback:{user_id}:{msg_id}")

    async with sqlite_session_factory() as s, transaction(s):
        other = SysUser(username="student2")
        s.add(other)
        await s.flush()
        other_id = other.user_id

    with pytest.raises(ForbiddenError):
        await adapter.delete_conversation(user_id=other_id, conversation_id=conv_id)

    await adapter.delete_conversation(user_id=user_id, conversation_id=conv_id)
    assert await adapter.list_conversations(user_id=user_id, page=1, page_size=10) == []
    with pytest.raises(NotFoundError):
        await adapter.list_messages(user_id=user_id, conversation_id=conv_id, limit=20, after_sequence=0)


async def test_redis_exact_cache_roundtrip():
    fake_redis = fakeredis.aioredis.FakeRedis(decode_responses=True)
    redis_cache = RedisCacheAdapter(fake_redis, module="teaching")
    cache = SharedExactCacheAdapter(redis_cache)
    now = utc_now()
    ref = SourceRef(
        ref_index=1,
        document_id="doc-1",
        document_title="讲义",
        document_version=1,
        course_id="c-1",
        chunk_id="ch-1",
        heading_path=("第1章",),
        reader_anchor="第1章",
        page_number=2,
        quote="原文",
    )
    entry = CachedAnswer(
        question_norm="Transformer 是什么?",
        answer="基于自注意力 [1]。",
        source_refs=(ref,),
        course_id="c-1",
        kb_version="kb1",
        prompt_version="v1",
        created_at=now,
    )
    await cache.set_answer("teaching:l0:c-1:kb1:v1:abc", entry, ttl_seconds=60)
    loaded = await cache.get_answer("teaching:l0:c-1:kb1:v1:abc")
    assert loaded is not None
    assert loaded.answer == entry.answer
    assert loaded.source_refs[0].reader_anchor == "第1章"


async def test_markdown_loader_prevents_path_traversal_and_bm25_scores(tmp_path: Path, sqlite_session_factory):
    docs_dir = tmp_path / "docs"
    docs_dir.mkdir()
    md_file = docs_dir / "lesson.md"
    md_file.write_text("<!-- page: 1 -->\n# 列表切片\n切片语法为 lst[::-1] 实现倒序。", encoding="utf-8")
    outside = tmp_path / "secret.md"
    outside.write_text("secret", encoding="utf-8")

    loader = LocalMarkdownContentStore(docs_dir)
    assert "lst[::-1]" in await loader.read_markdown("lesson.md")
    with pytest.raises(ForbiddenError):
        await loader.read_markdown("../secret.md")

    repo = SqlDocumentRepository(sqlite_session_factory)
    doc = await repo.upsert_pending(
        course_id="c-1",
        title="Python基础",
        file_path="lesson.md",
        file_type="md",
        file_hash="h1",
    )
    await repo.mark_ready(doc.document_id, version=1, chunk_count=1)
    bm25 = LocalBM25KeywordRetriever(document_repo=repo, document_content=loader)
    hits = await bm25.search(
        "列表倒序切片",
        course_id="c-1",
        published_versions={doc.document_id: 1},
        top_k=5,
    )
    assert len(hits) == 1
    assert hits[0].bm25_score > 0


async def test_http_rerank_and_course_permission_fail_closed():
    def rerank_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"results": [{"index": 1, "relevance_score": 0.92}, {"index": 0, "relevance_score": 0.41}]},
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(rerank_handler)) as client:
        rerank = HttpRerankAdapter(
            api_key="k",
            base_url="https://rerank.example/v1/rerank",
            model="bge-reranker",
            http_client=client,
        )
        c0 = RetrievedChunk(
            chunk=DocumentChunk("id0", "d1", "t", 1, "c1", "", "a", ("h",), "h", 1),
            vector_score=0.8,
        )
        c1 = RetrievedChunk(
            chunk=DocumentChunk("id1", "d1", "t", 1, "c1", "", "b", ("h",), "h", 1),
            vector_score=0.6,
        )
        ordered = await rerank.rerank("q", [c0, c1], top_k=2)
        assert ordered[0].chunk.chunk_id == "id1"
        assert ordered[0].rerank_score == pytest.approx(0.92)

    def course_handler(request: httpx.Request) -> httpx.Response:
        if request.headers.get("token") == "ok-token":
            return httpx.Response(200, json={"success": True, "data": {"items": [{"courseId": "c-100"}]}})
        return httpx.Response(500, json={"success": False})

    async with httpx.AsyncClient(transport=httpx.MockTransport(course_handler)) as raw:
        http_client = HTTPClient(client=raw)
        perm = MbzCoursePermissionAdapter(
            course_http=http_client,
            course_api_base_url="https://www.mbz-edu.cn",
            enforce_external_permission=True,
        )
        assert await perm.has_course_access("u1", "c-100", auth_context={"external_token": "ok-token"}) is True
        assert await perm.has_course_access("u1", "c-999", auth_context={"external_token": "ok-token"}) is False
        with pytest.raises(ForbiddenError):
            await perm.has_course_access("u1", "c-100", auth_context=None)

        # 默认严格 Fail-Closed：不传 external_token 时拒绝访问
        default_perm = MbzCoursePermissionAdapter(
            course_http=http_client,
            course_api_base_url="https://www.mbz-edu.cn",
        )
        with pytest.raises(ForbiddenError):
            await default_perm.has_course_access("u1", "c-100", auth_context=None)

        # 未开启外部课程权限校验时，已登录用户默认放行
        open_perm = MbzCoursePermissionAdapter(
            course_http=http_client,
            course_api_base_url="",
            enforce_external_permission=False,
        )
        assert await open_perm.has_course_access("u1", "c-999") is True
        assert await open_perm.has_course_access("", "c-999") is False


async def test_milvus_chunk_store_with_fake_connection():
    stored_rows = []

    class FakeMilvusClient:
        def has_collection(self, name):
            return True

        def upsert(self, collection_name, data):
            stored_rows.extend(data)

        def delete(self, collection_name, filter):
            return None

        def search(self, collection_name, data, filter, limit, output_fields):
            assert 'course_id == "c-1"' in filter
            assert 'document_version == 2' in filter
            return [[{
                "distance": 0.87,
                "entity": stored_rows[0],
            }]]

    class FakeConn:
        async def aget_client(self):
            return FakeMilvusClient()

    store = MilvusChunkStore(FakeConn(), collection_name="teaching_assistant_chunks", embedding_dim=2)
    chunk = DocumentChunk("ck-1", "doc-1", "讲义", 2, "c-1", "", "正文内容", ("第1章",), "第1章", 3)
    await store.upsert_chunks([chunk], [[0.5, 0.5]])
    hits = await store.search([0.5, 0.5], course_id="c-1", published_versions={"doc-1": 2}, top_k=5)
    assert len(hits) == 1
    assert hits[0].vector_score == pytest.approx(0.87)
    assert hits[0].chunk.heading_path == ("第1章",)
    assert hits[0].chunk.page_number == 3


async def test_kb_rebuild_hash_update_skip_and_failure_version_recovery(
    isolate_process_environ, tmp_path: Path, sqlite_session_factory
):
    docs_dir = tmp_path / "docs"
    docs_dir.mkdir()
    md_path = docs_dir / "guide.md"
    md_path.write_text("<!-- page: 1 -->\n# 第一版\n第一版正文内容。", encoding="utf-8")

    class ToggleEmbedding:
        def __init__(self):
            self.fail = False

        async def embed_texts(self, texts):
            if self.fail:
                raise RuntimeError("emb down")
            return [[1.0, 0.0, 0.0, 0.0] for _ in texts]

        async def embed_query(self, text):
            return [1.0, 0.0, 0.0, 0.0]

    repo = SqlDocumentRepository(sqlite_session_factory)
    loader = LocalMarkdownContentStore(docs_dir)
    emb = ToggleEmbedding()
    conn = MilvusConnection(Settings(_env_file=None, milvus_uri=str(tmp_path / "vec.db")))
    vs = MilvusChunkStore(conn, collection_name="teaching_assistant_chunks", embedding_dim=4)
    kb = KnowledgeBaseService(
        document_repo=repo,
        document_content=loader,
        embedding=emb,
        vector_store=vs,
    )
    try:
        res1 = await kb.rebuild([RebuildTarget(course_id="c1", title="指南", file_path="guide.md")])
        assert res1["processed"] == 1

        md_path.write_text("<!-- page: 1 -->\n# 第二版\n第二版更新内容。", encoding="utf-8")
        res2 = await kb.rebuild([RebuildTarget(course_id="c1", title="指南v2", file_path="guide.md")])
        assert res2["processed"] == 1
        ready_docs = await repo.list_ready_by_course("c1")
        assert ready_docs[0].version == 2
        assert ready_docs[0].title == "指南v2"

        res3 = await kb.rebuild([RebuildTarget(course_id="c1", title="指南v2", file_path="guide.md")])
        assert res3["skipped"] == 1

        md_path.write_text("<!-- page: 1 -->\n# 第三版\n第三版内容。", encoding="utf-8")
        emb.fail = True
        res4 = await kb.rebuild([RebuildTarget(course_id="c1", title="指南v3", file_path="guide.md")])
        assert res4["failed"] == 1
        failed_status = await kb.get_status(course_id="c1")
        assert failed_status["failed_documents"] == 1
        assert failed_status["total_chunks"] > 0
        still_ready = await repo.list_ready_by_course("c1")
        assert still_ready[0].version == 2
        hits_v2 = await vs.search(
            [1.0, 0.0, 0.0, 0.0],
            course_id="c1",
            published_versions={still_ready[0].document_id: 2},
            top_k=5,
        )
        assert len(hits_v2) == 1
        assert "第二版更新内容" in hits_v2[0].chunk.content

        emb.fail = False
        res5 = await kb.rebuild([RebuildTarget(course_id="c1", title="指南v3", file_path="guide.md")])
        assert res5["processed"] == 1
        final_ready = await repo.list_ready_by_course("c1")
        assert final_ready[0].version == 3
        hits_v3 = await vs.search(
            [1.0, 0.0, 0.0, 0.0],
            course_id="c1",
            published_versions={final_ready[0].document_id: 3},
            top_k=5,
        )
        assert len(hits_v3) == 1
        assert "第三版内容" in hits_v3[0].chunk.content

        # 关闭后新建连接重新打开持久化 vec.db，检索前应自动 load_collection（防止 code=101 released 报错）
        await conn.aclose()
        reopened_conn = MilvusConnection(Settings(_env_file=None, milvus_uri=str(tmp_path / "vec.db")))
        try:
            reopened_vs = MilvusChunkStore(
                reopened_conn, collection_name="teaching_assistant_chunks", embedding_dim=4
            )
            reopened_hits = await reopened_vs.search(
                [1.0, 0.0, 0.0, 0.0],
                course_id="c1",
                published_versions={final_ready[0].document_id: 3},
                top_k=5,
            )
            assert len(reopened_hits) == 1
            assert "第三版内容" in reopened_hits[0].chunk.content
        finally:
            await reopened_conn.aclose()
    finally:
        await conn.aclose()
