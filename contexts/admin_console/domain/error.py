"""管理后台领域异常。"""


class AdminError(Exception):
    """管理后台领域异常基类。"""


class PermissionDeniedError(AdminError):
    """缺少所需权限码。"""


class InvalidLeadStatusError(AdminError):
    """线索状态取值非法。"""


class InvalidFollowUpError(AdminError):
    """跟进内容不合法。"""


class NotFoundError(AdminError):
    """对象不存在。"""


class LeadWriteUnavailableError(AdminError):
    """线索写入能力尚未接入（sales 领域未提供管理端口）。"""
