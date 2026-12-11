"""管理后台领域规则。

只实现文档明确要求的部分，不擅自增加业务规则：
- 手机号脱敏（需求 §12.3、调用说明 §7「后台按权限访问」）
- 跟进记录校验（调用说明 §4）
- 状态取值校验（crm_lead 的 CheckConstraint）
"""

from __future__ import annotations

from datetime import datetime

from .error import InvalidFollowUpError, InvalidLeadStatusError
from .models import FollowUpEntry, LeadStatus

MAX_CONTENT_LEN = 500


def normalize_status(status: str | None) -> str | None:
    """校验状态取值；None 表示不修改状态。"""
    if status is None:
        return None
    if status not in LeadStatus:
        raise InvalidLeadStatusError(f"线索状态只能是 {'/'.join(LeadStatus)}")
    return status


def mask_phone(phone: str | None) -> str | None:
    """手机号脱敏：保留前 3 位与后 4 位，绝不返回原文。"""
    if not phone:
        return None
    value = phone.strip()
    if len(value) <= 7:
        return "*" * len(value)
    return f"{value[:3]}{'*' * (len(value) - 7)}{value[-4:]}"


def build_follow_up(
    *,
    follow_up_id: str,
    sales_user_id: str,
    content: str,
    created_at: datetime,
) -> FollowUpEntry:
    """构造一条跟进记录（v0.5 冻结结构）。"""
    cleaned = (content or "").strip()
    if not cleaned:
        raise InvalidFollowUpError("跟进内容不能为空")
    if len(cleaned) > MAX_CONTENT_LEN:
        raise InvalidFollowUpError(f"跟进内容不能超过 {MAX_CONTENT_LEN} 字")
    if not sales_user_id:
        raise InvalidFollowUpError("缺少操作人")
    return FollowUpEntry(
        follow_up_id=follow_up_id,
        sales_user_id=sales_user_id,
        content=cleaned,
        created_at=created_at,
    )


def append_history(existing: list[dict] | None, entry: FollowUpEntry) -> list[dict]:
    """追加历史；返回新列表，不原地修改（并发下不覆盖旧记录）。"""
    history = list(existing or [])
    history.append(entry.to_dict())
    return history


def parse_history(history: list[dict] | None) -> tuple[FollowUpEntry, ...]:
    """把 JSON 历史转成领域对象，按时间倒序；脏数据跳过。"""
    entries: list[FollowUpEntry] = []
    for raw in history or []:
        if not isinstance(raw, dict):
            continue
        try:
            entries.append(
                FollowUpEntry(
                    follow_up_id=str(raw["follow_up_id"]),
                    sales_user_id=str(raw.get("sales_user_id") or ""),
                    content=str(raw.get("content") or ""),
                    created_at=datetime.fromisoformat(
                        str(raw["created_at"]).replace("Z", "+00:00")
                    ),
                )
            )
        except (KeyError, TypeError, ValueError):
            continue
    entries.sort(key=lambda e: e.created_at, reverse=True)
    return tuple(entries)
