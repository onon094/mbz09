"""后台运行期可改项的落地存储（JSON 文件）。

为什么用文件而不是新建表：`sys_*` 只冻结了 4 张身份表，权限码字典与运行参数
没有对应表（数据字典 v0.6 未含 sys_permission / sys_config）。在不动公共迁移的
前提下，后台把「可改的运行参数」和「自定义权限码」落在 `data/admin_runtime.json`，
进程内加锁读写 + 原子替换，语义等价于一张两列的 KV 表。

**限制（已写入修复报告）**：多进程/多实例部署时文件不共享，正式上线应升级为
`sys_config` / `sys_permission` 表；当前单进程 uvicorn 下行为正确。
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any

_DEFAULT_PATH = Path("data/admin_runtime.json")

#: 允许在线修改的运行参数（白名单）：只放真正被业务读取、且改了不会破坏契约的项。
EDITABLE_KEYS: dict[str, dict[str, Any]] = {
    "admin.max_upload_bytes": {
        "label": "课件单文件大小上限",
        "unit": "字节",
        "description": "超过该大小的上传会被拒绝（默认 5MB）",
        "minimum": 1024,
        "maximum": 200 * 1024 * 1024,
    },
    "admin.rebuild_timeout_s": {
        "label": "知识库重建超时",
        "unit": "秒",
        "description": "后台调助教 /kb/rebuild 的等待上限（默认 120 秒）",
        "minimum": 10,
        "maximum": 1800,
    },
}

#: 只读项：直接映射 Settings/环境变量，界面上只展示不修改。
#: 每项为 (settings 字段名, 展示名, 是否敏感, 说明)，说明供后台「系统配置」页展示。
READONLY_KEYS: tuple[tuple[str, str, bool, str], ...] = (
    (
        "platform_api_base_url",
        "老师平台地址（PLATFORM_API_BASE_URL）",
        False,
        "老师平台接口地址，用于登录与课程数据代理",
    ),
    ("llm_model", "对话模型（LLM_MODEL）", False, "对话与学情归因使用的大模型"),
    ("embedding_model", "向量模型（EMBEDDING_MODEL）", False, "课件向量化使用的向量模型"),
    ("milvus_uri", "向量库地址（MILVUS_URI）", True, "Milvus 向量库连接地址（敏感值）"),
    (
        "access_token_expire_minutes",
        "本站 JWT 有效期（分钟）",
        False,
        "本站 JWT 的过期时间",
    ),
    ("api_prefix", "接口前缀（API_PREFIX）", False, "API 路由统一前缀"),
)


class RuntimeStore:
    """极简 KV 存储：`{"items": {...}, "permissions": {...}}`，读多写少。"""

    def __init__(self, path: Path | str | None = None) -> None:
        self._path = Path(path or os.getenv("ADMIN_RUNTIME_FILE") or _DEFAULT_PATH)
        self._lock = threading.Lock()
        self._data: dict[str, Any] | None = None

    # ---------------------------------------------------------------- 基础读写
    def _load(self) -> dict[str, Any]:
        if self._data is not None:
            return self._data
        data: dict[str, Any] = {"items": {}, "permissions": {}}
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                data["items"] = raw.get("items") if isinstance(raw.get("items"), dict) else {}
                data["permissions"] = (
                    raw.get("permissions") if isinstance(raw.get("permissions"), dict) else {}
                )
        except (OSError, ValueError):
            # 文件不存在 / 损坏：当作空配置，不影响启动
            pass
        self._data = data
        return data

    def _flush(self, data: dict[str, Any]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self._path)  # 原子替换，避免读到半个文件

    # ---------------------------------------------------------------- 运行参数
    def get_item(self, key: str) -> Any | None:
        with self._lock:
            return self._load()["items"].get(key)

    def items(self) -> dict[str, Any]:
        with self._lock:
            return dict(self._load()["items"])

    def set_items(self, values: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            data = self._load()
            data["items"].update(values)
            self._flush(data)
            return dict(data["items"])

    # ---------------------------------------------------------------- 权限码字典
    def permissions(self) -> dict[str, Any]:
        with self._lock:
            return json.loads(json.dumps(self._load()["permissions"]))

    def save_permissions(self, permissions: dict[str, Any]) -> None:
        with self._lock:
            data = self._load()
            data["permissions"] = permissions
            self._flush(data)


#: 进程内单例（配置是全局事实，不需要每个请求新建）
STORE = RuntimeStore()
