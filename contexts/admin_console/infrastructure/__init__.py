"""基础设施层。

- repository.py：crm_lead 只读 + RBAC 查询（只 flush，不提交）
- uow.py：事务边界（由用例控制）
- lead_write_local.py：线索跟进写入的临时适配器（待 sales 端口）
"""

from . import lead_write_local, repository, uow  # noqa: F401
