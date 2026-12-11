"""接口层 DTO（Pydantic v2，对外 camelCase）。"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


def to_camel(name: str) -> str:
    head, *tail = name.split("_")
    return head + "".join(word.capitalize() for word in tail)


class _CamelModel(BaseModel):
    """统一驼峰输出；内部仍可按 snake_case 构造。"""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class ProfileOut(_CamelModel):
    """FR-022 学习画像。"""

    student_id: str
    accuracy: float | None = Field(default=None, description="整体正确率 0~1，无数据为 null")
    subjective_avg: float | None = Field(default=None, description="论述/场景题平均分，无数据为 null")
    last_active_at: datetime | None = Field(default=None, description="最近作答时间，无数据为 null")


class TrendPointOut(_CamelModel):
    """FR-023 趋势点（断点折线图：只含有作答的日期）。"""

    chapter_id: str
    chapter_title: str | None = Field(default=None, description="章节标题，缺数据源时为 null")
    stat_date: date
    accuracy: float
    sample: int = Field(description="当天作答量，供前端调整点的视觉大小")


class TrendOut(_CamelModel):
    student_id: str
    points: list[TrendPointOut]


class ActionOut(_CamelModel):
    """可执行建议。type 为固定枚举。"""

    type: Literal["practice", "review"]
    target: str
    description: str


class WeaknessOut(_CamelModel):
    chapter_id: str
    chapter_title: str | None = None
    accuracy: float
    reason: str
    actions: list[ActionOut] = Field(default_factory=list)
    source: Literal["llm", "fallback"] = Field(description="归因来源，fallback 为确定性兜底")


class WeaknessListOut(_CamelModel):
    student_id: str
    items: list[WeaknessOut]
