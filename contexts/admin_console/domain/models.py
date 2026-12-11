"""管理后台领域模型。

严格遵循：
- docs/数据表调用说明_v0.5.md §4：follow_up_history 的 JSON 结构为
  [{"follow_up_id","sales_user_id","content","created_at"}]
- docs/database-contract.md：crm_lead 由 sales 写入，后台按权限访问
- 字段命名 snake_case（组长 2026-12-11 确认）
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

#: 线索状态，与 crm_lead 的 CheckConstraint 一致
LeadStatus = ("new", "contacted", "converted", "closed")


@dataclass(frozen=True)
class FollowUpEntry:
    """一条跟进记录，字段名与 v0.5 冻结结构一致。"""

    follow_up_id: str
    sales_user_id: str
    content: str
    created_at: datetime

    def to_dict(self) -> dict:
        return {
            "follow_up_id": self.follow_up_id,
            "sales_user_id": self.sales_user_id,
            "content": self.content,
            "created_at": self.created_at.isoformat().replace("+00:00", "Z"),
        }


@dataclass(frozen=True)
class LeadRecord:
    """线索原始记录（跟进历史尚未解析），跨端口传递的纯数据。"""

    lead_id: str
    name: str | None
    phone: str | None
    contact: str | None
    course_id: str | None
    category_id: str | None
    source: str
    status: str
    vip_registered: bool | None
    remark: str | None
    sales_user_id: str | None
    conversation_id: str | None
    last_follow_up_at: datetime | None
    created_at: datetime
    updated_at: datetime
    follow_up_history: list[dict]


@dataclass(frozen=True)
class LeadSummary:
    """线索列表项（电话已脱敏）。"""

    lead_id: str
    name: str | None
    phone_masked: str | None
    course_id: str | None
    category_id: str | None
    source: str
    status: str
    vip_registered: bool | None
    sales_user_id: str | None
    last_follow_up_at: datetime | None
    created_at: datetime


@dataclass(frozen=True)
class LeadDetail:
    """线索详情，含完整跟进历史（倒序）。"""

    lead_id: str
    name: str | None
    phone_masked: str | None
    contact: str | None
    course_id: str | None
    category_id: str | None
    source: str
    status: str
    vip_registered: bool | None
    remark: str | None
    sales_user_id: str | None
    conversation_id: str | None
    last_follow_up_at: datetime | None
    created_at: datetime
    updated_at: datetime
    follow_up_history: tuple[FollowUpEntry, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class FollowUpResult:
    """一次跟进的结果。"""

    lead_id: str
    status: str
    sales_user_id: str
    last_follow_up_at: datetime
    entry: FollowUpEntry


@dataclass(frozen=True)
class PageResult:
    """分页结果，对应 api-contract §2 的 {items,page,page_size,total}。"""

    items: tuple[object, ...]
    page: int
    page_size: int
    total: int
