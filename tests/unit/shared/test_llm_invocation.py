"""只验证统一调用和配置，不请求真实模型，不复测其他 Shared 业务。"""

import json
from unittest.mock import AsyncMock, Mock

import httpx
import pytest
from openai import AsyncOpenAI, OpenAI
from openai.types.chat import ChatCompletion

import shared.infrastructure.llm.client as module
from shared.common.exception.errors import LLMError, LLMOutputError, LLMTimeoutError
from shared.infrastructure.config.settings import Settings
from shared.infrastructure.llm import LLMClient, ainvoke_llm, invoke_llm

MESSAGES = [
    {"role": "system", "content": "Be concise."},
    {"role": "user", "content": "My name is Alice."},
    {"role": "assistant", "content": "Hello Alice."},
    {"role": "user", "content": "What is my name?"},
]


def settings(**overrides):
    values = dict(
        _env_file=None,
        llm_api_key="unit-test-key",
        llm_base_url="https://model.test/v1",
        llm_model="configured-model",
        llm_temperature=0.3,
        llm_timeout_seconds=3.5,
        llm_max_retries=1,
    )
    values.update(overrides)
    return Settings(**values)


def result(content="Alice"):
    return {
        "id": "unit",
        "object": "chat.completion",
        "created": 1,
        "model": "configured-model",
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": content},
                "finish_reason": "stop",
            }
        ],
    }


def test_sync_entry_multiturn_and_temperature(monkeypatch):
    requests = []

    def handler(request):
        requests.append(json.loads(request.content))
        return httpx.Response(200, json=result())

    with httpx.Client(transport=httpx.MockTransport(handler)) as http:
        sdk = OpenAI(
            api_key="unit-test-key",
            base_url="https://model.test/v1",
            http_client=http,
            max_retries=0,
        )
        client = LLMClient(settings=settings(), sync_client=sdk)
        monkeypatch.setattr(module, "get_llm_client", lambda: client)
        original = [dict(item) for item in MESSAGES]
        assert invoke_llm(MESSAGES) == "Alice"
        assert invoke_llm(MESSAGES, temperature=0) == "Alice"
        assert requests[0]["messages"] == original == MESSAGES
        assert requests[0]["model"] == "configured-model"
        assert requests[0]["temperature"] == 0.3
        assert requests[1]["temperature"] == 0
        client.close()
        assert not http.is_closed  # 注入者管理该连接池。


async def test_async_entry_uses_async_sdk(monkeypatch):
    requests = []

    def handler(request):
        requests.append(json.loads(request.content))
        return httpx.Response(200, json=result())

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        sdk = AsyncOpenAI(
            api_key="unit-test-key",
            base_url="https://model.test/v1",
            http_client=http,
            max_retries=0,
        )
        client = LLMClient(settings=settings(), client=sdk)
        monkeypatch.setattr(module, "get_llm_client", lambda: client)
        monkeypatch.setattr(module, "OpenAI", Mock(side_effect=AssertionError("Blocking SDK used")))
        assert await ainvoke_llm(MESSAGES) == "Alice"
        assert await ainvoke_llm(MESSAGES, 0.1) == "Alice"
        assert requests[0]["messages"] == MESSAGES
        assert requests[0]["temperature"] == 0.3
        assert requests[1]["temperature"] == 0.1
        await client.aclose()
        assert not http.is_closed


def test_sdk_settings_and_lazy_sync_pool(monkeypatch):
    sdk = Mock()
    sdk.chat.completions.create.return_value = ChatCompletion(**result())
    constructor = Mock(return_value=sdk)
    monkeypatch.setattr(module, "OpenAI", constructor)
    s = settings()
    client = LLMClient(settings=s)
    constructor.assert_not_called()
    assert client.invoke(MESSAGES) == client.invoke(MESSAGES) == "Alice"
    constructor.assert_called_once_with(
        api_key="unit-test-key", base_url=s.llm_base_url, timeout=3.5, max_retries=1
    )
    client.close()
    client.close()
    sdk.close.assert_called_once()


async def test_sdk_settings_and_owned_async_cleanup(monkeypatch):
    sdk = Mock()
    sdk.chat.completions.create = AsyncMock(return_value=ChatCompletion(**result()))
    sdk.close = AsyncMock()
    constructor = Mock(return_value=sdk)
    monkeypatch.setattr(module, "AsyncOpenAI", constructor)
    client = LLMClient(settings=settings())
    assert await client.ainvoke(MESSAGES) == "Alice"
    assert await client.ainvoke(MESSAGES) == "Alice"
    constructor.assert_called_once_with(
        api_key="unit-test-key", base_url="https://model.test/v1", timeout=3.5, max_retries=1
    )
    await client.aclose()
    await client.aclose()
    sdk.close.assert_awaited_once()


@pytest.mark.parametrize("status,expected_calls", [(401, 1), (429, 2), (500, 2)])
def test_sync_retry_limit_and_safe_error(status, expected_calls):
    calls = 0

    def handler(request):
        nonlocal calls
        calls += 1
        return httpx.Response(status, json={"error": {"message": "private-upstream-key"}})

    with httpx.Client(transport=httpx.MockTransport(handler)) as http:
        sdk = OpenAI(
            api_key="unit-test-key",
            base_url="https://model.test/v1",
            http_client=http,
            max_retries=1,
        )
        client = LLMClient(settings=settings(), sync_client=sdk)
        with pytest.raises(LLMError) as caught:
            client.invoke(MESSAGES)
        assert caught.value.code == "UPSTREAM_ERROR"
        assert "private-upstream-key" not in str(caught.value)
        assert calls == expected_calls


def test_sync_timeout_maps_to_public_exception():
    def timeout(request):
        raise httpx.ReadTimeout("private-url", request=request)

    with httpx.Client(transport=httpx.MockTransport(timeout)) as http:
        sdk = OpenAI(
            api_key="unit-test-key",
            base_url="https://model.test/v1",
            http_client=http,
            max_retries=0,
        )
        with pytest.raises(LLMTimeoutError):
            LLMClient(settings=settings(), sync_client=sdk).invoke(MESSAGES)


@pytest.mark.parametrize("missing", ["llm_api_key", "llm_base_url", "llm_model"])
async def test_missing_config_fails_before_network(monkeypatch, missing):
    s = settings(**{missing: ""})
    constructor = Mock(side_effect=AssertionError("Network client must not be constructed"))
    monkeypatch.setattr(module, "OpenAI", constructor)
    monkeypatch.setattr(module, "AsyncOpenAI", constructor)
    client = LLMClient(settings=s)
    with pytest.raises(LLMError, match="缺少模型配置"):
        client.invoke(MESSAGES)
    with pytest.raises(LLMError, match="缺少模型配置"):
        await client.ainvoke(MESSAGES)
    constructor.assert_not_called()


@pytest.mark.parametrize(
    "messages",
    [[], [{"role": "unknown", "content": "x"}], [{"role": "user", "content": 1}], "hello"],
)
def test_invalid_messages_rejected(messages):
    with pytest.raises(ValueError):
        LLMClient(settings=settings()).invoke(messages)


@pytest.mark.parametrize("temperature", [-0.1, 3, float("nan"), True])
def test_invalid_temperature_rejected(temperature):
    with pytest.raises(ValueError):
        LLMClient(settings=settings()).invoke(MESSAGES, temperature)


def test_malformed_content_is_public_output_error():
    with httpx.Client(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json=result(None)))
    ) as http:
        sdk = OpenAI(
            api_key="unit-test-key",
            base_url="https://model.test/v1",
            http_client=http,
            max_retries=0,
        )
        with pytest.raises(LLMOutputError):
            LLMClient(settings=settings(), sync_client=sdk).invoke(MESSAGES)


def test_env_file_and_environment_override(monkeypatch, tmp_path):
    path = tmp_path / ".env"
    path.write_text(
        "LLM_API_KEY=file-key\nLLM_BASE_URL=https://file.test/v1\nLLM_MODEL=file-model\nLLM_TEMPERATURE=0.2\nLLM_TIMEOUT=8\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("LLM_API_KEY", "environment-key")
    monkeypatch.setenv("LLM_MODEL", "environment-model")
    s = Settings(_env_file=path)
    assert s.llm_api_key.get_secret_value() == "environment-key"
    assert s.llm_base_url == "https://file.test/v1"
    assert s.llm_model == "environment-model"
    assert s.llm_temperature == 0.2
    assert s.llm_timeout == 8
    assert "environment-key" not in repr(s)


async def test_shared_singleton_cleanup(monkeypatch):
    monkeypatch.setattr(module, "_client", None)
    first = module.get_llm_client()
    assert module.get_llm_client() is first
    first.aclose = AsyncMock()
    await module.close_llm_client()
    first.aclose.assert_awaited_once()
    assert module._client is None


def test_production_without_llm_config_starts_but_call_fails(monkeypatch):
    # 新约定：配置按需验证；缺少 Key 不能阻断不使用模型的模块启动。
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    configured = Settings(
        _env_file=None,
        app_env="prod",
        jwt_secret_key="unit-test-0123456789-ABCDEFGHIJK",
        database_url="sqlite+aiosqlite:///:memory:",
        llm_api_key="",
        llm_base_url="",
        llm_model="",
    )
    with pytest.raises(LLMError, match="LLM_API_KEY"):
        LLMClient(configured).invoke(MESSAGES)


def test_config_validation_does_not_expose_key():
    with pytest.raises(ValueError) as caught:
        settings(llm_api_key="private-config-key", llm_temperature=-1)
    assert "private-config-key" not in str(caught.value)
