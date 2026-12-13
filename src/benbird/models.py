"""The data contract between fetchers and the pet (see docs/architecture.md)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

SCHEMA_VERSION = 1


@dataclass(frozen=True)
class Assignment:
    id: str  # stable across fetches, e.g. "cool:<course_id>:<assignment_id>"
    course: str
    title: str
    due_at: datetime  # timezone-aware
    url: str = ""
    submitted: bool = False
    note: str = ""  # optional one-line summary written by the Claude fetcher

    def __post_init__(self) -> None:
        if self.due_at.tzinfo is None:
            raise ValueError(f"due_at must be timezone-aware: {self.id}")


@dataclass(frozen=True)
class Inbox:
    """Everything one fetch run produced. Written atomically as inbox.json."""

    fetched_at: datetime
    source: str  # "ics" | "canvas_api" | "claude"
    assignments: tuple[Assignment, ...]
    schema_version: int = SCHEMA_VERSION
