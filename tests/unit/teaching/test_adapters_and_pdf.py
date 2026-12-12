from pathlib import Path
from types import SimpleNamespace

import pymupdf
import pytest

from api.main import create_app
from contexts.teaching_assistant.infrastructure.config import TeachingConfig
from contexts.teaching_assistant.infrastructure.embedding_adapter import (
    OpenAICompatibleEmbeddingAdapter,
)
from contexts.teaching_assistant.infrastructure.llm_adapter import SharedLLMAdapter
from contexts.teaching_assistant.infrastructure.pdf_converter import (
    _clean_page_text,
    clean_markdown_text,
    convert_pdf_to_markdown_text,
)
from shared.common.exception.errors import UpstreamError
from shared.infrastructure.config.settings import Settings


async def test_embedding_adapter_requires_config_and_orders_vectors():
    unconfigured = OpenAICompatibleEmbeddingAdapter(api_key="", base_url="", model="")
    with pytest.raises(UpstreamError):
        await unconfigured.embed_query("hello")

    class FakeEmbeddingsAPI:
        async def create(self, **kwargs):
            return SimpleNamespace(
                data=[
                    SimpleNamespace(index=1, embedding=[0.3, 0.4]),
                    SimpleNamespace(index=0, embedding=[0.1, 0.2]),
                ]
            )

    fake_client = SimpleNamespace(embeddings=FakeEmbeddingsAPI())
    adapter = OpenAICompatibleEmbeddingAdapter(
        api_key="k",
        base_url="https://emb.example/v1",
        model="text-embedding-v3",
        dimensions=2,
        client=fake_client,
    )
    vecs = await adapter.embed_texts(["a", "b"])
    assert vecs == [[0.1, 0.2], [0.3, 0.4]]


async def test_shared_llm_adapter_and_config_from_settings():
    class FakeSharedLLM:
        async def ainvoke(self, messages, temperature=None):
            return "ok"

        async def astream(self, messages, temperature=None):
            yield "a"
            yield "b"

    adapter = SharedLLMAdapter(FakeSharedLLM())
    assert await adapter.generate([{"role": "user", "content": "hi"}]) == "ok"
    chunks = [c async for c in adapter.stream([{"role": "user", "content": "hi"}])]
    assert chunks == ["a", "b"]

    cfg = TeachingConfig.from_settings(Settings(_env_file=None))
    assert cfg.collection_name == "teaching_assistant_chunks"
    assert cfg.docs_root == "uploads/teaching/docs"


def test_pdf_converter_inserts_page_markers(tmp_path: Path):
    pdf_path = tmp_path / "sample.pdf"
    doc = pymupdf.open()
    page1 = doc.new_page()
    page1.insert_text((72, 72), "Chapter 1 Transformer Overview")
    page2 = doc.new_page()
    page2.insert_text((72, 72), "Page Two Attention Details")
    doc.save(str(pdf_path))
    doc.close()

    md = convert_pdf_to_markdown_text(pdf_path)
    assert "<!-- page: 1 -->" in md
    assert "<!-- page: 2 -->" in md
    assert "Transformer Overview" in md
    assert "Page Two Attention Details" in md
    assert _clean_page_text("hello\ud83dworld") == "helloworld"


def test_clean_markdown_text_strips_watermarks_html_footers_and_fixes_headings():
    raw = """<!-- page: 1 -->
# **1.2 传统搜索遇到了什么问题？**
<!-- Start of picture text -->
普通内容<br>第二行<br><!-- End of picture text -->
# 老师(VX：13640933610)
1.2.1 搜索引擎知道文字
**6.2 创建向量索引**
<mark>CREATE VECTOR INDEX k</mark><u>;</u>
1

<!-- page: 2 -->
## **这就是最核心的思想。**
```python
# 代码里的 # 注释保留，页脚 9 不删除
x = 1
9
```
"""
    cleaned = clean_markdown_text(raw)
    assert "13640933610" not in cleaned
    assert "<mark>" not in cleaned and "<u>" not in cleaned and "<br>" not in cleaned
    assert "Start of picture text" not in cleaned
    assert "## 1.2 传统搜索遇到了什么问题？" in cleaned
    assert "### 1.2.1 搜索引擎知道文字" in cleaned
    assert "## 6.2 创建向量索引" in cleaned
    assert "CREATE VECTOR INDEX k;" in cleaned
    # 孤立页脚 1 被移除，代码块里的 9 保留
    assert "\n1\n" not in cleaned
    assert "这就是最核心的思想。" in cleaned and "## **这就是" not in cleaned
    assert "# 代码里的 # 注释保留" in cleaned
    assert "\n9\n" in cleaned


def test_module_app_openapi_mounts_teaching_routes():
    app = create_app(Settings(_env_file=None), module="teaching")
    paths = app.openapi()["paths"]
    assert "/api/v1/teaching/ask" in paths
    assert "/api/v1/teaching/ask/stream" in paths
    assert "/api/v1/teaching/conversations" in paths
    assert "/api/v1/teaching/documents/{document_id}/content" in paths
    assert "/api/v1/teaching/feedback" in paths
    assert "/api/v1/teaching/kb/status" in paths
    assert "/api/v1/teaching/kb/rebuild" in paths
