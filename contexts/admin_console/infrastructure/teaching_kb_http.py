"""助教知识库 HTTP 适配器（FR-030/031）。

依据《组员4后台及学情对接文档》：
- 方式 A：管理端用 HTTPClient 带管理员 JWT 调 /api/v1/teaching/kb/*
- 不得 import contexts.teaching_assistant（import-linter independence）

本适配器只做三件事：转发请求、带上 Bearer token、把 HTTP 状态码翻译成领域异常。
"""

from __future__ import annotations

from typing import Any

import httpx

from shared.infrastructure.http.client import HTTPClient

from ..domain.error import (
    DocumentBusyError,
    NotFoundError,
    PermissionDeniedError,
    TeachingKbUnavailableError,
)
from ..domain.ports import TeachingKbPort

KB_STATUS_PATH = "/api/v1/teaching/kb/status"
KB_REBUILD_PATH = "/api/v1/teaching/kb/rebuild"


class HttpTeachingKbAdapter(TeachingKbPort):
    """用 shared 的 HTTPClient 调助教接口。"""

    def __init__(
        self,
        http: HTTPClient,
        *,
        base_url: str,
        token: str,
        timeout_s: float = 120.0,
    ) -> None:
        self._http = http
        self._base_url = base_url.rstrip("/")
        self._token = token
        self._timeout = timeout_s

    # ---------------------------------------------------------------- 内部
    async def _request(self, method: str, path: str, **kwargs: Any) -> dict:
        headers = {"Authorization": f"Bearer {self._token}"}
        try:
            # 直接用底层 httpx 客户端，才能按状态码分流（HTTPClient 会把 4xx 统一转 502）
            response = await self._http.client.request(
                method, f"{self._base_url}{path}", headers=headers, timeout=self._timeout, **kwargs
            )
        except httpx.HTTPError as exc:  # 网络/超时
            raise TeachingKbUnavailableError("助教知识库服务不可用") from exc

        if response.status_code == 409:
            raise DocumentBusyError("知识库正在构建中，请稍后再试")
        if response.status_code == 403:
            raise PermissionDeniedError("无权调用助教知识库接口")
        if response.status_code == 404:
            raise NotFoundError("课件文件或文档不存在")
        if response.status_code == 401:
            raise PermissionDeniedError("管理员身份无效或已过期")
        if response.status_code >= 400:
            raise TeachingKbUnavailableError(
                f"助教知识库返回 {response.status_code}"
            )
        try:
            return response.json()
        except ValueError as exc:
            raise TeachingKbUnavailableError("助教知识库返回格式无效") from exc

    # ---------------------------------------------------------------- 端口
    async def status(self, course_id: str | None = None) -> dict:
        params = {"course_id": course_id} if course_id else None
        return await self._request("GET", KB_STATUS_PATH, params=params)

    async def rebuild(
        self,
        *,
        course_id: str | None = None,
        targets: list[dict] | None = None,
        force: bool = False,
    ) -> dict:
        body: dict[str, Any] = {"force": force}
        if course_id:
            body["course_id"] = course_id
        if targets:
            body["targets"] = targets
        return await self._request("POST", KB_REBUILD_PATH, json=body)
