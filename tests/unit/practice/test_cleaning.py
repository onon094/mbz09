"""Markdown 清洗测试（domain，无 IO）。"""

from contexts.exam_paper_generation.domain.clean import clean_markdown


def test_noise_lines_are_removed_or_normalized():
    raw = "\n".join(
        [
            "• 项目符号内容",
            "→ 箭头内容",
            "□",
            "• ●",
            "[1]",
            "42",
            "IGZHUAI",
            "",
            "",
            "正文段落。",
        ]
    )
    assert clean_markdown(raw) == "\n".join(
        ["- 项目符号内容", "箭头内容", "", "正文段落。"]
    )


def test_pdf_hard_breaks_are_merged_but_headings_are_kept():
    raw = "## 标题\n这是第一行没有句号\n续写第二行。\nThis is an English line\ncontinues here."
    cleaned = clean_markdown(raw)
    assert cleaned == (
        "## 标题\n"
        "这是第一行没有句号续写第二行。\n"
        "This is an English line continues here."
    )


def test_code_fence_content_is_preserved_verbatim():
    raw = "说明\n```python\n# • 注释保留\nvalue = 1\n```\n结束"
    cleaned = clean_markdown(raw)
    assert "# • 注释保留" in cleaned
    assert "value = 1" in cleaned
    assert cleaned.startswith("说明")


def test_blank_lines_are_compressed_to_one():
    raw = "第一段。\n\n\n\n第二段。\n\n\n第三段。"
    assert clean_markdown(raw) == "第一段。\n\n第二段。\n\n第三段。"


def test_empty_and_none_like_input():
    assert clean_markdown("") == ""
    assert clean_markdown("\n\n") == ""
