"""Product analytics request bodies. Extra fields are rejected."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.services.product_analytics import EVENT_NAMES


class AnalyticsEventIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=64)
    at: datetime | None = None

    @field_validator("name")
    @classmethod
    def known_event(cls, value: str) -> str:
        if value not in EVENT_NAMES or value == "account_created":
            raise ValueError("Unknown analytics event")
        return value


class AnalyticsBatchIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    install_id: str = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    events: list[AnalyticsEventIn] = Field(min_length=1, max_length=20)
