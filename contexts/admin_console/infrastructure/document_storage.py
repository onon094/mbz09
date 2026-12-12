"""课件文件落盘。

安全约束：
1. 只接受 .md
2. 文件名做白名单清洗，拒绝路径分隔符与 ..（防目录穿越）
3. 落盘路径必须位于配置的 docs_root 内（resolve 后再校验）
4. 每个课程一个子目录，避免同名覆盖其它课程的文件
"""

from __future__ import annotations

import re
from pathlib import Path

from ..domain.error import UploadRejectedError

ALLOWED_SUFFIXES = {".md"}
_SAFE_NAME = re.compile(r"[^\w\u4e00-\u9fa5\-.]")
_SAFE_DIR = re.compile(r"[^\w\u4e00-\u9fa5\-]")


def sanitize_filename(filename: str) -> str:
    """只保留基名 + 白名单字符；拒空、拒非 .md。"""
    base = Path(filename.replace("\\", "/")).name.strip()
    if not base or base in {".", ".."}:
        raise UploadRejectedError("文件名不合法")
    if Path(base).suffix.lower() not in ALLOWED_SUFFIXES:
        raise UploadRejectedError("只支持 .md 文件（PDF 需先离线转换为 Markdown）")
    cleaned = _SAFE_NAME.sub("_", base)
    if not cleaned or cleaned.startswith("."):
        raise UploadRejectedError("文件名不合法")
    return cleaned


def sanitize_course_id(course_id: str) -> str:
    cleaned = _SAFE_DIR.sub("_", (course_id or "").strip())
    if not cleaned:
        raise UploadRejectedError("course_id 不能为空")
    return cleaned


class LocalDocumentStorage:
    """把课件写到 docs_root 下的 <course_id>/<filename>。"""

    def __init__(self, root: str) -> None:
        self._root = Path(root).resolve()

    async def save(
        self, *, course_id: str, filename: str, content: bytes
    ) -> tuple[str, int]:
        course_dir = sanitize_course_id(course_id)
        safe_name = sanitize_filename(filename)

        target_dir = (self._root / course_dir).resolve()
        # 防目录穿越：最终路径必须仍在 root 之下
        if self._root != target_dir and self._root not in target_dir.parents:
            raise UploadRejectedError("目标路径越界")

        target = target_dir / safe_name
        target_dir.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        relative = f"{course_dir}/{safe_name}"
        return relative, len(content)
