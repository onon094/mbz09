"""归因的输入证据与输出结果。"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from .accuracy import Accuracy
from .action import Action


@dataclass(frozen=True)
class ChapterEvidence:
    """喂给 LLM 的全部证据（都由确定性代码算好，LLM 不得自行推断）。"""

    chapter_id: str
    chapter_title: str | None
    accuracy: Accuracy
    #: 题型 → 正确率，如 {"indefinite": Accuracy(0.85), "code": Accuracy(0)}
    by_question_type: Mapping[str, Accuracy]
    #: 会话类型 → 正确率，如 {"practice": …, "chapter_exam": …}
    by_session_type: Mapping[str, Accuracy]

    @property
    def display_title(self) -> str:
        """章节标题缺省时的展示文案（chapterTitle 可为空）。"""
        return self.chapter_title or f"章节 {self.chapter_id}"


@dataclass(frozen=True)
class AttributionResult:
    """一次归因的结果。actions 可为空（例如证据不足时只给一句话）。"""

    reason: str
    actions: tuple[Action, ...]
