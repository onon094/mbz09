"""self_practice 组合根辅助（供 api 装配使用）。

本文件属于 self_practice 的 infrastructure 层。三个上下文互相零导入，装配只能发生
在 api；本函数把「生产者适配器 + 公共 Settings + 课程 HTTP 客户端」组装成
PracticeService，供 api 在 lifespan 中执行：

    from contexts.exam_grading.infrastructure.adapter import ExamGradingAdapter
    from contexts.exam_paper_generation.infrastructure.adapter import ExamPaperGeneratorAdapter
    from contexts.self_practice.infrastructure.assembly import build_practice_service

    app.state.practice_service = build_practice_service(
        generation=ExamPaperGeneratorAdapter(),
        grading=ExamGradingAdapter(),
        settings=app.state.settings,
        course_http=app.state.course_http,
    )

这是 PR 中的协调项 C1；在 api 完成上述一行前，practice 端点返回 503
PRACTICE_UNAVAILABLE，不静默降级。
"""

from contexts.self_practice.application.service import PracticeService
from contexts.self_practice.domain.ports import GradingPort, QuestionGenerationPort
from contexts.self_practice.infrastructure.course_source import build_course_source
from contexts.self_practice.infrastructure.settings import PracticeSettings
from shared.infrastructure.config.settings import Settings


def build_practice_service(
    *,
    generation: QuestionGenerationPort,
    grading: GradingPort,
    settings: Settings,
    course_http=None,
) -> PracticeService:
    """构造 PracticeService，并按其配置创建课程素材源。

    参数:
        generation: 出题生产者适配器（结构性子类型）。
        grading: 判分生产者适配器（结构性子类型）。
        settings: 公共 Settings，提供 app_env 与 course_api_base_url。
        course_http: 公共课程 HTTP 客户端；http 模式需要，其他模式可为 None。

    返回:
        PracticeService: 可直接挂到 app.state.practice_service 的服务实例。

    异常:
        ValueError: 模块私有环境变量非法，或生产环境关闭限额。
    """
    module_settings = PracticeSettings.from_shared(settings)
    course_source = build_course_source(module_settings, course_http)
    return PracticeService(
        generation=generation,
        grading=grading,
        settings=module_settings,
        course_source=course_source,
    )
