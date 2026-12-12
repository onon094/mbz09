"""self_practice 应用层命令对象。

本文件属于 application 层，把 interface 的 Pydantic 请求模型转成与框架无关的
dataclass，避免应用层反向依赖 FastAPI。字段与设计说明书 §11.2 / §11.3 一致。
"""

from dataclasses import dataclass, field
from typing import Any

from contexts.self_practice.domain.types import SessionType


@dataclass(frozen=True)
class VideoCommand:
    """创建会话时的单条视频素材输入。"""

    video_id: str
    chapter_id: str | None = None
    title: str | None = None
    course_document: str | None = None
    summary: str | None = None
    duration_seconds: float | None = None


@dataclass(frozen=True)
class CreateSessionCommand:
    """创建练习/考试会话命令。"""

    course_id: str
    course_title: str
    session_type: SessionType = "practice"
    chapter_id: str | None = None
    videos: list[VideoCommand] = field(default_factory=list)


@dataclass(frozen=True)
class AnswerCommand:
    """学生提交的单题作答（形状由领域规则校验）。"""

    question_id: str
    answer_content: Any
