"""线索用例：列表、详情、意向跟进。

事务边界在用例（docs/port-contract.md §2：Repository 只 flush，由用例提交）。
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import datetime, timezone

from ..domain.error import NotFoundError
from ..domain.models import (
    FollowUpResult,
    LeadDetail,
    LeadRecord,
    PageResult,
)
from ..domain.ports import LeadReadRepository, LeadWritePort, UnitOfWork
from ..domain.rules import (
    build_follow_up,
    mask_phone,
    normalize_status,
    parse_history,
)
from .authorize import PERM_LEAD_FOLLOW, PERM_LEAD_READ, ensure_permission
from .config import DEFAULT_CONFIG, AdminConfig


def _to_detail(record: LeadRecord) -> LeadDetail:
    return LeadDetail(
        lead_id=record.lead_id,
        name=record.name,
        phone_masked=mask_phone(record.phone),
        contact=record.contact,
        course_id=record.course_id,
        category_id=record.category_id,
        source=record.source,
        status=record.status,
        vip_registered=record.vip_registered,
        remark=record.remark,
        sales_user_id=record.sales_user_id,
        conversation_id=record.conversation_id,
        last_follow_up_at=record.last_follow_up_at,
        created_at=record.created_at,
        updated_at=record.updated_at,
        follow_up_history=parse_history(record.follow_up_history),
    )


class ListLeads:
    """FR-028 线索列表（电话脱敏）。"""

    def __init__(
        self,
        repository: LeadReadRepository,
        config: AdminConfig = DEFAULT_CONFIG,
    ) -> None:
        self._repository = repository
        self._config = config

    async def execute(
        self,
        *,
        granted: frozenset[str],
        status: str | None = None,
        keyword: str | None = None,
        source: str | None = None,
        category_id: str | None = None,
        vip_registered: bool | None = None,
        page: int = 1,
        page_size: int | None = None,
    ) -> PageResult:
        ensure_permission(granted, PERM_LEAD_READ)
        size = _clamp(page_size, self._config)
        items, total = await self._repository.list_leads(
            status=normalize_status(status),
            keyword=keyword,
            page=page,
            page_size=size,
            source=(source or "").strip() or None,
            category_id=(category_id or "").strip() or None,
            vip_registered=vip_registered,
        )
        return PageResult(items=tuple(items), page=page, page_size=size, total=total)


class GetLead:
    """FR-028 线索详情（含跟进历史，倒序）。"""

    def __init__(self, repository: LeadReadRepository) -> None:
        self._repository = repository

    async def execute(self, *, granted: frozenset[str], lead_id: str) -> LeadDetail:
        ensure_permission(granted, PERM_LEAD_READ)
        record = await self._repository.get_lead(lead_id)
        if record is None:
            raise NotFoundError("线索不存在")
        return _to_detail(record)


class AddFollowUp:
    """意向跟进：追加一条跟进并同步状态。

    写入通过 LeadWritePort（应由 sales 领域提供），不直接写 crm_lead。
    """

    def __init__(
        self,
        repository: LeadReadRepository,
        writer: LeadWritePort,
        uow: UnitOfWork,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._repository = repository
        self._writer = writer
        self._uow = uow
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    async def execute(
        self,
        *,
        granted: frozenset[str],
        lead_id: str,
        content: str,
        operator_id: str,
        status: str | None = None,
    ) -> FollowUpResult:
        ensure_permission(granted, PERM_LEAD_FOLLOW)

        record = await self._repository.get_lead(lead_id)
        if record is None:
            raise NotFoundError("线索不存在")

        target_status = normalize_status(status) or record.status
        at = self._clock()
        entry = build_follow_up(
            follow_up_id=str(uuid.uuid4()),
            sales_user_id=operator_id,
            content=content,
            created_at=at,
        )
        try:
            await self._writer.append_follow_up(
                lead_id,
                entry=entry,
                status=target_status,
                operator_id=operator_id,
                at=at,
            )
            await self._uow.commit()
        except Exception:
            await self._uow.rollback()
            raise

        return FollowUpResult(
            lead_id=lead_id,
            status=target_status,
            sales_user_id=operator_id,
            last_follow_up_at=at,
            entry=entry,
        )


def _clamp(page_size: int | None, config: AdminConfig) -> int:
    if page_size is None:
        return config.default_page_size
    return max(1, min(page_size, config.max_page_size))
