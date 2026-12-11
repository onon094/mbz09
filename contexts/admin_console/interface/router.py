"""管理后台路由（仅实现已有表 + 已有领域能力支撑的部分）。

路径（router 已由组长按 /admin 注册，全局前缀来自 Settings.api_prefix）：
    GET  /api/v1/admin/leads
    GET  /api/v1/admin/leads/{lead_id}
    POST /api/v1/admin/leads/{lead_id}/follow-ups

响应遵循 docs/api-contract.md：
    成功直接返回业务对象；列表为 {items, page, page_size, total}；
    错误由公共处理器输出 {code, message, details, request_id}。

未实现（缺端口或契约未冻结，见 PR 待裁决项）：
    管理端登录 / 课程管理 / 题目上下架 / 会话查询 / 文档运维 / 配置与监控
"""

from __future__ import annotations

from fastapi import APIRouter, Query

from ..application import AddFollowUp, GetLead, ListLeads
from ..domain.error import AdminError
from .dependencies import (
    LeadRepoDep,
    LeadWriterDep,
    OperatorDep,
    PermissionsDep,
    UowDep,
)
from .errors import translate
from .mappers import page_payload, to_follow_up_entry, to_lead_detail, to_lead_item
from .schemas import FollowUpRequest, FollowUpResultOut, LeadDetailOut, LeadItemOut, PageOut

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/leads", response_model=PageOut[LeadItemOut], summary="线索列表（电话脱敏）")
async def list_leads(
    granted: PermissionsDep,
    repo: LeadRepoDep,
    status: str | None = Query(default=None, description="new/contacted/converted/closed"),
    keyword: str | None = Query(default=None, description="姓名/电话/联系方式模糊匹配"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict:
    try:
        result = await ListLeads(repo).execute(
            granted=granted,
            status=status,
            keyword=keyword,
            page=page,
            page_size=page_size,
        )
    except AdminError as exc:
        raise translate(exc) from exc
    return page_payload(result, to_lead_item)


@router.get("/leads/{lead_id}", response_model=LeadDetailOut, summary="线索详情（含跟进历史）")
async def get_lead(lead_id: str, granted: PermissionsDep, repo: LeadRepoDep) -> dict:
    try:
        detail = await GetLead(repo).execute(granted=granted, lead_id=lead_id)
    except AdminError as exc:
        raise translate(exc) from exc
    return to_lead_detail(detail).model_dump()


@router.post(
    "/leads/{lead_id}/follow-ups",
    response_model=FollowUpResultOut,
    summary="意向跟进（追加记录，可同步状态）",
)
async def add_follow_up(
    lead_id: str,
    payload: FollowUpRequest,
    granted: PermissionsDep,
    operator_id: OperatorDep,
    repo: LeadRepoDep,
    writer: LeadWriterDep,
    uow: UowDep,
) -> dict:
    try:
        result = await AddFollowUp(repo, writer, uow).execute(
            granted=granted,
            lead_id=lead_id,
            content=payload.content,
            operator_id=operator_id,
            status=payload.status,
        )
    except AdminError as exc:
        raise translate(exc) from exc
    return FollowUpResultOut(
        lead_id=result.lead_id,
        status=result.status,
        sales_user_id=result.sales_user_id,
        last_follow_up_at=result.last_follow_up_at,
        entry=to_follow_up_entry(result.entry),
    ).model_dump()
