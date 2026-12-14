"""课件 Markdown 原文与章节锚点目录读取服务（供溯源跳转使用）。"""

from typing import Any

from contexts.teaching_assistant.domain.chunking import extract_anchors
from contexts.teaching_assistant.domain.ports import (
    CoursePermissionPort,
    DocumentContentPort,
    DocumentRepositoryPort,
)
from shared.common.exception.errors import ForbiddenError, NotFoundError


class DocumentService:
    """按课程权限校验后返回课件 Markdown 正文与锚点。"""

    def __init__(
        self,
        *,
        course_permission: CoursePermissionPort,
        document_repo: DocumentRepositoryPort,
        document_content: DocumentContentPort,
    ) -> None:
        self._course_permission = course_permission
        self._document_repo = document_repo
        self._document_content = document_content

    async def get_document_content(
        self,
        *,
        user_id: str,
        document_id: str,
        auth_context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        doc = await self._document_repo.get_by_id(document_id)
        if doc is None:
            raise NotFoundError("课件文档不存在")

        try:
            allowed = await self._course_permission.has_course_access(
                user_id, doc.course_id, auth_context=auth_context
            )
        except Exception as exc:
            raise ForbiddenError("暂时无法确认您的课程访问权限，请稍后重试") from exc
        if not allowed:
            raise ForbiddenError("您暂无权查看该课程的课件内容")

        content_md = await self._document_content.read_markdown(doc.file_path)
        anchors = [item.to_dict() for item in extract_anchors(content_md)]
        return {
            "document_id": doc.document_id,
            "document_title": doc.title,
            "document_version": doc.version,
            "course_id": doc.course_id,
            "content_md": content_md,
            "anchors": anchors,
        }
