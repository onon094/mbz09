"""操作审计查询（ViewAuditLog）。

数据源：公共层 operation_log（sys_user FK + target 索引已就绪），只读投影。
筛选：操作人 / 动作 / 对象类型 / 时间范围；分页与其它后台列表一致。
"""

from __future__ import annotations

from datetime import datetime

from ..domain.models import PageResult
from ..domain.ports import AuditLogPort
from .authorize import PERM_AUDIT_READ, ensure_permission
from .config import DEFAULT_CONFIG, AdminConfig


class ListAuditLogs:
    def __init__(self, repo: AuditLogPort, config: AdminConfig = DEFAULT_CONFIG) -> None:
        self._repo = repo
        self._config = config

    async def execute(
        self,
        *,
        granted: frozenset[str],
        operator_id: str | None = None,
        action: str | None = None,
        target_type: str | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        page: int = 1,
        page_size: int | None = None,
    ) -> PageResult:
        ensure_permission(granted, PERM_AUDIT_READ)
        size = page_size or self._config.default_page_size
        size = max(1, min(size, self._config.max_page_size))
        items, total = await self._repo.list_logs(
            operator_id=operator_id,
            action=action,
            target_type=target_type,
            date_from=date_from,
            date_to=date_to,
            page=page,
            page_size=size,
        )
        return PageResult(items=tuple(items), page=page, page_size=size, total=total)
