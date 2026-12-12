"""安全读取受控课件根目录下的 Markdown 文件（防止路径穿越）。"""

import asyncio
from pathlib import Path

from shared.common.exception.errors import ForbiddenError, NotFoundError


class LocalMarkdownContentStore:
    """限制只读取 docs_root 目录树内的 .md 文件。"""

    def __init__(self, docs_root: str | Path) -> None:
        self._root = Path(docs_root).expanduser().resolve()

    def _resolve_safe_path(self, file_path: str) -> Path:
        raw = Path(file_path)
        candidate = raw.resolve() if raw.is_absolute() else (self._root / raw).resolve()
        try:
            candidate.relative_to(self._root)
        except ValueError as exc:
            raise ForbiddenError("无权读取课件根目录之外的文件") from exc
        if not candidate.exists() or not candidate.is_file():
            raise NotFoundError("课件 Markdown 文件不存在")
        return candidate

    def _read_sync(self, file_path: str) -> str:
        target = self._resolve_safe_path(file_path)
        return target.read_text(encoding="utf-8")

    async def read_markdown(self, file_path: str) -> str:
        return await asyncio.to_thread(self._read_sync, file_path)
