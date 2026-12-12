"""Product events and cohort counts. Payloads cannot carry diary text."""

from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import commit_session, utcnow
from app.models.analytics import ProductEvent

EVENT_NAMES = frozenset(
    {
        "first_open",
        "onboarding_started",
        "onboarding_completed",
        "account_created",
        "first_entry_created",
        "day_bowel_status_tracked",
        "food_event_created",
        "factor_marked",
        "reminder_opt_in",
        "period_completed",
        "report_eligible",
        "report_generate_clicked",
        "report_ready",
        "report_opened",
        "report_failed",
    }
)

_ELIGIBLE = "report_eligible"
_REQUESTED = "report_generate_clicked"
_TRACKED = "day_bowel_status_tracked"
_FIRST_ENTRY = "first_entry_created"


def summarize_events(
    rows: list[tuple[str | None, str | None, str, datetime]],
) -> dict[str, object]:
    """Cohort math over (install_id, user_id, name, occurred_at)."""

    installs: set[str] = set()
    started: set[str] = set()
    eligible: set[str] = set()
    requested: set[str] = set()
    accounts = 0
    by_install: dict[str, list[tuple[str, datetime]]] = {}
    first_entry_at: dict[str, datetime] = {}

    for install_id, user_id, name, occurred_at in rows:
        if name not in EVENT_NAMES:
            continue
        stamp = occurred_at if occurred_at.tzinfo else occurred_at.replace(tzinfo=timezone.utc)
        if name == "account_created":
            accounts += 1
        key = install_id or (f"user:{user_id}" if user_id else None)
        if key is None:
            continue
        if name == "first_open" and install_id:
            installs.add(install_id)
        bucket = by_install.setdefault(key, [])
        bucket.append((name, stamp))
        if name == _FIRST_ENTRY:
            started.add(key)
            previous = first_entry_at.get(key)
            if previous is None or stamp < previous:
                first_entry_at[key] = stamp
        if name == _ELIGIBLE:
            eligible.add(key)
        if name == _REQUESTED:
            requested.add(key)

    returned = 0
    tracked = {3: 0, 7: 0, 14: 0, 30: 0}
    for key, events in by_install.items():
        days = {item[1].date() for item in events}
        if len(days) >= 2:
            returned += 1
        anchor = first_entry_at.get(key)
        if anchor is None:
            continue
        bowel_days = [stamp for name, stamp in events if name == _TRACKED]
        for window, bucket_count in list(tracked.items()):
            limit = anchor + timedelta(days=window)
            if any(anchor <= stamp <= limit for stamp in bowel_days):
                tracked[window] = bucket_count + 1

    return {
        "installs": len(installs),
        "accounts_created": accounts,
        "started_diary": len(started),
        "returned": returned,
        "tracked_within_days": {str(day): tracked[day] for day in (3, 7, 14, 30)},
        "report_eligible": len(eligible),
        "report_requested": len(requested),
    }


async def record_events(
    session: AsyncSession,
    install_id: str,
    events: list[tuple[str, datetime | None]],
    user_id: UUID | None,
) -> int:
    now = utcnow()
    saved = 0
    for name, stamp in events:
        if name not in EVENT_NAMES or name == "account_created":
            continue
        occurred = stamp or now
        if occurred.tzinfo is None:
            occurred = occurred.replace(tzinfo=timezone.utc)
        if occurred > now + timedelta(minutes=5):
            continue
        if occurred < now - timedelta(days=366):
            continue
        session.add(
            ProductEvent(
                install_id=install_id,
                user_id=user_id,
                event_name=name,
                occurred_at=occurred,
            )
        )
        saved += 1
    await commit_session(session)
    return saved


async def record_account_created(session: AsyncSession, user_id: UUID) -> None:
    session.add(
        ProductEvent(
            install_id=None,
            user_id=user_id,
            event_name="account_created",
            occurred_at=utcnow(),
        )
    )


async def summary(session: AsyncSession) -> dict[str, object]:
    statement = select(
        ProductEvent.install_id,
        ProductEvent.user_id,
        ProductEvent.event_name,
        ProductEvent.occurred_at,
    )
    result = await session.execute(statement)
    rows = [
        (install_id, str(user_id) if user_id is not None else None, name, occurred)
        for install_id, user_id, name, occurred in result.all()
    ]
    return summarize_events(rows)
