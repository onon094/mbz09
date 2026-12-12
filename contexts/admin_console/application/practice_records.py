"""FR-033 练习记录与作答明细用例（只读部分）。

「多学员学情对比」由学情分析模块提供，后台不重复实现统计口径，
这里只提供练习记录与作答明细的查询。
"""

from __future__ import annotations

from ..domain.models import AnswerDetail, PageResult
from ..domain.ports import PracticeReadPort
from .authorize import PERM_PRACTICE_READ, ensure_permission
from .config import DEFAULT_CONFIG, AdminConfig


class ListPracticeSessions:
    """练习/考试记录列表。"""

    def __init__(
        self,
        repository: PracticeReadPort,
        config: AdminConfig = DEFAULT_CONFIG,
    ) -> None:
        self._repository = repository
        self._config = config

    async def execute(
        self,
        *,
        granted: frozenset[str],
        student_id: str | None = None,
        course_id: str | None = None,
        session_type: str | None = None,
        page: int = 1,
        page_size: int | None = None,
    ) -> PageResult:
        ensure_permission(granted, PERM_PRACTICE_READ)
        size = page_size or self._config.default_page_size
        size = max(1, min(size, self._config.max_page_size))
        items, total = await self._repository.list_sessions(
            student_id=student_id,
            course_id=course_id,
            session_type=session_type,
            page=page,
            page_size=size,
        )
        return PageResult(items=tuple(items), page=page, page_size=size, total=total)


class GetPracticeAnswers:
    """某次练习的逐题作答明细。"""

    def __init__(self, repository: PracticeReadPort) -> None:
        self._repository = repository

    async def execute(
        self, *, granted: frozenset[str], practice_id: str
    ) -> tuple[AnswerDetail, ...]:
        ensure_permission(granted, PERM_PRACTICE_READ)
        return tuple(await self._repository.get_session_answers(practice_id))
