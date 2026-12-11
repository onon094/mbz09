"""管理后台应用层。

本期只实现已有表 + 已有领域能力支撑的部分：
线索读取、意向跟进（经 LeadWritePort）。
会话/题目/课程/登录因缺少端口或未冻结，暂不实现，见 PR 待裁决项。
"""

from .leads import AddFollowUp, GetLead, ListLeads

__all__ = ["ListLeads", "GetLead", "AddFollowUp"]
