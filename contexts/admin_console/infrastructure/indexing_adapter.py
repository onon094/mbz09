"""向量化触发适配器（FR-031）。

契约要求（docs/shared-agent-integration-v2.md §4/§6）：
- 向量化管线属 teaching；后台只负责"触发"与"进度展示"
- `EMBEDDING_*` 配置尚未实现，管线本身不存在
- 缺外部能力时通过 Port + 注入，不把临时代码接到正式路径

因此这里只提供 Unavailable 实现：调用返回 503，
待 teaching 提供 `trigger_indexing` 端口后，由组长装配真实适配器。
"""

from __future__ import annotations

from ..domain.error import IndexingUnavailableError


class UnavailableIndexingAdapter:
    """teaching 尚未提供向量化能力时的占位实现（符合契约）。"""

    async def trigger_indexing(self, document_id: str | None = None) -> None:
        raise IndexingUnavailableError(
            "向量化能力尚未接入：需 teaching 提供切块/向量化端口，"
            "且 EMBEDDING_* 配置需先实现"
        )
