"""analytics 独立路由；业务端点由对应组员添加。

路径（组长已按 /analytics 注册，全局前缀由 Settings.api_prefix 提供）：
    GET /api/v1/analytics/students/{studentId}/profile
    GET /api/v1/analytics/students/{studentId}/trend
    GET /api/v1/analytics/students/{studentId}/weaknesses
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from shared.infrastructure.web.responses import Envelope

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
    response_model=Envelope[ProfileOut],
    summary="学习画像（FR-022）",
)
async def get_profile(
    student_id: StudentIdDep,
    use_case: Annotated[GetProfile, Depends(get_profile_use_case)],
) -> dict:
    profile = await use_case.execute(student_id)
    dto = to_profile_dto(profile)
    return {"code": 0, "message": "success", "data": dto.model_dump(by_alias=True)}


@router.get(
    "/students/{student_id}/trend",
    response_model=Envelope[TrendOut],
    summary="掌握度趋势（FR-023，断点折线图）",
)
async def get_trend(
    student_id: StudentIdDep,
    use_case: Annotated[GetTrend, Depends(get_trend_use_case)],
) -> dict:
    trend = await use_case.execute(student_id)
    dto = to_trend_dto(trend)
    return {"code": 0, "message": "success", "data": dto.model_dump(by_alias=True)}


@router.get(
    "/students/{student_id}/weaknesses",
    response_model=Envelope[WeaknessListOut],
    summary="薄弱点归因（FR-024，最多 3 条）",
)
async def get_weaknesses(
    student_id: StudentIdDep,
    use_case: Annotated[GetWeaknesses, Depends(get_weakness_use_case)],
) -> dict:
    report = await use_case.execute(student_id)
    dto = to_weakness_list_dto(report)
    return {"code": 0, "message": "success", "data": dto.model_dump(by_alias=True)}
