"""题型分配与代码块门禁测试（domain，无 IO）。"""

from contexts.exam_paper_generation.domain.allocate import (
    allocate_counts,
    extract_code_source,
    fenced_code_blocks,
    has_code_block,
)

CODE_20_LINES = "\n".join(f"value_{index} = {index}" for index in range(20))
CODE_14_LINES = "\n".join(f"value_{index} = {index}" for index in range(14))


def test_fenced_code_blocks_supports_language_and_tilde_fences():
    text = "说明\n```python\nprint(1)\n```\n~~~\nx = 1\n~~~"
    assert fenced_code_blocks(text) == ["print(1)", "x = 1"]


def test_has_code_block_requires_fifteen_effective_lines():
    assert has_code_block(f"```python\n{CODE_20_LINES}\n```") is True
    assert has_code_block(f"```python\n{CODE_14_LINES}\n```") is False
    assert has_code_block("没有围栏代码") is False


def test_allocate_counts_applies_scenario_and_code_gate():
    counts = {"indefinite": 10, "essay": 3, "code": 1, "scenario": 1, "total": 15}
    with_code = allocate_counts(counts, code_available=True)
    assert with_code == {
        "indefinite": 10,
        "essay": 3,
        "scenario": 1,
        "code": 1,
        "total": 15,
    }
    without_code = allocate_counts(counts, code_available=False)
    assert without_code["code"] == 0
    assert without_code["total"] == 14
    # 场景题固定 1 道，即使外部传入 0。
    assert allocate_counts({**counts, "scenario": 0}, True)["scenario"] == 1


def test_extract_code_source_picks_longest_block():
    shorter = "```python\nprint(1)\nprint(2)\n```"
    longer = f"```python\n{CODE_20_LINES}\n```"
    items = [
        {"video_id": "v1", "content": shorter},
        {"video_id": "v2", "content": longer},
    ]
    selected = extract_code_source(items)
    assert selected is not None
    assert selected[0]["video_id"] == "v2"
    assert "value_19" in selected[1]
    assert extract_code_source([{"video_id": "v1", "content": "无代码"}]) is None
