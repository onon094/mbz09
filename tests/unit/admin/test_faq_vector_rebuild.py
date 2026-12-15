"""FAQ 发布后的销售助手向量重建对接测试。

覆盖：
- 发布 FAQ 时写 faq.md 后确实调用 sales_faq 重建；
- 重建失败时不会把 FAQ 标记为已发布、不写成功审计；
- HTTP 适配器的成功、部分失败和 HTTP 错误处理。
"""

from __future__ import annotations

from datetime import datetime, timezone

import httpx
import pytest

from contexts.admin_console.application.authorize import PERM_FAQ_WRITE
from contexts.admin_console.application.faq import RebuildFaq
from contexts.admin_console.domain.error import FaqVectorRebuildError
from contexts.admin_console.domain.models import FaqItem
from contexts.admin_console.infrastructure.faq_publisher import MarkdownFaqPublisher
from contexts.admin_console.infrastructure.sales_faq_http import (
    SALES_FAQ_REBUILD_PATH,
    HttpSalesFaqRebuildAdapter,
)
from shared.infrastructure.http.client import HTTPClient

NOW = datetime(2026, 12, 15, 8, 0, tzinfo=timezone.utc)


def _faq() -> FaqItem:
    return FaqItem(
        faq_id="faq-1",
        category="service",
        question="可以试听吗？",
        answer="可以，联系老师安排。",
        keywords="试听",
        status="active",
        published_rev=0,
        created_at=NOW,
        updated_at=NOW,
    )


class _FakeRepo:
    def __init__(self) -> None:
        self.published_rev: int | None = None

    async def list_publishable(self):
        return [_faq()]

    async def bump_published(self, faq_ids, rev):
        self.published_rev = rev
        self.bumped_ids = list(faq_ids)


class _FakeAudit:
    def __init__(self) -> None:
        self.entries: list[dict] = []

    async def append(self, **kwargs):
        self.entries.append(kwargs)


class _FakeVectorRebuild:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.calls = 0

    async def rebuild(self) -> dict:
        self.calls += 1
        if self.fail:
            raise FaqVectorRebuildError("销售助手 FAQ 向量重建失败（HTTP 502）")
        return {
            "collection": "sales_faq",
            "processed": 1,
            "skipped": 0,
            "failed": 0,
            "total_chunks": 1,
            "built_at": "2026-12-15T08:00:00Z",
        }


def _http_client(handler) -> HTTPClient:
    return HTTPClient(
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="http://test")
    )


async def test_rebuild_faq_publishes_markdown_then_rebuilds_vector(tmp_path) -> None:
    repo = _FakeRepo()
    audit = _FakeAudit()
    vector = _FakeVectorRebuild()
    publisher = MarkdownFaqPublisher(tmp_path / "faq.md", vector_rebuild=vector)

    result = await RebuildFaq(repo, publisher, audit).execute(
        granted=frozenset({PERM_FAQ_WRITE}), operator_id="admin-1"
    )

    assert result.published == 1
    assert vector.calls == 1
    assert (tmp_path / "faq.md").read_text(encoding="utf-8").startswith("# 销售助手 FAQ")
    assert repo.published_rev is not None
    assert repo.bumped_ids == ["faq-1"]
    assert audit.entries[0]["after"]["vector_rebuild"]["processed"] == 1


async def test_rebuild_faq_vector_failure_does_not_mark_published(tmp_path) -> None:
    repo = _FakeRepo()
    audit = _FakeAudit()
    publisher = MarkdownFaqPublisher(
        tmp_path / "faq.md", vector_rebuild=_FakeVectorRebuild(fail=True)
    )

    with pytest.raises(FaqVectorRebuildError):
        await RebuildFaq(repo, publisher, audit).execute(
            granted=frozenset({PERM_FAQ_WRITE}), operator_id="admin-1"
        )

    assert repo.published_rev is None
    assert audit.entries == []


async def test_sales_faq_adapter_calls_rebuild_with_bearer_token() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200,
            json={
                "collection": "sales_faq",
                "processed": 2,
                "skipped": 0,
                "failed": 0,
                "total_chunks": 2,
                "built_at": "2026-12-15T08:00:00Z",
            },
        )

    adapter = HttpSalesFaqRebuildAdapter(
        _http_client(handler), base_url="http://test", token="admin-token"
    )
    result = await adapter.rebuild()

    assert result["processed"] == 2
    assert seen[0].method == "POST"
    assert seen[0].url.path == SALES_FAQ_REBUILD_PATH
    assert seen[0].headers["authorization"] == "Bearer admin-token"


async def test_sales_faq_adapter_treats_partial_failure_as_error() -> None:
    adapter = HttpSalesFaqRebuildAdapter(
        _http_client(
            lambda _request: httpx.Response(
                200,
                json={
                    "collection": "sales_faq",
                    "processed": 1,
                    "skipped": 0,
                    "failed": 1,
                    "total_chunks": 1,
                    "built_at": "2026-12-15T08:00:00Z",
                },
            )
        ),
        base_url="http://test",
        token="admin-token",
    )

    with pytest.raises(FaqVectorRebuildError, match="部分失败"):
        await adapter.rebuild()


async def test_sales_faq_adapter_translates_http_error() -> None:
    adapter = HttpSalesFaqRebuildAdapter(
        _http_client(
            lambda _request: httpx.Response(
                502,
                json={"code": "UPSTREAM_ERROR", "message": "尚未配置 Embedding"},
            )
        ),
        base_url="http://test",
        token="admin-token",
    )

    with pytest.raises(FaqVectorRebuildError, match="尚未配置 Embedding"):
        await adapter.rebuild()
