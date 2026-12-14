"""v0.7: sales_faq 词条表（后台 FAQ 管理 FR-032）。"""

import sqlalchemy as sa
from alembic import op

revision = "0003_sales_faq"
down_revision = "0002_shared_collaboration"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "sales_faq",
        sa.Column("faq_id", sa.String(32), primary_key=True),
        sa.Column("category", sa.String(50), nullable=False, server_default="enrollment"),
        sa.Column("question", sa.String(500), nullable=False),
        sa.Column("answer", sa.Text(), nullable=False),
        sa.Column("keywords", sa.String(500), nullable=False, server_default=""),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("published_rev", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("status IN ('active','disabled')", name="ck_sales_faq_status"),
    )
    op.create_index("ix_sales_faq_category_status", "sales_faq", ["category", "status"])


def downgrade():
    op.drop_index("ix_sales_faq_category_status", table_name="sales_faq")
    op.drop_table("sales_faq")
