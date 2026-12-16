import json
import logging
from datetime import timedelta

import httpx
import pytest

from shared.common.exception.errors import (
    AuthenticationError,
    ConflictError,
    ExternalServiceError,
    ForbiddenError,
    ToolExecutionError,
    ValidationError,
)
from shared.infrastructure.config.settings import Settings
from shared.infrastructure.http.client import HTTPClient
from shared.infrastructure.observability.context import get_request_id, request_id_context
from shared.infrastructure.observability.logging import (
    JsonFormatter,
    SafeFormatter,
    configure_logging,
)
from shared.infrastructure.security.tokens import TokenService, hash_password, verify_password
from shared.infrastructure.tool_registry import ToolRegistry

KEY = "testing-only-key-0123456789-ABCDEFG"


def test_password_hash():
    hashed = hash_password("shared-test-password")
    assert hashed != "shared-test-password"
    assert verify_password("shared-test-password", hashed)
    assert not verify_password("wrong", hashed)
    assert not verify_password("password", "invalid")
    with pytest.raises(ValueError):
        hash_password("")


def test_jwt_technical_contract():
    service = TokenService(Settings(_env_file=None, jwt_secret_key=KEY))
    token = service.issue("user-1", claims={"custom": "value"})
    assert service.verify(token)["sub"] == "user-1"
    with pytest.raises(AuthenticationError):
        service.verify(service.issue("user-1", expires_delta=timedelta(seconds=-1)))
    with pytest.raises(AuthenticationError):
        service.verify(token[:-4] + "xxxx")
    with pytest.raises(AuthenticationError):
        service.verify("invalid-token")
    with pytest.raises(ValueError):
        TokenService(Settings(_env_file=None))
    with pytest.raises(ValueError):
        service.issue("user", claims={"sub": "other"})


def test_production_config():
    model_config = dict(
        llm_api_key="unit-test-key", llm_base_url="https://model.test/v1", llm_model="unit-model"
    )
    with pytest.raises(ValueError):
        Settings(_env_file=None, app_env="prod", jwt_secret_key="a" * 64, **model_config)
    s = Settings(
        _env_file=None,
        app_env="prod",
        jwt_secret_key=KEY,
        database_url="mysql+asyncmy://u:p@localhost/test",
        **model_config,
    )
    assert not s.debug
    assert KEY not in repr(s)
    with pytest.raises(ValueError):
        Settings(
            _env_file=None,
            app_env="prod",
            jwt_secret_key=KEY,
            database_url="sqlite+aiosqlite:///:memory:",
            debug=True,
            **model_config,
        )


async def test_tool_validation_permission_and_errors():
    registry = ToolRegistry()
    schema = {
        "type": "object",
        "properties": {"value": {"type": "integer"}},
        "required": ["value"],
        "additionalProperties": False,
    }

    @registry.register("shared_test_echo", "echo", schema, module="shared_test", agents=("agent",))
    def echo(value):
        return value + 1

    assert (
        await registry.execute(
            "shared_test_echo", {"value": 1}, agent="agent", module="shared_test"
        )
        == 2
    )
    with pytest.raises(ConflictError):
        registry.register("shared_test_echo")(echo)
    with pytest.raises(ValidationError):
        await registry.execute("shared_test_echo", {"value": "bad"}, agent="agent")
    with pytest.raises(ForbiddenError):
        await registry.invoke("shared_test_echo", value=2)
    with pytest.raises(ForbiddenError):
        await registry.execute("shared_test_echo", {"value": 1}, agent="agent", allowed_tools=[])
    assert registry.schemas(agent="agent")[0]["function"]["name"] == "shared_test_echo"
    assert registry.schemas(module="other") == []

    @registry.register("broken")
    async def broken():
        raise RuntimeError("private")

    with pytest.raises(ToolExecutionError):
        await registry.invoke("broken")
    assert (await registry.invoke_safe("broken", {}))["error"]["code"] == "TOOL_EXECUTION_ERROR"
    assert not (await registry.invoke_safe("missing", {}))["ok"]
    with pytest.raises(ValueError):
        registry.register("bad.name")
    with pytest.raises(ValueError):
        registry.register("without_prefix", module="sales")


@pytest.mark.parametrize("method,count", [("GET", 3), ("POST", 1)])
async def test_http_retry_boundary(method, count):
    calls = 0

    def handler(request):
        nonlocal calls
        calls += 1
        return httpx.Response(503, json={"secret": "private"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        client = HTTPClient(client=http, max_retries=2)
        with pytest.raises(ExternalServiceError):
            await client.request_json(method, "https://external.test")
        assert calls == count


async def test_http_post_retry_opt_in_attempts_once_more():
    """N-04：显式 retry=True 的幂等 POST，失败时最多重试一次（总共 2 次）。"""
    calls = 0

    def handler(request):
        nonlocal calls
        calls += 1
        return httpx.Response(503, json={})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        client = HTTPClient(client=http, max_retries=2)
        with pytest.raises(ExternalServiceError):
            await client.post("https://external.test", json={"a": 1}, retry=True)
        assert calls == 2


async def test_http_post_retry_opt_in_can_succeed_on_second_attempt():
    """N-04：第一次失败、第二次成功时，能拿到结果（课程列表偶发抖动可恢复）。"""
    calls = 0

    def handler(request):
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(503, json={})
        return httpx.Response(200, json={"ok": True})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        client = HTTPClient(client=http, max_retries=2)
        result = await client.post("https://external.test", json={"a": 1}, retry=True)
        assert result == {"ok": True}
        assert calls == 2


async def test_http_post_retry_does_not_retry_on_bad_request():
    """N-04：4xx（如 400 参数错误）不属于“服务不可用”，即使 retry=True 也不重试。"""
    calls = 0

    def handler(request):
        nonlocal calls
        calls += 1
        return httpx.Response(400, json={})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        client = HTTPClient(client=http, max_retries=2)
        with pytest.raises(ExternalServiceError):
            await client.post("https://external.test", retry=True)
        assert calls == 1


async def test_http_post_retry_respects_global_max_retries_zero():
    """全局关闭重试（max_retries=0）时，retry=True 也不会重试。"""
    calls = 0

    def handler(request):
        nonlocal calls
        calls += 1
        return httpx.Response(503, json={})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        client = HTTPClient(client=http, max_retries=0)
        with pytest.raises(ExternalServiceError):
            await client.post("https://external.test", retry=True)
        assert calls == 1


async def test_http_json_and_owned_lifecycle():
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda r: httpx.Response(200, json={"ok": True}))
    ) as http:
        client = HTTPClient(client=http)
        assert await client.get("https://external.test") == {"ok": True}
        assert await client.post("https://external.test", json={"a": 1}) == {"ok": True}
        await client.aclose()
        assert not http.is_closed  # injected clients belong to the caller
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda r: httpx.Response(200, text="invalid"))
    ) as http:
        with pytest.raises(ExternalServiceError):
            await HTTPClient(client=http).get("https://external.test")
    client = HTTPClient()
    await client.aclose()
    assert client.client.is_closed


def test_logging_redaction_and_context():
    configure_logging(secrets=("actual-secret-value",))
    root = logging.getLogger()
    count = len(root.handlers)
    configure_logging(secrets=("actual-secret-value",))
    assert len(root.handlers) == count
    record = logging.LogRecord(
        "shared_test",
        logging.INFO,
        "",
        1,
        "api_key=private Bearer jwt-value mysql://user:pass@host/db actual-secret-value",
        (),
        None,
    )
    token = request_id_context.set("request-one")
    try:
        formatted = JsonFormatter().format(record)
        data = json.loads(formatted)
        assert data["request_id"] == "request-one"
        for secret in ("private", "jwt-value", "user:pass", "actual-secret-value"):
            assert secret not in formatted
        assert "request-one" in SafeFormatter("%(request_id)s %(message)s").format(record)
    finally:
        request_id_context.reset(token)
    assert get_request_id() is None
