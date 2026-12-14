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
        def __init__(self):
            self.batches: list[list[str]] = []

        async def create(self, **kwargs):
            batch = list(kwargs["input"])
            self.batches.append(batch)
            # 故意返回乱序 index，验证适配器按 index 重排并按批拼接
            items = [
                SimpleNamespace(index=idx, embedding=[float(len(batch)), float(idx)])
                for idx in reversed(range(len(batch)))
            ]
            return SimpleNamespace(data=items)

    fake_api = FakeEmbeddingsAPI()
    fake_client = SimpleNamespace(embeddings=fake_api)
    adapter = OpenAICompatibleEmbeddingAdapter(
        api_key="k",
        base_url="https://emb.example/v1",
        model="text-embedding-v4",
        dimensions=2,
        batch_size=10,
        client=fake_client,
    )
    texts = [f"chunk-{i}" for i in range(25)]
    vecs = await adapter.embed_texts(texts)
    assert len(vecs) == 25
    assert [len(b) for b in fake_api.batches] == [10, 10, 5]
    assert vecs[0] == [10.0, 0.0]
    assert vecs[20] == [5.0, 0.0]
    assert vecs[24] == [5.0, 4.0]

    class MismatchEmbeddingsAPI:
        async def create(self, **kwargs):
            return SimpleNamespace(data=[SimpleNamespace(index=0, embedding=[0.1, 0.2])])

    mismatch = OpenAICompatibleEmbeddingAdapter(
        api_key="k",
        base_url="https://emb.example/v1",
        model="text-embedding-v4",
        batch_size=10,
        client=SimpleNamespace(embeddings=MismatchEmbeddingsAPI()),
    )
    with pytest.raises(UpstreamError, match="数量不匹配"):
        await mismatch.embed_texts(["a", "b"])


async def test_shared_llm_adapter_and_config_from_settings():
    seen_sources = []

    class FakeSharedLLM:
        async def ainvoke(self, messages, temperature=None, *, source=None):
            seen_sources.append(source)
            return "ok"

        async def astream(self, messages, temperature=None, *, source=None):
            seen_sources.append(source)
            yield "a"
            yield "b"

    adapter = SharedLLMAdapter(FakeSharedLLM())
    assert await adapter.generate([{"role": "user", "content": "hi"}]) == "ok"
    chunks = [c async for c in adapter.stream([{"role": "user", "content": "hi"}])]
    assert chunks == ["a", "b"]
    # 来源标记用于后台 token 用量分模块统计
    assert seen_sources == ["teaching", "teaching"]

    cfg = TeachingConfig.from_settings(Settings(_env_file=None))
    assert cfg.collection_name == "teaching_assistant_chunks"
    assert cfg.docs_root == "uploads/teaching/docs"
    assert cfg.enforce_external_course_permission is True
    assert cfg.embedding_batch_size == 10


def test_teaching_config_reads_dotenv_fallback_and_process_env_precedence(
    tmp_path: Path, monkeypatch
):
    for key in (
        "EMBEDDING_API_KEY",
        "EMBEDDING_BASE_URL",
        "EMBEDDING_MODEL",
        "EMBEDDING_BATCH_SIZE",
        "TA_ENFORCE_COURSE_PERMISSION",
    ):
        monkeypatch.delenv(key, raising=False)

    env_path = tmp_path / ".env"
    env_path.write_text(
        "EMBEDDING_API_KEY=sk-ws-test\n"
        "EMBEDDING_BASE_URL=https://ws.cn-beijing.maas.aliyuncs.com/compatible-mode/v1\n"
        "EMBEDDING_MODEL=text-embedding-v4\n"
        "EMBEDDING_BATCH_SIZE=8\n"
        "TA_ENFORCE_COURSE_PERMISSION=false\n",
        encoding="utf-8",
    )
    cfg = TeachingConfig.from_settings(Settings(_env_file=env_path), env_file=env_path)
    assert cfg.embedding_api_key == "sk-ws-test"
    assert cfg.embedding_base_url == "https://ws.cn-beijing.maas.aliyuncs.com/compatible-mode/v1"
    assert cfg.embedding_model == "text-embedding-v4"
    assert cfg.embedding_batch_size == 8
    assert cfg.enforce_external_course_permission is False

    monkeypatch.setenv("EMBEDDING_MODEL", "text-embedding-v3")
    monkeypatch.setenv("TA_ENFORCE_COURSE_PERMISSION", "true")
    overridden = TeachingConfig.from_settings(Settings(_env_file=env_path), env_file=env_path)
    assert overridden.embedding_model == "text-embedding-v3"
    assert overridden.enforce_external_course_permission is True


async def test_embedding_dependency_never_copies_chat_llm_credentials(monkeypatch):
    from contexts.teaching_assistant.interface.dependencies import _get_embedding

    for key in ("EMBEDDING_API_KEY", "EMBEDDING_BASE_URL", "EMBEDDING_MODEL"):
        monkeypatch.delenv(key, raising=False)

    settings = Settings(
        _env_file=None,
        llm_api_key="chat-only-key",
        llm_base_url="https://chat.example/v1",
        llm_model="chat-model",
    )
    cfg = TeachingConfig.from_settings(settings)
    req = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace()))
    adapter = _get_embedding(req, cfg)
    assert adapter._api_key == ""
    assert adapter._base_url == ""
    with pytest.raises(UpstreamError):
        await adapter.embed_query("hi")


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
