"""只在公共组合根导入领域，实现已合入模块的显式装配。"""

from importlib.util import find_spec


def available(module):
    try:
        return find_spec(module) is not None
    except ModuleNotFoundError as exc:
        if module == exc.name or module.startswith(exc.name + "."):
            return False
        raise


def assemble_business(app):
    app.state.practice_service = None
    if app.state.module in (None, "practice") and available(
        "contexts.self_practice.infrastructure.assembly"
    ):
        from contexts.exam_grading.infrastructure.adapter import ExamGradingAdapter
        from contexts.exam_paper_generation.infrastructure.adapter import ExamPaperGeneratorAdapter
        from contexts.self_practice.infrastructure.assembly import build_practice_service

        app.state.practice_service = build_practice_service(
            generation=ExamPaperGeneratorAdapter(),
            grading=ExamGradingAdapter(),
            settings=app.state.settings,
            course_http=app.state.course_http,
        )
    if app.state.module in (None, "admin") and available(
        "contexts.admin_console.interface.dependencies"
    ):
        from typing import Annotated

        from fastapi import Depends

        from api.lead_writer import AuditedLeadWriter
        from contexts.admin_console.interface.dependencies import get_lead_writer
        from shared.infrastructure.web.dependencies import get_db

        async def writer(session: Annotated[object, Depends(get_db)]):
            return AuditedLeadWriter(session)

        app.dependency_overrides[get_lead_writer] = writer
