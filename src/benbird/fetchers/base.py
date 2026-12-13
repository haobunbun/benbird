"""Every data source implements this and returns an Inbox; nothing else is shared."""
from __future__ import annotations

from typing import Protocol

from benbird.models import Inbox


class Fetcher(Protocol):
    name: str

    def fetch(self) -> Inbox: ...


# Planned implementations (see docs/architecture.md, section 3):
#   ics.py         NTU COOL calendar feed URL -> Inbox          (M1, no login needed)
#   canvas_api.py  Canvas REST API with a personal token        (M2, if NTU COOL allows tokens)
#   The Claude fetcher is not Python: it is the scheduled-task prompt in scheduled/,
#   which writes inbox.json directly.
