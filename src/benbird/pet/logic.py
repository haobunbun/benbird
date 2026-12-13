"""Qt-free decisions for the pet: where to look, and which nudge to show next."""
from __future__ import annotations

import math
from collections.abc import Mapping
from datetime import datetime

from benbird.reminder import Nudge, Urgency

LINES: dict[Urgency, str] = {
    Urgency.CALM: "還早，不過先看一眼？",
    Urgency.HEADS_UP: "這份快到了。",
    Urgency.SOON: "一天內要交。",
    Urgency.BELL: "鐘響了，剩不到三小時。",
}
NOTHING_DUE = "目前沒有要交的作業，去椰林大道走走吧。"


def look_vector(origin: tuple[float, float], cursor: tuple[float, float], full_at: float = 300.0) -> tuple[float, float]:
    """Direction from origin to cursor, length 0..1 (1 once the cursor is `full_at` px away)."""
    dx, dy = cursor[0] - origin[0], cursor[1] - origin[1]
    distance = math.hypot(dx, dy)
    if distance == 0:
        return (0.0, 0.0)
    scale = min(distance / full_at, 1.0) / distance
    return (dx * scale, dy * scale)


def next_nudge(
    nudges: tuple[Nudge, ...],
    shown: Mapping[str, int],
    snoozed_until: Mapping[str, datetime],
    now: datetime,
) -> Nudge | None:
    """The most urgent nudge that has reached a level not announced yet and is not snoozed."""
    for nudge in nudges:  # already sorted soonest first
        item_id = nudge.assignment.id
        if nudge.urgency < Urgency.HEADS_UP:
            continue
        if nudge.urgency <= shown.get(item_id, -1):
            continue
        if item_id in snoozed_until and now < snoozed_until[item_id]:
            continue
        return nudge
    return None
