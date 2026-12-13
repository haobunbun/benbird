from datetime import datetime

import pytest

from benbird.fetchers.ics import TAIPEI, IcsError, download, parse_ics, split_summary

NOW = datetime(2026, 12, 13, 12, 0, tzinfo=TAIPEI)


def event(summary: str, body: str) -> str:
    return f"BEGIN:VEVENT\r\nUID:{abs(hash(summary + body))}@x\r\nSUMMARY:{summary}\r\n{body}\r\nEND:VEVENT\r\n"


def cal(*events: str) -> str:
    return "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//t//t//\r\n" + "".join(events) + "END:VCALENDAR\r\n"


@pytest.mark.parametrize(
    ("summary", "expected"),
    [
        ("[機器學習] HW4", ("機器學習", "HW4")),
        ("HW4 報告 [文字探勘 Text Mining]", ("文字探勘 Text Mining", "HW4 報告")),
        ("期末考", ("未分類", "期末考")),
        ("Assignment 3 [財務管理 (FIN3001-01、ECON5144-01)]", ("財務管理", "Assignment 3")),
        ("HW [Vibe Coding 實踐：AI時代的程式設計 (CSIE1931)]", ("Vibe Coding 實踐：AI時代的程式設計", "HW")),
        ("HW [(ABC1234)]", ("(ABC1234)", "HW")),
    ],
)
def test_split_summary(summary, expected):
    assert split_summary(summary) == expected


def test_duet_style_event():
    text = cal(event(
        "[機器學習] HW4",
        "DTSTART:20261220T152900Z\r\nDTEND:20261220T155900Z\r\n"
        "DESCRIPTION:https://cool.ntu.edu.tw/courses/1/assignments/2\\n交 notebook 與報告",
    ))
    (a,) = parse_ics(text, NOW)
    assert (a.course, a.title) == ("機器學習", "HW4")
    assert a.due_at == datetime(2026, 12, 20, 23, 59, tzinfo=TAIPEI)
    assert a.url == "https://cool.ntu.edu.tw/courses/1/assignments/2"
    assert a.note == "交 notebook 與報告"


def test_all_day_event_is_due_end_of_start_day():
    text = cal(event("HW [課]", "DTSTART;VALUE=DATE:20261218\r\nDTEND;VALUE=DATE:20261219"))
    (a,) = parse_ics(text, NOW)
    assert a.due_at == datetime(2026, 12, 18, 23, 59, tzinfo=TAIPEI)


def test_duplicates_collapse_and_old_or_cancelled_events_drop():
    text = cal(
        event("[課] HW1", "DTEND:20261215T100000Z\r\nDTSTART:20261215T093000Z"),
        event("[課] HW1", "DTEND:20261216T100000Z\r\nDTSTART:20261216T093000Z"),
        event("[課] 舊作業", "DTEND:20261201T100000Z\r\nDTSTART:20261201T093000Z"),
        event("[課] 取消", "DTEND:20261220T100000Z\r\nDTSTART:20261220T093000Z\r\nSTATUS:CANCELLED"),
    )
    items = parse_ics(text, NOW)
    assert [a.title for a in items] == ["HW1"]
    assert items[0].due_at.day == 15


def test_non_https_link_is_dropped():
    text = cal(event("[課] HW", "DTEND:20261220T100000Z\r\nDTSTART:20261220T093000Z\r\nURL:javascript:alert(1)"))
    assert parse_ics(text, NOW)[0].url == ""


def test_invalid_ics_and_bad_scheme_raise():
    with pytest.raises(IcsError):
        parse_ics("not a calendar", NOW)
    with pytest.raises(IcsError):
        download("file:///etc/passwd")


def test_long_description_is_trimmed_for_the_bubble():
    text = cal(event("[課] HW", "DTEND:20261220T100000Z\r\nDTSTART:20261220T093000Z\r\nDESCRIPTION:" + "很長的作業說明" * 30))
    note = parse_ics(text, NOW)[0].note
    assert len(note) == 40 and note.endswith("…")
