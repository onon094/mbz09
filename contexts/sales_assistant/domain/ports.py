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
    remark: str | None = None       # 备注（本轮原话，便于老师回看）
    source: str = "sales"           # 来源，固定 sales
    #: 是否已挂接 VIP 报到流程：True 成功 / False 失败 / None 尚未上报。
    vip_registered: bool | None = None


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

    有两个实现：本地确定性检索（faq_retriever.LocalFaqRetriever）和向量检索
    （vector_faq_retriever.VectorFaqRetriever），通过 AsyncLocalFaqRetriever 统一成
    异步端口。向量检索需要发起 embedding 网络调用，所以本端口是异步的。
    """

    async def search(self, question: str, top_k: int = 3) -> list[FaqEntry]: ...


class VipReportPort(Protocol):
    """VIP 上报：留资后把线索推给现有 VIP 报到流程（当前 Fake 只打日志）。"""

    async def report(self, lead: Lead) -> None: ...


class LeadRepositoryPort(Protocol):
    """线索仓储：把线索写入 crm_lead 表，返回线索 id。"""

    async def save(self, lead: Lead) -> str: ...

    async def update_vip_status(self, lead_id: str, registered: bool) -> None: ...
    # 上报 VIP 的结果回写到 crm_lead.vip_registered（True/False）


class ConversationRepositoryPort(Protocol):
    """会话仓储：把每轮问答写进 conversation_message（source=sales）。"""

    async def append_message(self, *, role: str, message: str, conversation_id: str) -> str | None: ...
    # 返回 message_id（落库成功时），供响应体回报「本轮已落库」

    async def list_user_messages(self, conversation_id: str) -> list[str]: ...
    # 读这个会话里用户说过的所有话（role=user），用于“状态失忆时恢复”用

    async def list_recent_messages(self, conversation_id: str, limit: int = 6) -> list[dict]: ...
    # 读最近若干轮对话（含 user/assistant），给意图识别与话术生成提供上下文
