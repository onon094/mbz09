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
class FaqChunk:
    """一条要写进向量库的 FAQ 块（= faq.md 里的一个 ### 条目）。

    faq_id 由问题算出来（sha256），所以同一条 FAQ 每次重建得到同一个 faq_id；
    重建时用它做“更新/删除旧条目”（幂等：重复重建不会越攒越多）。
    """

    faq_id: str
    question: str
    keywords: str
    answer: str


@dataclass(frozen=True)
class FaqRebuildResult:
    """FR-032：一次“重建 sales_faq 向量库”的结果。"""

    collection: str        # 集合名，固定 "sales_faq"
    processed: int         # 成功写入的条数
    skipped: int           # 跳过的条数（问题或答案为空）
    failed: int            # 失败条数（embedding 或写库失败）
    total_chunks: int      # 重建后集合里的总条数
    built_at: str          # 本次构建时间（UTC，ISO 格式）


@dataclass(frozen=True)
class FaqKbStatus:
    """FR-032：向量库集合状态。"""

    collection: str             # 集合名
    chunk_count: int            # 集合里的 chunk 数
    last_built_at: str | None   # 最近一次构建时间（没建过就是 None）
    status: str                 # ready / empty / unavailable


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
    #: 这条线索来自哪次会话（conversation_id）。ZG-04：保存时一起写入，
    #: 后台才能从一条线索反查到「是哪一次对话里留下的联系方式」。
    conversation_id: str | None = None
    #: 是否已挂接 VIP 报到流程：True 成功 / False 失败 / None 尚未上报。
    vip_registered: bool | None = None


# ---------- 5 个端口 ----------

class CourseCatalogPort(Protocol):
    """课程目录：取一级方向、二级岗位、课程列表。

    真实实现调外部课程接口；开发 / 测试用 mock 或兜底树。
    """

    async def get_level1(self) -> list[Category]: ...

    async def get_level2(self, parent_id: str) -> list[Category]: ...

    async def get_courses(
        self, level2_id: str | None = None, level1_id: str | None = None
    ) -> list[Course]:
        """查课程列表。

        为什么有两个参数（FR-002 的要求：“携带二级分类 id 与一级分类 id”）：
        - level2_id：二级岗位的 id。传了它，就只查这个岗位下的课程；
        - level1_id：一级方向的 id。和 level2_id 一起传给接口做一级过滤；
          如果只传 level1_id（level2_id 传 None），就查这个一级方向下的全部课程；
        - 两个都不传：查全部课程（相当于真实接口传 {}）。
        """
        ...


class FaqRetrieverPort(Protocol):
    """FAQ 检索：根据问题找最相关的 FAQ 条目。

    有两个实现：本地确定性检索（faq_retriever.LocalFaqRetriever）和向量检索
    （vector_faq_retriever.VectorFaqRetriever），通过 AsyncLocalFaqRetriever 统一成
    异步端口。向量检索需要发起 embedding 网络调用，所以本端口是异步的。
    """

    async def search(self, question: str, top_k: int = 3) -> list[FaqEntry]: ...


class EmbeddingPort(Protocol):
    """Embedding：把文字变成向量（给 FAQ 向量库用）。"""

    async def embed_texts(self, texts: list[str]) -> list[list[float]]: ...

    async def embed_query(self, text: str) -> list[float]: ...


class FaqVectorStorePort(Protocol):
    """FAQ 向量库（Milvus 的 sales_faq 集合）要做的事。"""

    async def upsert(
        self, chunks: list[FaqChunk], vectors: list[list[float]], *, built_at: str
    ) -> None: ...
    # 写入/更新若干 FAQ 块（同一个 faq_id 会覆盖旧的）

    async def delete_ids(self, ids: list[str]) -> None: ...
    # 删除指定 faq_id（faq.md 里删掉的旧条目）

    async def existing_ids(self) -> list[str]: ...
    # 取集合里当前所有 faq_id（重建时用来算“哪些旧条目要删”）

    async def search(self, vector: list[float], top_k: int = 3) -> list[FaqEntry]: ...
    # 按查询向量找最相似的 FAQ

    async def count(self) -> int: ...
    # 集合里的 chunk 数

    async def last_built_at(self) -> str | None: ...
    # 最近一次构建时间（没建过返回 None）


class FaqSourcePort(Protocol):
    """FAQ 内容源：应用层只认这个口子，不关心 FAQ 是从 faq.md 还是别处来的。

    ZG-08：以前「重建」用例直接 import 基础设施的 LocalFaqRetriever._load 来解析
    faq.md，这是应用层越层。现在把“解析 FAQ 文件”抽成端口，由基础设施实现，
    应用层只依赖端口（本文件）。
    """

    def load(self) -> list[tuple[FaqEntry, str]]: ...
    # 返回 [(FAQ 条目, 关键词文字), ...]，关键词可为空字符串


class VipReportPort(Protocol):
    """VIP 上报：留资后把线索推给现有 VIP 报到流程（当前 Fake 只打日志）。"""

    async def report(self, lead: Lead) -> None: ...


class LeadRepositoryPort(Protocol):
    """线索仓储：把线索写入 crm_lead 表，返回线索 id。"""

    async def save(self, lead: Lead) -> str: ...

    async def exists(self, conversation_id: str, contact: str) -> bool: ...
    # A-2：按「会话编号 + 联系方式」查数据库里是不是已经有这条线索了。
    # 去重最终以数据库为准（缓存只是加速；缓存过期/重启也不会重复存）。

    async def update_vip_status(self, lead_id: str, registered: bool) -> None: ...
    # 上报 VIP 的结果回写到 crm_lead.vip_registered（True/False）


class ConversationRepositoryPort(Protocol):
    """会话仓储：把每轮问答写进 conversation_message（source=sales）。"""

    async def append_message(
        self,
        *,
        role: str,
        message: str,
        conversation_id: str,
        source_refs: list | None = None,
    ) -> str | None: ...
    # 返回 message_id（落库成功时），供响应体回报「本轮已落库」
    # source_refs：可选的上下文（FR-006 的“意向方向/岗位”），以 JSON 存进会话消息

    async def list_user_messages(self, conversation_id: str) -> list[str]: ...
    # 读这个会话里用户说过的所有话（role=user），用于“状态失忆时恢复”用

    async def list_recent_messages(self, conversation_id: str, limit: int = 6) -> list[dict]: ...
    # 读最近若干轮对话（含 user/assistant），给意图识别与话术生成提供上下文


class StateStore(Protocol):
    """会话状态存取端口：存 / 取一个会话当前选了哪个一级 / 二级方向。

    N-05：这个端口以前定义在 application 层，现在按分层挪到领域层（本文件）。
    实现是缓存（Redis / 本地），由组合根注入。
    """

    async def get(self, key: str) -> dict | None: ...

    async def set(self, key: str, value: dict, ttl: int | None = None) -> None: ...
