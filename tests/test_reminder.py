from datetime import datetime, timedelta, timezone

import pytest

from benbird.models import Assignment
from benbird.reminder import Urgency, classify, pending_nudges

NOW = datetime(2026, 12, 13, 12, 0, tzinfo=timezone(timedelta(hours=8)))


def make(id_: str, hours: float, submitted: bool = False) -> Assignment:
    return Assignment(id_, "機器學習", id_, NOW + timedelta(hours=hours), submitted=submitted)


@pytest.mark.parametrize(
    ("hours", "expected"),
    [(2, Urgency.BELL), (3, Urgency.BELL), (20, Urgency.SOON), (48, Urgency.HEADS_UP), (100, Urgency.CALM)],
)
def test_classify(hours, expected):
    assert classify(timedelta(hours=hours)) is expected


def test_pending_nudges_skips_done_and_overdue_and_sorts():
    items = (make("late", 100), make("done", 1, submitted=True), make("overdue", -1), make("soon", 5))
    assert [n.assignment.id for n in pending_nudges(items, NOW)] == ["soon", "late"]


def test_naive_due_date_rejected():
    with pytest.raises(ValueError):
        Assignment("x", "c", "t", datetime(2026, 12, 13))
