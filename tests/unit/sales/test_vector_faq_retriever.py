"""测试：FAQ 向量检索器（Milvus sales_faq 版）与异步本地包装。"""

from contexts.sales_assistant.domain.ports import FaqEntry
from contexts.sales_assistant.infrastructure.faq_retriever import LocalFaqRetriever
from contexts.sales_assistant.infrastructure.vector_faq_retriever import (
    AsyncLocalFaqRetriever,
    VectorFaqRetriever,
)


class FakeEmbedder:
    """假 embedding：query 失败开关；返回固定向量（假向量库只认向量是否为空）。"""

    def __init__(self, fail_on_query=False):
        self.fail_on_query = fail_on_query
        self.query_calls = 0

    async def embed_query(self, text):
        self.query_calls += 1
        if self.fail_on_query:
            raise RuntimeError("embedding down")
        return [1.0, 0.0, 0.0]


class FakeVectorStore:
    """假向量库：直接返回预设的 FaqEntry 列表（带 score）。"""

    def __init__(self, entries=None, fail=False):
        self.entries = entries or []
        self.fail = fail
        self.search_calls = 0

    async def search(self, vector, top_k=3):
        self.search_calls += 1
        if self.fail:
            raise RuntimeError("milvus down")
        return list(self.entries[:top_k])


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


async def test_vector_retriever_returns_milvus_hits(tmp_path):
    store = FakeVectorStore(entries=[FaqEntry(question="学费是多少？", answer="咨询老师", score=0.9)])
    retriever = VectorFaqRetriever(
        FakeEmbedder(), store, fallback=LocalFaqRetriever(faq_path=_make_faq(tmp_path))
    )
    results = await retriever.search("学费多少钱", top_k=3)
    assert results
    assert "学费" in results[0].question
    assert store.search_calls == 1


async def test_vector_retriever_falls_back_on_embedding_failure(tmp_path):
    store = FakeVectorStore(entries=[FaqEntry(question="不相关的问题", answer="x", score=0.9)])
    retriever = VectorFaqRetriever(
        FakeEmbedder(fail_on_query=True),
        store,
        fallback=LocalFaqRetriever(faq_path=_make_faq(tmp_path)),
    )
    # query 向量失败 -> 回退本地关键词检索，仍能命中
    results = await retriever.search("零基础能学吗", top_k=3)
    assert results
    assert any("零基础" in entry.question for entry in results)


async def test_vector_retriever_falls_back_on_store_failure(tmp_path):
    retriever = VectorFaqRetriever(
        FakeEmbedder(),
        FakeVectorStore(fail=True),
        fallback=LocalFaqRetriever(faq_path=_make_faq(tmp_path)),
    )
    # Milvus 查询失败 -> 回退本地关键词检索
    results = await retriever.search("怎么报名", top_k=3)
    assert results
    assert any("报名" in entry.question for entry in results)


async def test_vector_retriever_falls_back_when_no_match_above_threshold(tmp_path):
    store = FakeVectorStore(entries=[FaqEntry(question="完全无关的问题", answer="x", score=0.1)])
    retriever = VectorFaqRetriever(
        FakeEmbedder(),
        store,
        threshold=0.45,
        fallback=LocalFaqRetriever(faq_path=_make_faq(tmp_path)),
    )
    # 向量分数低于阈值 -> 视为没命中 -> 回退本地检索
    results = await retriever.search("学费多少钱", top_k=3)
    assert results
    assert "学费" in results[0].question


async def test_async_local_retriever_wraps_sync(tmp_path):
    wrapped = AsyncLocalFaqRetriever(LocalFaqRetriever(faq_path=_make_faq(tmp_path)))
    results = await wrapped.search("学费多少钱", top_k=3)
    assert results
    assert "学费" in results[0].question
