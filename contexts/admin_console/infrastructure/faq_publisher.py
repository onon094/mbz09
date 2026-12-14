"""FAQ 发布器：把 sales_faq 表导出为销售助手可检索的 Markdown。

为什么需要「发布」这一步，而不是让销售助手直接查库：
- 销售助手的 `FaqRetrieverPort.search()` 是**同步纯函数**，不能 await 数据库；
- 现有实现（`LocalFaqRetriever`）按 `### 问题` + `关键词：…` 解析 Markdown，
  已被单测覆盖；保持这个格式，就等于零售后风险地让后台改动即时生效。

因此链路是：
    POST /admin/faqs/rebuild
        → 读 sales_faq(status=active)
        → 原子写 contexts/sales_assistant/data/faq.md
        → 写同名 .state.json（revision / 条目数 / 字符数 / 时间）
        → LocalFaqRetriever 下次检索发现 mtime 变化后自动重载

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
    def __init__(self, target_path: str | Path) -> None:
        self._target = Path(target_path)

    @property
    def target_path(self) -> str:
        return str(self._target)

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
