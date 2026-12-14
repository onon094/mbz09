"""薄弱点与归因结果（FR-024）。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .accuracy import Accuracy
from .action import Action

AttributionSource = Literal["llm", "fallback"]


@dataclass(frozen=True)
class Weakness:
    """一个薄弱点。"""

    chapter_id: str
    chapter_title: str | None
    accuracy: Accuracy
    reason: str
    actions: tuple[Action, ...]
    source: AttributionSource
    #: 该章节错题题干（最多 5 条）。到不了知识点级——无知识点表。
    wrong_questions: tuple[str, ...] = ()


@dataclass(frozen=True)
class WeaknessReport:
    """薄弱点列表。

    不变量：
    - items 按正确率升序（最差在前），同分按 chapter_id 稳定排序
    - len(items) <= limit
    """

    student_id: str
    items: tuple[Weakness, ...]
