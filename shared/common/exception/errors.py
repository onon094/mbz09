"""业务异常基类与常用子类。

约定：
- 错误码 UPPER_SNAKE_CASE，前端按 code 做分支，不解析 message。
- message 面向终端用户，可直接展示。
"""


class AppError(Exception):
    """所有可预期业务异常的基类。"""

    status_code: int = 400
    code: str = "APP_ERROR"
    message: str = "请求处理失败"

    def __init__(
        self, message: str | None = None, *, code: str | None = None, details: dict | None = None
    ):
        self.message = message or self.message
        self.code = code or self.code
        self.details = details or {}
        super().__init__(self.message)


class ValidationError(AppError):
    status_code = 422
    code = "VALIDATION_ERROR"
    message = "参数校验失败"


class NotFoundError(AppError):
    status_code = 404
    code = "NOT_FOUND"
    message = "资源不存在"


class ConflictError(AppError):
    status_code = 409
    code = "CONFLICT"
    message = "资源状态冲突"


class UnauthorizedError(AppError):
    status_code = 401
    code = "UNAUTHORIZED"
    message = "未登录或登录已失效"


class PlatformSessionError(AppError):
    """老师平台会话失效。

    与本站登录失效（UNAUTHORIZED）严格区分：本站 JWT 仍然有效，只是服务端缓存的
    平台 token 过期/缺失，用户重新走一次平台登录即可。前端据此提示「平台登录已过期」，
    不能把本站会话一起清掉，否则会把一个下游失败升级成整站登出。
    """

    status_code = 401
    code = "PLATFORM_SESSION_EXPIRED"
    message = "老师平台登录状态已失效，请重新登录"


class ForbiddenError(AppError):
    status_code = 403
    code = "FORBIDDEN"
    message = "无权访问该资源"


class UpstreamError(AppError):
    """下游依赖（LLM、第三方服务）失败。"""

    status_code = 502
    code = "UPSTREAM_ERROR"
    message = "依赖服务暂时不可用"


class BusinessError(AppError):
    """Generic business base; concrete domain codes belong to their owner."""


class RateLimitError(AppError):
    status_code = 429
    code = "RATE_LIMITED"
    message = "请求过于频繁"


class DatabaseError(AppError):
    status_code = 503
    code = "DATABASE_ERROR"
    message = "数据库暂时不可用"


class CacheError(UpstreamError):
    code = "CACHE_ERROR"
    message = "缓存服务暂时不可用"


class LLMError(UpstreamError):
    message = "模型服务暂时不可用"


class LLMTimeoutError(LLMError):
    message = "模型服务请求超时"


class LLMOutputError(LLMError):
    message = "模型输出格式无效"


class ToolExecutionError(AppError):
    code = "TOOL_EXECUTION_ERROR"
    message = "工具执行失败"


# Compatibility aliases, rather than parallel exception hierarchies.
AuthenticationError = UnauthorizedError
PermissionDeniedError = ForbiddenError
ResourceNotFoundError = NotFoundError
ExternalServiceError = UpstreamError
