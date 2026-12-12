"""30-day periods and one immutable server report per finished window.

The saved text and the structured analysis count recorded matches only.
Three different dates are required. A match is not a cause or a diagnosis.
"""

import asyncio
import uuid
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import commit_session, utcnow
from app.core.exceptions import AppError, not_found
from app.models.diary import DiaryEntry
from app.models.report import AiReport, ReportStatus
from app.models.user import User
from app.services.report_analysis import build_report
from app.services.report_narrative import apply_narrative

_MIN_TRACKED = 15
_RETRY_LIMIT = 2
_STALE_GENERATING = timedelta(minutes=3)


def _today() -> date:
    return datetime.now(timezone.utc).date()


def _period_bounds(anchor: date, period_index: int) -> tuple[date, date, int, int]:
    start_day = (period_index - 1) * 30 + 1
    end_day = start_day + 29
    start = anchor + timedelta(days=start_day - 1)
    end = anchor + timedelta(days=end_day - 1)
    return start, end, start_day, end_day


def _is_tracked(entry: DiaryEntry) -> bool:
    return bool(entry.bowel_movements) or entry.no_bowel_movement


def _compose(anchor: date, period_index: int, entries: list[DiaryEntry]) -> dict:
    return build_report(anchor, period_index, entries)


async def _anchor(session: AsyncSession, user: User) -> date | None:
    if user.tracking_started_on is not None:
        return user.tracking_started_on
    result = await session.scalar(
        select(DiaryEntry.entry_date)
        .where(DiaryEntry.user_id == user.id)
        .order_by(DiaryEntry.entry_date.asc())
        .limit(1)
    )
    return result


async def _entries_between(
    session: AsyncSession,
    user_id: uuid.UUID,
    start: date,
    end: date,
) -> list[DiaryEntry]:
    result = await session.scalars(
        select(DiaryEntry)
        .where(
            DiaryEntry.user_id == user_id,
            DiaryEntry.entry_date >= start,
            DiaryEntry.entry_date <= end,
        )
        .options(
            selectinload(DiaryEntry.bowel_movements),
            selectinload(DiaryEntry.food_drinks),
        )
        .order_by(DiaryEntry.entry_date.asc())
    )
    return list(result.all())


def _state(period_end: date, tracked: int, report: AiReport | None, today: date) -> str:
    if report is not None and report.status == ReportStatus.COMPLETED:
        return "report_ready"
    if report is not None and report.status == ReportStatus.GENERATING:
        return "generating"
    if report is not None and report.status == ReportStatus.FAILED:
        return "failed"
    if period_end >= today:
        return "in_progress"
    if tracked < _MIN_TRACKED:
        return "add_more_days"
    return "ready_to_generate"


async def list_periods(session: AsyncSession, user: User) -> dict:
    anchor = await _anchor(session, user)
    if anchor is None:
        return {"tracking_started_on": None, "periods": []}
    today = _today()
    day_number = (today - anchor).days + 1
    if day_number < 1:
        return {"tracking_started_on": anchor, "periods": []}
    last_period = (day_number - 1) // 30 + 1
    reports = list(
        (
            await session.scalars(
                select(AiReport).where(AiReport.user_id == user.id)
            )
        ).all()
    )
    by_index = {row.period_index: row for row in reports}
    periods = []
    for index in range(1, last_period + 1):
        start, end, start_day, end_day = _period_bounds(anchor, index)
        rows = await _entries_between(session, user.id, start, end)
        tracked = sum(1 for row in rows if _is_tracked(row))
        report = by_index.get(index)
        periods.append(
            {
                "period_index": index,
                "start_day": start_day,
                "end_day": end_day,
                "start_date": start,
                "end_date": end,
                "tracked_days": tracked,
                "state": _state(end, tracked, report, today),
                "report_id": report.id if report and report.status == ReportStatus.COMPLETED else None,
            }
        )
    return {"tracking_started_on": anchor, "periods": periods}


async def get_report(session: AsyncSession, user_id: uuid.UUID, period_index: int) -> AiReport:
    report = await session.scalar(
        select(AiReport).where(
            AiReport.user_id == user_id,
            AiReport.period_index == period_index,
        )
    )
    if report is None or report.status != ReportStatus.COMPLETED:
        raise not_found("No saved report for this period")
    return report


def _retry_blocked(report: AiReport, now: datetime) -> bool:
    if report.window_started_at is None:
        return False
    window_age = now - report.window_started_at
    if window_age >= timedelta(hours=24):
        report.attempts_in_window = 0
        report.window_started_at = now
        return False
    return report.attempts_in_window >= _RETRY_LIMIT


async def generate_report(
    session: AsyncSession,
    user: User,
    period_index: int,
    replace: bool = False,
) -> AiReport:
    anchor = await _anchor(session, user)
    if anchor is None:
        raise AppError(409, "The 30-day period has not started", "period_not_started")
    start, end, _, _ = _period_bounds(anchor, period_index)
    today = _today()
    if end >= today:
        raise AppError(409, "This 30-day period is not finished yet", "period_open")

    rows = await _entries_between(session, user.id, start, end)
    tracked = sum(1 for row in rows if _is_tracked(row))
    if tracked < _MIN_TRACKED:
        raise AppError(
            409,
            f"This period has {tracked}/30 tracked days. 15 are required.",
            "not_enough_days",
        )

    now = utcnow()
    report = await session.scalar(
        select(AiReport).where(
            AiReport.user_id == user.id,
            AiReport.period_index == period_index,
        )
    )
    if report is not None and report.status == ReportStatus.COMPLETED and not replace:
        return report
    if report is not None and report.status == ReportStatus.GENERATING:
        updated = report.updated_at
        if updated.tzinfo is None:
            updated = updated.replace(tzinfo=timezone.utc)
        if now - updated < _STALE_GENERATING:
            raise AppError(409, "This report is already being generated", "already_generating")
    if (
        report is not None
        and report.status == ReportStatus.FAILED
        and not replace
        and _retry_blocked(report, now)
    ):
        raise AppError(429, "Retry is limited to two attempts in 24 hours", "too_many_retries")

    if report is None:
        report = AiReport(
            user_id=user.id,
            period_index=period_index,
            start_date=start,
            end_date=end,
            tracked_days=tracked,
            status=ReportStatus.GENERATING,
            request_id=uuid.uuid4().hex,
            attempts_in_window=1,
            window_started_at=now,
            input_snapshot={},
            evidence_dates=[],
        )
        session.add(report)
    else:
        if report.window_started_at is None or now - report.window_started_at >= timedelta(hours=24):
            report.attempts_in_window = 0
            report.window_started_at = now
        report.attempts_in_window += 1
        report.status = ReportStatus.GENERATING
        report.request_id = uuid.uuid4().hex
        report.error_detail = None
        report.start_date = start
        report.end_date = end
        report.tracked_days = tracked
    await commit_session(session, {"uq_ai_reports_user_period": "This period is already generating"})

    try:
        composed = _compose(anchor, period_index, rows)
        composed = await asyncio.to_thread(apply_narrative, composed)
    except Exception as exc:  # noqa: BLE001 — a failed build must not become a saved report
        report.status = ReportStatus.FAILED
        report.error_detail = "The report could not be built"
        report.gut_picture = None
        report.stood_out = None
        report.food_patterns = None
        report.days_worth_reviewing = None
        report.limitations = None
        report.generated_at = None
        await commit_session(session)
        raise AppError(502, "The report could not be built", "report_failed") from exc

    report.status = ReportStatus.COMPLETED
    report.tracked_days = composed["tracked_days"]
    report.input_snapshot = composed["input_snapshot"]
    report.gut_picture = composed["gut_picture"]
    report.stood_out = composed["stood_out"]
    report.food_patterns = composed["food_patterns"]
    report.days_worth_reviewing = composed["days_worth_reviewing"]
    report.limitations = composed["limitations"]
    report.evidence_dates = composed["evidence_dates"]
    report.generated_at = now
    report.error_detail = None
    await commit_session(session)
    return report
