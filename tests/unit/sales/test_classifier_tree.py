"""测试：内置兜底分类树。"""

from contexts.sales_assistant.domain import classifier_tree


def test_get_level1_has_four_directions():
    """一级方向有 4 个，顺序稳定。"""
    items = classifier_tree.get_level1()
    ids = [item.id for item in items]
    assert ids == ["ai", "fe", "be", "db"]


def test_get_level2_for_backend():
    """后端方向下能找到 Java 后端工程师。"""
    items = classifier_tree.get_level2("be")
    names = [item.name for item in items]
    assert "Java 后端工程师" in names


def test_get_level2_unknown_returns_empty():
    """不认识的一级方向返回空列表（而不是报错）。"""
    assert classifier_tree.get_level2("不存在的方向") == []


def test_get_level1_returns_copy():
    """返回的是副本，改返回值不会影响兜底树本身。"""
    level1 = classifier_tree.get_level1()
    level1.clear()
    assert len(classifier_tree.get_level1()) == 4
