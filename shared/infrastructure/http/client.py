"""Reusable HTTPX pool. Safe methods retry by default; idempotent non-safe requests can opt in."""

import asyncio
import contextlib

import httpx

from shared.common.exception.errors import ExternalServiceError


class HTTPClient:
    def __init__(
        self, *, timeout=10, max_retries=2, client=None, base_url="", headers=None, direct_origin=""
    ):
        self.max_retries = max_retries
        self._owned = client is None
        self.client = client or httpx.AsyncClient(
            timeout=timeout,
            base_url=base_url,
            headers=headers,
            # 仅指定源使用默认连接池，其他地址沿用 HTTPX 的代理规则。
            mounts={direct_origin: None} if direct_origin else None,
            limits=httpx.Limits(max_connections=50, max_keepalive_connections=20),
        )

    async def request(self, method: str, url: str, *, retry: bool = False, **kwargs):
        """发一次 HTTP 请求。

        retry 参数（N-04）：只给“幂等、可以安全重发”的非安全方法用（例如只查不改的 POST）。
        - 默认 False：POST/PUT/PATCH/DELETE 等写操作绝不自动重试，避免重复提交；
        - 传 True：最多重试 1 次（首次失败后再试一次），且不会超过全局 max_retries；
        - GET/HEAD/OPTIONS 仍按原来的 max_retries 规则重试，不受这个参数影响。
        """
        method = method.upper()
        if method in {"GET", "HEAD", "OPTIONS"}:
            retries = self.max_retries
        elif retry:
            # N-04：调用方显式声明这是幂等请求（例如课程列表查询），才允许重试一次。
            retries = min(1, self.max_retries)
        else:
            retries = 0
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
        if not self._owned:
            return
        # 事件循环已关闭时（进程退出 / 测试 teardown 顺序不定）httpx 会在
        # call_soon 阶段抛 RuntimeError: Event loop is closed。
        # 连接最终由操作系统回收，这里不需要让它把进程/测试打断。
        with contextlib.suppress(RuntimeError):
            await self.client.aclose()
