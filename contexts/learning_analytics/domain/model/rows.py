"""仓储返回的行模型（纯数据，不含 ORM）。

字段与 shared 的 v0.5 表一一对应，由 infrastructure 层负责映射。
chapter_title 由仓储层从老师平台 `getChapterVideo` 解析回填（见
infrastructure/chapter_catalog.py）；平台取不到时为空，接口降级为「未命名章节」，
不暴露 chapter_id。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime


@dataclass(frozen=True)
class AnswerRow:
    """一条已判分的作答（最小字段集）。

    只取学情分析需要的列，避免 SELECT *。
    session_type 来自 practice_session，用于练习/考试加权。
    """

    chapter_id: str | None
    chapter_title: str | None
    question_type: str
    session_type: str
    is_correct: bool | None
    score: object | None
    answered_at: datetime
    #: 题干（practice_question.content["stem"]），用于归因里的「错题摘要」。
    #: 到不了知识点级——无知识点表（见修复报告 D06 已知限制）。
    stem: str | None = None


@dataclass(frozen=True)
class ChapterDailyRow:
    """某章节某一天的作答汇总（仅已判分、有章节归属）。"""

    chapter_id: str
    chapter_title: str | None
    stat_date: date
    total: int
    correct: int


@dataclass(frozen=True)
class ChapterTypeStat:
    """某章节某题型的作答汇总（用于归因证据）。"""

    chapter_id: str
    chapter_title: str | None
    question_type: str
    total: int
    correct: int


@dataclass(frozen=True)
class ChapterSessionStat:
    """某章节某会话类型的作答汇总（用于加权）。"""

    chapter_id: str
    chapter_title: str | None
    session_type: str
    total: int
    correct: int
