"""测试：FR-032 的 FAQ 知识库接口（临时 FastAPI + 覆盖依赖，不连真实 Milvus / Embedding）。"""

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from contexts.sales_assistant.application.faq_kb_service import FaqKnowledgeService
from contexts.sales_assistant.infrastructure.faq_retriever import FaqFileSource
from contexts.sales_assistant.interface.dependencies import get_faq_kb_service
from contexts.sales_assistant.interface.router import router
from shared.infrastructure.web.dependencies import get_current_user


class FakeEmbedder:
    """假 Embedding：返回固定向量。"""

    async def embed_texts(self, texts):
        return [[0.1, 0.2] for _ in texts]

    async def embed_query(self, text):
        return [0.1, 0.2]


class FakeStore:
    """假向量库：用内存字典模拟 sales_faq 集合。"""

    def __init__(self):
        self.rows = {}  # faq_id -> built_at

    async def upsert(self, chunks, vectors, *, built_at):
        for chunk, _vector in zip(chunks, vectors, strict=True):
            self.rows[chunk.faq_id] = built_at

    async def delete_ids(self, ids):
        for faq_id in ids:
            self.rows.pop(faq_id, None)

    async def existing_ids(self):
        return list(self.rows.keys())

    async def search(self, vector, top_k=3):
        return []

    async def count(self):
        return len(self.rows)

    async def last_built_at(self):
        return max(self.rows.values()) if self.rows else None


def _make_app(tmp_path):
    faq = tmp_path / "faq.md"
    faq.write_text(
        "# FAQ\n\n"
        "### 学费是多少？\n关键词：学费\n咨询老师。\n\n"
        "### 怎么报名？\n关键词：报名\n留联系方式。\n",
        encoding="utf-8",
    )
    service = FaqKnowledgeService(FakeEmbedder(), FakeStore(), source=FaqFileSource(faq))
    app = FastAPI()
    app.include_router(router, prefix="/api/v1")
    app.dependency_overrides[get_faq_kb_service] = lambda: service
    # ZG-01：重建/状态接口需要登录；测试里覆盖成“已登录”，避免真的去验 JWT。
    app.dependency_overrides[get_current_user] = lambda: object()
    return app


def test_rebuild_then_status(tmp_path):
    """调重建接口返回重建结果；再查状态能看到 chunk 数和最近构建时间。"""
    with TestClient(_make_app(tmp_path)) as client:
        resp = client.post("/api/v1/sales/faqs/rebuild")
        assert resp.status_code == 200
        rebuilt = resp.json()
        assert rebuilt["collection"] == "sales_faq"
        assert rebuilt["processed"] == 2
        assert rebuilt["failed"] == 0
        assert rebuilt["total_chunks"] == 2
        assert rebuilt["built_at"].endswith("Z")

        resp2 = client.get("/api/v1/sales/faqs/kb-status")
        assert resp2.status_code == 200
        status = resp2.json()
        assert status["collection"] == "sales_faq"
        assert status["chunk_count"] == 2
        assert status["last_built_at"] == rebuilt["built_at"]
        assert status["status"] == "ready"


def test_rebuild_requires_login(tmp_path):
    """ZG-01：没有登录（匿名访客）调用重建接口，应被 401 拒绝。"""
    app = _make_app(tmp_path)

    def _deny():
        # 生产里 get_current_user 会抛 UnauthorizedError（由全局异常处理器转成 401）。
        # 这里的测试 App 没有装全局异常处理器，所以用 HTTPException 直接表达 401。
        raise HTTPException(status_code=401, detail="未登录")

    app.dependency_overrides[get_current_user] = _deny
    with TestClient(app) as client:
        resp = client.post("/api/v1/sales/faqs/rebuild")
        assert resp.status_code == 401
