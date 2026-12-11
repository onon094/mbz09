"""学情分析 DTO。

遵循 docs/api-contract.md：
- 字段 snake_case（组长 2026-12-11 确认，Python/SQL/JSON 统一）
- 时间 ISO 8601 UTC，以 Z 结尾
- 成功直接返回业务对象（不包 code/message/data 信封）
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field, field_serializer


def iso_z(value: datetime | None) -> str | None:
    """统一输出形如 2026-12-11T08:00:00Z 的时间。"""
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class ProfileOut(BaseModel):
    """FR-022 学习画像。无数据时相关字段为 null。"""

    student_id: str
    accuracy: float | None = Field(default=None, description="整体正确率 0~1，无有效样本为 null")
    subjective_avg: float | None = Field(default=None, description="论述/场景题平均分")
    last_active_at: datetime | None = Field(default=None, description="最近作答时间")

    @field_serializer("last_active_at")
    def _ser_time(self, value: datetime | None) -> str | None:
        return iso_z(value)


class TrendPointOut(BaseModel):
    """FR-023 趋势点（断点折线图：只含有作答的日期）。"""

    chapter_id: str
    chapter_title: str | None = Field(default=None, description="章节标题，缺数据源时为 null")
    stat_date: date
    accuracy: float
    sample: int = Field(description="当天有效作答量，供前端调整点的大小")


class TrendOut(BaseModel):
    student_id: str
    points: list[TrendPointOut]


class ActionOut(BaseModel):
    """可执行建议。type 为固定枚举。"""

    type: Literal["practice", "review"]
    target: str
    description: str


class WeaknessOut(BaseModel):
    chapter_id: str
    chapter_title: str | None = None
    accuracy: float
    reason: str
    actions: list[ActionOut] = Field(default_factory=list)
    source: Literal["llm", "fallback"] = Field(description="归因来源，fallback 为确定性兜底")


class WeaknessListOut(BaseModel):
    student_id: str
    items: list[WeaknessOut]
