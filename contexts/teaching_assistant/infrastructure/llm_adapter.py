"""基于 shared.infrastructure.llm 的文本生成与流式适配器。"""

from collections.abc import AsyncIterator
from contextlib import aclosing


class SharedLLMAdapter:
    """复用注入的 shared LLMClient（ainvoke / astream）。"""

    def __init__(self, client: object) -> None:
        self._client = client

    async def generate(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float | None = None,
    ) -> str:
        return await self._client.ainvoke(messages, temperature=temperature)

    async def stream(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float | None = None,
    ) -> AsyncIterator[str]:
        async with aclosing(self._client.astream(messages, temperature=temperature)) as chunks:
            async for piece in chunks:
                yield piece
