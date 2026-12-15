"""重置学员今日练习/考试次数的后台用例。

只重置当日限额口径，不删除或修改历史会话、题目和作答。
"""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from shared.common.util.data import iso8601, natural_day_bounds, utc_now

from ..domain.error import InvalidFilterError
from ..domain.models import PracticeQuotaResetItem, PracticeQuotaResetResult
from ..domain.ports import AuditLogPort, PracticeQuotaResetPort
from .authorize import PERM_QUESTION_READ, ensure_permission

#: 与 practice_session.session_type 的冻结枚举一致。
QUOTA_SESSION_TYPES = ("practice", "chapter_exam")


class ResetPracticeQuota:
    """把某学员今日自主练习与章节考试的已用次数一起清零。"""

    def __init__(
        self,
        repository: PracticeQuotaResetPort,
        audit: AuditLogPort | None = None,
    ) -> None:
        self._repository = repository
        self._audit = audit

    async def execute(
        self,
        *,
        granted: frozenset[str],
        student_id: str,
        operator_id: str,
        now: datetime | None = None,
    ) -> PracticeQuotaResetResult:
        """执行重置并记录审计。

        参数:
            granted: 当前操作人拥有的权限码集合。
            student_id: 目标学员用户 ID。
            operator_id: 操作人用户 ID，用于审计。
            now: 重置时刻；测试可注入，默认 UTC 当前时间。

        返回:
            PracticeQuotaResetResult: 含练习/考试重置前已用次数与重置时刻。

        异常:
            PermissionDeniedError: 缺少题目查看权限。
            InvalidFilterError: 学员 ID 为空。
            NotFoundError: 学员不存在。
        """
        ensure_permission(granted, PERM_QUESTION_READ)
        normalized_student_id = (student_id or "").strip()
        if not normalized_student_id:
            raise InvalidFilterError("学员 ID 不能为空")

        reset_at = now or utc_now()
        quota_day = reset_at.astimezone(ZoneInfo("Asia/Shanghai")).date()
        quota_date = quota_day.isoformat()
        day_start, day_end = natural_day_bounds(quota_day)
        items: list[PracticeQuotaResetItem] = []
        for session_type in QUOTA_SESSION_TYPES:
            used_before = await self._repository.reset_student_quota(
                student_id=normalized_student_id,
                session_type=session_type,
                quota_date=quota_date,
                day_start=day_start,
                day_end=day_end,
                reset_at=reset_at,
            )
            items.append(
                PracticeQuotaResetItem(
                    session_type=session_type,
                    used_before=used_before,
                )
            )
        if self._audit is not None and operator_id:
            await self._audit.append(
                operator_id=operator_id,
                action="practice.quota.reset",
                target_type="sys_user",
                target_id=normalized_student_id,
                before={
                    "quota_date": quota_date,
                    "used_before": {
                        item.session_type: item.used_before for item in items
                    },
                },
                after={
                    "quota_date": quota_date,
                    "reset_at": iso8601(reset_at),
                },
            )
        return PracticeQuotaResetResult(
            student_id=normalized_student_id,
            quota_date=quota_date,
            reset_at=reset_at,
            items=tuple(items),
        )
