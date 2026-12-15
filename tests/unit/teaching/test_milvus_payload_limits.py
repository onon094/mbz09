"""回归：Milvus VARCHAR 字段按 UTF-8 字节校验，多字节中文内容写入前必须安全截断。"""

import json

from contexts.teaching_assistant.domain.models import DocumentChunk
from contexts.teaching_assistant.infrastructure.milvus_chunk_store import (
    MilvusChunkStore,
    _fit_heading_path,
    _fit_utf8,
)


class _CollectingClient:
    """记录 upsert 入参的假 MilvusClient；集合已存在时跳过建表逻辑。"""

    def __init__(self) -> None:
        self.rows: list[dict] = []

    def has_collection(self, collection_name: str) -> bool:
        return True

    def upsert(self, *, collection_name: str, data: list[dict]) -> None:
        self.rows.extend(data)


def test_fit_utf8_never_exceeds_byte_limit_for_chinese():
    text = "中" * 1000

    fitted = _fit_utf8(text, 250)

    assert len(fitted.encode("utf-8")) <= 250
    assert fitted == "中" * 83
    assert "\ufffd" not in fitted


def test_fit_heading_path_truncates_valid_json_by_bytes():
    parts = ("第一章",) + tuple(f"第{index}节" + "长" * 80 for index in range(10))

    serialized = _fit_heading_path(parts)

    assert len(serialized.encode("utf-8")) <= 1000
    parsed = json.loads(serialized)
    assert isinstance(parsed, list)
    assert parsed == list(parts[: len(parsed)])
    assert len(parsed) < len(parts)


def test_upsert_payload_respects_milvus_varchar_limits():
    chunk = DocumentChunk(
        chunk_id="chunk-1",
        document_id="doc-1",
        document_title="中文标题" * 100,
        document_version=1,
        course_id="course-1",
        chapter_id="chapter-1",
        content="正文" * 5000,
        heading_path=("第一章",) + tuple(f"第{index}节" + "长" * 80 for index in range(10)),
        reader_anchor="锚点" * 300,
        page_number=1,
    )
    client = _CollectingClient()
    store = MilvusChunkStore(connection=object(), collection_name="teaching_assistant_chunks")

    store._upsert_sync(client, [chunk], [[0.1, 0.2, 0.3]])

    row = client.rows[0]
    assert len(row["content"].encode("utf-8")) <= 8000
    assert len(row["document_title"].encode("utf-8")) <= 250
    assert len(row["heading_path"].encode("utf-8")) <= 1000
    assert len(row["reader_anchor"].encode("utf-8")) <= 250
    assert json.loads(row["heading_path"])[0] == "第一章"
