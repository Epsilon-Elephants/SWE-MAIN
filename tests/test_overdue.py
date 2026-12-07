from datetime import datetime, timedelta, timezone

from pages.dashboards.student.due_dates import count_overdue


def test_only_unsubmitted_past_due_work_counts():
    now = datetime(2026, 12, 6, tzinfo=timezone.utc)
    rows = [
        {"submitted": False, "due_date": now - timedelta(days=1)},
        {"submitted": True, "due_date": now - timedelta(days=1)},
        {"submitted": False, "due_date": now + timedelta(days=1)},
        {"submitted": False, "due_date": None},
    ]
    assert count_overdue(rows, now) == 1
