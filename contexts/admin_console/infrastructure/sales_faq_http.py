"""销售助手 FAQ 向量库重建 HTTP 适配器（FR-032）。

后台发布 FAQ 时先写 faq.md，再调销售助手的 `POST /api/v1/sales/faqs/rebuild`
把最新词条向量化写入 Milvus 的 `sales_faq` 集合。

跨模块边界：
- 不 import contexts.sales_assistant 的内部 Service；
- 复用 shared HTTPClient，按 sales 的公开接口调用；
- 传递当前管理员请求的 Bearer token（sales 侧要求登录后才能重建）；
- 把 HTTP / 网络错误翻译成 admin_console 的领域异常。
"""

from __future__ import annotations

import httpx

from shared.infrastructure.http.client import HTTPClient

from ..domain.error import FaqVectorRebuildError
from ..domain.ports import FaqVectorRebuildPort

SALES_FAQ_REBUILD_PATH = "/api/v1/sales/faqs/rebuild"


class HttpSalesFaqRebuildAdapter(FaqVectorRebuildPort):
    """通过销售助手公开 HTTP 接口触发 FAQ 向量库重建。"""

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

    async def rebuild(self) -> dict:
        headers = {"Authorization": f"Bearer {self._token}"}
        try:
            response = await self._http.client.request(
                "POST",
                f"{self._base_url}{SALES_FAQ_REBUILD_PATH}",
                headers=headers,
                timeout=self._timeout,
            )
        except httpx.HTTPError as exc:
            raise FaqVectorRebuildError("销售助手 FAQ 向量重建服务不可用") from exc

        if response.status_code >= 400:
            detail = self._error_detail(response)
            suffix = f"：{detail}" if detail else ""
            raise FaqVectorRebuildError(
                f"销售助手 FAQ 向量重建失败（HTTP {response.status_code}{suffix}）"
            )

        try:
            data = response.json()
        except ValueError as exc:
            raise FaqVectorRebuildError("销售助手 FAQ 向量重建返回格式无效") from exc
        if not isinstance(data, dict):
            raise FaqVectorRebuildError("销售助手 FAQ 向量重建返回格式无效")

        failed = data.get("failed", 0)
        if isinstance(failed, bool) or not isinstance(failed, int | float):
            raise FaqVectorRebuildError("销售助手 FAQ 向量重建返回格式无效")
        if int(failed) > 0:
            raise FaqVectorRebuildError(
                "销售助手 FAQ 向量重建部分失败："
                f"成功 {data.get('processed', 0)} 条，失败 {int(failed)} 条"
            )
        return data

    @staticmethod
    def _error_detail(response: httpx.Response) -> str:
        try:
            payload = response.json()
        except ValueError:
            return ""
        if not isinstance(payload, dict):
            return ""
        return str(payload.get("message") or payload.get("code") or "")
