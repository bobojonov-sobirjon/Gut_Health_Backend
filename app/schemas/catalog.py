"""Catalog item payloads."""

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_serializer

from app.models.catalog import CatalogKind
from app.services.storage_service import to_public_url


class CatalogItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    kind: CatalogKind
    name: str
    code: str | None = None
    emoji: str | None = None
    image_url: str | None = None
    sort_order: int
    is_active: bool
    is_other: bool

    @field_serializer("image_url")
    def serialize_image_url(self, value: str | None) -> str | None:
        return to_public_url(value)


class CatalogItemWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: CatalogKind
    name: str = Field(min_length=1, max_length=120)
    code: str | None = Field(default=None, max_length=40)
    emoji: str | None = Field(default=None, max_length=16)
    image_url: str | None = Field(default=None, max_length=500)
    sort_order: int = Field(default=0, ge=0, le=999)
    is_active: bool = True
    is_other: bool = False


class CatalogItemUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=120)
    code: str | None = Field(default=None, max_length=40)
    emoji: str | None = Field(default=None, max_length=16)
    image_url: str | None = Field(default=None, max_length=500)
    sort_order: int | None = Field(default=None, ge=0, le=999)
    is_active: bool | None = None
    is_other: bool | None = None
