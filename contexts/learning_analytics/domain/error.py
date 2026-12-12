"""领域异常。

只表达「输入不合法 / 规则被违反」，不依赖框架异常体系。
接口层负责把它们映射成 shared 的统一错误码。
"""


class AnalyticsError(Exception):
    """本上下文领域异常基类。"""


class InvalidActionTypeError(AnalyticsError):
    """行动项类型不在固定枚举内（LLM 输出非法时必须走兜底）。"""


class InvalidMetricError(AnalyticsError):
    """统计指标不合法，例如总数小于 0、答对数超过总数。"""
