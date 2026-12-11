"""会话状态（SalesState）：记住这个会话“选到哪一步”了，多轮对话不失忆。

状态存在短期缓存里（按 conversation_id 存），本文件只定义状态本身和推进逻辑。
本文件是纯逻辑，不依赖数据库 / 网络。
"""

from dataclasses import dataclass


@dataclass
class SalesState:
    """一个销售会话当前的选择状态。

    level1_id: 已选的一级方向 id（如 "be" 后端开发）；没选为 None。
    level2_id: 已选的二级岗位 id（如 "be_java" Java 后端工程师）；没选为 None。
    """

    level1_id: str | None = None
    level2_id: str | None = None


def next_step(state: SalesState) -> str:
    """判断下一步该引导用户做什么。

    返回三种情况之一：
        "level1"：还没选一级方向 -> 让用户选一级。
        "level2"：选了一级但没选二级 -> 让用户选二级岗位。
        "done"  ：一级、二级都选好了 -> 可以推荐课程了。
    """
    if state.level1_id is None:
        return "level1"
    if state.level2_id is None:
        return "level2"
    return "done"
