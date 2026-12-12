"""管理后台应用配置。

课件根目录必须与助教的 `TA_DOCS_ROOT` 保持一致（默认 uploads/teaching/docs），
否则 rebuild 会因 file_path 越界返回 403。
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class AdminConfig:
    #: 分页默认值与上限
    default_page_size: int = 20
    max_page_size: int = 100

    #: 课件落盘根目录（对齐 teaching 的 TA_DOCS_ROOT）
    docs_root: str = field(
        default_factory=lambda: os.getenv("ADMIN_DOCS_ROOT", "uploads/teaching/docs")
    )

    #: 单文件大小上限（默认 5MB）
    max_upload_bytes: int = field(
        default_factory=lambda: int(os.getenv("ADMIN_MAX_UPLOAD_BYTES", str(5 * 1024 * 1024)))
    )

    #: 助教服务地址（同进程部署时默认本机）
    teaching_base_url: str = field(
        default_factory=lambda: os.getenv("ADMIN_TEACHING_BASE_URL", "http://127.0.0.1:8000")
    )

    #: 调 rebuild 的超时（秒）——重建可能较久
    rebuild_timeout_s: float = field(
        default_factory=lambda: float(os.getenv("ADMIN_REBUILD_TIMEOUT_S", "120"))
    )


DEFAULT_CONFIG = AdminConfig()
