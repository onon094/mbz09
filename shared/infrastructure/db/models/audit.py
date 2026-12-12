"""统一操作审计结构，不记录完整业务正文或密码。"""

from sqlalchemy import JSON, ForeignKey, Index, String
from sqlalchemy.orm import mapped_column

from shared.common.util.data import utc_now
from shared.common.util.ids import new_uuid
from shared.infrastructure.db.base import Base
from shared.infrastructure.db.types import UTCDateTime


class OperationLog(Base):
    __tablename__ = "operation_log"
    audit_id = mapped_column(String(36), primary_key=True, default=new_uuid)
    operator_id = mapped_column(String(36), ForeignKey("sys_user.user_id"), nullable=False)
    action = mapped_column(String(50), nullable=False)
    target_type = mapped_column(String(50), nullable=False)
    target_id = mapped_column(String(128), nullable=False)
    before = mapped_column(JSON(none_as_null=True), nullable=True)
    after = mapped_column(JSON(none_as_null=True), nullable=True)
    created_at = mapped_column(UTCDateTime(), nullable=False, default=utc_now)
    __table_args__ = (
        Index("ix_operation_log_operator_time", "operator_id", "created_at"),
        Index("ix_operation_log_target", "target_type", "target_id"),
    )
