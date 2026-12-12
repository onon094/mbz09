"""FR-030 课件文档查看用例（只读部分）。

上传/替换/删除/切块向量化属 teaching 领域，且 R2 §4 明确
EMBEDDING_* 配置未实现，因此后台只做查询。
"""

from __future__ import annotations

from ..domain.models import PageResult
from ..domain.ports import DocumentReadPort
from .authorize import PERM_DOCUMENT_READ, ensure_permission
from .config import DEFAULT_CONFIG, AdminConfig


class ListDocuments:
    """课件文档列表（只读）。"""

    def __init__(
        self,
        repository: DocumentReadPort,
        config: AdminConfig = DEFAULT_CONFIG,
    ) -> None:
        self._repository = repository
        self._config = config

    async def execute(
        self,
        *,
        granted: frozenset[str],
        course_id: str | None = None,
        status: str | None = None,
        page: int = 1,
        page_size: int | None = None,
    ) -> PageResult:
        ensure_permission(granted, PERM_DOCUMENT_READ)
        size = page_size or self._config.default_page_size
        size = max(1, min(size, self._config.max_page_size))
        items, total = await self._repository.list_documents(
            course_id=course_id, status=status, page=page, page_size=size
        )
        return PageResult(items=tuple(items), page=page, page_size=size, total=total)
