"""FAQ 管理（FR-032）：列表 / 详情 / 分类 / 增删改 / 发布。

契约（sales v1 + 后台对齐）：
    GET    /admin/faqs                  列表（分页 + 分类筛选）
    GET    /admin/faqs/categories       分类枚举
    POST   /admin/faqs                  新增（faq_id = sha256(分类|问题)[:12]）
    PUT    /admin/faqs/{faq_id}         修改（只改答案/关键词/分类）
    DELETE /admin/faqs/{faq_id}         删除
    POST   /admin/faqs/rebuild          发布（DB → 销售助手检索文件）
    GET    /admin/faqs/kb-status        发布状态

设计说明：
- faq_id 由后端生成而**不是**前端传入，避免同一问题产生多个 ID；
- 修改不允许改 question：问题变了就是新词条（faq_id 会变），否则历史引用失真；
- 发布 = 写 faq.md + 调销售助手重建 sales_faq 向量库；销售助手检索查 Milvus，
  只有向量重建成功后才 bump published_rev，失败则整个发布返回 502 并回滚数据库。
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone

from ..domain.error import InvalidFilterError, NotFoundError
from ..domain.models import FaqItem, FaqRebuildResult, PageResult
from ..domain.ports import (
    AuditLogPort,
    FaqPublisherPort,
    FaqRepositoryPort,
)
from .authorize import PERM_FAQ_READ, PERM_FAQ_WRITE, ensure_permission
from .config import DEFAULT_CONFIG, AdminConfig

ALLOWED_STATUS = ("active", "disabled")
DEFAULT_CATEGORY = "enrollment"

CATEGORY_NAMES: dict[str, str] = {
    "enrollment": "报名与学费",
    "study": "学习与课程",
    "career": "就业与薪资",
    "industry": "行业与前景",
    "service": "服务与保障",
}


def make_faq_id(category: str, question: str) -> str:
    """与 sales 契约一致：sha256(分类|问题)[:12]。"""
    raw = f"{category.strip()}|{question.strip()}".encode()
    return hashlib.sha256(raw).hexdigest()[:12]


class ListFaqs:
    def __init__(self, repo: FaqRepositoryPort, config: AdminConfig = DEFAULT_CONFIG) -> None:
        self._repo = repo
        self._config = config

    async def execute(
        self,
        *,
        granted: frozenset[str],
        category: str | None = None,
        keyword: str | None = None,
        status: str | None = None,
        page: int = 1,
        page_size: int | None = None,
    ) -> PageResult:
        ensure_permission(granted, PERM_FAQ_READ)
        if status is not None and status not in ALLOWED_STATUS:
            raise InvalidFilterError("status 只能是 active 或 disabled")
        size = page_size or self._config.default_page_size
        size = max(1, min(size, self._config.max_page_size))
        items, total = await self._repo.list_faqs(
            category=category, keyword=keyword, status=status, page=page, page_size=size
        )
        return PageResult(items=tuple(items), page=page, page_size=size, total=total)


class GetFaq:
    def __init__(self, repo: FaqRepositoryPort) -> None:
        self._repo = repo

    async def execute(self, *, granted: frozenset[str], faq_id: str) -> FaqItem:
        ensure_permission(granted, PERM_FAQ_READ)
        item = await self._repo.get_faq(faq_id)
        if item is None:
            raise NotFoundError("FAQ 不存在")
        return item


class ListFaqCategories:
    def __init__(self, repo: FaqRepositoryPort) -> None:
        self._repo = repo

    async def execute(self, *, granted: frozenset[str]) -> list[dict]:
        ensure_permission(granted, PERM_FAQ_READ)
        codes = await self._repo.list_categories()
        merged = list(dict.fromkeys([*CATEGORY_NAMES.keys(), *codes]))
        return [
            {"code": code, "name": CATEGORY_NAMES.get(code, code)} for code in merged
        ]


class CreateFaq:
    def __init__(self, repo: FaqRepositoryPort, audit: AuditLogPort) -> None:
        self._repo = repo
        self._audit = audit

    async def execute(
        self,
        *,
        granted: frozenset[str],
        operator_id: str,
        category: str,
        question: str,
        answer: str,
        keywords: str = "",
    ) -> FaqItem:
        ensure_permission(granted, PERM_FAQ_WRITE)
        faq_id = make_faq_id(category, question)
        # 同 ID 视为「同一分类同一问题」，直接冲突，避免静默覆盖人工维护的答案
        existing = await self._repo.get_faq(faq_id)
        if existing is not None:
            raise InvalidFilterError("该分类下已存在完全相同的问题")
        item = await self._repo.create_faq(
            faq_id=faq_id,
            category=category,
            question=question.strip(),
            answer=answer.strip(),
            keywords=keywords.strip(),
        )
        await self._audit.append(
            operator_id=operator_id,
            action="faq.create",
            target_type="sales_faq",
            target_id=faq_id,
            before=None,
            after={"category": category, "question": question[:80]},
        )
        return item


class UpdateFaq:
    def __init__(self, repo: FaqRepositoryPort, audit: AuditLogPort) -> None:
        self._repo = repo
        self._audit = audit

    async def execute(
        self,
        *,
        granted: frozenset[str],
        operator_id: str,
        faq_id: str,
        answer: str,
        keywords: str,
        category: str | None = None,
    ) -> FaqItem:
        ensure_permission(granted, PERM_FAQ_WRITE)
        before = await self._repo.get_faq(faq_id)
        if before is None:
            raise NotFoundError("FAQ 不存在")
        updated = await self._repo.update_faq(
            faq_id, answer=answer.strip(), keywords=keywords.strip(), category=category
        )
        assert updated is not None
        await self._audit.append(
            operator_id=operator_id,
            action="faq.update",
            target_type="sales_faq",
            target_id=faq_id,
            before={"answer_chars": len(before.answer), "keywords": before.keywords},
            after={"answer_chars": len(updated.answer), "keywords": updated.keywords},
        )
        return updated


class DeleteFaq:
    def __init__(self, repo: FaqRepositoryPort, audit: AuditLogPort) -> None:
        self._repo = repo
        self._audit = audit

    async def execute(
        self, *, granted: frozenset[str], operator_id: str, faq_id: str
    ) -> None:
        ensure_permission(granted, PERM_FAQ_WRITE)
        before = await self._repo.get_faq(faq_id)
        if before is None:
            raise NotFoundError("FAQ 不存在")
        await self._repo.delete_faq(faq_id)
        await self._audit.append(
            operator_id=operator_id,
            action="faq.delete",
            target_type="sales_faq",
            target_id=faq_id,
            before={"question": before.question[:80]},
            after=None,
        )


class RebuildFaq:
    """把 active 词条发布为销售助手可检索的 Markdown。"""

    def __init__(
        self,
        repo: FaqRepositoryPort,
        publisher: FaqPublisherPort,
        audit: AuditLogPort,
    ) -> None:
        self._repo = repo
        self._publisher = publisher
        self._audit = audit

    async def execute(
        self, *, granted: frozenset[str], operator_id: str
    ) -> FaqRebuildResult:
        ensure_permission(granted, PERM_FAQ_WRITE)
        entries = list(await self._repo.list_publishable())
        revision = int(datetime.now(timezone.utc).timestamp())
        target, chars = self._publisher.publish(entries, revision=revision)
        # faq.md 已原子写入；现在触发销售助手把最新文件重建进 Milvus sales_faq。
        # 失败会抛 FaqVectorRebuildError（由路由翻译为 502），此时不 bump、不写成功审计，
        # 待后台重试发布；避免“文件已发布但向量库还是旧数据”被记录成成功。
        rebuild = await self._publisher.rebuild_vector()
        await self._repo.bump_published([e.faq_id for e in entries], revision)
        await self._audit.append(
            operator_id=operator_id,
            action="faq.rebuild",
            target_type="sales_faq",
            target_id="all",
            before=None,
            after={
                "published": len(entries),
                "revision": revision,
                "vector_rebuild": rebuild or {},
            },
        )
        return FaqRebuildResult(
            published=len(entries),
            disabled=0,
            total_chars=chars,
            target_path=target,
        )


class GetFaqKbStatus:
    def __init__(self, repo: FaqRepositoryPort, publisher: FaqPublisherPort) -> None:
        self._repo = repo
        self._publisher = publisher

    async def execute(self, *, granted: frozenset[str]) -> dict:
        ensure_permission(granted, PERM_FAQ_READ)
        entries = list(await self._repo.list_publishable())
        state = getattr(self._publisher, "read_state", lambda: {})()
        published_rev = max((e.published_rev for e in entries), default=0)
        pending = sum(1 for e in entries if e.published_rev != published_rev) if entries else 0
        return {
            "is_rebuilding": False,
            "total_faqs": len(entries),
            "pending_faqs": pending,
            "published_rev": published_rev,
            "published_at": state.get("published_at"),
            "target_path": getattr(self._publisher, "target_path", ""),
            "total_chars": int(state.get("chars") or 0),
        }
