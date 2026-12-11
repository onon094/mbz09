"""共享真实模型入口：同步、异步及基础流式文本。"""

from shared.infrastructure.llm.client import (
    LLMClient,
    ainvoke_llm,
    astream_llm,
    close_llm_client,
    get_llm_client,
    invoke_llm,
)

__all__ = [
    "LLMClient",
    "invoke_llm",
    "ainvoke_llm",
    "astream_llm",
    "get_llm_client",
    "close_llm_client",
]
