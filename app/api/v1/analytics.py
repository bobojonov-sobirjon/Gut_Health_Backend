"""Product analytics ingest and the admin cohort summary."""

from fastapi import APIRouter

from app.api.deps import CurrentAdmin, DbSession, OptionalUser
from app.schemas.analytics import AnalyticsBatchIn
from app.services.product_analytics import record_events, summary

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.post("/events", status_code=204)
async def ingest_events(
    payload: AnalyticsBatchIn,
    session: DbSession,
    current_user: OptionalUser,
) -> None:
    """Store event names and times. Diary text is not accepted."""

    await record_events(
        session,
        payload.install_id,
        [(item.name, item.at) for item in payload.events],
        current_user.id if current_user is not None else None,
    )


@router.get("/summary")
async def cohort_summary(_admin: CurrentAdmin, session: DbSession) -> dict[str, object]:
    """Aggregate counts. Individual diary entries are not included."""

    return await summary(session)
