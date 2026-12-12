"""Admin catalog for food, drinks, and factors.

Revision ID: 0006_log_catalog
Revises: 0008_ai_reports
Create Date: 2026-10-18

"""

import uuid
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006_log_catalog"
down_revision: Union[str, Sequence[str], None] = "0008_ai_reports"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

KIND = postgresql.ENUM("food", "drink", "factor", name="catalog_kind")
KIND_COLUMN = postgresql.ENUM("food", "drink", "factor", name="catalog_kind", create_type=False)


def upgrade() -> None:
    KIND.create(op.get_bind(), checkfirst=True)
    op.create_table(
        "catalog_items",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("kind", KIND_COLUMN, nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("code", sa.String(40), nullable=True),
        sa.Column("emoji", sa.String(16), nullable=True),
        sa.Column("image_url", sa.String(500), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("is_other", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("kind", "name", name="uq_catalog_items_kind_name"),
    )
    op.create_index("ix_catalog_items_kind_sort", "catalog_items", ["kind", "sort_order"])
    _seed()


def downgrade() -> None:
    op.drop_index("ix_catalog_items_kind_sort", table_name="catalog_items")
    op.drop_table("catalog_items")
    KIND.drop(op.get_bind(), checkfirst=True)


def _seed() -> None:
    table = sa.table(
        "catalog_items",
        sa.column("id", sa.Uuid()),
        sa.column("kind", KIND_COLUMN),
        sa.column("name", sa.String()),
        sa.column("code", sa.String()),
        sa.column("emoji", sa.String()),
        sa.column("sort_order", sa.Integer()),
        sa.column("is_active", sa.Boolean()),
        sa.column("is_other", sa.Boolean()),
    )
    rows = []

    def add(kind: str, name: str, emoji: str, order: int, code: str | None = None, other: bool = False) -> None:
        rows.append(
            {
                "id": uuid.uuid4(),
                "kind": kind,
                "name": name,
                "code": code,
                "emoji": emoji,
                "sort_order": order,
                "is_active": True,
                "is_other": other,
            }
        )

    foods = [
        ("Dairy", "🥛"),
        ("Beans & legumes", "🫘"),
        ("Spicy food", "🌶️"),
        ("High-fibre food", "🥦"),
        ("Fried / fatty food", "🍟"),
        ("Fast food", "🍔"),
        ("Sweets", "🧁"),
        ("Sweeteners", "🍬"),
    ]
    drinks = [
        ("Coffee", "☕"),
        ("Water", "💧"),
        ("Alcohol", "🍷"),
        ("Energy drink", "⚡"),
        ("Dairy", "🥛"),
    ]
    factors = [
        ("Stress", "😣", "stress"),
        ("Poor sleep", "🌙", "poor_sleep"),
        ("Exercise", "🏃", "exercise"),
        ("Travel / routine change", "✈️", "travel"),
        ("Low water", "💧", "low_water"),
        ("Plenty of water", "💦", "plenty_water"),
        ("Bloating", "🎈", "bloating"),
    ]
    for index, (name, emoji) in enumerate(foods, start=1):
        add("food", name, emoji, index)
    add("food", "Other", "⋯", 99, other=True)
    for index, (name, emoji) in enumerate(drinks, start=1):
        add("drink", name, emoji, index)
    add("drink", "Other", "⋯", 99, other=True)
    for index, (name, emoji, code) in enumerate(factors, start=1):
        add("factor", name, emoji, index, code=code)
    add("factor", "Other", "⋯", 99, code="other", other=True)
    op.bulk_insert(table, rows)
