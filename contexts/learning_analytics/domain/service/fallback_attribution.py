"""确定性兜底归因。

当 LLM 超时、返回非法 JSON、或行动类型不在枚举内时使用。
文案按 §8.4.4 的兜底格式；因视频统计已取消，「回看视频」改为「复习该章节」。
"""

from __future__ import annotations

from ..model.action import Action
from ..model.attribution import AttributionResult, ChapterEvidence


class FallbackAttribution:
    """零依赖、永不失败的归因实现。"""

    def build(self, evidence: ChapterEvidence, *, max_actions: int = 2) -> AttributionResult:
        title = evidence.display_title
        reason = (
            f"{title}正确率 {evidence.accuracy.to_text()}，"
            "建议复习该章节内容并加强练习。"
        )
        actions: list[Action] = [
            Action(
                type="practice",
                target=evidence.chapter_id,
                description=f"针对「{title}」再练一组题",
            ),
            Action(
                type="review",
                target=evidence.chapter_id,
                description="重做本章错题",
            ),
        ][: max(max_actions, 0)]
        return AttributionResult(reason=reason, actions=tuple(actions))
