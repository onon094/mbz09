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


class InvalidFilterError(AdminError):
    """筛选参数不合法（如 source 取值非法）。"""


class IndexingUnavailableError(AdminError):
    """向量化能力尚未接入（teaching 领域未提供切块/向量化端口）。"""


class DocumentBusyError(AdminError):
    """文档正在索引中，不能重复触发。"""


class UploadRejectedError(AdminError):
    """上传被拒（类型不符、超出大小、文件名非法等）。"""


class TeachingKbUnavailableError(AdminError):
    """助教知识库接口不可用（网络/5xx）。"""


class FaqVectorRebuildError(AdminError):
    """销售助手 FAQ 向量库重建失败（网络/5xx/部分失败）。"""


class LeadWriteUnavailableError(AdminError):
    """线索写入能力尚未接入（sales 领域未提供管理端口）。"""


class UserInUseError(AdminError):
    """用户仍被业务数据引用，物理删除会破坏审计/业务链。"""
