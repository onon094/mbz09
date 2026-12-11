"""Reusable HTTPX pool. Only safe methods retry by default."""

import asyncio

import httpx

from shared.common.exception.errors import ExternalServiceError


class HTTPClient:
    def __init__(self, *, timeout=10, max_retries=2, client=None, base_url="", headers=None):
        self.max_retries = max_retries
        self._owned = client is None
        self.client = client or httpx.AsyncClient(
            timeout=timeout,
            base_url=base_url,
            headers=headers,
            limits=httpx.Limits(max_connections=50, max_keepalive_connections=20),
        )

    async def request(self, method: str, url: str, **kwargs):
        method = method.upper()
        retries = self.max_retries if method in {"GET", "HEAD", "OPTIONS"} else 0
        for attempt in range(retries + 1):
            try:
                response = await self.client.request(method, url, **kwargs)
                response.raise_for_status()
                return response
            except (httpx.TimeoutException, httpx.NetworkError, httpx.HTTPStatusError) as exc:
                retryable = not isinstance(
                    exc, httpx.HTTPStatusError
                ) or exc.response.status_code in {429, 502, 503, 504}
                if not retryable or attempt == retries:
                    raise ExternalServiceError() from exc
                await asyncio.sleep(min(0.1 * 2**attempt, 2))
            except httpx.HTTPError as exc:
                raise ExternalServiceError() from exc
        raise AssertionError("Unreachable")

    async def request_json(self, method: str, url: str, **kwargs):
        response = await self.request(method, url, **kwargs)
        try:
            return response.json()
        except ValueError as exc:
            raise ExternalServiceError("外部服务返回格式无效") from exc

    async def get(self, url: str, **kwargs):
        return await self.request_json("GET", url, **kwargs)

    async def post(self, url: str, **kwargs):
        return await self.request_json("POST", url, **kwargs)

    async def aclose(self):
        if self._owned:
            await self.client.aclose()
