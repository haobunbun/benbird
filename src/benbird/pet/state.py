"""Small things the pet remembers between runs, in ~/.benbird/state.json."""
from __future__ import annotations

import json
import sys
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path

from benbird.store import DEFAULT_DIR

STATE_NAME = "state.json"


@dataclass(frozen=True)
class PetState:
    first_seen: date
    sound_mode: str = "headphones"
    bell_file: str = ""  # a song or sound the user picked to replace the bell
    shown: dict[str, int] = field(default_factory=dict)  # assignment id -> highest level announced
    done: tuple[str, ...] = ()  # assignments the user marked as handed in, oldest first


def load_state(today: date, directory: Path = DEFAULT_DIR) -> PetState:
    try:
        raw = json.loads((directory / STATE_NAME).read_text(encoding="utf-8"))
        return PetState(
            first_seen=date.fromisoformat(raw["first_seen"]) if "first_seen" in raw else today,
            sound_mode=str(raw.get("sound_mode", "headphones")),
            bell_file=str(raw.get("bell_file", "")),
            shown={str(k): int(v) for k, v in raw.get("shown", {}).items()},
            done=tuple(str(i) for i in raw.get("done", [])),
        )
    except (OSError, ValueError, TypeError, AttributeError):
        return PetState(first_seen=today)


def save_state(state: PetState, directory: Path = DEFAULT_DIR) -> None:
    try:
        directory.mkdir(parents=True, exist_ok=True)
        payload = {**asdict(state), "first_seen": state.first_seen.isoformat()}
        (directory / STATE_NAME).write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    except OSError as exc:
        print(f"無法儲存狀態：{exc}", file=sys.stderr)
