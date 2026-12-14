from datetime import datetime, timedelta, timezone

import pytest

from benbird.models import Assignment
from benbird.pet.logic import (
    PECK_HIT_AT, look_vector, next_nudge, palm_segment_at, palm_segment_height, peck_pose, prune_done,
    timer_label, without_done,
)
from benbird.reminder import Urgency, format_remaining, pending_nudges

NOW = datetime(2026, 12, 13, 12, 0, tzinfo=timezone(timedelta(hours=8)))


def nudges(**hours: float):
    return pending_nudges(tuple(Assignment(k, "課", k, NOW + timedelta(hours=h)) for k, h in hours.items()), NOW)


def test_look_vector_direction_and_clamp():
    assert look_vector((0, 0), (0, 0)) == (0.0, 0.0)
    assert look_vector((0, 0), (150, 0)) == pytest.approx((0.5, 0.0))
    x, y = look_vector((0, 0), (3000, 4000))
    assert (x, y) == pytest.approx((0.6, 0.8))


def test_next_nudge_ignores_calm_and_picks_soonest():
    assert next_nudge(nudges(far=200), {}, {}, NOW) is None
    assert next_nudge(nudges(far=200, mid=40, near=2), {}, {}, NOW).assignment.id == "near"


def test_next_nudge_only_repeats_when_level_rises():
    shown = {"a": int(Urgency.HEADS_UP)}
    assert next_nudge(nudges(a=40), shown, {}, NOW) is None
    assert next_nudge(nudges(a=20), shown, {}, NOW).urgency is Urgency.SOON


def test_next_nudge_respects_snooze():
    later = {"a": NOW + timedelta(minutes=30)}
    assert next_nudge(nudges(a=2, b=40), {}, later, NOW).assignment.id == "b"
    assert next_nudge(nudges(a=2), {}, later, NOW + timedelta(minutes=31)).assignment.id == "a"


@pytest.mark.parametrize(("minutes", "text"), [(45, "45 分鐘"), (150, "2 小時"), (47 * 60, "47 小時"), (72 * 60, "3 天")])
def test_format_remaining(minutes, text):
    assert format_remaining(timedelta(minutes=minutes)) == text


def test_peck_pose_leans_in_hits_then_rings():
    assert peck_pose(0.0) == (0.0, 0.0)
    lean, swing = peck_pose(PECK_HIT_AT)
    assert lean == pytest.approx(1.0) and swing == pytest.approx(0.0)
    lean, swing = peck_pose(PECK_HIT_AT + 0.1)
    assert lean < 1.0 and swing < 0  # the bell swings away from the bird
    assert peck_pose(0.9)[0] == 0.0 and abs(peck_pose(0.9)[1]) < 0.15


@pytest.mark.parametrize(
    ("remaining", "text"),
    [(None, "計時器：未啟動"), (timedelta(seconds=42), "計時器：剩 42 秒"),
     (timedelta(minutes=24, seconds=10), "計時器：剩 25 分鐘"), (timedelta(seconds=-5), "計時器：剩 0 秒")],
)
def test_timer_label(remaining, text):
    assert timer_label(remaining) == text


def test_done_assignments_are_skipped_and_pruned():
    left = without_done(nudges(a=2, b=40), ("a",))
    assert [n.assignment.id for n in left] == ["b"]
    assert next_nudge(left, {}, {}, NOW).assignment.id == "b"
    assert prune_done(("a", "gone", "b"), {"a", "b", "c"}) == ("a", "b")


def test_palm_segments_shrink_and_hit_test():
    assert palm_segment_height(0) == 0 and palm_segment_at(190, 0) is None
    assert palm_segment_height(3) == 22 and palm_segment_height(7) == 18
    assert palm_segment_at(199, 3) == 0 and palm_segment_at(170, 3) == 1 and palm_segment_at(140, 3) == 2
    assert palm_segment_at(120, 3) is None  # above the trunk: the crown
    assert palm_segment_at(205, 3) is None


def test_click_cycles_through_the_actions_and_back_home():
    from benbird.pet.logic import ACTIONS, next_action
    seen, action = [], "home"
    for _ in ACTIONS:
        action = next_action(action)
        seen.append(action)
    assert seen == ["perch", "circle", "rest", "home"]
    assert next_action("unknown") == "perch"


def test_hop_starts_and_ends_on_its_spots_and_arcs_upward():
    from benbird.pet.logic import hop_offset
    assert hop_offset((0, 0), (80, -60), 0.0) == (0, 0)
    end = hop_offset((0, 0), (80, -60), 1.0)
    assert abs(end[0] - 80) < 1e-6 and abs(end[1] + 60) < 1e-6
    assert hop_offset((0, 0), (80, 0), 0.5)[1] < 0  # screen y grows downward


def test_orbit_leaves_and_returns_to_the_top_and_passes_behind_the_tree():
    from benbird.pet.logic import orbit_pose
    for t in (0.0, 1.0):
        dx, dy, behind, _ = orbit_pose(t)
        assert abs(dx) < 1e-6 and abs(dy) < 1e-6 and not behind
    dx, dy, behind, right = orbit_pose(0.5)
    assert behind and not right and dy > 0 and abs(dx) < 1e-6
    assert orbit_pose(0.25)[0] > 0 > orbit_pose(0.75)[0]


def test_palm_top_drops_as_todos_are_done():
    from benbird.pet.logic import PALM_BASE_Y, palm_top
    assert palm_top(5) < palm_top(2) < palm_top(0) < PALM_BASE_Y
