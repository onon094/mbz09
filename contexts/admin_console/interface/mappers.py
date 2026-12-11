"""领域对象 → DTO（字段 snake_case，时间 Z 结尾由 DTO 处理）。"""

from __future__ import annotations

from ..domain.models import (
    FollowUpEntry,
    LeadDetail,
    LeadSummary,
    PageResult,
)
from .schemas import FollowUpEntryOut, LeadDetailOut, LeadItemOut


def to_lead_item(model: LeadSummary) -> LeadItemOut:
    return LeadItemOut(
        lead_id=model.lead_id,
        name=model.name,
        phone_masked=model.phone_masked,
        course_id=model.course_id,
        category_id=model.category_id,
        source=model.source,
        status=model.status,
        vip_registered=model.vip_registered,
        sales_user_id=model.sales_user_id,
        last_follow_up_at=model.last_follow_up_at,
        created_at=model.created_at,
    )


def to_follow_up_entry(entry: FollowUpEntry) -> FollowUpEntryOut:
    return FollowUpEntryOut(
        follow_up_id=entry.follow_up_id,
        sales_user_id=entry.sales_user_id,
        content=entry.content,
        created_at=entry.created_at,
    )


def to_lead_detail(model: LeadDetail) -> LeadDetailOut:
    return LeadDetailOut(
        lead_id=model.lead_id,
        name=model.name,
        phone_masked=model.phone_masked,
        contact=model.contact,
        course_id=model.course_id,
        category_id=model.category_id,
        source=model.source,
        status=model.status,
        vip_registered=model.vip_registered,
        remark=model.remark,
        sales_user_id=model.sales_user_id,
        conversation_id=model.conversation_id,
        last_follow_up_at=model.last_follow_up_at,
        created_at=model.created_at,
        updated_at=model.updated_at,
        follow_up_history=[to_follow_up_entry(e) for e in model.follow_up_history],
    )


def page_payload(page: PageResult, mapper) -> dict:
    return {
        "items": [mapper(item) for item in page.items],
        "page": page.page,
        "page_size": page.page_size,
        "total": page.total,
    }
