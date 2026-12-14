"""FR-022 学习画像用例。"""

from __future__ import annotations

from ..domain.model.profile import StudentProfile
from ..domain.port.repositories import AnalyticsQueryRepository
from ..domain.service.answer_aggregator import chapter_overview
from ..domain.service.profile_assembler import assemble_profile


class GetProfile:
    """聚合学生画像。

    口径（§8.4.2，按需求原文）：
    - 整体正确率 = 已判分作答中答对数 / 已判分作答数
    - 主观题平均分仅统计论述/场景题已评分项
    - 最近活跃时间 = 最近作答时间（视频进度已取消）
    - 分章节明细复用 `answers()`：章节名由仓储统一解析，口径与趋势/薄弱点一致
    """

    def __init__(self, repository: AnalyticsQueryRepository) -> None:
        self._repository = repository

    async def execute(self, student_id: str) -> StudentProfile:
        total, correct = await self._repository.overall_stat(student_id)
        subjective_avg = await self._repository.subjective_average(student_id)
        last_answer_at = await self._repository.last_answer_at(student_id)
        answers = await self._repository.answers(student_id)
        return assemble_profile(
            student_id,
            judged_total=total,
            judged_correct=correct,
            subjective_avg=subjective_avg,
            last_answer_at=last_answer_at,
            chapters=tuple(chapter_overview(answers)),
        )
