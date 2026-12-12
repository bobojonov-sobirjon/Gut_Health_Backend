"""Food, drink, and factor choices for the diary screens."""

from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, DbSession
from app.models.catalog import CatalogKind
from app.schemas.catalog import CatalogItemRead
from app.services import catalog_service

router = APIRouter(prefix="/catalog", tags=["catalog"])


@router.get("", response_model=list[CatalogItemRead])
async def list_catalog(
    current_user: CurrentUser,
    session: DbSession,
    kind: CatalogKind | None = Query(default=None),
) -> list[CatalogItemRead]:
    """Active catalog items, with emoji or an uploaded image."""

    items = await catalog_service.list_items(session, kind=kind, active_only=True)
    return [CatalogItemRead.model_validate(item) for item in items]
