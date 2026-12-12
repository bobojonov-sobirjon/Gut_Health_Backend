"""Product events and Apple refresh token for account deletion.

Revision ID: 0009_release_ops
Revises: 0006_log_catalog
Create Date: 2026-11-16

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0009_release_ops"
down_revision: Union[str, Sequence[str], None] = "0006_log_catalog"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("apple_refresh_token", sa.String(length=512), nullable=True))
    op.create_table(
        "product_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("install_id", sa.String(length=64), nullable=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("event_name", sa.String(length=64), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_product_events_user_id", "product_events", ["user_id"])
    op.create_index("ix_product_events_name_time", "product_events", ["event_name", "occurred_at"])
    op.create_index("ix_product_events_install", "product_events", ["install_id", "occurred_at"])


def downgrade() -> None:
    op.drop_index("ix_product_events_install", table_name="product_events")
    op.drop_index("ix_product_events_name_time", table_name="product_events")
    op.drop_index("ix_product_events_user_id", table_name="product_events")
    op.drop_table("product_events")
    op.drop_column("users", "apple_refresh_token")
