"""内置兜底分类树：外部课程接口挂掉时，用它继续引导用户选方向。

需求要求：外部接口失败时对话不能中断，所以把最常用的方向 / 岗位写死在这里当“备份”。
本文件是纯逻辑，不依赖数据库 / 网络。
"""

from contexts.sales_assistant.domain.ports import Category

# 兜底的一级方向（大方向）
_FALLBACK_LEVEL1 = [
    Category(id="ai", name="人工智能"),
    Category(id="fe", name="前端开发"),
    Category(id="be", name="后端开发"),
    Category(id="db", name="数据库开发"),
]

# 兜底的二级岗位：一级方向 id -> 该方向下的岗位列表
_FALLBACK_LEVEL2 = {
    "ai": [
        Category(id="ai_agent", name="Agent 开发"),
        Category(id="ai_app", name="大模型应用开发"),
        Category(id="ai_pm", name="AI 产品经理"),
    ],
    "fe": [Category(id="fe_web", name="Web 前端工程师")],
    "be": [Category(id="be_java", name="Java 后端工程师")],
    "db": [Category(id="db_data", name="数据工程师")],
}


def get_level1() -> list[Category]:
    """返回兜底的一级方向列表。"""
    return list(_FALLBACK_LEVEL1)


def get_level2(parent_id: str) -> list[Category]:
    """返回某个一级方向下的二级岗位列表（兜底）。

    参数：
        parent_id: 一级方向的 id，例如 "be" 表示后端开发。
    返回：
        该方向下的岗位列表；id 不认识时返回空列表。
    """
    return list(_FALLBACK_LEVEL2.get(parent_id, []))
