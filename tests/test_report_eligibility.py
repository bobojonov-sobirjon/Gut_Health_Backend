"""Eligibility boundary for a finished 30-day report window."""

from datetime import date

from app.services.report_service import _MIN_TRACKED, _state


def test_finished_period_requires_fifteen_tracked_days():
    period_end = date(2026, 11, 5)
    today = date(2026, 11, 6)
    assert _MIN_TRACKED == 15
    assert _state(period_end, 14, None, today) == "add_more_days"
    assert _state(period_end, 15, None, today) == "ready_to_generate"
    assert _state(period_end, 28, None, today) == "ready_to_generate"


def test_open_period_stays_in_progress_even_with_enough_days():
    assert _state(date(2026, 11, 5), 28, None, date(2026, 11, 5)) == "in_progress"
