"""学习画像（FR-022）。

已按用户决定移除视频相关字段（已购课程数 / 完成视频数 / 视频总数）；
「最近活跃时间」退化为最近作答时间（视频进度已取消）。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from .accuracy import Accuracy


@dataclass(frozen=True)
class ChapterMastery:
    """分章节掌握度（FR-022 画像的章节视角）。

    只统计「有章节归属且已判分」的作答，与趋势/薄弱点同一口径。
    """

    chapter_id: str
    chapter_title: str | None
    judged_total: int
    judged_correct: int
    accuracy: Accuracy

    @property
    def display_title(self) -> str:
        """章节名没解析出来时的展示文案：不暴露雪花编号。"""
        return self.chapter_title or "未命名章节"


@dataclass(frozen=True)
class StudentProfile:
    """学生学情画像。

    无数据时 accuracy 为无样本、其余字段为 None（§8.4.2「字段置空」）。
    `chapters` 按作答量倒序，供页面分章节展示。
    """

    student_id: str
    accuracy: Accuracy
    subjective_avg: Decimal | None
    last_active_at: datetime | None
    chapters: tuple[ChapterMastery, ...] = ()
