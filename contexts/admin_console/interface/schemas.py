"""管理后台 DTO。

遵循 docs/api-contract.md：
- 字段 snake_case（组长 2026-12-11 确认）
- 时间 ISO 8601 UTC，以 Z 结尾
- 成功直接返回业务对象；列表为 {items, page, page_size, total}
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Generic, TypeVar

from pydantic import BaseModel, Field, field_serializer

T = TypeVar("T")


def iso_z(value: datetime | None) -> str | None:
    """统一输出形如 2026-12-11T08:00:00Z 的时间。"""
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class PageOut(BaseModel, Generic[T]):
    items: list[T]
    page: int
    page_size: int
    total: int


class LeadItemOut(BaseModel):
    lead_id: str
    name: str | None = None
    phone_masked: str | None = None
    course_id: str | None = None
    category_id: str | None = None
    source: str
    status: str
    vip_registered: bool | None = None
    sales_user_id: str | None = None
    last_follow_up_at: datetime | None = None
    created_at: datetime

    @field_serializer("last_follow_up_at", "created_at")
    def _ser_time(self, value: datetime | None) -> str | None:
        return iso_z(value)


class FollowUpEntryOut(BaseModel):
    follow_up_id: str
    sales_user_id: str
    content: str
    created_at: datetime

    @field_serializer("created_at")
    def _ser_time(self, value: datetime) -> str:
        return iso_z(value) or ""


class LeadDetailOut(BaseModel):
    lead_id: str
    name: str | None = None
    phone_masked: str | None = None
    contact: str | None = None
    course_id: str | None = None
    category_id: str | None = None
    source: str
    status: str
    vip_registered: bool | None = None
    remark: str | None = None
    sales_user_id: str | None = None
    conversation_id: str | None = None
    last_follow_up_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    follow_up_history: list[FollowUpEntryOut] = Field(default_factory=list)

    @field_serializer("last_follow_up_at", "created_at", "updated_at")
    def _ser_time(self, value: datetime | None) -> str | None:
        return iso_z(value)


class FollowUpRequest(BaseModel):
    content: str = Field(min_length=1, max_length=500, description="跟进内容")
    status: str | None = Field(default=None, description="new/contacted/converted/closed，不传则不变")


class FollowUpResultOut(BaseModel):
    lead_id: str
    status: str
    sales_user_id: str
    last_follow_up_at: datetime
    entry: FollowUpEntryOut

    @field_serializer("last_follow_up_at")
    def _ser_time(self, value: datetime) -> str:
        return iso_z(value) or ""
