"""管理后台应用配置。

课件根目录必须与助教的 `TA_DOCS_ROOT` 保持一致，否则 rebuild 会因 file_path
越界返回 403（本地实测过：后台写 `uploads/teaching/docs`、助教读 `docs`，
上传成功但重建报「课件 Markdown 文件不存在」）。
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import dotenv_values

_FILE_VALUES: dict[str, str] = {}


def _env(name: str, default: str = "") -> str:
    """先看进程环境，再看仓库根 `.env`。

    pydantic Settings 只解析自己声明的字段，`ADMIN_DOCS_ROOT` 这类模块私有变量
    不会进入 os.environ，因此这里补读一次 .env，保证与 TA_DOCS_ROOT 同源。
    """
    value = os.getenv(name)
    if value not in (None, ""):
        return value
    if not _FILE_VALUES:
        path = Path.cwd() / ".env"
        if path.is_file():
            _FILE_VALUES.update(
                {k: v for k, v in dotenv_values(path).items() if v is not None}
            )
    return _FILE_VALUES.get(name, default)


@dataclass(frozen=True)
class AdminConfig:
    #: 分页默认值与上限
    default_page_size: int = 20
    max_page_size: int = 100

    #: 课件落盘根目录（对齐 teaching 的 TA_DOCS_ROOT）
    docs_root: str = field(default_factory=lambda: _env("ADMIN_DOCS_ROOT", "uploads/teaching/docs"))

    #: 单文件大小上限（默认 5MB）
    max_upload_bytes: int = field(
        default_factory=lambda: int(_env("ADMIN_MAX_UPLOAD_BYTES", str(5 * 1024 * 1024)))
    )

    #: 助教服务地址（同进程部署时默认本机）
    teaching_base_url: str = field(
        default_factory=lambda: _env("ADMIN_TEACHING_BASE_URL", "http://127.0.0.1:8000")
    )

    #: 销售助手服务地址（同进程部署时默认本机；未单独配置时沿用 API 地址）
    sales_base_url: str = field(
        default_factory=lambda: _env(
            "ADMIN_SALES_BASE_URL", _env("ADMIN_TEACHING_BASE_URL", "http://127.0.0.1:8000")
        )
    )

    #: 调 rebuild 的超时（秒）——重建可能较久
    rebuild_timeout_s: float = field(
        default_factory=lambda: float(_env("ADMIN_REBUILD_TIMEOUT_S", "120"))
    )

    #: FAQ 发布目标文件（销售助手按 mtime 热加载此文件）
    sales_faq_path: str = field(
        default_factory=lambda: _env("SALES_FAQ_PATH", "contexts/sales_assistant/data/faq.md")
    )


DEFAULT_CONFIG = AdminConfig()
