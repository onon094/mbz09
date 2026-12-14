"""crm_lead 合并线索与跟进；sales_faq 承载销售助手 FAQ 词条。

sales_faq 由「后台管理」维护（FR-032），由「销售助手」检索使用。
faq_id 由 sales 侧按 sha256(分类|问题)[:12] 契约生成，后台直接透传，
不做二次编码，保证同一问题在多端（后台 / FAQ 文件 / 向量库）ID 一致。
"""

from sqlalchemy import JSON, Boolean, CheckConstraint, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import mapped_column

from shared.common.util.data import utc_now
from shared.common.util.ids import new_uuid
from shared.infrastructure.db.base import Base
from shared.infrastructure.db.types import UTCDateTime


class CrmLead(Base):
    __tablename__ = "crm_lead"
    lead_id = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id = mapped_column(String(36), ForeignKey("sys_user.user_id"), nullable=True)
    conversation_id = mapped_column(String(36), nullable=True)
    name = mapped_column(String(100), nullable=True)
    phone = mapped_column(String(32), nullable=True)
    contact = mapped_column(String(200), nullable=True)
    course_id = mapped_column(String(128), nullable=True)
    category_id = mapped_column(String(128), nullable=True)
    source = mapped_column(String(50), nullable=False, default="sales")
    vip_registered = mapped_column(Boolean, nullable=True)
    remark = mapped_column(Text, nullable=True)
    sales_user_id = mapped_column(String(36), ForeignKey("sys_user.user_id"), nullable=True)
    last_follow_up_at = mapped_column(UTCDateTime(), nullable=True)
    follow_up_history = mapped_column(JSON(none_as_null=True), nullable=False, default=list)
    status = mapped_column(String(20), nullable=False, default="new")
    created_at = mapped_column(UTCDateTime(), nullable=False, default=utc_now)
    updated_at = mapped_column(UTCDateTime(), nullable=False, default=utc_now, onupdate=utc_now)
    __table_args__ = (
        Index("ix_crm_lead_status_created", "status", "created_at"),
        Index("ix_crm_lead_sales_follow_up", "sales_user_id", "last_follow_up_at"),
        CheckConstraint("status IN ('new','contacted','converted','closed')", name="status"),
    )


class SalesFaq(Base):
    """销售助手 FAQ 词条（后台可增删改，销售助手检索使用）。"""

    __tablename__ = "sales_faq"
    faq_id = mapped_column(String(32), primary_key=True)
    category = mapped_column(String(50), nullable=False, default="enrollment")
    question = mapped_column(String(500), nullable=False)
    answer = mapped_column(Text, nullable=False)
    keywords = mapped_column(String(500), nullable=False, default="")
    status = mapped_column(String(20), nullable=False, default="active")
    published_rev = mapped_column(Integer, nullable=False, default=0)
    created_at = mapped_column(UTCDateTime(), nullable=False, default=utc_now)
    updated_at = mapped_column(UTCDateTime(), nullable=False, default=utc_now, onupdate=utc_now)
    __table_args__ = (
        Index("ix_sales_faq_category_status", "category", "status"),
        CheckConstraint("status IN ('active','disabled')", name="status"),
    )
