"""self_practice 模块私有异常。

本文件属于 domain 层，只继承公共 ``AppError`` 体系，不定义第二套全局响应。
错误码与状态码必须与设计说明书 §11.7 一致；Router 不捕获这些异常，由公共
``api/handlers.py`` 统一转换为 ``{code, message, details, request_id}``。
"""

from shared.common.exception.errors import BusinessError


class QuotaExceededError(BusinessError):
    """当日练习/考试次数已用完。

    状态码 429，前端按 ``QUOTA_EXCEEDED`` 分支提示次日再来；出题成功即消耗额度，
    中途退出或判分失败都不退还。
    """

    status_code = 429
    code = "QUOTA_EXCEEDED"
    message = "今日练习次数已用完"


class CourseContentUnavailable(BusinessError):
    """课程素材不可用（真实接口失败且未开启回退，或快照缺失/损坏）。"""

    status_code = 502
    code = "COURSE_CONTENT_UNAVAILABLE"
    message = "课程内容暂时不可用"


class PracticeUnavailableError(BusinessError):
    """practice 模块尚未由公共装配注入 PracticeService。

    api 未装配时 Router 返回 503，明确提示不静默降级；装配步骤见模块 README 与
    PR 说明（协调项 C1）。
    """

    status_code = 503
    code = "PRACTICE_UNAVAILABLE"
    message = "practice 模块尚未装配，请联系集成负责人"
