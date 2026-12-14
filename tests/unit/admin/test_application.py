"""用例层：权限校验、分页夹取、意向跟进的事务与失败回滚。"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

import pytest

from contexts.admin_console.application.authorize import PERM_LEAD_FOLLOW, PERM_LEAD_READ
from contexts.admin_console.application.leads import AddFollowUp, GetLead, ListLeads
from contexts.admin_console.domain.error import (
    InvalidLeadStatusError,
    NotFoundError,
    PermissionDeniedError,
)
from contexts.admin_console.domain.models import LeadRecord, LeadSummary

NOW = datetime(2026, 12, 11, 8, 0, tzinfo=timezone.utc)


def _record(**overrides) -> LeadRecord:
    base = dict(
        lead_id="lead_1",
        name="张三",
        phone="13812345678",
        contact="微信 zs",
        course_id="c1",
        category_id="cat1",
        source="sales",
        status="new",
        vip_registered=False,
        remark="想学机器学习",
        sales_user_id="sales_1",
        conversation_id="conv_1",
        last_follow_up_at=None,
        created_at=NOW,
        updated_at=NOW,
        follow_up_history=[],
    )
    base.update(overrides)
    return LeadRecord(**base)


class FakeReader:
    def __init__(self, record: LeadRecord | None) -> None:
        self._record = record

    async def list_leads(
        self, *, status, keyword, page, page_size, source=None, category_id=None, vip_registered=None
    ):
        # 后台列表已支持来源 / 分类 / VIP 三个附加筛选（新后台筛选栏），
        # 假实现要跟着端口签名走，否则用例只会测到参数不匹配。
        del source, category_id, vip_registered
        if self._record is None:
            return [], 0
        return [
            LeadSummary(
                lead_id=self._record.lead_id,
                name=self._record.name,
                phone_masked="138****5678",
                course_id=self._record.course_id,
                category_id=self._record.category_id,
                source=self._record.source,
                status=self._record.status,
                vip_registered=self._record.vip_registered,
                sales_user_id=self._record.sales_user_id,
                last_follow_up_at=self._record.last_follow_up_at,
                created_at=self._record.created_at,
            )
        ], 1

    async def get_lead(self, lead_id):
        return self._record


class FakeWriter:
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.calls: list = []

    async def append_follow_up(self, lead_id, *, entry, status, operator_id, at):
        if self.fail:
            raise RuntimeError("sales port down")
        self.calls.append((lead_id, entry, status, operator_id, at))


class FakeUow:
    def __init__(self) -> None:
        self.committed = False
        self.rolled_back = False

    async def commit(self) -> None:
        self.committed = True

    async def rollback(self) -> None:
        self.rolled_back = True


# ---------------------------------------------------------------- 读取
def test_list_leads_requires_permission() -> None:
    with pytest.raises(PermissionDeniedError):
        asyncio.run(ListLeads(FakeReader(_record())).execute(granted=frozenset()))


def test_list_leads_clamps_page_size() -> None:
    page = asyncio.run(
        ListLeads(FakeReader(_record())).execute(
            granted=frozenset({PERM_LEAD_READ}), page_size=500
        )
    )
    assert page.page_size == 100
    assert page.total == 1


def test_get_lead_masks_phone() -> None:
    detail = asyncio.run(
        GetLead(FakeReader(_record())).execute(
            granted=frozenset({PERM_LEAD_READ}), lead_id="lead_1"
        )
    )
    assert detail.phone_masked == "138****5678"
    # 领域对象里也不应残留原号码
    assert not hasattr(detail, "phone")


def test_get_lead_not_found() -> None:
    with pytest.raises(NotFoundError):
        asyncio.run(
            GetLead(FakeReader(None)).execute(
                granted=frozenset({PERM_LEAD_READ}), lead_id="x"
            )
        )


# ---------------------------------------------------------------- 跟进
def test_follow_up_writes_through_port_and_commits() -> None:
    writer, uow = FakeWriter(), FakeUow()
    result = asyncio.run(
        AddFollowUp(FakeReader(_record()), writer, uow, clock=lambda: NOW).execute(
            granted=frozenset({PERM_LEAD_FOLLOW}),
            lead_id="lead_1",
            content="已电话沟通",
            operator_id="u1",
            status="contacted",
        )
    )
    assert uow.committed and not uow.rolled_back
    assert result.status == "contacted"
    assert result.sales_user_id == "u1"
    assert result.entry.content == "已电话沟通"
    assert len(writer.calls) == 1
    _, entry, status, operator_id, at = writer.calls[0]
    assert status == "contacted" and operator_id == "u1" and at == NOW


def test_follow_up_without_status_keeps_current() -> None:
    writer, uow = FakeWriter(), FakeUow()
    result = asyncio.run(
        AddFollowUp(FakeReader(_record(status="contacted")), writer, uow).execute(
            granted=frozenset({PERM_LEAD_FOLLOW}),
            lead_id="lead_1",
            content="再跟进",
            operator_id="u1",
        )
    )
    assert result.status == "contacted"


def test_follow_up_requires_permission() -> None:
    with pytest.raises(PermissionDeniedError):
        asyncio.run(
            AddFollowUp(FakeReader(_record()), FakeWriter(), FakeUow()).execute(
                granted=frozenset({PERM_LEAD_READ}),
                lead_id="lead_1",
                content="无权限",
                operator_id="u1",
            )
        )


def test_follow_up_rejects_invalid_status() -> None:
    with pytest.raises(InvalidLeadStatusError):
        asyncio.run(
            AddFollowUp(FakeReader(_record()), FakeWriter(), FakeUow()).execute(
                granted=frozenset({PERM_LEAD_FOLLOW}),
                lead_id="lead_1",
                content="状态非法",
                operator_id="u1",
                status="archived",
            )
        )


def test_follow_up_rolls_back_when_writer_fails() -> None:
    writer, uow = FakeWriter(fail=True), FakeUow()
    with pytest.raises(RuntimeError):
        asyncio.run(
            AddFollowUp(FakeReader(_record()), writer, uow).execute(
                granted=frozenset({PERM_LEAD_FOLLOW}),
                lead_id="lead_1",
                content="写入失败",
                operator_id="u1",
            )
        )
    assert uow.rolled_back and not uow.committed


def test_follow_up_unknown_lead() -> None:
    with pytest.raises(NotFoundError):
        asyncio.run(
            AddFollowUp(FakeReader(None), FakeWriter(), FakeUow()).execute(
                granted=frozenset({PERM_LEAD_FOLLOW}),
                lead_id="nope",
                content="x",
                operator_id="u1",
            )
        )
