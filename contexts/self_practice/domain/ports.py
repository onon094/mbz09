"""self_practice 领域端口。

本文件属于 domain 层，用 typing.Protocol 描述编排者对「出题生产者」「判分生产者」
「课程素材源」的最小认知。三个上下文互相零导入，因此这里只有方法名与 JSON 兼容的
dict 结构，没有生产者的任何实现类型。运行时由 api 装配具体适配器。
"""

from typing import Any, Protocol


class QuestionGenerationPort(Protocol):
    """出题生产者端口。

    实现方：exam_paper_generation.infrastructure.adapter.ExamPaperGeneratorAdapter。
    契约：入参/出参结构见 self_practice.domain.contracts 的 JSON Schema。
    """

    def plan_counts(self, total_chars: int, mode: str) -> dict[str, int]:
        """按模式与素材总字符数计算题量。

        参数:
            total_chars: 合并后素材的总字符数，非负整数。
            mode: 会话模式，取值 practice 或 chapter_exam。

        返回:
            dict[str, int]: 含 indefinite/essay/code/scenario/total 五个键。

        异常:
            ValueError: mode 非法或 total_chars 为负数。
        """
        ...

    async def generate(self, request: dict[str, Any]) -> dict[str, Any]:
        """生成题目。

        参数:
            request: 符合出题请求 Schema 的 dict，含 mode/course_id/counts/items。

        返回:
            dict[str, Any]: 含 questions（题目数组）与 warnings（字符串数组）。

        异常:
            UpstreamError: 模型全部失败或结果不合法，编排者不得落库。
        """
        ...


class GradingPort(Protocol):
    """判分生产者端口。

    实现方：exam_grading.infrastructure.adapter.ExamGradingAdapter。
    契约：入参/出参结构见 self_practice.domain.contracts 的判分 JSON Schema。
    """

    async def grade(self, request: dict[str, Any]) -> dict[str, Any]:
        """判分。

        参数:
            request: 含 items（题目与参考答案）与 answers（学生作答）的 dict。

        返回:
            dict[str, Any]: 含 results（逐题判分结果）的 dict。

        异常:
            UpstreamError: 结果结构不可用且无法转人工复核时由实现方决定是否抛出。
        """
        ...


class CourseContentSource(Protocol):
    """课程素材源端口。

    实现方：self_practice.infrastructure.course_source 中的 mock / http 实现。
    返回的条目字段固定为 video_id/chapter_id/title/content/summary/duration_seconds。
    """

    async def fetch(self, course_id: str) -> list[dict[str, Any]]:
        """按课程 ID 取全部视频条目。

        参数:
            course_id: 外部课程 ID，字符串。

        返回:
            list[dict[str, Any]]: 素材条目列表，可能为空（由调用方判断是否可用）。

        异常:
            CourseContentUnavailable: 快照缺失/损坏或外部接口不可用。
        """
        ...
