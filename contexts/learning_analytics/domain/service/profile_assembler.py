"""FR-022 画像组装。

规则（§8.4.2，按用户确认的原文口径）：
- 整体正确率 = 已判分作答中答对数 / 已判分作答数
- 主观题平均分仅统计论述/场景题已评分项
- 最近活跃时间 = 最近作答时间（视频进度已取消）
- 无数据时相关字段置空
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from ..model.accuracy import Accuracy
from ..model.profile import ChapterMastery, StudentProfile


def assemble_profile(
    student_id: str,
    *,
    judged_total: int,
    judged_correct: int,
    subjective_avg: Decimal | None,
    last_answer_at: datetime | None,
    chapters: tuple[ChapterMastery, ...] = (),
) -> StudentProfile:
    """把仓储查到的原始计数装配成画像。

    不做任何数据库访问，纯计算，便于单测。
    """
    return StudentProfile(
        student_id=student_id,
        accuracy=Accuracy.of(judged_correct, judged_total),
        subjective_avg=subjective_avg,
        last_active_at=last_answer_at,
        chapters=chapters,
    )
