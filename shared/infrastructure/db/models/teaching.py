"""v0.5 文档元数据；不在 SQL 中存储切片或向量。"""

from sqlalchemy import CheckConstraint, Index, Integer, String, Text
from sqlalchemy.orm import mapped_column

from shared.common.util.data import utc_now
from shared.common.util.ids import new_uuid
from shared.infrastructure.db.base import Base
from shared.infrastructure.db.types import UTCDateTime


class KnowledgeDocument(Base):
    __tablename__ = "knowledge_document"
    document_id = mapped_column(String(36), primary_key=True, default=new_uuid)
    course_id = mapped_column(String(128), nullable=False)
    title = mapped_column(String(200), nullable=False)
    file_path = mapped_column(String(500), nullable=False)
    file_type = mapped_column(String(20), nullable=False)
    version = mapped_column(Integer, nullable=False, default=1)
    status = mapped_column(String(20), nullable=False, default="pending")
    error_message = mapped_column(Text, nullable=True)
    indexed_at = mapped_column(UTCDateTime(), nullable=True)
    file_hash = mapped_column(String(64), nullable=True)
    chunk_count = mapped_column(Integer, nullable=False, default=0)
    created_at = mapped_column(UTCDateTime(), nullable=False, default=utc_now)
    updated_at = mapped_column(UTCDateTime(), nullable=False, default=utc_now, onupdate=utc_now)
    __table_args__ = (
        Index("ix_knowledge_document_course_status", "course_id", "status"),
        Index("ix_knowledge_document_course_hash", "course_id", "file_hash"),
        CheckConstraint("chunk_count >= 0", name="chunk_count"),
        CheckConstraint("status IN ('pending','indexing','ready','failed')", name="status"),
    )
