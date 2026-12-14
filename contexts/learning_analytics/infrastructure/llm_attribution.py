"""LLM 归因适配器。

职责边界：
- 只负责「把确定性证据组织成人话 + 结构化行动项」
- 输出必须是 JSON；行动类型必须落在固定枚举内，否则抛异常
- 任何失败都向上抛，由 application 层降级为 FallbackAttribution

复用 shared 的统一 LLM 客户端（含超时与有限重试），不新建客户端。
"""

from __future__ import annotations

import json
import re
from typing import Any

from ..domain.error import InvalidActionTypeError
from ..domain.model.action import Action
from ..domain.model.attribution import AttributionResult, ChapterEvidence
from ..domain.service.evidence_builder import describe_evidence

_JSON_BLOCK = re.compile(r"\{.*\}", re.DOTALL)

_SYSTEM_PROMPT = """你是学习分析师。根据给定的章节正确率与分项证据，写一句中文归因，并给出可执行建议。

硬性要求：
1. reason：一句话，不超过 60 字，必须基于给定证据，不得编造未提供的信息。
2. actions：1~2 条，type 只能是 "practice" 或 "review"。
   - practice：建议再练题
   - review：建议复习或重做错题
3. target：章节 ID，原样返回给定的 chapterId。
4. 只输出 JSON，不要 Markdown 代码块，不要多余文字。

输出格式：
{"reason": "...", "actions": [{"type": "practice", "target": "ch_01", "description": "..."}]}
"""


class LlmAttribution:
    """基于 shared LLMClient 的归因实现。"""

    def __init__(self, llm: Any, *, temperature: float = 0.3, max_actions: int = 2) -> None:
        self._llm = llm
        self._temperature = temperature
        self._max_actions = max_actions

    async def explain(self, evidence: ChapterEvidence) -> AttributionResult:
        messages = [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"chapterId：{evidence.chapter_id}\n"
                    f"{describe_evidence(evidence)}\n"
                    "请输出 JSON。"
                ),
            },
        ]
        raw = await self._llm.ainvoke(messages, temperature=self._temperature, source="analytics")
        return self._parse(raw, evidence.chapter_id)

    # ---------------------------------------------------------------- 解析
    def _parse(self, raw: str, chapter_id: str) -> AttributionResult:
        """解析并校验；任何不合规都抛异常，绝不返回半成品。"""
        if not raw or not raw.strip():
            raise ValueError("LLM 返回空内容")

        match = _JSON_BLOCK.search(raw)
        if match is None:
            raise ValueError(f"LLM 输出不是 JSON: {raw[:80]!r}")

        data = json.loads(match.group(0))
        reason = str(data.get("reason", "")).strip()
        if not reason:
            raise ValueError("LLM 输出缺少 reason")

        raw_actions = data.get("actions") or []
        if not isinstance(raw_actions, list):
            raise ValueError("actions 必须是数组")

        actions: list[Action] = []
        for item in raw_actions[: self._max_actions]:
            if not isinstance(item, dict):
                raise ValueError("action 必须是对象")
            action_type = item.get("type")
            if action_type not in ("practice", "review"):
                raise InvalidActionTypeError(f"非法行动类型: {action_type!r}")
            actions.append(
                Action(
                    type=action_type,
                    target=str(item.get("target") or chapter_id),
                    description=str(item.get("description", "")).strip() or "继续练习",
                )
            )
        return AttributionResult(reason=reason[:120], actions=tuple(actions))
