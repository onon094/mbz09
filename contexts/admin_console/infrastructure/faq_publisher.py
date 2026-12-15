"""FAQ 发布器：把 sales_faq 表导出为销售助手可检索的 Markdown，并可触发向量库重建。

为什么需要「发布」这一步，而不是让销售助手直接查库：
- 销售助手的 FAQ 检索使用 Milvus `sales_faq` 集合，后台修改数据库不会自动进向量库；
- 发布时先原子写 `faq.md`，再调用销售助手的 `POST /sales/faqs/rebuild` 把最新词条
  向量化写入 `sales_faq`（FR-032 的「重建后即时生效」）。

因此链路是：
    POST /admin/faqs/rebuild
        → 读 sales_faq(status=active)
        → 原子写 contexts/sales_assistant/data/faq.md
        → 写同名 .state.json（revision / 条目数 / 字符数 / 时间）
        → 通过 FaqVectorRebuildPort 调销售助手重建 sales_faq
        → 向量重建成功后才 bump published_rev 并写审计

写入采用「临时文件 + os.replace」，避免销售助手读到半截文件。
"""

from __future__ import annotations

import json
import os
import tempfile
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path

from ..domain.models import FaqItem
from ..domain.ports import FaqVectorRebuildPort

_TMP_SUFFIX = ".tmp"


def render_markdown(entries: Sequence[FaqItem]) -> str:
    """按 LocalFaqRetriever 的解析规则渲染 Markdown。"""
    blocks: list[str] = ["# 销售助手 FAQ（由后台自动发布，请勿手工编辑）\n"]
    for entry in entries:
        blocks.append(f"### {entry.question.strip()}")
        if entry.keywords.strip():
            blocks.append(f"关键词：{entry.keywords.strip()}")
        blocks.append(entry.answer.strip())
        blocks.append("")  # 条目之间空行
    return "\n".join(blocks).rstrip() + "\n"


class MarkdownFaqPublisher:
    def __init__(
        self,
        target_path: str | Path,
        *,
        vector_rebuild: FaqVectorRebuildPort | None = None,
    ) -> None:
        self._target = Path(target_path)
        self._vector_rebuild = vector_rebuild

    @property
    def target_path(self) -> str:
        return str(self._target)

    async def rebuild_vector(self) -> dict | None:
        """按当前 faq.md 触发销售助手 sales_faq 向量重建。

        未装配重建能力（如单测直接构造本类）时返回 None，保持向后兼容。
        """
        if self._vector_rebuild is None:
            return None
        return await self._vector_rebuild.rebuild()

    def publish(self, entries: Sequence[FaqItem], *, revision: int) -> tuple[str, int]:
        content = render_markdown(entries)
        self._target.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(
            dir=str(self._target.parent), prefix=self._target.name, suffix=_TMP_SUFFIX
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(content)
            os.replace(tmp_name, self._target)
        except BaseException:
            Path(tmp_name).unlink(missing_ok=True)
            raise

        state = {
            "revision": revision,
            "entries": len(entries),
            "chars": len(content),
            "published_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        }
        state_path = self._state_path()
        state_path.write_text(
            json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return str(self._target), len(content)

    def _state_path(self) -> Path:
        return self._target.with_suffix(self._target.suffix + ".state.json")

    def read_state(self) -> dict:
        state_path = self._state_path()
        if not state_path.is_file():
            return {}
        try:
            return json.loads(state_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
