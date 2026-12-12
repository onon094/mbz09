"""self_practice REST 路由（唯一对外入口）。

本文件属于 interface 层，只做请求模型 → 应用命令的转换、身份注入与响应映射；
业务规则、事务和模型调用都在 application/domain/infrastructure。路由前缀
``/practice`` 由模块自带，公共入口仅追加一次 ``/api/v1``。

端点（设计说明书 §11）：
- POST   /sessions                         创建练习/考试会话（201）
- POST   /sessions/{practice_id}/answers   提交作答（200，幂等）
- GET    /sessions                         历史   列表（仅已提交）
- GET    /sessions/in-progress             未完成会话（静态路径必须先注册）
- GET    /sessions/{practice_id}           会话详情（按状态脱敏）
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from contexts.self_practice.application import mappers
from contexts.self_practice.application.commands import (
    AnswerCommand,
    CreateSessionCommand,
    VideoCommand,
)
from contexts.self_practice.application.service import PracticeService
from contexts.self_practice.interface.dependencies import get_practice_service, get_student_id
from contexts.self_practice.interface.schemas import (
    CreateSessionRequest,
    CreateSessionResponse,
    InProgressListResponse,
    SessionDetailResponse,
    SessionListResponse,
    SubmitAnswersRequest,
    SubmitAnswersResponse,
)
from shared.infrastructure.web.dependencies import get_db

router = APIRouter(prefix="/practice", tags=["practice"])


@router.post(
    "/sessions",
    response_model=CreateSessionResponse,
    status_code=201,
    operation_id="practice_create_session",
    summary="创建练习或考试会话",
)
async def create_session(
    body: CreateSessionRequest,
    student_id: Annotated[str, Depends(get_student_id)],
    service: Annotated[PracticeService, Depends(get_practice_service)],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    """创建会话并返回脱敏题面。

    参数:
        body: 创建请求（课程、类型、videos[]）。
        student_id: 验签 Token 中的本地学生 ID。
        service: 公共装配注入的 PracticeService。
        session: 每请求一个 AsyncSession。

    返回:
        dict: 与 CreateSessionResponse 一致的 201 响应体。

    异常:
        ValidationError/QuotaExceededError/CourseContentUnavailable/UpstreamError:
        由公共异常处理器映射为对应状态码。
    """
    command = CreateSessionCommand(
        course_id=body.course_id,
        course_title=body.course_title,
        session_type=body.session_type,
        chapter_id=body.chapter_id,
        videos=[
            VideoCommand(
                video_id=video.video_id,
                chapter_id=video.chapter_id,
                title=video.title,
                course_document=video.course_document,
                summary=video.summary,
                duration_seconds=video.duration_seconds,
            )
            for video in body.videos
        ],
    )
    result = await service.create_session(session, student_id=student_id, command=command)
    return mappers.to_created_response(result)


@router.post(
    "/sessions/{practice_id}/answers",
    response_model=SubmitAnswersResponse,
    operation_id="practice_submit_answers",
    summary="提交作答并返回判分结果",
)
async def submit_answers(
    practice_id: str,
    body: SubmitAnswersRequest,
    student_id: Annotated[str, Depends(get_student_id)],
    service: Annotated[PracticeService, Depends(get_practice_service)],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    """提交作答；已提交会话幂等返回既有成绩。

    参数:
        practice_id: 练习 ID。
        body: 作答数组。
        student_id: 验签 Token 中的本地学生 ID。
        service: 装配注入的服务。
        session: 每请求一个 AsyncSession。

    返回:
        dict: 与 SubmitAnswersResponse 一致的 200 响应体。

    异常:
        NotFoundError: 会话不存在或不属于本人。
        ValidationError: 作答形状非法。
    """
    answers = [
        AnswerCommand(question_id=answer.question_id, answer_content=answer.answer_content)
        for answer in body.answers
    ]
    result = await service.submit_answers(
        session,
        student_id=student_id,
        practice_id=practice_id,
        answers=answers,
    )
    return mappers.to_submit_response(result)


@router.get(
    "/sessions",
    response_model=SessionListResponse,
    operation_id="practice_list_sessions",
    summary="分页查询已提交练习/考试历史",
)
async def list_sessions(
    student_id: Annotated[str, Depends(get_student_id)],
    service: Annotated[PracticeService, Depends(get_practice_service)],
    session: Annotated[AsyncSession, Depends(get_db)],
    session_type: Annotated[str | None, Query(description="practice 或 chapter_exam")] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> dict:
    """查询历史列表，仅返回 status=submitted 的会话。

    参数:
        student_id: 当前学生 ID。
        service: 装配注入的服务。
        session: 每请求一个 AsyncSession。
        session_type: 可选类型过滤。
        page: 页码，从 1 开始。
        page_size: 每页条数，1–100。

    返回:
        dict: {items,page,page_size,total}。
    """
    summaries, total = await service.list_history(
        session,
        student_id=student_id,
        session_type=session_type,
        page=page,
        page_size=page_size,
    )
    return {
        "items": [mappers.to_summary(summary) for summary in summaries],
        "page": page,
        "page_size": page_size,
        "total": total,
    }


@router.get(
    "/sessions/in-progress",
    response_model=InProgressListResponse,
    operation_id="practice_list_in_progress",
    summary="查询未完成会话",
)
async def list_in_progress(
    student_id: Annotated[str, Depends(get_student_id)],
    service: Annotated[PracticeService, Depends(get_practice_service)],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    """查询当前有效未完成会话，每种类型最多一条，供前端决定「继续 / 重新出题」。

    参数:
        student_id: 当前学生 ID。
        service: 装配注入的服务。
        session: 每请求一个 AsyncSession。

    返回:
        dict: {items,total}；列表项与历史结构一致，成绩字段为 null。
    """
    summaries = await service.list_in_progress(session, student_id=student_id)
    return {
        "items": [mappers.to_summary(summary) for summary in summaries],
        "total": len(summaries),
    }


@router.get(
    "/sessions/{practice_id}",
    response_model=SessionDetailResponse,
    response_model_exclude_unset=True,
    operation_id="practice_get_session_detail",
    summary="查询会话详情",
)
async def get_session_detail(
    practice_id: str,
    student_id: Annotated[str, Depends(get_student_id)],
    service: Annotated[PracticeService, Depends(get_practice_service)],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    """查询会话详情；未提交脱敏，已提交返回完整回顾。

    参数:
        practice_id: 练习 ID。
        student_id: 当前学生 ID。
        service: 装配注入的服务。
        session: 每请求一个 AsyncSession。

    返回:
        dict: 会话元信息 + questions[]。

    异常:
        NotFoundError: 会话不存在或不属于本人（统一 404）。
    """
    detail = await service.get_session_detail(
        session, student_id=student_id, practice_id=practice_id
    )
    return mappers.to_detail(detail)
