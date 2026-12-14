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


class ChapterMasteryOut(BaseModel):
    """分章节掌握度：每章作答量与正确率（章节名由平台解析，不给编号）。"""

    chapter_id: str
    chapter_title: str | None = Field(default=None, description="平台章节名，取不到为 null")
    judged_total: int = Field(description="已判分作答数")
    judged_correct: int = Field(description="其中答对数")
    accuracy: float | None = Field(default=None, description="该章正确率 0~1，2 位小数")


class ProfileOut(BaseModel):
    """FR-022 学习画像。无数据时相关字段为 null。"""

    student_id: str
    accuracy: float | None = Field(default=None, description="整体正确率 0~1，无有效样本为 null")
    subjective_avg: float | None = Field(default=None, description="论述/场景题平均分")
    last_active_at: datetime | None = Field(default=None, description="最近作答时间")
    chapters: list[ChapterMasteryOut] = Field(
        default_factory=list, description="分章节掌握度，按作答量倒序"
    )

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


class TrendSeriesPointOut(BaseModel):
    """章节序列内的一个点（不补 null，缺日期由前端按 dates 补齐）。"""

    stat_date: date
    accuracy: float
    sample: int


class TrendSeriesOut(BaseModel):
    """一个章节一条线（D05/D12）。"""

    chapter_id: str
    chapter_title: str | None = Field(default=None, description="章节标题，缺数据源时为 null")
    points: list[TrendSeriesPointOut]


class TrendOut(BaseModel):
    student_id: str
    #: 兼容字段：扁平趋势点（旧前端/新后台都在读），不要删除。
    points: list[TrendPointOut]
    #: 全量日期轴（升序，仅含有作答的日期），前端按它补 null 才能断开缺口。
    dates: list[date] = Field(default_factory=list)
    #: 按章节分组的序列（D05）：一个章节一条线。
    series: list[TrendSeriesOut] = Field(default_factory=list)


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
    #: 错题题干摘要（D06，最多 5 条）；到不了知识点级。
    wrong_questions: list[str] = Field(default_factory=list)


class WeaknessListOut(BaseModel):
    student_id: str
    items: list[WeaknessOut]
