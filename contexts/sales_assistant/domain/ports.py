"""端口协议（Ports）：定义销售助手依赖的“外部能力”长什么样，只声明不实现。

为什么要有端口？application 层只认这些接口，不关心具体是谁实现的——
真实课程接口、本地 mock、测试假实现都可以，这叫“依赖倒置”，换实现不用改业务逻辑。
本文件是纯声明，不依赖数据库 / 网络。
"""

from dataclasses import dataclass
from typing import Protocol

# ---------- 领域里的小数据对象 ----------

@dataclass(frozen=True)
class Category:
    """一个课程分类：可以是一级方向，也可以是二级岗位。"""

    id: str
    name: str


@dataclass(frozen=True)
class Course:
    """一门课程。红线：话术只讲名称与核心内容，不报价格 / 课时。"""

    name: str
    intro: str
    cover: str = ""
    duration: str = ""


@dataclass(frozen=True)
class FaqEntry:
    """一条 FAQ（问题 + 答案）。score 是命中分数，越大越相关。"""

    question: str
    answer: str
    score: float = 0.0


@dataclass(frozen=True)
class Lead:
    """一条销售线索（用户留资）。"""

    contact: str                    # 联系方式（手机号或微信，必填）
    phone: str | None = None        # 手机号（是手机号就填这里）
    wechat: str | None = None       # 微信（是微信就填这里）
    category_id: str | None = None  # 意向方向（二级岗位 id）
    name: str | None = None         # 姓氏（客户留资时填的姓氏）
    remark: str | None = None       # 备注
    source: str = "sales"           # 来源，固定 sales


# ---------- 5 个端口 ----------

class CourseCatalogPort(Protocol):
    """课程目录：取一级方向、二级岗位、课程列表。

    真实实现调外部课程接口；开发 / 测试用 mock 或兜底树。
    """

    async def get_level1(self) -> list[Category]: ...

    async def get_level2(self, parent_id: str) -> list[Category]: ...

    async def get_courses(self, level2_id: str) -> list[Course]: ...


class FaqRetrieverPort(Protocol):
    """FAQ 检索：根据问题找最相关的 FAQ 条目。

    当前实现是本地确定性检索 faq.md；以后可换成向量检索。
    因为纯本地计算、不访问数据库 / 网络，所以是同步方法。
    """

    def search(self, question: str, top_k: int = 3) -> list[FaqEntry]: ...


class VipReportPort(Protocol):
    """VIP 上报：留资后把线索推给现有 VIP 报到流程（当前 Fake 只打日志）。"""

    async def report(self, lead: Lead) -> None: ...


class LeadRepositoryPort(Protocol):
    """线索仓储：把线索写入 crm_lead 表，返回线索 id。"""

    async def save(self, lead: Lead) -> str: ...


class ConversationRepositoryPort(Protocol):
    """会话仓储：把每轮问答写进 conversation_message（source=sales）。"""

    async def append_message(self, *, role: str, message: str, conversation_id: str) -> None: ...

    async def list_user_messages(self, conversation_id: str) -> list[str]: ...
    # 读这个会话里用户说过的所有话（role=user），用于“状态失忆时恢复”用
