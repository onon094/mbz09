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
class StudentProfile:
    """学生学情画像。

    无数据时 accuracy 为无样本、其余字段为 None（§8.4.2「字段置空」）。
    """

    student_id: str
    accuracy: Accuracy
    subjective_avg: Decimal | None
    last_active_at: datetime | None
