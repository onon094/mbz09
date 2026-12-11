"""跨路由复用的 FastAPI 依赖项（分页、鉴权、当前用户等）。"""

from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Query

# 原 API 路径保留兼容；Context 应从 Shared 导入同一依赖函数。
from shared.infrastructure.web.dependencies import (
    cache_dependency,
    get_cache,
    get_conversation_store,
    get_course_http_client,
    get_current_identity,
    get_current_user,
    get_db,
    get_http_client,
    get_llm,
    get_memory,
    get_settings_dependency,
    get_tool_registry,
    get_vectorstore,
    memory_dependency,
)


@dataclass(frozen=True)
class Pagination:
    page: int
    page_size: int

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size

    @property
    def limit(self) -> int:
        return self.page_size


def pagination(
    page: int = Query(1, ge=1, description="页码，从 1 开始"),
    page_size: int = Query(20, ge=1, le=100, description="每页条数，最大 100"),
) -> Pagination:
    return Pagination(page=page, page_size=page_size)


PaginationDep = Annotated[Pagination, Depends(pagination)]


__all__ = [
    "get_settings_dependency",
    "get_llm",
    "get_cache",
    "get_memory",
    "get_http_client",
    "get_tool_registry",
    "get_db",
    "cache_dependency",
    "memory_dependency",
    "get_conversation_store",
    "get_vectorstore",
    "get_current_identity",
    "get_course_http_client",
    "get_current_user",
    "Pagination",
    "pagination",
    "PaginationDep",
]
