from datetime import datetime, timedelta, timezone

import pytest

from benbird.models import Assignment
from benbird.pet.logic import look_vector, next_nudge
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
