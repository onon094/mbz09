"""课程与课件的读取入口。

本平台不保存课程数据，课程/视频都来自老师平台。平台 token 不落浏览器，
因此这里提供**服务端代理**：用登录时缓存的平台 token 代取数据，前端只认本接口。

四条路径：

- `GET /learning/catalog`：平台**公开**课程目录（`getFrontCourseList` 匿名可调）；
- `GET /learning/courses`：平台「我的课程」（已授权，需本站登录 + 平台 token）；
- `GET /learning/my-courses`：本站课程投影（由已入库课件反推），不代表账号授权；
- `GET /learning/courses/{id}/videos`：平台课程视频（章节/时长/正文/摘要），练习出题用。

鉴权边界（2026-12-14 修正）：`/learning` 前端是**游客可见的公开页**，落地页也复用同一份
课程数据，因此 catalog 必须匿名可访问；其余三条是个性化数据，仍要求本站登录。
平台会话失效统一抛 `PLATFORM_SESSION_EXPIRED`（不是 `UNAUTHORIZED`），避免前端把
「平台 token 过期」误判成「本站登出」。
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, select

from api.routes.auth import TOKEN_CACHE_KEY
from shared.common.exception.errors import (
    ExternalServiceError,
    PlatformSessionError,
)
from shared.infrastructure.db.models import KnowledgeDocument
from shared.infrastructure.web.dependencies import get_current_user, get_db

router = APIRouter(prefix="/learning", tags=["learning"])

#: 已知课程的中文标题；未登记的 course_id 直接回显，不编造名称。
COURSE_TITLES: dict[str, str] = {
    "ai-fullstack": "AI 全栈知识库",
    "mbz-ai-fullstack": "AI 全栈知识库",
}

#: 平台会话失效类业务码。
PLATFORM_SESSION_CODES = {20081, 20003}


async def _platform_token(request: Request, user_id: str) -> str:
    token = await request.app.state.cache.get(TOKEN_CACHE_KEY.format(user_id=user_id))
    if not token:
        # 服务重启（内存缓存）或超过 TTL：只能重新登录平台。
        raise PlatformSessionError("平台登录状态已失效，请重新登录")
    return str(token)


def _unwrap(result: dict, *, allow_list: bool = False) -> dict | list:
    """校验平台 envelope 并返回 data。"""
    if not isinstance(result, dict):
        raise ExternalServiceError("平台响应格式异常")
    code = result.get("code")
    if code == 20000 and result.get("success") is not False:
        data = result.get("data")
        if isinstance(data, dict) or (allow_list and isinstance(data, list)):
            return data
        raise ExternalServiceError("平台响应数据格式异常")
    message = result.get("message") or "老师平台返回异常"
    if code in PLATFORM_SESSION_CODES:
        raise PlatformSessionError("平台登录状态已失效，请重新登录")
    raise ExternalServiceError(message)


@router.get("/my-courses", summary="知识库课件目录（不代表已购课程）")
async def my_courses(
    identity: Annotated[object, Depends(get_current_user)],
    db: Annotated[object, Depends(get_db)],
):
    _ = identity
    rows = (
        await db.execute(
            select(
                KnowledgeDocument.course_id,
                func.count(KnowledgeDocument.document_id).label("doc_count"),
                func.sum(KnowledgeDocument.chunk_count).label("chunk_count"),
            )
            .where(KnowledgeDocument.indexed_at.is_not(None))
            .group_by(KnowledgeDocument.course_id)
            .order_by(KnowledgeDocument.course_id)
        )
    ).all()

    items = [
        {
            "id": course_id,
            "course_id": course_id,
            "title": COURSE_TITLES.get(course_id, f"课程 {course_id}"),
            "cover": "",
            "theme": "indigo",
            "lessonCount": 0,
            "document_count": int(doc_count or 0),
            "chunk_count": int(chunk_count or 0),
            "source": "local",
        }
        for course_id, doc_count, chunk_count in rows
    ]
    return {"items": items, "total": len(items), "source": "local"}


@router.get("/courses", summary="我的课程（平台代理，需平台登录态）")
async def platform_courses(
    request: Request,
    identity: Annotated[object, Depends(get_current_user)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=100, ge=1, le=100),
):
    settings = request.app.state.settings
    if not settings.platform_api_base_url.strip():
        raise ExternalServiceError("未配置老师平台地址")
    token = await _platform_token(request, identity.user_id)
    base = settings.platform_api_base_url.rstrip("/")
    result = await request.app.state.http.post(
        f"{base}/eduservice/coursefront/getUsersCourseList/{page}/{page_size}",
        headers={"token": token},
        json={},
    )
    data = _unwrap(result, allow_list=True)
    # 授权列表可能返回关联记录，courseId 才是课程 ID。无法识别的响应不能冒充零授权。
    if isinstance(data, list):
        data = {"items": data}
    raw_items = next((data[k] for k in ("items", "rows", "list", "courses") if k in data), None)
    if not isinstance(raw_items, list):
        raise ExternalServiceError("平台未返回有效的授权课程列表")
    items = []
    try:
        for raw in raw_items:
            if not isinstance(raw, dict):
                raise ValueError
            course_id = raw.get("courseId") or raw.get("course_id") or raw.get("id")
            if not isinstance(course_id, str | int) or isinstance(course_id, bool) or not str(course_id).strip():
                raise ValueError
            items.append(
                {
                    "id": str(course_id),
                    "course_id": str(course_id),
                    "title": raw.get("title") or raw.get("courseTitle") or raw.get("name") or "未命名课程",
                    "cover": raw.get("cover") or raw.get("coverUrl") or "",
                    "subject_id": "" if raw.get("subjectId") is None else str(raw.get("subjectId")),
                    "intro": _strip_html(raw.get("description") or ""),
                    "duration_seconds": int(raw.get("duration") or 0),
                    "lessonCount": int(raw.get("lessonNum") or 0),
                    "price": float(raw.get("price") or 0),
                    "source": "platform",
                }
            )
        total = int(data.get("total", len(items)))
        size = int(data.get("size") or page_size)
        if size < 1 or total < len(items):
            raise ValueError
        pages = int(data.get("pages") or (total + size - 1) // size)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ExternalServiceError("平台授权课程数据格式异常") from exc
    return {
        "items": items, "total": total, "source": "platform",
        "page": page, "page_size": size, "pages": max(1, pages),
    }


@router.get("/catalog", summary="课程中心列表（平台公开课程，匿名可访问）")
async def platform_catalog(
    request: Request,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=200),
    subject_id: str | None = Query(default=None),
):
    """平台公开课程列表。

    刻意**不依赖登录**：`/learning` 与落地页都是游客可见页面，平台
    `getFrontCourseList` 本身也是匿名接口。这里仍走服务端代理，是为了让浏览器
    不直接接触平台域名与报文格式，而不是为了鉴权。
    """
    settings = request.app.state.settings
    if not settings.platform_api_base_url.strip():
        raise ExternalServiceError("未配置老师平台地址")
    base = settings.platform_api_base_url.rstrip("/")
    result = await request.app.state.http.post(
        f"{base}/eduservice/coursefront/getFrontCourseList/{page}/{page_size}/"
        f"{subject_id or 'undefined'}",
        json={},
    )
    data = _unwrap(result)
    raw_items = data.get("items") if isinstance(data, dict) else None
    items = [
        {
            "id": str(raw.get("id")),
            "title": raw.get("title") or raw.get("name") or "未命名课程",
            "cover": raw.get("cover") or raw.get("coverUrl") or "",
            # 保持平台原始字段名，前端 adaptCourse/adaptPlatformCourse 直接复用。
            "description": raw.get("description") or "",
            "duration": raw.get("duration") or 0,
            "lessonNum": raw.get("lessonNum") or 0,
            "subjectId": "" if raw.get("subjectId") is None else str(raw.get("subjectId")),
            "price": raw.get("price") or 0,
        }
        for raw in (raw_items or [])
        if isinstance(raw, dict) and raw.get("id") is not None
    ]
    return {
        "items": items,
        "current": int(data.get("current") or page),
        "size": int(data.get("size") or page_size),
        "total": int(data.get("total") or len(items)),
        "pages": int(data.get("pages") or 1),
        "hasNext": bool(data.get("hasNext")),
        "source": "platform",
    }


@router.get("/courses/{course_id}/videos", summary="课程视频（平台代理）")
async def platform_videos(
    course_id: str,
    request: Request,
    identity: Annotated[object, Depends(get_current_user)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=100, ge=1, le=100),
):
    settings = request.app.state.settings
    if not settings.platform_api_base_url.strip():
        raise ExternalServiceError("未配置老师平台地址")
    token = await _platform_token(request, identity.user_id)
    base = settings.platform_api_base_url.rstrip("/")
    result = await request.app.state.http.post(
        f"{base}/eduvod/video/getFrontVideoList/{course_id}/{page}/{page_size}",
        headers={"token": token},
        json={},
    )
    data = _unwrap(result)
    raw_items = data.get("items") if isinstance(data, dict) else None
    items = []
    for raw in raw_items or []:
        if not isinstance(raw, dict):
            continue
        video_id = raw.get("videoSourceId") or raw.get("videoId") or raw.get("id")
        if not video_id:
            continue
        items.append(
            {
                "video_id": str(video_id),
                "chapter_id": None if raw.get("chapterId") is None else str(raw.get("chapterId")),
                "title": str(raw.get("title") or raw.get("name") or ""),
                "duration_seconds": int(raw.get("duration") or 0),
                "course_document": str(raw.get("courseDocument") or ""),
                "summary": str(raw.get("summary") or ""),
            }
        )
    return {"items": items, "total": len(items), "source": "platform"}


def _strip_html(html: str) -> str:
    """富文本 → 单行纯文本（不引入第三方解析器，转义标签一并去掉）。"""
    import re

    text = re.sub(r"<[^>]*>", " ", str(html or ""))
    return re.sub(r"\s+", " ", text).strip()
