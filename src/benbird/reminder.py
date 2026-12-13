"""Pure reminder logic: which assignment deserves a nudge right now, and how loud."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import IntEnum

from benbird.models import Assignment


class Urgency(IntEnum):
    CALM = 0  # more than 3 days: bird only mentions it when clicked
    HEADS_UP = 1  # within 3 days: bird walks out with a speech bubble
    SOON = 2  # within 24 hours: bird flaps
    BELL = 3  # within 3 hours: the Fu Bell takes over


THRESHOLDS: tuple[tuple[timedelta, Urgency], ...] = (
    (timedelta(hours=3), Urgency.BELL),
    (timedelta(hours=24), Urgency.SOON),
    (timedelta(days=3), Urgency.HEADS_UP),
)


@dataclass(frozen=True)
class Nudge:
    assignment: Assignment
    urgency: Urgency
    remaining: timedelta


def classify(remaining: timedelta) -> Urgency:
    for limit, urgency in THRESHOLDS:
        if remaining <= limit:
            return urgency
    return Urgency.CALM


def pending_nudges(assignments: tuple[Assignment, ...], now: datetime) -> tuple[Nudge, ...]:
    """Unsubmitted, not-yet-overdue assignments, most urgent first."""
    nudges = [
        Nudge(a, classify(a.due_at - now), a.due_at - now)
        for a in assignments
        if not a.submitted and a.due_at > now
    ]
    return tuple(sorted(nudges, key=lambda n: n.remaining))


def format_remaining(remaining: timedelta) -> str:
    minutes = int(remaining.total_seconds() // 60)
    if minutes < 60:
        return f"{max(minutes, 0)} 分鐘"
    if minutes < 48 * 60:
        return f"{minutes // 60} 小時"
    return f"{minutes // (24 * 60)} 天"
