"""标识符生成工具。"""

import uuid


def new_id(prefix: str = "") -> str:
    """生成带可选前缀的短 ID，例如 new_id("conv") -> "conv_3f9a1c2b..."。"""
    raw = uuid.uuid4().hex[:12]
    return f"{prefix}_{raw}" if prefix else raw


def new_trace_id() -> str:
    """请求追踪 ID，贯穿日志与下游调用。"""
    return uuid.uuid4().hex


def new_uuid() -> str:
    """v0.5 数据字典要求的 36 位 UUID 字符串。"""
    return str(uuid.uuid4())
