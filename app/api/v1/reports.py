"""30-day report periods and the saved analysis for the signed-in user."""

from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession
from app.models.report import ReportStatus
from app.schemas.report import ReportGenerateRequest, ReportPeriodList, ReportRead
from app.services import report_service

router = APIRouter(prefix="/reports", tags=["reports"])


def _read(report) -> ReportRead:
    snapshot = report.input_snapshot if isinstance(report.input_snapshot, dict) else {}
    analysis = snapshot.get("analysis")
    return ReportRead(
        id=report.id,
        period_index=report.period_index,
        start_date=report.start_date,
        end_date=report.end_date,
        tracked_days=report.tracked_days,
        status=report.status.value if isinstance(report.status, ReportStatus) else str(report.status),
        gut_picture=report.gut_picture,
        stood_out=report.stood_out,
        food_patterns=report.food_patterns,
        days_worth_reviewing=report.days_worth_reviewing,
        limitations=report.limitations,
        evidence_dates=list(report.evidence_dates or []),
        generated_at=report.generated_at,
        error_detail=report.error_detail,
        analysis=analysis if isinstance(analysis, dict) else None,
    )


@router.get("/periods", response_model=ReportPeriodList)
async def list_periods(current_user: CurrentUser, session: DbSession) -> dict:
    """List every 30-day window from the first entry through the current one."""

    return await report_service.list_periods(session, current_user)


@router.post("/generate", response_model=ReportRead)
async def generate_report(
    payload: ReportGenerateRequest,
    current_user: CurrentUser,
    session: DbSession,
) -> ReportRead:
    """Build one report for a finished period.

    A saved report is returned as-is unless replace is true. Replace is for
    testing, so a changed diary can be analysed again.
    """

    report = await report_service.generate_report(
        session,
        current_user,
        payload.period_index,
        replace=payload.replace,
    )
    return _read(report)


@router.get("/periods/{period_index}", response_model=ReportRead)
async def read_report(
    period_index: int,
    current_user: CurrentUser,
    session: DbSession,
) -> ReportRead:
    """Return the saved report. Opening it does not generate another one."""

    report = await report_service.get_report(session, current_user.id, period_index)
    return _read(report)
