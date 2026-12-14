"""测试：FAQ 向量检索器（VectorFaqRetriever）与异步包装（AsyncLocalFaqRetriever）。"""

import math

from contexts.sales_assistant.infrastructure.faq_retriever import LocalFaqRetriever
from contexts.sales_assistant.infrastructure.vector_faq_retriever import (
    AsyncLocalFaqRetriever,
    VectorFaqRetriever,
)


class FakeEmbedder:
    """假 embedding：把文本映射成可预测的向量，便于断言余弦相似度。"""

    def __init__(self, fail_on_query=False, fail_on_texts=False):
        self.fail_on_query = fail_on_query
        self.fail_on_texts = fail_on_texts
        self.embed_texts_calls = 0
        self.embed_query_calls = 0

    async def embed_texts(self, texts):
        self.embed_texts_calls += 1
        if self.fail_on_texts:
            raise RuntimeError("embedding down")
        # 用词向量的简单编码：每个字映射到一个维度方向，保证相关文本相似度更高
        return [self._vec(t) for t in texts]

    async def embed_query(self, text):
        self.embed_query_calls += 1
        if self.fail_on_query:
            raise RuntimeError("embedding down")
        return self._vec(text)

    @staticmethod
    def _vec(text):
        vec = [0.0] * 8
        for ch in text:
            vec[ord(ch) % 8] += 1.0
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]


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


async def test_vector_retriever_hits_relevant_faq(tmp_path):
    faq = _make_faq(tmp_path)
    retriever = VectorFaqRetriever(FakeEmbedder(), faq_path=faq)
    results = await retriever.search("学费多少钱", top_k=3)
    assert results
    assert "学费" in results[0].question


async def test_vector_retriever_falls_back_on_embedding_failure(tmp_path):
    faq = _make_faq(tmp_path)
    retriever = VectorFaqRetriever(FakeEmbedder(fail_on_texts=True), faq_path=faq)
    # 索引建失败 -> 降级回字符串检索，仍能命中
    results = await retriever.search("零基础能学吗", top_k=3)
    assert results
    assert any("零基础" in entry.question for entry in results)


async def test_vector_retriever_falls_back_on_query_failure(tmp_path):
    faq = _make_faq(tmp_path)
    retriever = VectorFaqRetriever(FakeEmbedder(fail_on_query=True), faq_path=faq)
    # 索引能建，但 query 向量失败 -> 降级回字符串检索
    results = await retriever.search("怎么报名", top_k=3)
    assert results
    assert any("报名" in entry.question for entry in results)


async def test_vector_retriever_empty_faq_returns_empty(tmp_path):
    faq = tmp_path / "faq.md"
    faq.write_text("# 空\n", encoding="utf-8")
    retriever = VectorFaqRetriever(FakeEmbedder(), faq_path=faq)
    assert await retriever.search("学费", top_k=3) == []


async def test_vector_retriever_hot_reloads_on_faq_change(tmp_path):
    faq = _make_faq(tmp_path)
    retriever = VectorFaqRetriever(FakeEmbedder(), faq_path=faq)
    assert await retriever.search("学费", top_k=3)

    # 改写 faq.md：新增一条，旧问题应失效
    faq.write_text(
        "# FAQ\n\n### 课程是直播还是录播？\n关键词：直播、录播、上课形式\n视频录播 + 在线答疑。\n",
        encoding="utf-8",
    )
    results = await retriever.search("上课形式是直播吗", top_k=3)
    assert results
    assert any("直播" in entry.question for entry in results)


async def test_async_local_retriever_wraps_sync(tmp_path):
    faq = _make_faq(tmp_path)
    wrapped = AsyncLocalFaqRetriever(LocalFaqRetriever(faq_path=faq))
    results = await wrapped.search("学费多少钱", top_k=3)
    assert results
    assert "学费" in results[0].question
