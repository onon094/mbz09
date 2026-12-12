"""FR-027 题目查看用例（只读部分）。

状态变更（上架/下架）需写 practice_question.status，属 practice 领域，
按 docs/shared-agent-integration-v2.md §4「待办不能当现成功能用」，
本期不实现，等 practice 端口。
"""

from __future__ import annotations

from ..domain.models import PageResult
from ..domain.ports import QuestionReadPort
from .authorize import PERM_QUESTION_READ, ensure_permission
from .config import DEFAULT_CONFIG, AdminConfig


class ListQuestions:
    """题目列表（只读）。"""

    def __init__(
        self,
        repository: QuestionReadPort,
        config: AdminConfig = DEFAULT_CONFIG,
    ) -> None:
        self._repository = repository
        self._config = config

    async def execute(
        self,
        *,
        granted: frozenset[str],
        question_type: str | None = None,
        status: str | None = None,
        page: int = 1,
        page_size: int | None = None,
    ) -> PageResult:
        ensure_permission(granted, PERM_QUESTION_READ)
        size = page_size or self._config.default_page_size
        size = max(1, min(size, self._config.max_page_size))
        items, total = await self._repository.list_questions(
            question_type=question_type,
            status=status,
            page=page,
            page_size=size,
        )
        return PageResult(items=tuple(items), page=page, page_size=size, total=total)
