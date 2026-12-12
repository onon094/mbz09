"""analytics 独立路由；业务端点由对应组员添加。

路径（router 已由组长按 /analytics 注册，全局前缀由 Settings.api_prefix 提供）：
    GET /api/v1/analytics/students/{student_id}/profile
    GET /api/v1/analytics/students/{student_id}/trend
    GET /api/v1/analytics/students/{student_id}/weaknesses

响应遵循 docs/api-contract.md：成功直接返回业务对象，不包信封。
失败由公共处理器输出 {code, message, details, request_id}。
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from ..application.get_profile import GetProfile
from ..application.get_trend import GetTrend
from ..application.get_weaknesses import GetWeaknesses
from .dependencies import (
    StudentIdDep,
    get_profile_use_case,
    get_trend_use_case,
    get_weakness_use_case,
)
from .mappers import to_profile_dto, to_trend_dto, to_weakness_list_dto
from .schemas import ProfileOut, TrendOut, WeaknessListOut

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get(
    "/students/{student_id}/profile",
    response_model=ProfileOut,
    summary="学习画像（FR-022）",
)
async def get_profile(
    student_id: StudentIdDep,
    use_case: Annotated[GetProfile, Depends(get_profile_use_case)],
) -> ProfileOut:
    profile = await use_case.execute(student_id)
    return to_profile_dto(profile)


@router.get(
    "/students/{student_id}/trend",
    response_model=TrendOut,
    summary="掌握度趋势（FR-023，断点折线图）",
)
async def get_trend(
    student_id: StudentIdDep,
    use_case: Annotated[GetTrend, Depends(get_trend_use_case)],
) -> TrendOut:
    trend = await use_case.execute(student_id)
    return to_trend_dto(trend)


@router.get(
    "/students/{student_id}/weaknesses",
    response_model=WeaknessListOut,
    summary="薄弱点归因（FR-024，最多 3 条）",
)
async def get_weaknesses(
    student_id: StudentIdDep,
    use_case: Annotated[GetWeaknesses, Depends(get_weakness_use_case)],
) -> WeaknessListOut:
    report = await use_case.execute(student_id)
    return to_weakness_list_dto(report)
