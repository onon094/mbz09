import asyncio
from contextlib import aclosing
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from openai import APIConnectionError, APITimeoutError

from shared.common.exception.errors import LLMError, LLMTimeoutError
from shared.infrastructure.config.settings import Settings
from shared.infrastructure.llm import LLMClient


class StubStream:
    def __init__(self, *, error=None, wait=False):
        self.error, self.wait = error, wait
        self.closed = False
        self.started = asyncio.Event()
        self.sent = False

    def __aiter__(self):
        return self

    async def __anext__(self):
        self.started.set()
        if self.wait:
            await asyncio.Event().wait()
        if self.error:
            raise self.error
        if self.sent:
            raise StopAsyncIteration
        self.sent = True
        return SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content="回复"))])

    async def close(self):
        self.closed = True


def client_for(stream):
    create = AsyncMock(return_value=stream)
    sdk = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    return LLMClient(Settings(_env_file=None), client=sdk), create


async def test_stream_text_and_early_close():
    stream = StubStream()
    client, create = client_for(stream)
    async with aclosing(client.astream([{"role": "user", "content": "hi"}])) as chunks:
        assert await anext(chunks) == "回复"
    assert stream.closed
    assert create.call_args.kwargs["stream"] is True


@pytest.mark.parametrize(
    "exception,expected",
    [
        (APITimeoutError(request=httpx.Request("POST", "https://mock.test")), LLMTimeoutError),
        (APIConnectionError(request=httpx.Request("POST", "https://mock.test")), LLMError),
    ],
)
async def test_stream_failure_closes_and_maps(exception, expected):
    stream = StubStream(error=exception)
    client, _ = client_for(stream)
    with pytest.raises(expected):
        async for _ in client.astream([{"role": "user", "content": "hi"}]):
            pass
    assert stream.closed


async def test_stream_cancellation_releases_connection():
    stream = StubStream(wait=True)
    client, _ = client_for(stream)

    async def consume():
        async for _ in client.astream([{"role": "user", "content": "hi"}]):
            pass

    task = asyncio.create_task(consume())
    await stream.started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert stream.closed
