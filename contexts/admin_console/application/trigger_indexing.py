"""FR-031 向量化触发用例。

后台只做三件事：
1. 校验权限（admin:document:index）
2. 校验文档存在、且不处于 indexing（避免重复触发）
3. 调 IndexingPort.trigger_indexing，由 teaching 执行切块与向量化

进度不单独查：直接读 knowledge_document 的
status / indexed_at / chunk_count / error_message。
"""

from __future__ import annotations

from ..domain.error import DocumentBusyError, NotFoundError
from ..domain.models import DocumentSummary
from ..domain.ports import DocumentReadPort, IndexingPort
from .authorize import PERM_DOCUMENT_INDEX, ensure_permission


class TriggerIndexing:
    """触发向量化（单个文档或全量）。"""

    def __init__(self, repository: DocumentReadPort, indexing: IndexingPort) -> None:
        self._repository = repository
        self._indexing = indexing

    async def execute(
        self,
        *,
        granted: frozenset[str],
        document_id: str | None = None,
    ) -> DocumentSummary | None:
        ensure_permission(granted, PERM_DOCUMENT_INDEX)

        if document_id is not None:
            document = await self._repository.get_document(document_id)
            if document is None:
                raise NotFoundError("课件文档不存在")
            if document.status == "indexing":
                raise DocumentBusyError("该文档正在索引中，请稍后再试")
            await self._indexing.trigger_indexing(document_id)
            return document

        await self._indexing.trigger_indexing(None)
        return None
