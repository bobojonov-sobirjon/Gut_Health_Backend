"""Read and edit the food, drink, and factor catalog."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import commit_session
from app.core.exceptions import conflict, not_found
from app.models.catalog import CatalogItem, CatalogKind
from app.schemas.catalog import CatalogItemUpdate, CatalogItemWrite

_NAME_CONFLICTS = {"uq_catalog_items_kind_name": "That name already exists for this type"}


async def list_items(
    session: AsyncSession,
    *,
    kind: CatalogKind | None = None,
    active_only: bool = False,
) -> list[CatalogItem]:
    statement = select(CatalogItem).order_by(CatalogItem.sort_order, CatalogItem.name)
    if kind is not None:
        statement = statement.where(CatalogItem.kind == kind)
    if active_only:
        statement = statement.where(CatalogItem.is_active.is_(True))
    return list((await session.execute(statement)).scalars().all())


async def create_item(session: AsyncSession, payload: CatalogItemWrite) -> CatalogItem:
    item = CatalogItem(**payload.model_dump())
    session.add(item)
    await commit_session(session, _NAME_CONFLICTS)
    return item


async def update_item(session: AsyncSession, item_id: UUID, payload: CatalogItemUpdate) -> CatalogItem:
    item = await session.get(CatalogItem, item_id)
    if item is None:
        raise not_found("Catalog item not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(item, key, value)
    await commit_session(session, _NAME_CONFLICTS)
    return item


async def delete_item(session: AsyncSession, item_id: UUID) -> None:
    item = await session.get(CatalogItem, item_id)
    if item is None:
        raise not_found("Catalog item not found")
    if item.is_other:
        raise conflict("The Other choice stays in the app")
    await session.delete(item)
    await commit_session(session)
