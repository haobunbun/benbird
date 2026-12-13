"""Wires the pet window, bubble, tray icon, hourly fetch and nudges together."""
from __future__ import annotations

import sys
import threading
from datetime import datetime, timedelta

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QActionGroup, QDesktopServices, QIcon
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from dataclasses import replace

from benbird.config import ConfigError, load_config, load_stage_override
from benbird.fetchers.ics import TAIPEI, IcsError, IcsFetcher
from benbird.models import Inbox
from benbird.pet.audio import MODE_LABELS, MODES, SoundPlayer
from benbird.pet.bubble import Bubble
from benbird.pet.growth import STAGE_NAMES, days_together, resolve_stage
from benbird.pet.logic import LINES, NOTHING_DUE, next_nudge
from benbird.pet.state import load_state, save_state
from benbird.pet.window import PetWindow
from benbird.reminder import Nudge, Urgency, format_remaining, pending_nudges
from benbird.store import load_inbox, save_inbox

FETCH_EVERY_MS = 60 * 60 * 1000
CHECK_EVERY_MS = 60 * 1000
SNOOZE_FOR = timedelta(minutes=30)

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
        self._state = load_state(datetime.now(TAIPEI).date())
        save_state(self._state)  # records the first day on first run
        self._sound = SoundPlayer(self._state.sound_mode)
        self._snoozed: dict[str, datetime] = {}
        self._current: Nudge | None = None
        self._paused = False
        self._fetching = False

        self._menu = QMenu()
        self._stage_label = QAction("", self._menu, enabled=False)
        self._menu.addAction(self._stage_label)
        self._menu.addSeparator()
        refresh = QAction("現在更新", self._menu)
        refresh.triggered.connect(self.refresh)
        self._pause = QAction("暫停提醒", self._menu, checkable=True)
        self._pause.toggled.connect(self._set_paused)
        leave = QAction("離開", self._menu)
        leave.triggered.connect(app.quit)
        self._menu.addActions([refresh, self._pause])
        sound_menu = self._menu.addMenu("聲音")
        group = QActionGroup(sound_menu)
        for mode in MODES:
            action = QAction(MODE_LABELS[mode], sound_menu, checkable=True, checked=mode == self._sound.mode)
            action.triggered.connect(lambda _checked=False, m=mode: self._set_sound_mode(m))
            group.addAction(action)
            sound_menu.addAction(action)
        self._menu.addAction(leave)
        self._grow()
        self._grow_timer = QTimer(self)
        self._grow_timer.timeout.connect(self._grow)
        self._grow_timer.start(60 * 60 * 1000)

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
        nudge = next_nudge(self._nudges(), self._state.shown, self._snoozed, now)
        if nudge is None:
            return
        shown = {**self._state.shown, nudge.assignment.id: int(nudge.urgency)}
        self._state = replace(self._state, shown=shown)
        save_state(self._state)
        self._present(nudge, announce=True)

    def _present(self, nudge: Nudge, *, announce: bool) -> None:
        self._current = nudge
        a = nudge.assignment
        lines = [LINES[nudge.urgency], f"{a.course}｜{a.title}", f"剩 {format_remaining(nudge.remaining)}"]
        if a.note:
            lines.append(a.note)
        urgent = nudge.urgency >= Urgency.SOON
        if announce:
            bell = nudge.urgency is Urgency.BELL
            self._pet.excite(6 if urgent else 2.5, bell=bell)
            self._sound.play("bell", loops=3) if bell else self._sound.play(self._pet.stage.value)
        self._bubble.say("\n".join(lines), self._pet.anchor(), can_open=bool(a.url),
                         can_snooze=True, seconds=30 if urgent else 12)

    def _on_click(self) -> None:
        self._quiet()
        self._sound.play(self._pet.stage.value)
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
        self._quiet()

    def _snooze_current(self) -> None:
        if self._current:
            until = datetime.now(TAIPEI) + SNOOZE_FOR
            self._snoozed = {**self._snoozed, self._current.assignment.id: until}
        self._bubble.hide()
        self._quiet()

    def _quiet(self) -> None:
        self._pet.calm()
        self._sound.stop()

    def _set_sound_mode(self, mode: str) -> None:
        self._sound.mode = mode
        self._state = replace(self._state, sound_mode=mode)
        save_state(self._state)
        if mode == "off":
            self._sound.stop()

    def _grow(self) -> None:
        today = datetime.now(TAIPEI).date()
        stage = resolve_stage(load_stage_override(), self._state.first_seen, today)
        self._pet.stage = stage
        days = days_together(self._state.first_seen, today)
        self._stage_label.setText(f"{STAGE_NAMES[stage]}（第 {days} 天）")

    def _set_paused(self, paused: bool) -> None:
        self._paused = paused
        if paused:
            self._bubble.hide()
            self._quiet()


def main() -> int:
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    controller = Controller(app)
    controller.start()
    return app.exec()
