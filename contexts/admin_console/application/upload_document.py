"""FR-030 课件上传用例。

流程（对齐《组员4后台及学情对接文档》§2.3）：
1. 校验权限与文件（只允许 .md、限大小、文件名清洗）
2. 落盘到助教受控目录 TA_DOCS_ROOT 下
3. 调 /teaching/kb/rebuild，targets 传相对路径（默认 force=false 省 embedding 费用）
4. 返回上传信息 + 重建结果

不写 knowledge_document 表：登记由 teaching 的 rebuild 自己完成。
"""

from __future__ import annotations

from ..domain.error import UploadRejectedError
from ..domain.models import KbRebuildResult, UploadedDocument
from ..domain.ports import DocumentStoragePort, TeachingKbPort
from .authorize import PERM_DOCUMENT_INDEX, ensure_permission
from .config import DEFAULT_CONFIG, AdminConfig


class UploadDocument:
    """上传课件并触发增量重建。"""

    def __init__(
        self,
        storage: DocumentStoragePort,
        kb: TeachingKbPort,
        config: AdminConfig = DEFAULT_CONFIG,
    ) -> None:
        self._storage = storage
        self._kb = kb
        self._config = config

    async def execute(
        self,
        *,
        granted: frozenset[str],
        course_id: str,
        filename: str,
        content: bytes,
        title: str | None = None,
        force: bool = False,
    ) -> tuple[UploadedDocument, KbRebuildResult]:
        ensure_permission(granted, PERM_DOCUMENT_INDEX)

        if not content:
            raise UploadRejectedError("文件内容为空")
        if len(content) > self._config.max_upload_bytes:
            raise UploadRejectedError(
                f"文件超出大小上限（{self._config.max_upload_bytes} 字节）"
            )

        relative_path, size = await self._storage.save(
            course_id=course_id, filename=filename, content=content
        )
        document_title = (title or "").strip() or relative_path.rsplit("/", 1)[-1]

        raw = await self._kb.rebuild(
            course_id=course_id,
            targets=[
                {
                    "course_id": course_id,
                    "title": document_title,
                    "file_path": relative_path,
                    "file_type": "md",
                }
            ],
            force=force,
        )

        uploaded = UploadedDocument(
            course_id=course_id,
            title=document_title,
            file_path=relative_path,
            file_type="md",
            size_bytes=size,
        )
        return uploaded, to_rebuild_result(raw)


def to_rebuild_result(raw: dict) -> KbRebuildResult:
    """把 teaching 的响应转成领域模型（缺字段按 0 处理）。"""
    return KbRebuildResult(
        processed=int(raw.get("processed") or 0),
        skipped=int(raw.get("skipped") or 0),
        failed=int(raw.get("failed") or 0),
        total_chunks=int(raw.get("total_chunks") or 0),
        errors=tuple(raw.get("errors") or ()),
    )
