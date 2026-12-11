"""管理后台应用配置。"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AdminConfig:
    #: 分页默认值与上限（与 shared 的 Page 模型保持一致）
    default_page_size: int = 20
    max_page_size: int = 100
    #: 会话列表预览截断长度
    preview_length: int = 60


DEFAULT_CONFIG = AdminConfig()
