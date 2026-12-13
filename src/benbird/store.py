"""Read/write inbox.json. The file is the only coupling between fetchers and pet."""
from __future__ import annotations

import json
import os
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from benbird.models import SCHEMA_VERSION, Assignment, Inbox

DEFAULT_DIR = Path.home() / ".benbird"
INBOX_NAME = "inbox.json"


def save_inbox(inbox: Inbox, directory: Path = DEFAULT_DIR) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    payload = asdict(inbox)
    payload["fetched_at"] = inbox.fetched_at.isoformat()
    payload["assignments"] = [
        {**asdict(a), "due_at": a.due_at.isoformat()} for a in inbox.assignments
    ]
    target = directory / INBOX_NAME
    tmp = target.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, target)  # atomic: the pet never sees a half-written file
    return target


def load_inbox(directory: Path = DEFAULT_DIR) -> Inbox | None:
    target = directory / INBOX_NAME
    if not target.exists():
        return None
    raw = json.loads(target.read_text(encoding="utf-8"))
    if raw.get("schema_version") != SCHEMA_VERSION:
        raise ValueError(f"unsupported inbox schema: {raw.get('schema_version')!r}")
    assignments = tuple(
        Assignment(**{**a, "due_at": datetime.fromisoformat(a["due_at"])})
        for a in raw["assignments"]
    )
    return Inbox(
        fetched_at=datetime.fromisoformat(raw["fetched_at"]),
        source=raw["source"],
        assignments=assignments,
    )
