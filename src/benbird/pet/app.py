"""Wires the pet window, bubble, tray icon, hourly fetch and nudges together."""
from __future__ import annotations

import json
import sys
import threading
from datetime import datetime, timedelta

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QDesktopServices, QIcon
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from benbird.config import ConfigError, load_config
from benbird.fetchers.ics import TAIPEI, IcsError, IcsFetcher
from benbird.models import Inbox
from benbird.pet.bubble import Bubble
from benbird.pet.logic import LINES, NOTHING_DUE, next_nudge
from benbird.pet.window import PetWindow
from benbird.reminder import Nudge, Urgency, format_remaining, pending_nudges
from benbird.store import DEFAULT_DIR, load_inbox, save_inbox

FETCH_EVERY_MS = 60 * 60 * 1000
CHECK_EVERY_MS = 60 * 1000
SNOOZE_FOR = timedelta(minutes=30)
STATE_PATH = DEFAULT_DIR / "state.json"


def _load_shown() -> dict[str, int]:
    try:
        raw = json.loads(STATE_PATH.read_text(encoding="utf-8"))
        return {str(k): int(v) for k, v in raw.get("shown", {}).items()}
    except (OSError, ValueError, AttributeError):
        return {}


def _save_shown(shown: dict[str, int]) -> None:
    try:
        DEFAULT_DIR.mkdir(parents=True, exist_ok=True)
        STATE_PATH.write_text(json.dumps({"shown": shown}), encoding="utf-8")
    except OSError as exc:
        print(f"無法儲存提醒紀錄：{exc}", file=sys.stderr)


class Controller(QObject):
    fetched = Signal(object)
    fetch_failed = Signal(str)

    def __init__(self, app: QApplication) -> None:
        super().__init__()
        self._app = app
        self._pet = PetWindow()
        self._bubble = Bubble()
        self._inbox: Inbox | None = None
        self._problem = ""
        self._shown = _load_shown()
        self._snoozed: dict[str, datetime] = {}
        self._current: Nudge | None = None
        self._paused = False
        self._fetching = False

        self._menu = QMenu()
        refresh = QAction("現在更新", self._menu)
        refresh.triggered.connect(self.refresh)
        self._pause = QAction("暫停提醒", self._menu, checkable=True)
        self._pause.toggled.connect(self._set_paused)
        leave = QAction("離開", self._menu)
        leave.triggered.connect(app.quit)
        self._menu.addActions([refresh, self._pause, leave])

        self._tray = QSystemTrayIcon(QIcon(self._pet.icon_pixmap()), self)
        self._tray.setToolTip("笨鳥先飛")
        self._tray.setContextMenu(self._menu)
        self._tray.show()

        self._pet.clicked.connect(self._on_click)
        self._pet.menu_requested.connect(self._menu.popup)
        self._bubble.open_clicked.connect(self._open_current)
        self._bubble.snooze_clicked.connect(self._snooze_current)
        self.fetched.connect(self._on_fetched)
        self.fetch_failed.connect(self._on_fetch_failed)

        self._fetch_timer = QTimer(self)
        self._fetch_timer.timeout.connect(self.refresh)
        self._fetch_timer.start(FETCH_EVERY_MS)
        self._check_timer = QTimer(self)
        self._check_timer.timeout.connect(self._check)
        self._check_timer.start(CHECK_EVERY_MS)

    def start(self) -> None:
        self._pet.show()
        self._pet.move_to_corner()
        try:
            self._inbox = load_inbox()
        except (OSError, ValueError, KeyError, TypeError) as exc:
            self._problem = f"讀不到上次的作業清單：{exc}"
        self.refresh()
        QTimer.singleShot(1500, self._check)

    # --- fetching (network on a worker thread, results come back as signals) ---
    def refresh(self) -> None:
        if self._fetching:
            return
        self._fetching = True
        threading.Thread(target=self._fetch_worker, daemon=True).start()

    def _fetch_worker(self) -> None:
        try:
            inbox = IcsFetcher(load_config().ics_urls).fetch()
            save_inbox(inbox)
            self.fetched.emit(inbox)
        except (ConfigError, IcsError, OSError) as exc:
            self.fetch_failed.emit(str(exc))

    def _on_fetched(self, inbox: Inbox) -> None:
        self._fetching = False
        self._inbox, self._problem = inbox, ""
        self._check()

    def _on_fetch_failed(self, message: str) -> None:
        self._fetching = False
        self._problem = message
        print(f"更新失敗：{message}", file=sys.stderr)

    # --- nudging ---
    def _nudges(self) -> tuple[Nudge, ...]:
        if self._inbox is None:
            return ()
        return pending_nudges(self._inbox.assignments, datetime.now(TAIPEI))

    def _check(self) -> None:
        if self._paused or self._bubble.isVisible():
            return
        now = datetime.now(TAIPEI)
        nudge = next_nudge(self._nudges(), self._shown, self._snoozed, now)
        if nudge is None:
            return
        self._shown = {**self._shown, nudge.assignment.id: int(nudge.urgency)}
        _save_shown(self._shown)
        self._present(nudge, announce=True)

    def _present(self, nudge: Nudge, *, announce: bool) -> None:
        self._current = nudge
        a = nudge.assignment
        lines = [LINES[nudge.urgency], f"{a.course}｜{a.title}", f"剩 {format_remaining(nudge.remaining)}"]
        if a.note:
            lines.append(a.note)
        urgent = nudge.urgency >= Urgency.SOON
        if announce:
            self._pet.excite(6 if urgent else 2.5, bell=nudge.urgency is Urgency.BELL)
        self._bubble.say("\n".join(lines), self._pet.anchor(), can_open=bool(a.url),
                         can_snooze=True, seconds=30 if urgent else 12)

    def _on_click(self) -> None:
        self._pet.calm()
        nudges = self._nudges()
        if nudges:
            self._present(nudges[0], announce=False)
            return
        self._current = None
        text = self._problem if (self._problem and self._inbox is None) else NOTHING_DUE
        self._bubble.say(text, self._pet.anchor(), can_open=False, can_snooze=False, seconds=8)

    def _open_current(self) -> None:
        if self._current and self._current.assignment.url.startswith("https://"):
            QDesktopServices.openUrl(QUrl(self._current.assignment.url))
        self._bubble.hide()
        self._pet.calm()

    def _snooze_current(self) -> None:
        if self._current:
            until = datetime.now(TAIPEI) + SNOOZE_FOR
            self._snoozed = {**self._snoozed, self._current.assignment.id: until}
        self._bubble.hide()
        self._pet.calm()

    def _set_paused(self, paused: bool) -> None:
        self._paused = paused
        if paused:
            self._bubble.hide()
            self._pet.calm()


def main() -> int:
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    controller = Controller(app)
    controller.start()
    return app.exec()
