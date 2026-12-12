"""基础设施层：用 shared 的只读 ORM 实现查询端口。

约定：
- 只读，不写任何业务表（AGENTS.md §4）
- 口径集中在本文件（grading_status='graded'），不散落到用例
"""

from . import repository  # noqa: F401
