"""Cohort counts and the deletion code rule."""

from datetime import datetime, timezone

from app.services.auth_service import _hash_login_code, email_code_matches
from app.services.product_analytics import summarize_events


def test_deletion_code_does_not_accept_the_universal_test_code():
    email = "person@gutdaily.app"
    stored = _hash_login_code(email, "222222")
    assert email_code_matches(email, "222222", stored)
    assert not email_code_matches(email, "111111", stored)


def test_cohort_counts_ignore_unknown_names_and_diary_fields():
    start = datetime(2026, 11, 1, 8, tzinfo=timezone.utc)
    later = datetime(2026, 11, 4, 8, tzinfo=timezone.utc)
    rows = [
        ("install-a", None, "first_open", start),
        ("install-a", "user-1", "first_entry_created", start),
        ("install-a", "user-1", "day_bowel_status_tracked", start),
        ("install-a", "user-1", "day_bowel_status_tracked", later),
        ("install-a", "user-1", "report_eligible", later),
        ("install-a", "user-1", "report_generate_clicked", later),
        (None, "user-2", "account_created", start),
        ("install-a", "user-1", "stool type 4 with notes", start),
    ]
    summary = summarize_events(rows)
    assert summary["installs"] == 1
    assert summary["accounts_created"] == 1
    assert summary["started_diary"] == 1
    assert summary["returned"] == 1
    assert summary["tracked_within_days"] == {"3": 1, "7": 1, "14": 1, "30": 1}
    assert summary["report_eligible"] == 1
    assert summary["report_requested"] == 1
