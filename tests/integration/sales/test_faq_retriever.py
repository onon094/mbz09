"""测试：本地 FAQ 检索。"""

from contexts.sales_assistant.infrastructure.faq_retriever import LocalFaqRetriever


def test_search_returns_relevant_faq():
    """问“学费”，能命中学费那条。"""
    retriever = LocalFaqRetriever()
    results = retriever.search("学费多少钱？", top_k=3)
    assert results
    assert "学费" in results[0].question


def test_search_matches_multiple_topics():
    """不同主题的问题都能命中对应的 FAQ。"""
    retriever = LocalFaqRetriever()
    assert any("零基础" in entry.question for entry in retriever.search("我是零基础能学吗", top_k=3))
    assert any("报名" in entry.question for entry in retriever.search("怎么报名", top_k=3))


def test_search_returns_empty_for_unrelated():
    """完全不相关的问题，命中为空（低于阈值）。"""
    retriever = LocalFaqRetriever()
    assert retriever.search("我想买一台电脑", top_k=3) == []


def test_search_package_job_not_confused_with_postgraduate():
    """"包就业吗"应命中"就业前景"那条，而不是"考研还是就业"（Bug 11）。"""
    retriever = LocalFaqRetriever()
    results = retriever.search("包就业吗", top_k=3)
    assert results
    assert "就业前景" in results[0].question
    assert not any("考研" in entry.question for entry in results)
