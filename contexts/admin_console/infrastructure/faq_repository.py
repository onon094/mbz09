"""销售助手 FAQ 词条仓储（sales_faq）。

写入方：后台 FAQ 管理（FR-032）。读取方：后台列表 + 发布器（导出 Markdown 给
销售助手的关键词检索使用）。

契约要点：
- faq_id = sha256(分类|问题)[:12]，由用例层生成，仓储只存不改；
- `PUT` 只允许改答案/关键词，因此 update 不接收 question/category 变更；
- 删除是物理删除（FAQ 不是审计对象，历史由 operation_log 记录）。
"""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from shared.infrastructure.db.models import SalesFaq

from ..domain.models import FaqItem


def _to_item(row: SalesFaq) -> FaqItem:
    return FaqItem(
        faq_id=row.faq_id,
        category=row.category,
        question=row.question,
        answer=row.answer,
        keywords=row.keywords or "",
        status=row.status,
        published_rev=row.published_rev,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


class SqlFaqRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_faqs(
        self,
        *,
        category: str | None,
        keyword: str | None,
        status: str | None,
        page: int,
        page_size: int,
    ) -> tuple[Sequence[FaqItem], int]:
        conditions = []
        if category:
            conditions.append(SalesFaq.category == category)
        if status:
            conditions.append(SalesFaq.status == status)
        if keyword:
            like = f"%{keyword}%"
            conditions.append(
                or_(
                    SalesFaq.question.ilike(like),
                    SalesFaq.answer.ilike(like),
                    SalesFaq.keywords.ilike(like),
                )
            )

        total = (
            await self._session.execute(
                select(func.count(SalesFaq.faq_id)).where(*conditions)
            )
        ).scalar_one()
        rows = (
            await self._session.execute(
                select(SalesFaq)
                .where(*conditions)
                .order_by(SalesFaq.category, SalesFaq.created_at)
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        ).scalars().all()
        return [_to_item(row) for row in rows], int(total or 0)

    async def get_faq(self, faq_id: str) -> FaqItem | None:
        row = await self._session.get(SalesFaq, faq_id)
        return _to_item(row) if row is not None else None

    async def list_categories(self) -> Sequence[str]:
        rows = (
            await self._session.execute(
                select(SalesFaq.category).distinct().order_by(SalesFaq.category)
            )
        ).scalars().all()
        return list(rows)

    async def create_faq(
        self,
        *,
        faq_id: str,
        category: str,
        question: str,
        answer: str,
        keywords: str,
    ) -> FaqItem:
        row = SalesFaq(
            faq_id=faq_id,
            category=category,
            question=question,
            answer=answer,
            keywords=keywords,
            status="active",
        )
        self._session.add(row)
        await self._session.flush()
        return _to_item(row)

    async def update_faq(
        self, faq_id: str, *, answer: str, keywords: str, category: str | None = None
    ) -> FaqItem | None:
        values = {"answer": answer, "keywords": keywords}
        if category:
            values["category"] = category
        await self._session.execute(
            update(SalesFaq).where(SalesFaq.faq_id == faq_id).values(**values)
        )
        await self._session.flush()
        return await self.get_faq(faq_id)

    async def delete_faq(self, faq_id: str) -> bool:
        result = await self._session.execute(delete(SalesFaq).where(SalesFaq.faq_id == faq_id))
        await self._session.flush()
        return bool(result.rowcount)

    async def list_publishable(self) -> Sequence[FaqItem]:
        rows = (
            await self._session.execute(
                select(SalesFaq)
                .where(SalesFaq.status == "active")
                .order_by(SalesFaq.category, SalesFaq.created_at)
            )
        ).scalars().all()
        return [_to_item(row) for row in rows]

    async def bump_published(self, faq_ids: Sequence[str], rev: int) -> None:
        if not faq_ids:
            return
        await self._session.execute(
            update(SalesFaq)
            .where(SalesFaq.faq_id.in_(list(faq_ids)))
            .values(published_rev=rev)
        )
        await self._session.flush()
