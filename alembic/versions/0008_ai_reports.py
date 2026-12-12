"""One saved report per finished 30-day window.

Revision ID: 0008_ai_reports
Revises: 0007_account_history
Create Date: 2026-11-01

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0008_ai_reports"
down_revision: Union[str, Sequence[str], None] = "0007_account_history"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

STATUS = postgresql.ENUM("generating", "completed", "failed", name="report_status")
STATUS_COLUMN = postgresql.ENUM(
    "generating",
    "completed",
    "failed",
    name="report_status",
    create_type=False,
)


def upgrade() -> None:
    STATUS.create(op.get_bind(), checkfirst=True)
    op.create_table(
        "ai_reports",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("period_index", sa.Integer(), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("tracked_days", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", STATUS_COLUMN, nullable=False),
        sa.Column("request_id", sa.String(64), nullable=False),
        sa.Column("error_detail", sa.Text(), nullable=True),
        sa.Column("attempts_in_window", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("window_started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("input_snapshot", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("gut_picture", sa.Text(), nullable=True),
        sa.Column("stood_out", sa.Text(), nullable=True),
        sa.Column("food_patterns", sa.Text(), nullable=True),
        sa.Column("days_worth_reviewing", sa.Text(), nullable=True),
        sa.Column("limitations", sa.Text(), nullable=True),
        sa.Column("evidence_dates", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("user_id", "period_index", name="uq_ai_reports_user_period"),
    )
    op.create_index("ix_ai_reports_user_id", "ai_reports", ["user_id"])
    op.add_column("bowel_movements", sa.Column("straining", sa.String(16), nullable=True))
    op.add_column("bowel_movements", sa.Column("urgency", sa.Boolean(), nullable=True))
    op.add_column("bowel_movements", sa.Column("mucus", sa.Boolean(), nullable=True))
    op.create_check_constraint(
        "ck_bowel_movements_straining",
        "bowel_movements",
        "straining IS NULL OR straining IN ('none', 'mild', 'strong')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_bowel_movements_straining", "bowel_movements", type_="check")
    op.drop_column("bowel_movements", "mucus")
    op.drop_column("bowel_movements", "urgency")
    op.drop_column("bowel_movements", "straining")
    op.drop_index("ix_ai_reports_user_id", table_name="ai_reports")
    op.drop_table("ai_reports")
    STATUS.drop(op.get_bind(), checkfirst=True)
