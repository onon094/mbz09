"""系统配置与运行监控用例（新管理后台「系统配置」「系统监控」页）。

三个硬约束，写在这里避免以后被绕过：
1. **只暴露白名单里的运行参数**：模型 / 向量库等公共配置来自 `.env`，后台只读不改
   （改它们需要重启，且会影响其他领域）；
2. **监控只看不断言**：异常只展示，不自动告警（需求 §8.6.3.3）；
3. **没有数据源就如实说没有**：token 用量读的是 shared 侧旁路采集的真实 usage，
   表不可读时返回 `available=false` + 原因，前端显示「暂无数据源」，绝不用假数据凑图表。
"""

from __future__ import annotations

import logging
import time
from collections.abc import Awaitable, Callable
from datetime import datetime, timezone

from ..domain.error import InvalidFilterError
from ..infrastructure.runtime_store import EDITABLE_KEYS, READONLY_KEYS
from .authorize import PERM_CONFIG_READ, PERM_CONFIG_WRITE, PERM_MONITOR_READ, ensure_permission
from .config import AdminConfig

logger = logging.getLogger(__name__)

Probe = Callable[[], Awaitable[str]]


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


# ---------------------------------------------------------------- 系统配置
class GetRuntimeConfig:
    """配置视图：可改项（白名单）+ 只读项（环境变量）。"""

    def __init__(self, store, settings, override_file: str) -> None:
        self._store = store
        self._settings = settings
        self._override_file = override_file

    @property
    def store(self):
        return self._store

    async def execute(self, *, granted: frozenset[str]) -> dict:
        ensure_permission(granted, PERM_CONFIG_READ)
        return self.view()

    def view(self) -> dict:
        return self._view()

    def _view(self) -> dict:
        current = self._store.items()
        admin_config = AdminConfig()
        defaults = {
            "admin.max_upload_bytes": int(
                getattr(self._settings, "admin_max_upload_bytes", None)
                or admin_config.max_upload_bytes
            ),
            "admin.rebuild_timeout_s": int(admin_config.rebuild_timeout_s),
        }
        editable = []
        for key, meta in EDITABLE_KEYS.items():
            value = current.get(key, defaults.get(key))
            editable.append(
                {
                    "key": key,
                    "label": meta["label"],
                    "unit": meta["unit"],
                    "description": meta["description"],
                    "value": value,
                    "editable": True,
                }
            )

        readonly = []
        for name, label, secret, description in READONLY_KEYS:
            value = getattr(self._settings, name, None)
            text = "" if value is None else str(value)
            if secret and text:
                text = text[:6] + "…" if len(text) > 8 else "***"
            # 环境变量名由字段名大写推导（pydantic-settings 的默认映射），
            # 前端「环境变量」列直接展示，少了这个字段页面会崩。
            readonly.append(
                {
                    "key": name.upper(),
                    "label": label,
                    "value": text,
                    "secret": secret,
                    "description": description,
                }
            )

        return {
            "editable": editable,
            "readonly": readonly,
            "override_file": self._override_file,
        }


class UpdateRuntimeConfig:
    """改运行参数：只接受白名单 key + 数值范围校验。"""

    def __init__(self, view: GetRuntimeConfig) -> None:
        self._view = view
        self._store = view.store

    async def execute(self, *, granted: frozenset[str], values: dict) -> dict:
        ensure_permission(granted, PERM_CONFIG_WRITE)
        if not isinstance(values, dict) or not values:
            raise InvalidFilterError("values 不能为空")

        patch: dict[str, int] = {}
        for key, raw in values.items():
            meta = EDITABLE_KEYS.get(key)
            if meta is None:
                raise InvalidFilterError(f"不允许修改的配置项：{key}")
            try:
                number = int(raw)
            except (TypeError, ValueError) as exc:
                raise InvalidFilterError(f"{key} 必须是整数") from exc
            if not meta["minimum"] <= number <= meta["maximum"]:
                raise InvalidFilterError(
                    f"{key} 需在 {meta['minimum']}~{meta['maximum']} 之间"
                )
            patch[key] = number

        self._store.set_items(patch)
        return self._view.view()


# ---------------------------------------------------------------- 系统监控
class HealthCheck:
    """逐项探针：任何一项抛异常都记为该检查项异常，不影响其它项。"""

    def __init__(self, probes: dict[str, Probe]) -> None:
        self._probes = probes

    async def execute(self, *, granted: frozenset[str]) -> dict:
        ensure_permission(granted, PERM_MONITOR_READ)
        checks: list[dict] = []
        for name, probe in self._probes.items():
            started = time.perf_counter()
            try:
                detail = await probe()
                ok = True
            except Exception as exc:  # noqa: BLE001 - 探针失败本身就是要展示的信息
                detail = f"{type(exc).__name__}: {exc}"[:300]
                ok = False
            latency = round((time.perf_counter() - started) * 1000)
            checks.append({"name": name, "ok": ok, "detail": detail, "latency_ms": latency})
        return {
            "all_ok": all(item["ok"] for item in checks),
            "checks": checks,
            "checked_at": _iso_now(),
        }


class KbTasks:
    """知识库构建任务：代理助教 /kb/status，把文档列表当「任务」展示。"""

    def __init__(self, teaching_kb) -> None:
        self._kb = teaching_kb

    async def execute(self, *, granted: frozenset[str]) -> dict:
        ensure_permission(granted, PERM_MONITOR_READ)
        try:
            status = await self._kb.status(None)
        except Exception:  # noqa: BLE001 - 助教没起时前端应显示「暂无数据源」
            return {
                "source_available": False,
                "is_rebuilding": False,
                "total_documents": 0,
                "ready_documents": 0,
                "indexing_documents": 0,
                "failed_documents": 0,
                "tasks": [],
            }
        documents = status.get("documents") if isinstance(status, dict) else None
        tasks = [item for item in (documents or []) if isinstance(item, dict)]
        return {
            "source_available": True,
            "is_rebuilding": bool(status.get("is_rebuilding")),
            "total_documents": int(status.get("total_documents") or 0),
            "ready_documents": int(status.get("ready_documents") or 0),
            "indexing_documents": int(status.get("indexing_documents") or 0),
            "failed_documents": int(status.get("failed_documents") or 0),
            "tasks": tasks,
        }


class TokenUsage:
    """token 用量：按天聚合 `llm_token_usage`（shared 侧旁路采集的真实 usage）。

    表不存在（迁移未执行）等读不出来的情况，仍然如实返回「无数据源」+ 原因，
    不用空数组假装 0 消耗。
    """

    def __init__(self, usage) -> None:
        self._usage = usage

    async def execute(self, *, granted: frozenset[str], days: int = 7) -> dict:
        ensure_permission(granted, PERM_MONITOR_READ)
        if days < 1 or days > 90:
            raise InvalidFilterError("days 需在 1~90 之间")
        try:
            rows = await self._usage.daily_totals(days=days)
        except Exception:  # noqa: BLE001 - 统计是旁路，读不到只降级展示
            logger.warning("token_usage_unavailable", exc_info=True)
            return {
                "available": False,
                "reason": "用量表不可读：请确认已执行 alembic upgrade head（llm_token_usage）",
                "data": [],
            }
        return {"available": True, "reason": None, "data": rows}
