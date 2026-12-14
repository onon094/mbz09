"""统一真实 LLM 调用：只封装 SDK、配置、异常和连接生命周期。"""

import asyncio
import contextlib
import logging
import math
import os
from threading import Lock

from openai import APIError, APITimeoutError, AsyncOpenAI, OpenAI

from shared.common.exception.errors import LLMError, LLMOutputError, LLMTimeoutError
from shared.infrastructure.config.settings import Settings, get_settings
from shared.infrastructure.llm.usage import record_response_usage

logger = logging.getLogger(__name__)


class LLMClient:
    """通过 Settings 访问任意 OpenAI 兼容模型；SDK 仅在实际调用时创建。"""

    def __init__(self, settings: Settings | None = None, *, client=None, sync_client=None):
        self.settings = settings or get_settings()
        self._client, self._sync_client = client, sync_client
        self._owned_async, self._owned_sync = client is None, sync_client is None
        self._lock = Lock()
        # 流式接口默认索取 usage（OpenAI 兼容接口需 include_usage）；上游不支持时
        # 首次 400 会关闭本实例的探测，之后不再多发一次失败请求。
        self._stream_usage = os.getenv("LLM_STREAM_USAGE", "1").strip().lower() not in {
            "0",
            "false",
            "off",
            "no",
        }

    def _check_config(self):
        s = self.settings
        missing = [
            name
            for name, value in (
                ("LLM_API_KEY", s.llm_api_key.get_secret_value()),
                ("LLM_BASE_URL", s.llm_base_url),
                ("LLM_MODEL", s.llm_model),
            )
            if not value.strip()
        ]
        if missing:
            raise LLMError("缺少模型配置：" + "、".join(missing))
        if not s.llm_base_url.startswith(("https://", "http://")):
            raise LLMError("LLM_BASE_URL 必须是 HTTP(S) 兼容接口地址")
        return dict(
            api_key=s.llm_api_key.get_secret_value(),
            base_url=s.llm_base_url,
            timeout=s.llm_timeout,
            max_retries=s.llm_max_retries,
        )

    def _get_sync(self):
        with self._lock:
            if self._sync_client is None:
                self._sync_client = OpenAI(**self._check_config())
        return self._sync_client

    def _get_async(self):
        # 此处没有 await，同一应用事件循环内首次创建不会交错执行。
        if self._client is None:
            self._client = AsyncOpenAI(**self._check_config())
        return self._client

    def _payload(self, messages, temperature):
        if not isinstance(messages, list) or not messages:
            raise ValueError("messages 必须是非空消息列表")
        temperature = self.settings.llm_temperature if temperature is None else temperature
        if (
            not isinstance(temperature, int | float)
            or isinstance(temperature, bool)
            or not math.isfinite(temperature)
            or not 0 <= temperature <= 2
        ):
            raise ValueError("temperature 必须是 0 到 2 之间的有限数值")
        normalized = []
        for item in messages:
            if (
                not isinstance(item, dict)
                or item.get("role") not in {"system", "user", "assistant"}
                or not isinstance(item.get("content"), str)
            ):
                raise ValueError("消息必须包含 system/user/assistant 角色和字符串 content")
            # 复制每轮消息，保留顺序，不修改调用方历史、不注入业务 Prompt。
            normalized.append(
                {k: item[k] for k in ("role", "content", "name") if item.get(k) is not None}
            )
        return dict(
            model=self.settings.llm_model,
            messages=normalized,
            temperature=temperature,
            max_tokens=self.settings.llm_max_tokens,
        )

    def _text(self, response) -> str:
        try:
            content = response.choices[0].message.content
            if not isinstance(content, str):
                raise ValueError("Missing content")
            return content
        except (IndexError, AttributeError, TypeError, ValueError) as exc:
            logger.warning("llm_invalid_output", extra={"success": False})
            raise LLMOutputError() from exc

    def invoke(self, messages, temperature=None, *, source: str | None = None) -> str:
        """同步入口，返回文本；SDK 负责超时与有限重试，不叠加手写重试。"""
        payload = self._payload(messages, temperature)
        try:
            response = self._get_sync().chat.completions.create(**payload)
        except APITimeoutError as exc:
            raise LLMTimeoutError() from exc
        except APIError as exc:
            raise LLMError() from exc
        # 上游已经计费，先记账再解析；解析失败也不影响用量统计。
        record_response_usage(response, model=payload["model"], source=source or "unspecified")
        return self._text(response)

    async def ainvoke(self, messages, temperature=None, *, source: str | None = None) -> str:
        """异步入口，使用 AsyncOpenAI；不执行同步网络请求。"""
        payload = self._payload(messages, temperature)
        try:
            response = await self._get_async().chat.completions.create(**payload)
        except APITimeoutError as exc:
            raise LLMTimeoutError() from exc
        except APIError as exc:
            raise LLMError() from exc
        record_response_usage(response, model=payload["model"], source=source or "unspecified")
        return self._text(response)

    async def _open_stream(self, payload):
        """建立流；上游不认 stream_options 时降级重发一次并记住结论。"""
        if not self._stream_usage:
            return await self._get_async().chat.completions.create(**payload, stream=True)
        try:
            return await self._get_async().chat.completions.create(
                **payload, stream=True, stream_options={"include_usage": True}
            )
        except APIError as exc:
            if getattr(exc, "status_code", None) != 400 or "stream_options" not in str(exc):
                raise
            logger.info("llm_stream_options_unsupported")
            self._stream_usage = False
            return await self._get_async().chat.completions.create(**payload, stream=True)

    async def astream(self, messages, temperature=None, *, source: str | None = None):
        """基础文本增量；开始消费后不重试，提前结束时需关闭迭代器。

        流式调用的 usage 只在最后一帧返回（需 include_usage），拿到就记一笔；
        上游不回 usage 时这条流不产生统计行——不估算。
        """
        payload = self._payload(messages, temperature)
        stream = None
        usage_frame = None
        try:
            stream = await self._open_stream(payload)
            async for chunk in stream:
                if getattr(chunk, "usage", None) is not None:
                    usage_frame = chunk
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        except APITimeoutError as exc:
            raise LLMTimeoutError() from exc
        except APIError as exc:
            raise LLMError() from exc
        finally:
            if usage_frame is not None:
                record_response_usage(
                    usage_frame, model=payload["model"], source=source or "unspecified"
                )
            if stream is not None:
                await stream.close()

    def close(self):
        """同步脚本释放自建同步连接；注入的 SDK 由注入者关闭。"""
        if self._sync_client is not None and self._owned_sync:
            self._sync_client.close()
            self._sync_client = None

    async def aclose(self):
        """应用退出时释放自建连接池，关闭同步池的操作放到线程。

        事件循环可能已被关闭（pytest 每个用例一个 loop、进程退出等），
        httpx 的 aclose 会因此抛 `RuntimeError: Event loop is closed`。
        连接由内核回收，此处吞掉该异常以免打断退出流程。
        """
        if self._client is not None and self._owned_async:
            client, self._client = self._client, None
            with contextlib.suppress(RuntimeError):
                await client.close()
        with contextlib.suppress(RuntimeError):
            await asyncio.to_thread(self.close)


_client: LLMClient | None = None
_client_lock = Lock()


def get_llm_client() -> LLMClient:
    global _client
    with _client_lock:
        if _client is None:
            _client = LLMClient()
    return _client


def invoke_llm(messages, temperature=None, *, source: str | None = None) -> str:
    return get_llm_client().invoke(messages, temperature, source=source)


async def ainvoke_llm(messages, temperature=None, *, source: str | None = None) -> str:
    return await get_llm_client().ainvoke(messages, temperature, source=source)


async def close_llm_client():
    global _client
    if _client is not None:
        await _client.aclose()
    _client = None


async def astream_llm(messages, temperature=None, *, source: str | None = None):
    iterator = get_llm_client().astream(messages, temperature, source=source)
    try:
        async for chunk in iterator:
            yield chunk
    finally:
        await iterator.aclose()
