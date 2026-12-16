"""请求 / 响应的 Pydantic 模型（字段统一 snake_case）。"""

from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class ChatRequest(BaseModel):
    """POST /sales/chat 的请求体。"""

    conversation_id: str = Field(..., description="前端打开窗口时生成的 UUID，同一窗口多轮复用")
    message: str = Field(..., min_length=1, description="用户本轮输入")

    @field_validator("conversation_id")
    @classmethod
    def _validate_conversation_id(cls, value: str) -> str:
        """B-3：conversation_id 必须是合法 UUID（与共享会话存储的校验保持一致）。

        在入口就拒绝非法值：否则会先白白调用两次大模型，最后才在写会话记录时报错。
        """
        text = (value or "").strip()
        try:
            return str(UUID(text))
        except (ValueError, AttributeError, TypeError) as exc:
            raise ValueError("conversation_id 必须是合法的 UUID") from exc


class ChatResponse(BaseModel):
    """POST /sales/chat 的响应体（成功直接返回业务对象）。"""

    reply: str
    intent: str = ""
    options: list[dict] = Field(default_factory=list)  # 可点选项（方向引导）
    courses: list[dict] = Field(default_factory=list)  # 课程列表（推荐）
    state: dict = Field(default_factory=dict)          # 当前会话状态
    lead_saved: bool = False                           # 是否已落库线索
    contact_masked: str | None = None                  # 脱敏后的联系方式
    form: dict | None = None                           # 引导留资时返回的表单
    # FR-006：本轮问答是否已写入会话记录；message_id 可用于对账
    recorded: bool = False
    message_id: str | None = None
    # FR-005：线索是否已挂接 VIP 报到流程（None = 本轮没有产生线索）
    vip_registered: bool | None = None


class FaqRebuildResponse(BaseModel):
    """POST /sales/faqs/rebuild 的响应体（FR-032 的 sales_faq 重建结果）。"""

    collection: str                    # 集合名，固定 "sales_faq"
    processed: int                     # 成功写入的条数
    skipped: int                       # 跳过的条数（问题或答案为空）
    failed: int                        # 失败条数
    total_chunks: int                  # 重建后集合里的总条数
    built_at: str                      # 本次构建时间（UTC ISO）


class FaqKbStatusResponse(BaseModel):
    """GET /sales/faqs/kb-status 的响应体（FR-032 的集合状态）。"""

    collection: str                    # 集合名
    chunk_count: int                   # 集合里的 chunk 数
    last_built_at: str | None = None   # 最近一次构建时间（没建过为 None）
    status: str                        # ready / empty / unavailable
