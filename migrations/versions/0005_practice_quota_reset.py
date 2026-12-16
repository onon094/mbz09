"""v0.8: practice_quota_reset 学员每日练习/考试次数重置记录。

后台「题目查看」可以重置某学员今日的已用次数。这里只记录重置时刻，
历史 practice_session / practice_question / practice_answer 不被删除或改写；
额度统计只计入 reset_at 之后开始的会话。
"""

import sqlalchemy as sa
from alembic import op

revision = "0005_practice_quota_reset"
down_revision = "0004_llm_token_usage"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "practice_quota_reset",
        sa.Column(
            "student_id",
            sa.String(36),
            sa.ForeignKey("sys_user.user_id"),
            primary_key=True,
        ),
        sa.Column("session_type", sa.String(20), primary_key=True),
        sa.Column("quota_date", sa.String(10), primary_key=True),
        sa.Column("reset_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "session_type IN ('practice','chapter_exam')",
            name="ck_practice_quota_reset_session_type",
        ),
    )


def downgrade():
    op.drop_table("practice_quota_reset")
