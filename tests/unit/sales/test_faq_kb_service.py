"""测试：FR-032 的 FAQ 向量库（sales_faq）重建与状态（用假 Embedding/假向量库，不连 Milvus）。"""

import asyncio

import pytest

from contexts.sales_assistant.application.faq_kb_service import FaqKnowledgeService
from contexts.sales_assistant.domain.exceptions import FaqRebuildError
from contexts.sales_assistant.infrastructure.faq_retriever import FaqFileSource


class FakeEmbedder:
    """假 Embedding：返回固定向量；fail=True 时模拟 embedding 挂掉。"""

    def __init__(self, fail=False):
        self.fail = fail
        self.calls = []

    async def embed_texts(self, texts):
        self.calls.append(list(texts))
        if self.fail:
            raise RuntimeError("embedding down")
        return [[0.1, 0.2] for _ in texts]

    async def embed_query(self, text):
        return [0.1, 0.2]


class FakeStore:
    """假向量库：用内存字典模拟 sales_faq 集合。"""

    def __init__(self):
        self.rows = {}  # faq_id -> (chunk, vector, built_at)
        self.deleted = []

    async def upsert(self, chunks, vectors, *, built_at):
        for chunk, vector in zip(chunks, vectors, strict=True):
            self.rows[chunk.faq_id] = (chunk, vector, built_at)

    async def delete_ids(self, ids):
        self.deleted.extend(ids)
        for faq_id in ids:
            self.rows.pop(faq_id, None)

    async def existing_ids(self):
        return list(self.rows.keys())

    async def search(self, vector, top_k=3):
        return []

    async def count(self):
        return len(self.rows)

    async def last_built_at(self):
        values = [row[2] for row in self.rows.values()]
        return max(values) if values else None


def _make_faq(tmp_path):
    faq = tmp_path / "faq.md"
    faq.write_text(
        "# FAQ\n\n"
        "### 学费是多少？\n关键词：学费、价格、多少钱\n报班费用详情请咨询老师。\n\n"
        "### 零基础能学吗？\n关键词：零基础、没有基础\n可以，课程从零基础开始。\n\n"
        "### 怎么报名？\n关键词：报名、流程\n留下联系方式后老师会联系你。\n",
        encoding="utf-8",
    )
    return faq


async def test_rebuild_writes_chunks_and_reports_result(tmp_path):
    """重建：3 条 FAQ 全写入，返回 processed/skipped/failed/total_chunks/built_at。"""
    store = FakeStore()
    service = FaqKnowledgeService(FakeEmbedder(), store, source=FaqFileSource(_make_faq(tmp_path)))

    result = await service.rebuild()

    assert result.collection == "sales_faq"
    assert result.processed == 3
    assert result.skipped == 0
    assert result.failed == 0
    assert result.total_chunks == 3
    assert result.built_at.endswith("Z")
    assert len(store.rows) == 3
    # 每条记录都带同一个本次构建时间
    assert {row[2] for row in store.rows.values()} == {result.built_at}


async def test_rebuild_removes_stale_entries(tmp_path):
    """faq.md 删掉的旧条目，重建时会从集合里删掉。"""
    faq = _make_faq(tmp_path)
    store = FakeStore()
    service = FaqKnowledgeService(FakeEmbedder(), store, source=FaqFileSource(faq))
    first = await service.rebuild()
    assert first.total_chunks == 3

    # 把 faq.md 改成只剩 1 条
    faq.write_text(
        "# FAQ\n\n### 学费是多少？\n关键词：学费\n报班费用详情请咨询老师。\n", encoding="utf-8"
    )
    result = await service.rebuild()

    assert result.processed == 1
    assert len(store.rows) == 1
    assert store.deleted  # 旧的另外两条被删了


async def test_rebuild_counts_failed_when_embedding_fails(tmp_path):
    """embedding 失败：failed 计数正确，processed=0，不抛异常。"""
    store = FakeStore()
    service = FaqKnowledgeService(
        FakeEmbedder(fail=True), store, source=FaqFileSource(_make_faq(tmp_path))
    )

    result = await service.rebuild()

    assert result.processed == 0
    assert result.failed == 3
    assert result.total_chunks == 0


async def test_rebuild_skips_empty_question(tmp_path):
    """### 标题为空的那条算 skipped，不写入集合。"""
    faq = tmp_path / "faq.md"
    faq.write_text(
        "# FAQ\n\n### \n一些答案\n\n### 正常问题\n正常答案\n", encoding="utf-8"
    )
    store = FakeStore()
    service = FaqKnowledgeService(FakeEmbedder(), store, source=FaqFileSource(faq))

    result = await service.rebuild()

    assert result.skipped == 1
    assert result.processed == 1


async def test_rebuild_without_embedding_config_raises(tmp_path):
    """没配 Embedding 时重建明确报错（不假装成功）。"""
    service = FaqKnowledgeService(None, FakeStore(), source=FaqFileSource(_make_faq(tmp_path)))
    with pytest.raises(FaqRebuildError):
        await service.rebuild()


async def test_status_ready_after_rebuild(tmp_path):
    """重建后：状态 ready，chunk 数=3，最近构建时间=本次 built_at。"""
    store = FakeStore()
    service = FaqKnowledgeService(FakeEmbedder(), store, source=FaqFileSource(_make_faq(tmp_path)))
    result = await service.rebuild()

    status = await service.status()

    assert status.collection == "sales_faq"
    assert status.chunk_count == 3
    assert status.last_built_at == result.built_at
    assert status.status == "ready"


async def test_status_empty_before_any_rebuild(tmp_path):
    """还没重建过：chunk 数 0，最近构建时间 None，状态 empty。"""
    service = FaqKnowledgeService(FakeEmbedder(), FakeStore(), source=FaqFileSource(_make_faq(tmp_path)))

    status = await service.status()

    assert status.chunk_count == 0
    assert status.last_built_at is None
    assert status.status == "empty"


async def test_status_unavailable_when_store_fails(tmp_path):
    """向量库查不了：返回 unavailable，不抛异常。"""

    class FailingStore(FakeStore):
        async def count(self):
            raise RuntimeError("milvus down")

    service = FaqKnowledgeService(FakeEmbedder(), FailingStore(), source=FaqFileSource(_make_faq(tmp_path)))

    status = await service.status()

    assert status.status == "unavailable"
    assert status.chunk_count == 0
    assert status.last_built_at is None


def test_faq_kb_service_is_cached_on_app_state():
    """并发重建锁要生效，service（含它的 asyncio.Lock）必须在整个进程共用同一个实例。

    做法：get_faq_kb_service 把 service 缓存在 app.state 上，同一个 app 再次取到的是同一个对象。
    """
    from types import SimpleNamespace

    from contexts.sales_assistant.interface.dependencies import get_faq_kb_service

    app_state = SimpleNamespace()
    request = SimpleNamespace(app=SimpleNamespace(state=app_state))
    # 假 settings：没配 embedding（embedding_api_key=None）-> embedder 为 None，但 service 仍能建
    settings = SimpleNamespace(
        embedding_dim=8,
        embedding_api_key=None,
        embedding_model="",
        embedding_base_url="",
    )
    vectorstore = object()

    first = get_faq_kb_service(request, settings, vectorstore)
    second = get_faq_kb_service(request, settings, vectorstore)

    assert first is second
    assert app_state.sales_faq_kb_service is first


class ConcurrencyEmbedder:
    """假 Embedding：记录同一时刻有几个 embedding 调用在跑（用来验证锁有没有生效）。"""

    def __init__(self):
        self.active = 0
        self.max_active = 0

    async def embed_texts(self, texts):
        self.active += 1
        self.max_active = max(self.max_active, self.active)
        await asyncio.sleep(0.01)
        self.active -= 1
        return [[0.1, 0.2] for _ in texts]

    async def embed_query(self, text):
        return [0.1, 0.2]


async def test_concurrent_rebuilds_are_serialized(tmp_path):
    """同一个 service 被并发调用两次重建：锁让它们排队，不会同时进 embedding。"""
    embedder = ConcurrencyEmbedder()
    service = FaqKnowledgeService(embedder, FakeStore(), source=FaqFileSource(_make_faq(tmp_path)))

    results = await asyncio.gather(service.rebuild(), service.rebuild())

    assert len(results) == 2
    assert embedder.max_active == 1
