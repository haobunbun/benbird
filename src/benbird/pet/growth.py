"""The bird grows up with you: chick in month one, juvenile in month two, adult after."""
from __future__ import annotations

from datetime import date
from enum import Enum

DAYS_PER_STAGE = 30


class Stage(str, Enum):
    CHICK = "chick"
    JUVENILE = "juvenile"
    ADULT = "adult"


STAGE_NAMES = {Stage.CHICK: "雛鳥", Stage.JUVENILE: "亞成鳥", Stage.ADULT: "成鳥"}


def days_together(first_seen: date, today: date) -> int:
    return max((today - first_seen).days, 0) + 1  # the first day counts as day 1


def stage_for(first_seen: date, today: date) -> Stage:
    elapsed = max((today - first_seen).days, 0)
    if elapsed < DAYS_PER_STAGE:
        return Stage.CHICK
    if elapsed < 2 * DAYS_PER_STAGE:
        return Stage.JUVENILE
    return Stage.ADULT


def resolve_stage(override: str, first_seen: date, today: date) -> Stage:
    """`override` comes from config.toml: "auto" or a stage name (for previewing)."""
    return stage_for(first_seen, today) if override == "auto" else Stage(override)
