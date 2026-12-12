from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy.pool import StaticPool

from api.handlers import register_exception_handlers
from contexts.teaching_assistant.application.ask_service import AskConfig, AskService
from contexts.teaching_assistant.application.conversation_service import ConversationService
from contexts.teaching_assistant.application.document_service import DocumentService
from contexts.teaching_assistant.application.kb_service import KnowledgeBaseService
from contexts.teaching_assistant.domain.models import DocumentChunk, RetrievedChunk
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
from contexts.teaching_assistant.infrastructure.rerank_adapter import HttpRerankAdapter
from contexts.teaching_assistant.interface.dependencies import (
    get_ask_service,
    get_conversation_service,
    get_document_service,
    get_kb_service,
)
from contexts.teaching_assistant.interface.router import router as teaching_router
from shared.infrastructure.cache.store import InMemoryCacheAdapter
from shared.infrastructure.config.settings import Settings
from shared.infrastructure.conversation import ConversationStore
from shared.infrastructure.db import Base, transaction
from shared.infrastructure.db.models import SysUser
from shared.infrastructure.http.client import HTTPClient
from shared.infrastructure.security.identity import issue_visitor_token
from shared.infrastructure.security.tokens import TokenService

JWT_KEY = "testing-0123456789-ABCDEFGHIJKLMN"


class StubLLM:
    def __init__(self, reply="Transformer 使用多头注意力机制 [1]。", fail=False):
        self.reply = reply
        self.fail = fail

    async def generate(self, messages, *, temperature=None):
        if self.fail:
            raise RuntimeError("upstream llm down")
        return self.reply

    async def stream(self, messages, *, temperature=None):
        if self.fail:
            raise RuntimeError("upstream llm down")
        for piece in ("Transformer ", "使用多头注意力机制 [1]。"):
            yield piece


class StubEmbedding:
    async def embed_texts(self, texts):
        return [[0.8, 0.2] for _ in texts]

    async def embed_query(self, text):
        return [0.8, 0.2]


class StubVectorStore:
    def __init__(self, score=0.88):
        self.chunks: list[DocumentChunk] = []
        self.score = score

    async def upsert_chunks(self, chunks, embeddings):
        self.chunks.extend(chunks)

    async def delete_document_version(self, document_id, version):
        return None

    async def search(self, query_embedding, *, course_id, published_versions, top_k):
        return [
            RetrievedChunk(chunk=c, vector_score=self.score)
            for c in self.chunks
            if c.course_id == course_id and published_versions.get(c.document_id) == c.document_version
        ][:top_k]


@pytest.fixture
async def api_env(tmp_path: Path):
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    docs_dir = tmp_path / "docs"
    docs_dir.mkdir()
    (docs_dir / "transformer.md").write_text(
        "<!-- page: 12 -->\n# Transformer\n## Transformer训练原理\n"
        "Transformer 通过多头自注意力机制并行计算序列表示并反向传播更新参数。",
        encoding="utf-8",
    )

    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async with session_factory() as s, transaction(s):
        user = SysUser(username="stu_teaching")
        s.add(user)
        await s.flush()
        user_id = user.user_id

    settings = Settings(
        _env_file=None,
        database_url="sqlite+aiosqlite:///:memory:",
        jwt_secret_key=JWT_KEY,
        course_api_base_url="https://www.mbz-edu.cn",
    )

    def course_handler(request: httpx.Request) -> httpx.Response:
        if request.headers.get("token") == "stu-gj-token":
            return httpx.Response(200, json={"success": True, "data": {"items": [{"courseId": "course-1"}]}})
        return httpx.Response(200, json={"success": True, "data": {"items": []}})

    raw_course_client = httpx.AsyncClient(transport=httpx.MockTransport(course_handler))
    course_http = HTTPClient(client=raw_course_client)
    doc_repo = SqlDocumentRepository(session_factory)
    content_store = LocalMarkdownContentStore(docs_dir)
    vector_store = StubVectorStore(score=0.88)
    embedding = StubEmbedding()
    llm = StubLLM()
    cache_port = InMemoryCacheAdapter(module="teaching")
    conv_store = ConversationStore(session_factory)
    bm25 = LocalBM25KeywordRetriever(document_repo=doc_repo, document_content=content_store)
    perm = MbzCoursePermissionAdapter(
        course_http=course_http,
        course_api_base_url="https://www.mbz-edu.cn",
    )
    kb_service = KnowledgeBaseService(
        document_repo=doc_repo,
        document_content=content_store,
        embedding=embedding,
        vector_store=vector_store,
    )
    doc_service = DocumentService(
        course_permission=perm,
        document_repo=doc_repo,
        document_content=content_store,
    )
    conv_service = ConversationService(
        history=SharedConversationAdapter(conv_store),
        feedback=CacheFeedbackAdapter(cache_port),
    )

    def build_ask_service(min_score=0.45):
        return AskService(
            course_permission=perm,
            llm=llm,
            embedding=embedding,
            rerank=HttpRerankAdapter(api_key="", base_url="", model=""),
            vector_store=vector_store,
            keyword_retriever=bm25,
            cache=SharedExactCacheAdapter(cache_port),
            document_repo=doc_repo,
            conversation_history=SharedConversationAdapter(conv_store),
            config=AskConfig(min_evidence_score=min_score),
        )

    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(teaching_router, prefix="/api/v1")
    app.state.settings = settings
    app.state.session_factory = session_factory

    ask_state = {"min_score": 0.45}
    app.dependency_overrides[get_ask_service] = lambda: build_ask_service(ask_state["min_score"])
    app.dependency_overrides[get_conversation_service] = lambda: conv_service
    app.dependency_overrides[get_document_service] = lambda: doc_service
    app.dependency_overrides[get_kb_service] = lambda: kb_service

    token = TokenService(settings).issue(user_id)
    _, visitor_token = issue_visitor_token(settings)
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            yield {
                "client": client,
                "token": token,
                "visitor_token": visitor_token,
                "llm": llm,
                "vector_store": vector_store,
                "ask_state": ask_state,
            }
    finally:
        app.dependency_overrides.clear()
        await raw_course_client.aclose()
        await engine.dispose()


async def test_teaching_end_to_end_ask_cache_jump_stream_and_auth(api_env):
    client = api_env["client"]
    auth = {"Authorization": f"Bearer {api_env['token']}", "X-External-Token": "stu-gj-token"}

    # 1. 未登录与访客拒绝 401
    assert (
        await client.post("/api/v1/teaching/ask", json={"course_id": "course-1", "question": "q"})
    ).status_code == 401
    assert (
        await client.post(
            "/api/v1/teaching/ask",
            headers={"Authorization": f"Bearer {api_env['visitor_token']}"},
            json={"course_id": "course-1", "question": "q"},
        )
    ).status_code == 401

    # 2. 重建知识库并查看状态
    rebuild = await client.post(
        "/api/v1/teaching/kb/rebuild",
        headers=auth,
        json={
            "targets": [
                {"course_id": "course-1", "title": "05_Transformer", "file_path": "transformer.md"}
            ]
        },
    )
    assert rebuild.status_code == 200
    assert rebuild.json()["processed"] == 1

    status = await client.get("/api/v1/teaching/kb/status", headers=auth)
    assert status.status_code == 200
    doc_id = status.json()["documents"][0]["document_id"]

    # 3. 无课程权限或未购课程 403
    no_perm = await client.post(
        "/api/v1/teaching/ask",
        headers=auth,
        json={"course_id": "other-course", "question": "Transformer 是什么？"},
    )
    assert no_perm.status_code == 403
    assert no_perm.json()["code"] == "FORBIDDEN"

    # 4. 正常提问 + 溯源
    res1 = await client.post(
        "/api/v1/teaching/ask",
        headers=auth,
        json={"course_id": "course-1", "question": "Transformer 训练原理是什么？"},
    )
    assert res1.status_code == 200
    body1 = res1.json()
    assert body1["answer_type"] == "grounded"
    assert body1["from_cache"] is False
    assert body1["source_refs"][0]["document_id"] == doc_id
    assert body1["source_refs"][0]["page_number"] == 12
    anchor = body1["source_refs"][0]["reader_anchor"]

    # 5. 格式微调二次提问命中 L0 精确缓存并保留同款溯源
    res2 = await client.post(
        "/api/v1/teaching/ask",
        headers=auth,
        json={
            "course_id": "course-1",
            "question": "  Transformer\u3000训练原理是什么？ ",
            "conversation_id": body1["conversation_id"],
        },
    )
    assert res2.status_code == 200
    body2 = res2.json()
    assert body2["from_cache"] is True
    assert body2["source_refs"][0]["reader_anchor"] == anchor

    # 6. 点击溯源读取 Markdown 文档正文与锚点目录
    doc_res = await client.get(f"/api/v1/teaching/documents/{doc_id}/content", headers=auth)
    assert doc_res.status_code == 200
    doc_json = doc_res.json()
    assert "反向传播更新参数" in doc_json["content_md"]
    assert any(a["reader_anchor"] == anchor for a in doc_json["anchors"])

    # 7. 查询历史会话与消息列表
    conv_list = await client.get("/api/v1/teaching/conversations", headers=auth)
    assert conv_list.status_code == 200
    assert len(conv_list.json()["items"]) == 1

    msg_list = await client.get(
        f"/api/v1/teaching/conversations/{body1['conversation_id']}/messages",
        headers=auth,
    )
    assert msg_list.status_code == 200
    assert len(msg_list.json()["items"]) == 4

    # 8. 提交反馈
    fb = await client.post(
        "/api/v1/teaching/feedback",
        headers=auth,
        json={
            "conversation_id": body1["conversation_id"],
            "message_id": body1["message_id"],
            "rating": "up",
        },
    )
    assert fb.status_code == 200
    assert fb.json()["accepted"] is True

    # 9. SSE 流式输出
    stream_res = await client.post(
        "/api/v1/teaching/ask/stream",
        headers=auth,
        json={"course_id": "course-1", "question": "再详细解释一下多头注意力？"},
    )
    assert stream_res.status_code == 200
    assert "event: delta" in stream_res.text
    assert "event: done" in stream_res.text

    # 10. 未找到依据拒答 & LLM 降级
    api_env["ask_state"]["min_score"] = 0.99
    nf = await client.post(
        "/api/v1/teaching/ask",
        headers=auth,
        json={"course_id": "course-1", "question": "量子计算机原理是什么？"},
    )
    assert nf.status_code == 200
    assert nf.json()["answer_type"] == "not_found"
    assert nf.json()["source_refs"] == []

    api_env["ask_state"]["min_score"] = 0.45
    api_env["llm"].fail = True
    deg = await client.post(
        "/api/v1/teaching/ask",
        headers=auth,
        json={"course_id": "course-1", "question": "并行计算怎么实现？"},
    )
    assert deg.status_code == 200
    assert deg.json()["answer_type"] == "degraded"
    assert len(deg.json()["source_refs"]) >= 1

    # 11. 不存在文档 404
    missing_doc = await client.get(f"/api/v1/teaching/documents/{uuid4()}/content", headers=auth)
    assert missing_doc.status_code == 404
