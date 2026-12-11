"""测试：会话状态与推进逻辑。"""

from contexts.sales_assistant.domain.state import SalesState, next_step


def test_next_step_initial_is_level1():
    """一开始什么都没选，下一步该选一级方向。"""
    assert next_step(SalesState()) == "level1"


def test_next_step_after_level1_is_level2():
    """选了一级方向，下一步该选二级岗位。"""
    state = SalesState(level1_id="be")
    assert next_step(state) == "level2"


def test_next_step_after_both_is_done():
    """一级二级都选好了，下一步可以推荐课程。"""
    state = SalesState(level1_id="be", level2_id="be_java")
    assert next_step(state) == "done"


def test_state_defaults_are_none():
    """新建状态默认两个字段都是 None。"""
    state = SalesState()
    assert state.level1_id is None
    assert state.level2_id is None
