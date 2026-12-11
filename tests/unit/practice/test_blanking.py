"""代码挖空可回溯与确定性测试（domain，无 IO）。"""

from contexts.exam_paper_generation.domain.blanking import (
    BLANK_TEMPLATE,
    blank_code_block,
    extract_longest_code_block,
)

CODE_BLOCK = """```python
import os
from collections import defaultdict


def compute_score(values):
    total = 0
    count = 0
    for value in values:
        total = total + value
        count = count + 1
    average = total / count
    weighted = average * 2
    rounded = round(weighted)
    result = rounded + 1
    output = result * 2
    print(output)
    return output
```"""


def test_extract_longest_block_requires_fifteen_lines():
    assert extract_longest_code_block(CODE_BLOCK) is not None
    short = "```python\nprint(1)\nprint(2)\n```"
    assert extract_longest_code_block(short) is None


def test_blanking_is_deterministic_and_traceable():
    first = blank_code_block(extract_longest_code_block(CODE_BLOCK))
    second = blank_code_block(extract_longest_code_block(CODE_BLOCK))
    assert first == second
    assert first is not None
    content = first["content"]
    answers = first["reference_answer"]["blanks"]
    assert content["blanks"] == len(answers)
    assert 1 <= len(answers) <= 3
    for number in range(1, len(answers) + 1):
        assert BLANK_TEMPLATE.format(number=number) in content["code"]
    # 答案必须来自原始代码块，未被模型改写。
    for answer in answers:
        assert answer in CODE_BLOCK
    assert "collections" not in answers  # import 行不挖空
    assert "defaultdict" not in answers
    assert first["explanation"] == "空缺处应填入代码块中对应的标识符。"
    assert content["stem"].strip()


def test_no_blankable_identifier_returns_none():
    code = "\n".join('x = "foo"' for _ in range(15))
    assert blank_code_block(code) is None


def test_identifiers_only_in_strings_or_comments_are_not_blanked():
    code_lines = [
        'message = "secret_value here"',
        "# hidden_token should not be blanked",
    ]
    code_lines.extend(f"value_{index} = {index}" for index in range(15))
    built = blank_code_block("\n".join(code_lines))
    assert built is not None
    answers = built["reference_answer"]["blanks"]
    assert "secret_value" not in answers
    assert "hidden_token" not in answers
    assert len(answers) == len(set(answers))
