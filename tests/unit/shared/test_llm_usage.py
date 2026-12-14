"""用量采集：只认上游真实 usage，不估算；流式接口不支持 stream_options 时自动降级。"""

from __future__ import annotations

from contextlib import aclosing
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from openai import APIStatusError

import shared.infrastructure.llm.client as module
from shared.common.exception.errors import LLMError
from shared.infrastructure.config.settings import Settings
from shared.infrastructure.llm import LLMClient
from shared.infrastructure.llm.usage import usage_payload


def _usage(prompt=120, completion=30, total=None):
    return SimpleNamespace(
        prompt_tokens=prompt,
        completion_tokens=completion,
        total_tokens=prompt + completion if total is None else total,
    )


def _client(**kwargs) -> LLMClient:
    return LLMClient(
        Settings(_env_file=None, llm_api_key="k", llm_base_url="https://model.test/v1", llm_model="m"),
        **kwargs,
    )


def test_usage_payload_normalizes_counts():
    payload = usage_payload(SimpleNamespace(usage=_usage()), model="m", source="sales")

    assert payload == {
        "model": "m",
        "source": "sales",
        "kind": "chat",
        "prompt_tokens": 120,
        "completion_tokens": 30,
        "total_tokens": 150,
    }


def test_usage_payload_returns_none_without_usage():
    assert usage_payload(SimpleNamespace(usage=None), model="m") is None
    assert usage_payload(SimpleNamespace(), model="m") is None


def test_usage_payload_returns_none_for_all_zero():
    # 上游给了 usage 但全是 0（部分代理会这样），不写无意义的行。
    assert usage_payload(SimpleNamespace(usage=_usage(0, 0, 0)), model="m") is None


def test_invoke_records_real_usage(monkeypatch):
    recorded = []
    monkeypatch.setattr(
        module, "record_response_usage", lambda response, **kw: recorded.append(kw)
    )
    sdk = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(
                create=lambda **kw: SimpleNamespace(
                    choices=[
                        SimpleNamespace(message=SimpleNamespace(content="ok"))
                    ],
                    usage=_usage(),
                )
            )
        )
    )

    _client(sync_client=sdk).invoke([{"role": "user", "content": "hi"}], source="exam_grading")

    assert recorded == [{"model": "m", "source": "exam_grading"}]


async def test_ainvoke_defaults_source_when_not_given(monkeypatch):
    recorded = []
    monkeypatch.setattr(
        module, "record_response_usage", lambda response, **kw: recorded.append(kw)
    )
    create = AsyncMock(
        return_value=SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="ok"))], usage=_usage()
        )
    )
    sdk = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))

    await _client(client=sdk).ainvoke([{"role": "user", "content": "hi"}])

    assert recorded == [{"model": "m", "source": "unspecified"}]


class _StubStream:
    def __init__(self, *, chunk_usage=None) -> None:
        self._usage = chunk_usage
        self.closed = False
        self._sent = False

    def __aiter__(self):
        return self

    async def __anext__(self):
        if self._sent:
            raise StopAsyncIteration
        self._sent = True
        # 末帧：choices 为空、只带 usage，正是 include_usage 的返回形态。
        return SimpleNamespace(
            choices=[SimpleNamespace(delta=SimpleNamespace(content="回复"))], usage=self._usage
        )

    async def close(self):
        self.closed = True


async def test_stream_records_usage_from_final_frame(monkeypatch):
    recorded = []
    monkeypatch.setattr(
        module, "record_response_usage", lambda response, **kw: recorded.append(kw)
    )
    stream = _StubStream(chunk_usage=_usage())
    create = AsyncMock(return_value=stream)
    sdk = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    client = _client(client=sdk)

    async with aclosing(client.astream([{"role": "user", "content": "hi"}], source="teaching")) as chunks:
        assert await anext(chunks) == "回复"

    assert create.call_args.kwargs["stream_options"] == {"include_usage": True}
    assert recorded == [{"model": "m", "source": "teaching"}]
    assert stream.closed


async def test_stream_without_usage_records_nothing(monkeypatch):
    recorded = []
    monkeypatch.setattr(
        module, "record_response_usage", lambda response, **kw: recorded.append(kw)
    )
    create = AsyncMock(return_value=_StubStream())
    sdk = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))

    async with aclosing(_client(client=sdk).astream([{"role": "user", "content": "hi"}])) as chunks:
        assert await anext(chunks) == "回复"

    assert recorded == []


def _status_error(message: str) -> APIStatusError:
    request = httpx.Request("POST", "https://model.test/v1/chat/completions")
    return APIStatusError(message, response=httpx.Response(400, request=request), body=None)


async def test_stream_options_unsupported_falls_back_once():
    stream = _StubStream()
    create = AsyncMock(side_effect=[_status_error("unknown field stream_options"), stream])
    sdk = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    client = _client(client=sdk)

    async with aclosing(client.astream([{"role": "user", "content": "hi"}])) as chunks:
        assert await anext(chunks) == "回复"

    assert create.await_count == 2
    assert "stream_options" not in create.call_args.kwargs
    # 记住结论：后续流式请求不再多发一次失败请求。
    assert client._stream_usage is False


async def test_other_400_does_not_retry():
    create = AsyncMock(side_effect=_status_error("context length exceeded"))
    sdk = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    client = _client(client=sdk)

    # 400 但不是 stream_options 引起（如上下文超限）：不重发，按统一口径抛 LLMError。
    with pytest.raises(LLMError):
        async for _ in client.astream([{"role": "user", "content": "hi"}]):
            pass

    assert create.await_count == 1
