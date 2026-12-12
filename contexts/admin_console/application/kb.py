"""FR-031 知识库状态与手动重建用例（走助教 HTTP 接口）。"""

from __future__ import annotations

from ..domain.models import KbRebuildResult, KbStatus
from ..domain.ports import TeachingKbPort
from .authorize import PERM_DOCUMENT_INDEX, PERM_DOCUMENT_READ, ensure_permission
from .upload_document import to_rebuild_result


class GetKbStatus:
    """查看助教知识库状态（是否重建中、各文档状态、chunk 总数）。"""

    def __init__(self, kb: TeachingKbPort) -> None:
        self._kb = kb

    async def execute(
        self, *, granted: frozenset[str], course_id: str | None = None
    ) -> KbStatus:
        ensure_permission(granted, PERM_DOCUMENT_READ)
        raw = await self._kb.status(course_id)
        return KbStatus(
            is_rebuilding=bool(raw.get("is_rebuilding")),
            total_documents=int(raw.get("total_documents") or 0),
            ready_documents=int(raw.get("ready_documents") or 0),
            indexing_documents=int(raw.get("indexing_documents") or 0),
            failed_documents=int(raw.get("failed_documents") or 0),
            pending_documents=int(raw.get("pending_documents") or 0),
            total_chunks=int(raw.get("total_chunks") or 0),
            documents=tuple(raw.get("documents") or ()),
        )


class RebuildKnowledgeBase:
    """手动触发知识库重建（默认 force=false，按 file_hash 跳过未变更文档）。"""

    def __init__(self, kb: TeachingKbPort) -> None:
        self._kb = kb

    async def execute(
        self,
        *,
        granted: frozenset[str],
        course_id: str | None = None,
        force: bool = False,
    ) -> KbRebuildResult:
        ensure_permission(granted, PERM_DOCUMENT_INDEX)
        raw = await self._kb.rebuild(course_id=course_id, targets=None, force=force)
        return to_rebuild_result(raw)
