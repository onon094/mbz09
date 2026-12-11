"""可观测性：结构化日志、请求指标、链路追踪。"""

from shared.infrastructure.observability.logging import configure_logging, get_logger

__all__ = ["configure_logging", "get_logger"]
