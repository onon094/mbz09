"""出站端口：LLM 归因。

实现方（infrastructure）负责调用 shared 的 LLM 客户端并把输出
校验成 AttributionResult；任何失败都必须抛异常，由 application 层降级。
"""

from __future__ import annotations

from typing import Protocol

from ..model.attribution import AttributionResult, ChapterEvidence


class AttributionPort(Protocol):
    async def explain(self, evidence: ChapterEvidence) -> AttributionResult:
        """生成一句话归因 + 至多 2 条行动项。

        约定：非法输出（非 JSON、type 不在枚举内）抛异常，不要返回半成品。
        """
        ...
