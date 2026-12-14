"""智能助教领域层：纯 Python 模型、端口、切分、规范化与事实护栏。"""

from contexts.teaching_assistant.domain.models import (
    AnchorItem,
    AnswerType,
    AskResult,
    CachedAnswer,
    DocumentChunk,
    DocumentRecord,
    RetrievedChunk,
    SourceRef,
)

__all__ = [
    "AnchorItem",
    "AnswerType",
    "AskResult",
    "CachedAnswer",
    "DocumentChunk",
    "DocumentRecord",
    "RetrievedChunk",
    "SourceRef",
]
