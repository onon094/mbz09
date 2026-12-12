"""v0.6: answer classification and durable operation audit."""

import sqlalchemy as sa
from alembic import op

revision = "0002_shared_collaboration"
down_revision = "0001_v05_core"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("conversation_message", sa.Column("answer_type", sa.String(20), nullable=True))
    op.create_table(
        "operation_log",
        sa.Column("audit_id", sa.String(36), primary_key=True),
        sa.Column("operator_id", sa.String(36), sa.ForeignKey("sys_user.user_id"), nullable=False),
        sa.Column("action", sa.String(50), nullable=False),
        sa.Column("target_type", sa.String(50), nullable=False),
        sa.Column("target_id", sa.String(128), nullable=False),
        sa.Column("before", sa.JSON(none_as_null=True), nullable=True),
        sa.Column("after", sa.JSON(none_as_null=True), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index(
        "ix_operation_log_operator_time", "operation_log", ["operator_id", "created_at"]
    )
    op.create_index("ix_operation_log_target", "operation_log", ["target_type", "target_id"])


def downgrade():
    op.drop_index("ix_operation_log_target", table_name="operation_log")
    op.drop_index("ix_operation_log_operator_time", table_name="operation_log")
    op.drop_table("operation_log")
    with op.batch_alter_table("conversation_message") as batch:
        batch.drop_column("answer_type")
