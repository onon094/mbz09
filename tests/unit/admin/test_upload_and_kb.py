"""FR-030/031 上传与知识库用例测试（全部用假 HTTP / 假存储，不连外部）。"""

from __future__ import annotations

import asyncio

import pytest

from contexts.admin_console.application.authorize import (
    PERM_DOCUMENT_INDEX,
    PERM_DOCUMENT_READ,
)
from contexts.admin_console.application.config import AdminConfig
from contexts.admin_console.application.kb import GetKbStatus, RebuildKnowledgeBase
from contexts.admin_console.application.upload_document import UploadDocument
from contexts.admin_console.domain.error import (
    DocumentBusyError,
    NotFoundError,
    PermissionDeniedError,
    UploadRejectedError,
)
from contexts.admin_console.infrastructure.document_storage import (
    sanitize_course_id,
    sanitize_filename,
)
from contexts.admin_console.interface.schemas import KbStatusOut

CONFIG = AdminConfig(max_upload_bytes=1024)


class FakeStorage:
    def __init__(self) -> None:
        self.saved: list[tuple] = []

    async def save(self, *, course_id, filename, content):
        self.saved.append((course_id, filename, len(content)))
        return f"{course_id}/{filename}", len(content)


class FakeKb:
    def __init__(self, *, status=None, rebuild=None, error: Exception | None = None):
        self._status = status or {}
        self._rebuild = rebuild or {"processed": 1, "skipped": 0, "failed": 0, "total_chunks": 10}
        self._error = error
        self.rebuild_calls: list[dict] = []

    async def status(self, course_id=None):
        if self._error:
            raise self._error
        return self._status

    async def rebuild(self, *, course_id=None, targets=None, force=False):
        if self._error:
            raise self._error
        self.rebuild_calls.append({"course_id": course_id, "targets": targets, "force": force})
        return self._rebuild


# ---------------------------------------------------------------- 文件名安全
@pytest.mark.parametrize(
    "raw",
    ["../../etc/evil.md", "a/b/../c.md", "C:\\temp\\x.md"],
)
def test_filename_is_reduced_to_basename(raw: str) -> None:
    cleaned = sanitize_filename(raw)
    assert "/" not in cleaned and "\\" not in cleaned and ".." not in cleaned


def test_filename_rejects_non_md() -> None:
    with pytest.raises(UploadRejectedError):
        sanitize_filename("课件.pdf")


def test_filename_rejects_empty() -> None:
    with pytest.raises(UploadRejectedError):
        sanitize_filename("   ")


def test_course_id_is_sanitized() -> None:
    assert sanitize_course_id("../evil") == "___evil"


# ---------------------------------------------------------------- 上传
def test_upload_requires_permission() -> None:
    with pytest.raises(PermissionDeniedError):
        asyncio.run(
            UploadDocument(FakeStorage(), FakeKb(), CONFIG).execute(
                granted=frozenset(),
                course_id="c1",
                filename="a.md",
                content=b"# hi",
            )
        )


def test_upload_rejects_empty_content() -> None:
    with pytest.raises(UploadRejectedError):
        asyncio.run(
            UploadDocument(FakeStorage(), FakeKb(), CONFIG).execute(
                granted=frozenset({PERM_DOCUMENT_INDEX}),
                course_id="c1",
                filename="a.md",
                content=b"",
            )
        )


def test_upload_rejects_oversize() -> None:
    with pytest.raises(UploadRejectedError):
        asyncio.run(
            UploadDocument(FakeStorage(), FakeKb(), CONFIG).execute(
                granted=frozenset({PERM_DOCUMENT_INDEX}),
                course_id="c1",
                filename="a.md",
                content=b"x" * 2048,
            )
        )


def test_upload_saves_file_and_triggers_rebuild() -> None:
    storage, kb = FakeStorage(), FakeKb()
    uploaded, rebuild = asyncio.run(
        UploadDocument(storage, kb, CONFIG).execute(
            granted=frozenset({PERM_DOCUMENT_INDEX}),
            course_id="course_1",
            filename="00_知识图谱.md",
            content=b"# title\n<!-- page: 1 -->",
            title="知识图谱",
        )
    )
    assert uploaded.file_path == "course_1/00_知识图谱.md"
    assert uploaded.title == "知识图谱"
    assert storage.saved[0][0] == "course_1"
    call = kb.rebuild_calls[0]
    assert call["force"] is False
    assert call["targets"][0]["file_path"] == "course_1/00_知识图谱.md"
    assert call["targets"][0]["file_type"] == "md"
    assert rebuild.processed == 1


def test_upload_defaults_title_to_filename() -> None:
    uploaded, _ = asyncio.run(
        UploadDocument(FakeStorage(), FakeKb(), CONFIG).execute(
            granted=frozenset({PERM_DOCUMENT_INDEX}),
            course_id="c1",
            filename="a.md",
            content=b"# x",
        )
    )
    assert uploaded.title == "a.md"


# ---------------------------------------------------------------- 状态
def test_kb_status_requires_permission() -> None:
    with pytest.raises(PermissionDeniedError):
        asyncio.run(GetKbStatus(FakeKb()).execute(granted=frozenset()))


def test_kb_status_maps_fields() -> None:
    kb = FakeKb(
        status={
            "is_rebuilding": True,
            "total_documents": 2,
            "ready_documents": 1,
            "indexing_documents": 1,
            "failed_documents": 0,
            "pending_documents": 0,
            "total_chunks": 119,
            "documents": [{"document_id": "d1"}],
        }
    )
    status = asyncio.run(
        GetKbStatus(kb).execute(granted=frozenset({PERM_DOCUMENT_READ}))
    )
    assert status.is_rebuilding is True
    assert status.total_chunks == 119
    assert len(status.documents) == 1


def test_kb_status_missing_fields_default_to_zero() -> None:
    status = asyncio.run(
        GetKbStatus(FakeKb(status={})).execute(granted=frozenset({PERM_DOCUMENT_READ}))
    )
    assert status.total_documents == 0
    assert status.is_rebuilding is False


def test_kb_status_response_exposes_source_available() -> None:
    # 新后台课件页用 source_available 判断是否展示知识库指标卡；缺失时永远只显示「暂无数据源」。
    response = KbStatusOut(
        is_rebuilding=False,
        total_documents=0,
        ready_documents=0,
        indexing_documents=0,
        failed_documents=0,
        pending_documents=0,
        total_chunks=0,
    )
    assert response.model_dump()["source_available"] is True


# ---------------------------------------------------------------- 重建
def test_rebuild_requires_permission() -> None:
    with pytest.raises(PermissionDeniedError):
        asyncio.run(RebuildKnowledgeBase(FakeKb()).execute(granted=frozenset()))


def test_rebuild_passes_course_and_force() -> None:
    kb = FakeKb()
    result = asyncio.run(
        RebuildKnowledgeBase(kb).execute(
            granted=frozenset({PERM_DOCUMENT_INDEX}), course_id="c1", force=True
        )
    )
    assert kb.rebuild_calls[0] == {"course_id": "c1", "targets": None, "force": True}
    assert result.total_chunks == 10


def test_rebuild_conflict_propagates() -> None:
    kb = FakeKb(error=DocumentBusyError("正在构建"))
    with pytest.raises(DocumentBusyError):
        asyncio.run(
            RebuildKnowledgeBase(kb).execute(granted=frozenset({PERM_DOCUMENT_INDEX}))
        )


def test_rebuild_not_found_propagates() -> None:
    kb = FakeKb(error=NotFoundError("文件不存在"))
    with pytest.raises(NotFoundError):
        asyncio.run(
            RebuildKnowledgeBase(kb).execute(
                granted=frozenset({PERM_DOCUMENT_INDEX}), course_id="c1"
            )
        )
