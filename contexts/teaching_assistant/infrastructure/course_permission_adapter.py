"""外部已购课程权限校验适配器（严格 Fail-Closed：异常或缺少凭证一律拒绝）。"""

from typing import Any

from shared.common.exception.errors import ForbiddenError
from shared.infrastructure.http.client import HTTPClient


def _extract_course_ids(payload: Any) -> set[str]:
    if not isinstance(payload, dict):
        return set()
    data = payload.get("data")
    if isinstance(data, dict):
        rows = data.get("items") or data.get("rows") or data.get("list") or data.get("courses") or []
    elif isinstance(data, list):
        rows = data
    else:
        rows = []
    ids: set[str] = set()
    for row in rows:
        if isinstance(row, dict):
            cid = row.get("courseId") or row.get("course_id") or row.get("id")
            if cid:
                ids.add(str(cid))
    return ids


class MbzCoursePermissionAdapter:
    """对接外部 getUsersCourseList/1/8 校验课程归属；任何未知异常都按拒绝处理。"""

    def __init__(
        self,
        *,
        course_http: HTTPClient,
        course_api_base_url: str,
        enforce_external_permission: bool = True,
        dev_allowed_courses: tuple[str, ...] = (),
    ) -> None:
        self._course_http = course_http
        self._base_url = course_api_base_url.rstrip("/")
        self._enforce = enforce_external_permission
        self._dev_allowed = set(dev_allowed_courses)

    async def has_course_access(
        self,
        user_id: str,
        course_id: str,
        *,
        auth_context: dict[str, Any] | None = None,
    ) -> bool:
        if not user_id:
            return False
        if not self._enforce or course_id in self._dev_allowed:
            return True

        external_token = (auth_context or {}).get("external_token")
        if not external_token or not self._base_url:
            raise ForbiddenError("暂时无法确认您的课程权限，请先完成外部课程授权")

        url = f"{self._base_url}/eduservice/coursefront/getUsersCourseList/1/8"
        body = await self._course_http.post(
            url,
            headers={"token": str(external_token)},
            json={},
        )
        if not isinstance(body, dict) or body.get("success") is False:
            raise ForbiddenError("外部课程权限校验失败")
        owned_ids = _extract_course_ids(body)
        return course_id in owned_ids
