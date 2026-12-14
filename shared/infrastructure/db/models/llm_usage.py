"""LLM 调用用量明细（后台「token 用量」统计的数据源）。

一行 = 一次模型调用返回的 usage。只存计数与归属，**不存 prompt / 补全正文**，
避免把业务内容复制进统计表。聚合口径按 `created_at` 的自然日分组。
"""

from sqlalchemy import Index, Integer, String
from sqlalchemy.orm import mapped_column

from shared.common.util.data import utc_now
from shared.common.util.ids import new_uuid
from shared.infrastructure.db.base import Base
from shared.infrastructure.db.types import UTCDateTime


class LlmTokenUsage(Base):
    __tablename__ = "llm_token_usage"
    usage_id = mapped_column(String(36), primary_key=True, default=new_uuid)
    #: 实际调用的模型名（来自 Settings.llm_model），便于换模型后分段看。
    model = mapped_column(String(100), nullable=False, default="")
    #: 调用方归属：teaching / exam_grading / embedding / unspecified …
    source = mapped_column(String(50), nullable=False, default="unspecified")
    #: chat（对话补全）或 embedding（向量化）。
    kind = mapped_column(String(20), nullable=False, default="chat")
    prompt_tokens = mapped_column(Integer, nullable=False, default=0)
    completion_tokens = mapped_column(Integer, nullable=False, default=0)
    total_tokens = mapped_column(Integer, nullable=False, default=0)
    created_at = mapped_column(UTCDateTime(), nullable=False, default=utc_now)
    __table_args__ = (
        Index("ix_llm_token_usage_created_at", "created_at"),
        Index("ix_llm_token_usage_source_time", "source", "created_at"),
    )
