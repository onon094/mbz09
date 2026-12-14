from contexts.teaching_assistant.domain.chunking import (
    extract_anchors,
    format_chunk_for_embedding,
    make_reader_anchor,
    split_markdown_to_chunks,
)


def test_chunking_preserves_page_anchors_and_atomic_code_blocks():
    md = """<!-- page: 1 -->
# 第一章 Transformer
Transformer 基于自注意力机制。

<!-- page: 2 -->
## 1.1 代码实现
下面是示例：

```python
# 代码里的井号不能被当成标题
def attention(q, k, v):
    return q @ k.T
```

| 层 | 作用 |
| --- | --- |
| Encoder | 编码 |
| Decoder | 解码 |

<!-- page: 3 -->
## 1.1 代码实现
重复标题应生成区分锚点。
"""
    anchors = extract_anchors(md)
    assert [a.heading_path for a in anchors] == [
        ("第一章 Transformer",),
        ("第一章 Transformer", "1.1 代码实现"),
        ("第一章 Transformer", "1.1 代码实现"),
    ]
    assert anchors[0].page_number == 1
    assert anchors[1].page_number == 2
    assert anchors[2].page_number == 3
    assert anchors[1].reader_anchor != anchors[2].reader_anchor
    assert anchors[2].reader_anchor.endswith("-2")

    chunks = split_markdown_to_chunks(
        md,
        document_id="doc-1",
        document_title="Transformer讲义",
        document_version=1,
        course_id="course-1",
        max_chars=120,
        overlap_chars=20,
    )
    assert len(chunks) >= 3
    code_chunks = [c for c in chunks if "def attention" in c.content]
    assert len(code_chunks) == 1
    assert "# 代码里的井号不能被当成标题" in code_chunks[0].content
    assert "return q @ k.T" in code_chunks[0].content
    assert code_chunks[0].page_number == 2
    assert code_chunks[0].heading_path == ("第一章 Transformer", "1.1 代码实现")

    table_chunks = [c for c in chunks if "| Encoder | 编码 |" in c.content]
    assert len(table_chunks) == 1
    assert "| Decoder | 解码 |" in table_chunks[0].content

    formatted = format_chunk_for_embedding(code_chunks[0])
    assert "[Transformer讲义 | 第一章 Transformer > 1.1 代码实现]" in formatted


def test_make_reader_anchor_handles_symbols():
    assert make_reader_anchor(["3.2 列表", "3.2.4 切片 (Slice)"]) == "3-2-列表-3-2-4-切片-slice"
    assert make_reader_anchor(["   "]) == "section"


def test_chunking_ignores_pure_number_noise_and_strips_bold_headings():
    md = """<!-- page: 1 -->
# **1. 知识图谱**
## **1.1 简介**
3

## **结论句子**
12
"""
    chunks = split_markdown_to_chunks(
        md,
        document_id="doc-noise",
        document_title="test",
        document_version=1,
        course_id="c-1",
    )
    assert chunks == []
    anchors = extract_anchors(md)
    assert anchors[0].heading_path == ("1. 知识图谱",)
    assert anchors[1].heading_path == ("1. 知识图谱", "1.1 简介")


def test_bm25_tokenizer_drops_single_cjk_chars():
    """中文单字会把 BM25 的区分度拉平（实测「今天天气怎么样」得分高于「过拟合是什么」）。"""
    from contexts.teaching_assistant.infrastructure.bm25_retriever import tokenize_for_bm25

    tokens = tokenize_for_bm25("过拟合 dropout")
    assert "过拟合" not in tokens  # 中文按二元组，不切三元词
    assert "过拟" in tokens and "拟合" in tokens
    assert "dropout" in tokens
    # 单字不再进入词表
    assert "过" not in tokens and "拟" not in tokens
