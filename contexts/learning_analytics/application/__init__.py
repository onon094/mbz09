"""学情分析应用层（用例）。

只做编排：调端口取数 → 调领域服务计算 → 返回领域对象。
不写 SQL、不碰 HTTP、不定义 DTO。
"""

from .get_profile import GetProfile
from .get_trend import GetTrend
from .get_weaknesses import GetWeaknesses

__all__ = ["GetProfile", "GetTrend", "GetWeaknesses"]
