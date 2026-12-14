"""LLM 用量旁路采集：把每次调用返回的真实 `usage` 落一行明细。

三条硬规矩：
1. **只记上游真实返回的 usage**，字段缺失就记 0，绝不按字数估算、绝不造数；
2. **落库失败不影响主流程**：统计是旁路，写不进去只记一条 warning；
3. **不跨事件循环复用连接池**：有事件循环时用共享会话工厂，同步脚本另起线程
   和独立引擎（aiosqlite 的连接绑定 loop，混用会报 Event loop is closed）。
"""

from __future__ import annotations

import asyncio
import logging
import os
import threading
from typing import Any

logger = logging.getLogger(__name__)

#: 环境变量开关：`LLM_USAGE_RECORDING=0` 可整体关闭采集（压测 / 演示时用）。
_ENV_SWITCH = "LLM_USAGE_RECORDING"
_DISABLED_VALUES = {"0", "false", "off", "no"}


def recording_enabled() -> bool:
    return os.getenv(_ENV_SWITCH, "1").strip().lower() not in _DISABLED_VALUES


def _token_count(usage: Any, name: str) -> int:
    value = getattr(usage, name, None)
    if value is None:
        return 0
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return 0


def usage_payload(
    response: Any, *, model: str, source: str = "unspecified", kind: str = "chat"
) -> dict[str, Any] | None:
    """把上游响应的 usage 归一成一行明细；没有 usage 或全是 0 时返回 None。"""
    usage = getattr(response, "usage", None)
    if usage is None:
        return None
    prompt = _token_count(usage, "prompt_tokens")
    completion = _token_count(usage, "completion_tokens")
    total = _token_count(usage, "total_tokens") or prompt + completion
    if prompt == 0 and completion == 0 and total == 0:
        return None
    return {
        "model": model or "",
        "source": source or "unspecified",
        "kind": kind,
        "prompt_tokens": prompt,
        "completion_tokens": completion,
        "total_tokens": total,
    }


async def _persist(payload: dict[str, Any], factory) -> None:
    from shared.infrastructure.db.models.llm_usage import LlmTokenUsage

    async with factory() as session:
        session.add(LlmTokenUsage(**payload))
        await session.commit()


async def _persist_shared(payload: dict[str, Any]) -> None:
    from shared.infrastructure.db.session import get_session_factory

    await _persist(payload, get_session_factory())


async def _persist_isolated(payload: dict[str, Any]) -> None:
    """同步脚本用：自带引擎，避免复用绑定在别处事件循环上的连接池。"""
    from sqlalchemy.ext.asyncio import async_sessionmaker

    from shared.infrastructure.config.settings import get_settings
    from shared.infrastructure.db.session import create_engine

    engine = create_engine(get_settings())
    try:
        factory = async_sessionmaker(engine, expire_on_commit=False)
        await _persist(payload, factory)
    finally:
        await engine.dispose()


def _log_failure(task: asyncio.Task) -> None:
    if task.cancelled():
        return
    error = task.exception()
    if error is not None:
        logger.warning("llm_usage_record_failed", extra={"error": type(error).__name__})


def _in_thread(payload: dict[str, Any]) -> None:
    try:
        asyncio.run(_persist_isolated(payload))
    except Exception as error:  # noqa: BLE001 - 旁路失败不能影响调用方
        logger.warning("llm_usage_record_failed", extra={"error": type(error).__name__})


def record_usage(payload: dict[str, Any] | None) -> None:
    """立即返回，落库异步进行。"""
    if payload is None or not recording_enabled():
        return
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        threading.Thread(target=_in_thread, args=(payload,), daemon=True).start()
        return
    loop.create_task(_persist_shared(payload)).add_done_callback(_log_failure)


def record_response_usage(
    response: Any, *, model: str, source: str = "unspecified", kind: str = "chat"
) -> None:
    record_usage(usage_payload(response, model=model, source=source, kind=kind))
