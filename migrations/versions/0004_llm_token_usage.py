"""v0.6 补充: llm_token_usage 用量明细表（后台 token 统计）。

数据字典 v0.6 未包含用量表，导致「系统监控 → token 用量」只能显示「无数据源」。
本迁移补一张纯计数表：不存 prompt / 补全正文，只留归属与 token 数。
"""

import sqlalchemy as sa
from alembic import op

revision = "0004_llm_token_usage"
down_revision = "0003_sales_faq"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "llm_token_usage",
        sa.Column("usage_id", sa.String(36), primary_key=True),
        sa.Column("model", sa.String(100), nullable=False, server_default=""),
        sa.Column("source", sa.String(50), nullable=False, server_default="unspecified"),
        sa.Column("kind", sa.String(20), nullable=False, server_default="chat"),
        sa.Column("prompt_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completion_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_llm_token_usage_created_at", "llm_token_usage", ["created_at"])
    op.create_index(
        "ix_llm_token_usage_source_time", "llm_token_usage", ["source", "created_at"]
    )


def downgrade():
    op.drop_index("ix_llm_token_usage_source_time", table_name="llm_token_usage")
    op.drop_index("ix_llm_token_usage_created_at", table_name="llm_token_usage")
    op.drop_table("llm_token_usage")
