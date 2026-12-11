"""当前真实客户端的异步 SDK 回归：保留响应、重试、超时与安全异常断言。"""

import httpx
import pytest
from openai import AsyncOpenAI

from shared.common.exception.errors import LLMOutputError, LLMTimeoutError, UpstreamError
from shared.infrastructure.config.settings import Settings
from shared.infrastructure.llm import LLMClient

MESSAGES = [{"role": "user", "content": "private input"}]


def mock_llm(handler, *, max_retries=2):
    http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    sdk = AsyncOpenAI(
        api_key="unit-test-key",
        base_url="https://model.test/v1",
        max_retries=max_retries,
        http_client=http,
    )
    settings = Settings(
        _env_file=None,
        llm_api_key="unit-test-key",
        llm_base_url="https://model.test/v1",
        llm_model="model",
        llm_max_retries=max_retries,
    )
    return LLMClient(settings=settings, client=sdk), sdk


def completion(usage=True):
    data = {
        "id": "test",
        "object": "chat.completion",
        "created": 1,
        "model": "model",
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": '{"value":2}'},
                "finish_reason": "stop",
            }
        ],
    }
    if usage:
        data["usage"] = {"prompt_tokens": 3, "completion_tokens": 4, "total_tokens": 7}
    return data


@pytest.mark.parametrize("usage", [True, False])
async def test_sdk_text_with_optional_usage(usage):
    client, sdk = mock_llm(lambda request: httpx.Response(200, json=completion(usage)))
    try:
        assert await client.ainvoke(MESSAGES) == '{"value":2}'
    finally:
        await sdk.close()


@pytest.mark.parametrize("status,expected", [(401, 1), (400, 1), (429, 3), (500, 3)])
async def test_sdk_retry_bounds(status, expected):
    count = 0

    def handler(request):
        nonlocal count
        count += 1
        return httpx.Response(status, json={"error": {"message": "secret upstream detail"}})

    client, sdk = mock_llm(handler, max_retries=2)
    try:
        with pytest.raises(UpstreamError) as caught:
            await client.ainvoke(MESSAGES)
        assert "secret" not in str(caught.value)
        assert count == expected
    finally:
        await sdk.close()


async def test_async_timeout_maps_to_public_exception():
    count = 0

    def timeout(request):
        nonlocal count
        count += 1
        raise httpx.ReadTimeout("private", request=request)

    client, sdk = mock_llm(timeout, max_retries=0)
    try:
        with pytest.raises(LLMTimeoutError):
            await client.ainvoke(MESSAGES)
        assert count == 1
    finally:
        await sdk.close()


async def test_malformed_response_has_safe_failure_log(caplog):
    client, sdk = mock_llm(
        lambda request: httpx.Response(
            200,
            json={
                "id": "test",
                "object": "chat.completion",
                "created": 1,
                "model": "model",
                "choices": [],
            },
        )
    )
    try:
        with pytest.raises(LLMOutputError):
            await client.ainvoke(MESSAGES)
        records = [r for r in caplog.records if r.getMessage() == "llm_invalid_output"]
        assert len(records) == 1
        assert records[0].success is False
        assert "private input" not in caplog.text
    finally:
        await sdk.close()
