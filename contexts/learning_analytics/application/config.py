"""学情分析应用层配置。

业务参数集中在此，便于调整而不改代码（§13.3 可维护性）。
全部为确定性默认值；如需按环境覆盖，由 infrastructure/bootstrap 注入。
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class AnalyticsConfig:
    #: 薄弱点阈值：严格小于才算法薄弱（§8.4.4）
    weakness_threshold: Decimal = Decimal("0.6")
    #: 薄弱点最多返回条数
    weakness_limit: int = 3

    #: 趋势查询窗口（天），用户已确认 90 天
    trend_days: int = 90

    #: 加权：练习 1.0、考试 2.0
    practice_weight: Decimal = Decimal("1.0")
    exam_weight: Decimal = Decimal("2.0")
    #: 考试样本低于该值时权重归零（只用练习）
    min_exam_sample: int = 3

    #: 每条薄弱点最多几条行动项
    max_actions_per_weakness: int = 2


DEFAULT_CONFIG = AnalyticsConfig()
