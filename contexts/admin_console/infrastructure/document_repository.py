"""knowledge_document 只读仓储（FR-030 读部分）。

知识库的写入（上传/替换/删除/切块向量化）属 teaching 领域，
且 docs/shared-agent-integration-v2.md §4 明确 EMBEDDING_* 配置尚未实现，
因此后台只做只读查询。
"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from shared.infrastructure.db.models import KnowledgeDocument

from ..domain.models import DocumentSummary


class SqlDocumentReadRepository:
    """课件文档只读查询。"""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_documents(
        self,
        *,
        course_id: str | None,
        status: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[DocumentSummary], int]:
        conditions = []
        if course_id:
            conditions.append(KnowledgeDocument.course_id == course_id)
        if status:
            conditions.append(KnowledgeDocument.status == status)

        total = (
            await self._session.execute(
                select(func.count(KnowledgeDocument.document_id)).where(*conditions)
            )
        ).scalar_one()

        stmt = (
            select(KnowledgeDocument)
            .where(*conditions)
            .order_by(KnowledgeDocument.updated_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = (await self._session.execute(stmt)).scalars().all()
        items = [self._to_summary(row) for row in rows]
        return items, int(total or 0)

    async def get_document(self, document_id: str) -> DocumentSummary | None:
        row = (
            await self._session.execute(
                select(KnowledgeDocument).where(
                    KnowledgeDocument.document_id == document_id
                )
            )
        ).scalar_one_or_none()
        return self._to_summary(row) if row is not None else None

    @staticmethod
    def _to_summary(row: KnowledgeDocument) -> DocumentSummary:
        return DocumentSummary(
            document_id=row.document_id,
            course_id=row.course_id,
            title=row.title,
            file_type=row.file_type,
            version=row.version,
            status=row.status,
            chunk_count=row.chunk_count,
            indexed_at=row.indexed_at,
            error_message=row.error_message,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )
