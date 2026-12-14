"""practice 测试与本地联调共用的假模型。

本文件不是 pytest 测试文件，可被集成测试 conftest 与本地 dev_server 复用。
假模型只根据提示词中的题型与题量返回合法 JSON，不访问网络；判分统一给 8/10，
并支持切换“出题失败 / 判分失败”以测试 502 与 manual_review 展示。
"""

import json
from typing import Any


class FakeLLM:
    """按提示词返回固定 JSON 的假模型，并记录调用次数。"""

    def __init__(self) -> None:
        self.generation_calls = 0
        self.grading_calls = 0
        self.grading_failure = False
        self.generation_failure = False
        # 跨批次递增，保证同一试卷不同批次的题干不重复。
        self._question_serial = 0

    async def __call__(self, messages, temperature=None, *, source=None) -> str:
        system = messages[0]["content"]
        user = messages[-1]["content"]
        if "【批改】" in system:
            self.grading_calls += 1
            if self.grading_failure:
                raise RuntimeError("model down")
            return json.dumps({"score": 8.0, "feedback": "覆盖要点 2/3"}, ensure_ascii=False)
        self.generation_calls += 1
        if self.generation_failure:
            raise RuntimeError("generation down")
        question_type = generation_type(system)
        count = generation_count(user)
        start = self._question_serial
        self._question_serial += count
        return json.dumps(
            {
                "questions": [
                    fake_question(question_type, start + index)
                    for index in range(count)
                ]
            },
            ensure_ascii=False,
        )


def generation_type(system: str) -> str:
    """从 system 提示词中识别题型。

    参数:
        system: 生成提示词的 system 文本。

    返回:
        str: indefinite / essay / scenario。

    异常:
        AssertionError: 提示词不包含可识别题型。
    """
    for question_type in ("indefinite", "essay", "scenario"):
        if f"【题型】{question_type}" in system:
            return question_type
    raise AssertionError(f"无法识别题型：{system[:80]}")


def generation_count(user: str) -> int:
    """从 user 提示词中读取“题目数量：N”。

    参数:
        user: 生成提示词的 user 文本。

    返回:
        int: 本批题量。

    异常:
        ValueError: 找不到数量标记或数字。
    """
    marker = "题目数量："
    start = user.index(marker) + len(marker)
    end = start
    while end < len(user) and user[end].isdigit():
        end += 1
    return int(user[start:end])


def fake_question(question_type: str, index: int) -> dict[str, Any]:
    """构造一道符合出题契约的假题目。

    参数:
        question_type: 题型。
        index: 批内序号，用于让题干不重复。

    返回:
        dict[str, Any]: 含 source_index 的生产者内部题目。
    """
    if question_type == "indefinite":
        content = {"stem": f"不定项题干{index}", "options": ["选项A", "选项B", "选项C", "选项D"]}
        reference = {"correct_options": [0, 2]}
    elif question_type == "essay":
        content = {"stem": f"论述题干{index}"}
        reference = {"reference": "参考要点", "key_points": ["要点一", "要点二", "要点三"]}
    else:
        content = {"stem": f"场景题干{index}", "scenario": "你是助教，需在约束下给出方案"}
        reference = {"reference": "参考要点", "key_points": ["要点一", "要点二", "要点三"]}
    return {
        "question_type": question_type,
        "source_index": 0,
        "content": content,
        "reference_answer": reference,
        "explanation": "解析文本：说明该知识点的关键依据。",
    }
