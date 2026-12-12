"""Report period list and the saved snapshot."""

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ReportPeriodRead(BaseModel):
    period_index: int
    start_day: int
    end_day: int
    start_date: date
    end_date: date
    tracked_days: int
    state: str
    report_id: UUID | None = None


class ReportPeriodList(BaseModel):
    tracking_started_on: date | None
    periods: list[ReportPeriodRead]


class ReportGenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    period_index: int = Field(ge=1)
    replace: bool = False


class ReportRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    period_index: int
    start_date: date
    end_date: date
    tracked_days: int
    status: str
    gut_picture: str | None
    stood_out: str | None
    food_patterns: str | None
    days_worth_reviewing: str | None
    limitations: str | None
    evidence_dates: list[str]
    generated_at: datetime | None
    error_detail: str | None = None
    analysis: dict | None = None
