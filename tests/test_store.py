from datetime import datetime, timedelta, timezone

from benbird.models import Assignment, Inbox
from benbird.store import load_inbox, save_inbox

TPE = timezone(timedelta(hours=8))


def test_roundtrip(tmp_path):
    inbox = Inbox(
        fetched_at=datetime(2026, 12, 13, 8, 0, tzinfo=TPE),
        source="ics",
        assignments=(Assignment("cool:1:2", "文字探勘", "HW4", datetime(2026, 12, 20, 23, 59, tzinfo=TPE)),),
    )
    save_inbox(inbox, tmp_path)
    assert load_inbox(tmp_path) == inbox


def test_missing_inbox_is_none(tmp_path):
    assert load_inbox(tmp_path) is None
