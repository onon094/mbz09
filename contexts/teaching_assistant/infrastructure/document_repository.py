"""基于集中 ORM KnowledgeDocument 的课件文档元数据仓储。"""

from sqlalchemy import select

from contexts.teaching_assistant.domain.models import DocumentRecord
from shared.common.util.data import utc_now
from shared.infrastructure.db import transaction
from shared.infrastructure.db.models import KnowledgeDocument


def _to_record(row: KnowledgeDocument) -> DocumentRecord:
    return DocumentRecord(
        document_id=row.document_id,
        course_id=row.course_id,
        title=row.title,
        file_path=row.file_path,
        file_type=row.file_type,
        version=row.version,
        status=row.status,
        file_hash=row.file_hash,
        chunk_count=row.chunk_count,
        error_message=row.error_message,
        indexed_at=row.indexed_at,
    )


class SqlDocumentRepository:
    """使用 shared SessionFactory 与 KnowledgeDocument ORM 实现文档状态管理。"""

    def __init__(self, session_factory) -> None:
        self._session_factory = session_factory

    async def list_ready_by_course(self, course_id: str) -> list[DocumentRecord]:
        # 依据已发布索引版本（indexed_at 非空且 chunk_count > 0），保证重索引或失败时不中断旧版本检索
        async with self._session_factory() as session:
            rows = (
                await session.scalars(
                    select(KnowledgeDocument)
                    .where(
                        KnowledgeDocument.course_id == course_id,
                        KnowledgeDocument.indexed_at.is_not(None),
                        KnowledgeDocument.chunk_count > 0,
                    )
                    .order_by(KnowledgeDocument.created_at)
                )
            ).all()
            return [_to_record(row) for row in rows]

    async def list_ready_all(self) -> list[DocumentRecord]:
        """全部已发布课件（跨课程）——助教取消课程选择后按全库检索。"""
        async with self._session_factory() as session:
            rows = (
                await session.scalars(
                    select(KnowledgeDocument)
                    .where(
                        KnowledgeDocument.indexed_at.is_not(None),
                        KnowledgeDocument.chunk_count > 0,
                    )
                    .order_by(KnowledgeDocument.created_at)
                )
            ).all()
            return [_to_record(row) for row in rows]

    async def list_ready_course_ids(self) -> list[str]:
        """列出真正有已发布课件的课程（用于「课程没绑课件时的唯一兜底」判断）。"""
        async with self._session_factory() as session:
            rows = (
                await session.scalars(
                    select(KnowledgeDocument.course_id)
                    .where(
                        KnowledgeDocument.indexed_at.is_not(None),
                        KnowledgeDocument.chunk_count > 0,
                    )
                    .distinct()
                )
            ).all()
            return [str(row) for row in rows if row]

    async def get_by_id(self, document_id: str) -> DocumentRecord | None:
        async with self._session_factory() as session:
            row = await session.get(KnowledgeDocument, document_id)
            return _to_record(row) if row is not None else None

    async def list_all(self, *, course_id: str | None = None) -> list[DocumentRecord]:
        async with self._session_factory() as session:
            query = select(KnowledgeDocument).order_by(KnowledgeDocument.updated_at.desc())
            if course_id is not None:
                query = query.where(KnowledgeDocument.course_id == course_id)
            rows = (await session.scalars(query)).all()
            return [_to_record(row) for row in rows]

    async def upsert_pending(
        self,
        *,
        course_id: str,
        title: str,
        file_path: str,
        file_type: str,
        file_hash: str,
    ) -> DocumentRecord:
        async with self._session_factory() as session, transaction(session):
            existing = await session.scalar(
                select(KnowledgeDocument).where(
                    KnowledgeDocument.course_id == course_id,
                    KnowledgeDocument.file_path == file_path,
                )
            )
            if existing is not None:
                if existing.status != "ready":
                    existing.title = title
                    existing.file_type = file_type
                    existing.file_hash = file_hash
                    await session.flush()
                return _to_record(existing)

            created = KnowledgeDocument(
                course_id=course_id,
                title=title,
                file_path=file_path,
                file_type=file_type,
                version=1,
                status="pending",
                file_hash=file_hash,
                chunk_count=0,
            )
            session.add(created)
            await session.flush()
            return _to_record(created)

    async def mark_indexing(self, document_id: str) -> None:
        async with self._session_factory() as session, transaction(session):
            row = await session.get(KnowledgeDocument, document_id)
            if row is None:
                return
            row.status = "indexing"
            row.error_message = None
            await session.flush()

    async def mark_ready(
        self,
        document_id: str,
        *,
        version: int,
        chunk_count: int,
        file_hash: str | None = None,
        title: str | None = None,
    ) -> DocumentRecord:
        async with self._session_factory() as session, transaction(session):
            row = await session.get(KnowledgeDocument, document_id)
            if row is None:
                raise ValueError(f"KnowledgeDocument 不存在: {document_id}")
            row.status = "ready"
            row.version = version
            row.chunk_count = chunk_count
            if file_hash is not None:
                row.file_hash = file_hash
            if title is not None:
                row.title = title
            row.indexed_at = utc_now()
            row.error_message = None
            await session.flush()
            return _to_record(row)

    async def mark_failed(self, document_id: str, *, error_message: str) -> None:
        async with self._session_factory() as session, transaction(session):
            row = await session.get(KnowledgeDocument, document_id)
            if row is None:
                return
            # 按 v0.5 规范保留上次成功的 version、indexed_at 与 chunk_count
            row.status = "failed"
            row.error_message = error_message[:1000]
            await session.flush()
