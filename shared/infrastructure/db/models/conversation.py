"""统一会话消息；不建立 conversation_session 或业务专属会话表。"""

from sqlalchemy import (
    JSON,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import mapped_column

from shared.common.util.data import utc_now
from shared.common.util.ids import new_uuid
from shared.infrastructure.db.base import Base
from shared.infrastructure.db.types import UTCDateTime


class ConversationMessage(Base):
    __tablename__ = "conversation_message"
    message_id = mapped_column(String(36), primary_key=True, default=new_uuid)
    conversation_id = mapped_column(String(36), nullable=False)
    user_id = mapped_column(String(36), ForeignKey("sys_user.user_id"), nullable=True)
    visitor_id = mapped_column(String(36), nullable=True)
    source = mapped_column(String(20), nullable=False)
    role = mapped_column(String(20), nullable=False)
    message = mapped_column(Text, nullable=False)
    course_id = mapped_column(String(128), nullable=True)
    answer_type = mapped_column(String(20), nullable=True)
    source_refs = mapped_column(JSON(none_as_null=True), nullable=True)
    sequence_no = mapped_column(Integer, nullable=False)
    create_time = mapped_column(UTCDateTime(), nullable=False, default=utc_now)
    __table_args__ = (
        UniqueConstraint("conversation_id", "sequence_no"),
        Index("ix_conversation_message_user_source_time", "user_id", "source", "create_time"),
        Index("ix_conversation_message_visitor_source_time", "visitor_id", "source", "create_time"),
        CheckConstraint(
            "(user_id IS NOT NULL AND visitor_id IS NULL) OR (user_id IS NULL AND visitor_id IS NOT NULL)",
            name="identity",
        ),
        CheckConstraint("source IN ('sales','teaching')", name="source"),
        CheckConstraint("role IN ('user','assistant')", name="role"),
        CheckConstraint("sequence_no >= 1", name="sequence_no"),
    )
