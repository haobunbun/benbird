"""`uv run python -m benbird.fetch`: refresh inbox.json and print what the bird would say."""
from __future__ import annotations

import sys
from datetime import datetime

from benbird.config import ConfigError, load_config
from benbird.fetchers.ics import TAIPEI, IcsError, IcsFetcher
from benbird.reminder import pending_nudges
from benbird.store import save_inbox


def main() -> int:
    try:
        inbox = IcsFetcher(load_config().ics_urls).fetch()
    except (ConfigError, IcsError) as exc:
        print(f"錯誤：{exc}", file=sys.stderr)
        return 1
    path = save_inbox(inbox)
    nudges = pending_nudges(inbox.assignments, datetime.now(TAIPEI))
    print(f"已更新 {path}，未到期作業 {len(nudges)} 份")
    for n in nudges:
        hours = n.remaining.total_seconds() / 3600
        left = f"{hours:.0f} 小時" if hours < 48 else f"{hours / 24:.0f} 天"
        print(f"  [{n.urgency.name:8}] 剩 {left:>7}  {n.assignment.course}｜{n.assignment.title}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
