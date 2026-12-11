"""显式执行一次最小模型连通性检查：python -m scripts.check_llm_connection。

不会打印 Key、URL、Prompt 或回答；不会写入 .env，也不会连接业务数据库。
"""
import asyncio

from shared.common.exception.errors import LLMError
from shared.infrastructure.config.settings import get_settings
from shared.infrastructure.llm import LLMClient


async def main() -> int:
    try:
        settings = get_settings()
    except ValueError:
        print("配置校验失败；请检查本地配置（未输出配置值）。")
        return 2
    missing = [name for name, value in (
        ("LLM_API_KEY", settings.llm_api_key.get_secret_value()),
        ("LLM_BASE_URL", settings.llm_base_url),
        ("LLM_MODEL", settings.llm_model),
    ) if not value.strip()]
    if missing:
        print("未发起模型请求；请先填写：" + "、".join(missing))
        return 2

    # 只验证连通性：关闭重试，限制输出与超时，不携带真实业务内容。
    client = LLMClient(settings=settings.model_copy(update={
        "llm_max_retries": 0, "llm_max_tokens": 8, "llm_timeout_seconds": 10,
    }))
    try:
        await client.ainvoke([
            {"role": "system", "content": "Reply briefly."},
            {"role": "user", "content": "Reply OK."},
        ], temperature=0)
    except LLMError as exc:
        print(f"模型连通性失败：{type(exc).__name__}（未输出上游错误或密钥）")
        return 1
    finally:
        await client.aclose()
    print("模型连通性成功。")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
