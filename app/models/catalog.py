"""Admin-managed food, drink, and factor choices shown in the app."""

import enum
import uuid

from sqlalchemy import Boolean, Index, Integer, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TimestampMixin, pg_enum


class CatalogKind(str, enum.Enum):
    FOOD = "food"
    DRINK = "drink"
    FACTOR = "factor"


class CatalogItem(TimestampMixin, Base):
    __tablename__ = "catalog_items"
    __table_args__ = (
        UniqueConstraint("kind", "name", name="uq_catalog_items_kind_name"),
        Index("ix_catalog_items_kind_sort", "kind", "sort_order"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    kind: Mapped[CatalogKind] = mapped_column(pg_enum(CatalogKind, "catalog_kind"), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    code: Mapped[str | None] = mapped_column(String(40))
    emoji: Mapped[str | None] = mapped_column(String(16))
    image_url: Mapped[str | None] = mapped_column(String(500))
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_other: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
