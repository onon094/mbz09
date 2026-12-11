"""测试：课程目录适配器（mock 读文件 + 真实适配器回落兜底树）。"""

from contexts.sales_assistant.infrastructure.course_adapter import (
    CourseApiAdapter,
    MockCourseCatalogAdapter,
)


async def test_mock_adapter_loads_levels_and_courses():
    """mock 适配器能从 data/mock_courses.json 读出分类和课程。"""
    adapter = MockCourseCatalogAdapter()

    level1 = await adapter.get_level1()
    assert [item.id for item in level1] == ["ai", "fe", "be", "db"]

    level2 = await adapter.get_level2("be")
    assert [item.id for item in level2] == ["be_java"]

    courses = await adapter.get_courses("be_java")
    assert courses[0].name == "Java 后端工程师"


async def test_mock_adapter_unknown_returns_empty():
    """不存在的分类 / 课程返回空列表，不报错。"""
    adapter = MockCourseCatalogAdapter()
    assert await adapter.get_level2("不存在") == []
    assert await adapter.get_courses("不存在") == []


async def test_real_adapter_falls_back_to_tree():
    """真实适配器（接口待确认）当前回落内置兜底树。"""
    adapter = CourseApiAdapter()
    level1 = await adapter.get_level1()
    assert [item.id for item in level1] == ["ai", "fe", "be", "db"]
    assert await adapter.get_courses("be_java") == []
