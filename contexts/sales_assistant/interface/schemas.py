"""请求 / 响应的 Pydantic 模型（字段统一 snake_case）。"""

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    """POST /sales/chat 的请求体。"""

    conversation_id: str = Field(..., description="前端打开窗口时生成的 UUID，同一窗口多轮复用")
    message: str = Field(..., min_length=1, description="用户本轮输入")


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
