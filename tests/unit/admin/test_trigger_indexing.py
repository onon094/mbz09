"""FR-031 向量化触发用例测试。"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

import pytest

from contexts.admin_console.application.authorize import PERM_DOCUMENT_INDEX
from contexts.admin_console.application.trigger_indexing import TriggerIndexing
from contexts.admin_console.domain.error import (
    DocumentBusyError,
    IndexingUnavailableError,
    NotFoundError,
    PermissionDeniedError,
)
from contexts.admin_console.domain.models import DocumentSummary

NOW = datetime(2026, 12, 12, 8, 0, tzinfo=timezone.utc)


def _doc(status: str = "pending") -> DocumentSummary:
    return DocumentSummary(
        document_id="doc1",
        course_id="c1",
        title="Python 基础",
        file_type="md",
        version=1,
        status=status,
        chunk_count=0,
        indexed_at=None,
        error_message=None,
        created_at=NOW,
        updated_at=NOW,
    )


class FakeDocumentRepo:
    def __init__(self, doc: DocumentSummary | None) -> None:
        self._doc = doc

    async def list_documents(self, **kwargs):
        return ([self._doc] if self._doc else []), (1 if self._doc else 0)

    async def get_document(self, document_id):
        return self._doc


class RecordingIndexing:
    def __init__(self, fail: bool = False) -> None:
        self.calls: list = []
        self.fail = fail

    async def trigger_indexing(self, document_id=None):
        if self.fail:
            raise IndexingUnavailableError("teaching 端口未实现")
        self.calls.append(document_id)


def test_trigger_requires_permission() -> None:
    with pytest.raises(PermissionDeniedError):
        asyncio.run(
            TriggerIndexing(FakeDocumentRepo(_doc()), RecordingIndexing()).execute(
                granted=frozenset(), document_id="doc1"
            )
        )


def test_trigger_single_document() -> None:
    indexing = RecordingIndexing()
    result = asyncio.run(
        TriggerIndexing(FakeDocumentRepo(_doc()), indexing).execute(
            granted=frozenset({PERM_DOCUMENT_INDEX}), document_id="doc1"
        )
    )
    assert result is not None and result.document_id == "doc1"
    assert indexing.calls == ["doc1"]


def test_trigger_all_documents() -> None:
    indexing = RecordingIndexing()
    result = asyncio.run(
        TriggerIndexing(FakeDocumentRepo(_doc()), indexing).execute(
            granted=frozenset({PERM_DOCUMENT_INDEX}), document_id=None
        )
    )
    assert result is None
    assert indexing.calls == [None]


def test_trigger_unknown_document() -> None:
    with pytest.raises(NotFoundError):
        asyncio.run(
            TriggerIndexing(FakeDocumentRepo(None), RecordingIndexing()).execute(
                granted=frozenset({PERM_DOCUMENT_INDEX}), document_id="nope"
            )
        )


def test_trigger_rejects_document_already_indexing() -> None:
    with pytest.raises(DocumentBusyError):
        asyncio.run(
            TriggerIndexing(FakeDocumentRepo(_doc("indexing")), RecordingIndexing()).execute(
                granted=frozenset({PERM_DOCUMENT_INDEX}), document_id="doc1"
            )
        )


def test_unavailable_port_propagates() -> None:
    """teaching 未提供端口时抛异常，由接口层转 503。"""
    with pytest.raises(IndexingUnavailableError):
        asyncio.run(
            TriggerIndexing(FakeDocumentRepo(_doc()), RecordingIndexing(fail=True)).execute(
                granted=frozenset({PERM_DOCUMENT_INDEX}), document_id="doc1"
            )
        )
