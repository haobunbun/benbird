"""Qt-free decisions for the pet: where to look, and which nudge to show next."""
from __future__ import annotations

import math
from collections.abc import Mapping
from datetime import datetime, timedelta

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


def without_done(nudges: tuple[Nudge, ...], done: tuple[str, ...]) -> tuple[Nudge, ...]:
    finished = set(done)
    return tuple(n for n in nudges if n.assignment.id not in finished)


def prune_done(done: tuple[str, ...], current_ids: set[str]) -> tuple[str, ...]:
    """Forget marks for assignments that have left the feed, so the list cannot grow forever."""
    return tuple(i for i in done if i in current_ids)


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


PECK_SECONDS = 1.6  # one strike cycle: lean in, hit, pull back, let the bell ring
PECK_HIT_AT = 0.14  # fraction of the cycle at which the bill touches the bell
_PECK_END = 2 * PECK_HIT_AT


def peck_pose(t: float) -> tuple[float, float]:
    """(lean, swing) at fraction t of a strike cycle. lean 0..1 toward the bell; swing -1..1."""
    lean = math.sin(math.pi * t / _PECK_END) if t < _PECK_END else 0.0
    if t < PECK_HIT_AT:
        return lean, 0.0
    since = t - PECK_HIT_AT
    return lean, -math.exp(-3.2 * since) * math.sin(2 * math.pi * 2.5 * since)


TIMER_PRESETS = (5, 15, 25, 50)


def timer_label(remaining: timedelta | None) -> str:
    if remaining is None:
        return "計時器：未啟動"
    seconds = max(int(remaining.total_seconds()), 0)
    if seconds < 60:
        return f"計時器：剩 {seconds} 秒"
    return f"計時器：剩 {math.ceil(seconds / 60)} 分鐘"


PALM_MAX_SEGMENTS = 7  # the trunk shows at most this many to-dos, soonest at the bottom
PALM_BASE_Y, PALM_TRUNK_MAX = 200.0, 126.0
PALM_SEGMENT_MAX = 22.0
PALM_STUMP = 8.0  # what is left of the trunk when every to-do is done


def palm_segment_height(count: int) -> float:
    return min(PALM_SEGMENT_MAX, PALM_TRUNK_MAX / count) if count else 0.0


def palm_segment_at(y: float, count: int) -> int | None:
    """Which trunk segment (0 = bottom, most urgent) is at window y, if any."""
    height = palm_segment_height(count)
    if not count or y > PALM_BASE_Y or y <= PALM_BASE_Y - count * height:
        return None
    return min(int((PALM_BASE_Y - y) // height), count - 1)


def palm_top(count: int) -> float:
    """Window y of the top of the trunk, where the crown sits."""
    return PALM_BASE_Y - count * palm_segment_height(count) - PALM_STUMP


# What a click on the bird makes it do next, in order.
ACTIONS = ("perch", "circle", "rest", "home")
SPOT_OF = {"perch": "perch", "circle": "perch", "rest": "rest", "home": "home"}  # where each action ends
HOP_SECONDS, ORBIT_SECONDS = 0.9, 2.8


def next_action(last: str) -> str:
    return ACTIONS[(ACTIONS.index(last) + 1) % len(ACTIONS)] if last in ACTIONS else ACTIONS[0]


def hop_offset(start: tuple[float, float], end: tuple[float, float], t: float,
               lift: float = 28.0) -> tuple[float, float]:
    """Position at fraction t of a short flight from start to end: eased, with an upward arc."""
    t = min(max(t, 0.0), 1.0)
    eased = (1 - math.cos(math.pi * t)) / 2
    x = start[0] + (end[0] - start[0]) * eased
    y = start[1] + (end[1] - start[1]) * eased - lift * math.sin(math.pi * t)
    return (x, y)


def orbit_pose(t: float, radius: float = 36.0, dip: float = 44.0) -> tuple[float, float, bool, bool]:
    """One lap around the palm starting and ending on its top: (dx, dy, behind the tree, facing right)."""
    angle = 2 * math.pi * min(max(t, 0.0), 1.0)
    forward = math.cos(angle) >= 0
    return (radius * math.sin(angle), dip * (1 - math.cos(angle)) / 2, not forward, forward)
