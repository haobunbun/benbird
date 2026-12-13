"""Read assignments from iCal feeds: the Duet-maintained Google Calendar or NTU COOL's own feed."""
from __future__ import annotations

import hashlib
import re
import urllib.request
from datetime import date, datetime, time, timedelta, timezone

from icalendar import Calendar

from benbird.models import Assignment, Inbox

TAIPEI = timezone(timedelta(hours=8))  # no DST, so a fixed offset is enough
MAX_BYTES = 5 * 1024 * 1024
TIMEOUT_SECONDS = 20
KEEP_OVERDUE_FOR = timedelta(days=1)
DEFAULT_COURSE = "未分類"
NOTE_MAX = 40  # the bubble is small; NTU COOL descriptions are whole assignment pages

_LEADING = re.compile(r"^\[(?P<course>[^\]]+)\]\s*(?P<title>.+)$")  # "[課程] 作業" (Duet prompt)
_COURSE_CODE = re.compile(r"\s*[（(][A-Za-z]{2,}\d{3,}[^）)]*[）)]\s*$")  # "財務管理 (FIN3001-01、ECON5144-01)"
_TRAILING = re.compile(r"^(?P<title>.+?)\s*\[(?P<course>[^\]]+)\]$")  # "作業 [課程]" (Canvas feed)


class IcsError(Exception):
    """Raised with a message that never contains the feed URL (the URL is a secret)."""


def split_summary(summary: str) -> tuple[str, str]:
    """Return (course, title)."""
    text = summary.strip()
    match = _LEADING.match(text) or _TRAILING.match(text)
    if match:
        course = _COURSE_CODE.sub("", match["course"]).strip() or match["course"].strip()
        return course, match["title"].strip()
    return DEFAULT_COURSE, text


def _as_due(value: date | datetime) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=TAIPEI)
    return datetime.combine(value, time(23, 59), tzinfo=TAIPEI)  # all-day event


def _due_of(event) -> datetime | None:
    end, start = event.get("DTEND"), event.get("DTSTART")
    if end is not None and isinstance(end.dt, datetime):
        return _as_due(end.dt)
    if start is None:
        return None
    # All-day DTEND is exclusive (the next day), so an all-day event is due on DTSTART.
    return _as_due(start.dt)


def _link_and_note(event) -> tuple[str, str]:
    lines = [ln.strip() for ln in str(event.get("DESCRIPTION", "")).splitlines() if ln.strip()]
    url = str(event.get("URL", "")).strip()
    if lines and lines[0].startswith("https://"):
        url = url or lines[0]
        lines = lines[1:]
    if not url.startswith("https://"):
        url = ""
    note = lines[0] if lines else ""
    if len(note) > NOTE_MAX:
        note = note[: NOTE_MAX - 1] + "…"
    return url, note


def _stable_id(course: str, title: str) -> str:
    digest = hashlib.sha1(f"{course}|{title}".encode("utf-8")).hexdigest()[:12]
    return f"ics:{digest}"


def parse_ics(text: str, now: datetime) -> tuple[Assignment, ...]:
    """Events as assignments, deduplicated by course + title, soonest first."""
    try:
        calendar = Calendar.from_ical(text)
    except ValueError as exc:
        raise IcsError("行事曆內容不是有效的 iCal 格式") from exc

    by_id: dict[str, Assignment] = {}
    for event in calendar.walk("VEVENT"):
        if str(event.get("STATUS", "")).upper() == "CANCELLED":
            continue
        summary = str(event.get("SUMMARY", "")).strip()
        due = _due_of(event)
        if not summary or due is None or due < now - KEEP_OVERDUE_FOR:
            continue
        course, title = split_summary(summary)
        url, note = _link_and_note(event)
        item = Assignment(_stable_id(course, title), course, title, due, url=url, note=note)
        kept = by_id.get(item.id)
        if kept is None or item.due_at < kept.due_at:  # on duplicates, nag for the earlier deadline
            by_id[item.id] = item
    return tuple(sorted(by_id.values(), key=lambda a: a.due_at))


def download(url: str) -> str:
    if url.startswith("webcal://"):
        url = "https://" + url[len("webcal://"):]
    if not url.startswith("https://"):
        raise IcsError("行事曆網址必須是 https:// 或 webcal:// 開頭")
    try:
        with urllib.request.urlopen(url, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310
            body = response.read(MAX_BYTES + 1)
    except Exception as exc:  # urllib errors embed the URL; keep it out of logs
        raise IcsError(f"下載行事曆失敗（{type(exc).__name__}）") from None
    if len(body) > MAX_BYTES:
        raise IcsError("行事曆檔案過大")
    return body.decode("utf-8", errors="replace")


class IcsFetcher:
    name = "ics"

    def __init__(self, urls: tuple[str, ...]) -> None:
        if not urls:
            raise IcsError("沒有設定行事曆網址")
        self._urls = urls

    def fetch(self) -> Inbox:
        now = datetime.now(TAIPEI)
        merged: dict[str, Assignment] = {}
        for url in self._urls:
            for item in parse_ics(download(url), now):
                merged.setdefault(item.id, item)
        ordered = tuple(sorted(merged.values(), key=lambda a: a.due_at))
        return Inbox(fetched_at=now, source=self.name, assignments=ordered)
