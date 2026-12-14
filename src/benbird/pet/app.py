"""Wires the pet window, bubble, tray icon, hourly fetch and nudges together."""
from __future__ import annotations

import sys
import threading
from datetime import datetime, timedelta

from PySide6.QtCore import QLockFile, QObject, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QActionGroup, QDesktopServices, QIcon
from PySide6.QtWidgets import QApplication, QFileDialog, QInputDialog, QMenu, QSystemTrayIcon

from dataclasses import replace

from benbird.config import ConfigError, load_config, load_stage_override
from benbird.fetchers.ics import TAIPEI, IcsError, IcsFetcher
from benbird.models import Inbox
from benbird.pet.audio import BELL_FILE_FILTER, MODE_LABELS, MODES, SoundPlayer, prepare_sounds
from benbird.pet.bubble import Bubble
from benbird.pet.growth import STAGE_NAMES, days_together, resolve_stage
from benbird.pet.logic import (
    LINES, NOTHING_DUE, PALM_MAX_SEGMENTS, TIMER_PRESETS, next_nudge, prune_done, timer_label, without_done,
)
from benbird.pet.state import load_state, save_state
from benbird.pet.window import PetWindow
from benbird.reminder import Nudge, Urgency, format_remaining, pending_nudges
from benbird.store import DEFAULT_DIR, load_inbox, save_inbox

FETCH_EVERY_MS = 60 * 60 * 1000
CHECK_EVERY_MS = 60 * 1000
SNOOZE_FOR = timedelta(minutes=30)
BELL_STRIKES = 3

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
        self._sound = SoundPlayer(self._state.sound_mode, self._state.bell_file)
        self._snoozed: dict[str, datetime] = {}
        self._current: Nudge | None = None
        self._paused = False
        self._fetching = False
        self._countdown_end: datetime | None = None
        self._palm: tuple[Nudge, ...] = ()  # what each trunk segment stands for, bottom first
        self._countdown_minutes = 0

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
        undo_done = QAction("取消上一個「我交了」", self._menu)
        undo_done.triggered.connect(self._undo_done)
        self._menu.addActions([refresh, self._pause, undo_done])
        sound_menu = self._menu.addMenu("聲音")
        group = QActionGroup(sound_menu)
        for mode in MODES:
            action = QAction(MODE_LABELS[mode], sound_menu, checkable=True, checked=mode == self._sound.mode)
            action.triggered.connect(lambda _checked=False, m=mode: self._set_sound_mode(m))
            group.addAction(action)
            sound_menu.addAction(action)
        sound_menu.addSeparator()
        pick_bell = QAction("選擇鐘聲檔案…", sound_menu)
        pick_bell.triggered.connect(self._pick_bell_file)
        reset_bell = QAction("恢復預設鐘聲", sound_menu)
        reset_bell.triggered.connect(lambda: self._set_bell_file(""))
        sound_menu.addActions([pick_bell, reset_bell])
        timer_menu = self._menu.addMenu("計時器")
        self._timer_status = QAction(timer_label(None), timer_menu, enabled=False)
        timer_menu.addAction(self._timer_status)
        timer_menu.addSeparator()
        for minutes in TIMER_PRESETS:
            preset = QAction(f"{minutes} 分鐘", timer_menu)
            preset.triggered.connect(lambda _checked=False, m=minutes: self.start_countdown(m))
            timer_menu.addAction(preset)
        custom = QAction("自訂…", timer_menu)
        custom.triggered.connect(self._ask_countdown)
        cancel = QAction("取消計時", timer_menu)
        cancel.triggered.connect(self.cancel_countdown)
        timer_menu.addActions([custom, cancel])
        timer_menu.aboutToShow.connect(self._refresh_timer_status)
        self._countdown = QTimer(self, singleShot=True)
        self._countdown.timeout.connect(self._countdown_done)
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
        self._pet.struck.connect(self._sound.play_bell)
        self._pet.segment_clicked.connect(self._on_segment)
        self._pet.palm_clicked.connect(self._on_palm)
        self._bubble.hidden.connect(lambda: self._sync_palm())
        self._bubble.open_clicked.connect(self._open_current)
        self._bubble.snooze_clicked.connect(self._snooze_current)
        self._bubble.done_clicked.connect(self._mark_current_done)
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
        prepare_sounds()
        QTimer.singleShot(300, self._sound.warm_up)
        QTimer.singleShot(300, self._bubble.warm_up)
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
        kept = prune_done(self._state.done, {a.id for a in inbox.assignments})
        if kept != self._state.done:
            self._state = replace(self._state, done=kept)
            save_state(self._state)
        self._check()

    def _on_fetch_failed(self, message: str) -> None:
        self._fetching = False
        self._problem = message
        print(f"更新失敗：{message}", file=sys.stderr)

    # --- nudging ---
    def _nudges(self) -> tuple[Nudge, ...]:
        if self._inbox is None:
            return ()
        nudges = pending_nudges(self._inbox.assignments, datetime.now(TAIPEI))
        return without_done(nudges, self._state.done)

    def _sync_palm(self, selected: Nudge | None = None) -> None:
        self._palm = self._nudges()[:PALM_MAX_SEGMENTS]
        ids = [n.assignment.id for n in self._palm]
        index = ids.index(selected.assignment.id) if selected and selected.assignment.id in ids else None
        self._pet.set_todos([int(n.urgency) for n in self._palm], index)

    def _on_segment(self, index: int) -> None:
        if index < len(self._palm):
            self._quiet()
            self._present(self._palm[index], announce=False)

    def _on_palm(self) -> None:
        total = len(self._nudges())
        text = f"椰子樹上還有 {total} 件事，點樹幹的一節看內容。" if total else "椰子樹清空了，今天可以早點睡。"
        self._current = None
        self._bubble.say(text, self._pet.anchor(), can_open=False, can_snooze=False, seconds=6)

    def _check(self) -> None:
        if not self._bubble.isVisible():
            self._sync_palm()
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
        self._sync_palm(selected=nudge)
        a = nudge.assignment
        lines = [LINES[nudge.urgency], f"{a.course}｜{a.title}", f"剩 {format_remaining(nudge.remaining)}"]
        if a.note:
            lines.append(a.note)
        urgent = nudge.urgency >= Urgency.SOON
        if announce:
            if nudge.urgency is Urgency.BELL:
                self._pet.ring(BELL_STRIKES)  # each strike plays the bell through `struck`
            else:
                self._pet.excite(6 if urgent else 2.5)
                self._sound.play(self._pet.stage.value)
        self._bubble.say("\n".join(lines), self._pet.anchor(), can_open=bool(a.url),
                         can_snooze=True, seconds=30 if urgent else 12)

    def _on_click(self) -> None:
        self._quiet()
        self._pet.act_next()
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

    # --- countdown timer ---
    def start_countdown(self, minutes: int) -> None:
        self._countdown_minutes = minutes
        self._countdown_end = datetime.now(TAIPEI) + timedelta(minutes=minutes)
        self._countdown.start(minutes * 60 * 1000)
        self._bubble.say(f"開始計時 {minutes} 分鐘，時間到我敲鐘。", self._pet.anchor(),
                         can_open=False, can_snooze=False, seconds=4)

    def cancel_countdown(self) -> None:
        self._countdown.stop()
        self._countdown_end = None

    def _ask_countdown(self) -> None:
        minutes, ok = QInputDialog.getInt(None, "計時器", "幾分鐘？", 25, 1, 600)
        if ok:
            self.start_countdown(minutes)

    def _refresh_timer_status(self) -> None:
        remaining = None if self._countdown_end is None else self._countdown_end - datetime.now(TAIPEI)
        self._timer_status.setText(timer_label(remaining))

    def _countdown_done(self) -> None:
        self._countdown_end = None
        self._current = None
        self._pet.ring(BELL_STRIKES)
        self._bubble.say(f"時間到，{self._countdown_minutes} 分鐘結束了。", self._pet.anchor(),
                         can_open=False, can_snooze=False, seconds=15)

    def _quiet(self) -> None:
        self._pet.calm()
        self._sound.stop()

    def _set_sound_mode(self, mode: str) -> None:
        self._sound.mode = mode
        self._state = replace(self._state, sound_mode=mode)
        save_state(self._state)
        if mode == "off":
            self._sound.stop()

    def _pick_bell_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(None, "選擇鐘聲", "", BELL_FILE_FILTER)
        if path:
            self._set_bell_file(path)

    def _set_bell_file(self, path: str) -> None:
        self._sound.stop()
        self._sound.bell_file = path
        self._state = replace(self._state, bell_file=path)
        save_state(self._state)

    def _grow(self) -> None:
        today = datetime.now(TAIPEI).date()
        stage = resolve_stage(load_stage_override(), self._state.first_seen, today)
        self._pet.stage = stage
        days = days_together(self._state.first_seen, today)
        self._stage_label.setText(f"{STAGE_NAMES[stage]}（第 {days} 天）")

    def _mark_current_done(self) -> None:
        if self._current and self._current.assignment.id not in self._state.done:
            self._state = replace(self._state, done=(*self._state.done, self._current.assignment.id))
            save_state(self._state)
        self._bubble.hide()
        self._quiet()

    def _undo_done(self) -> None:
        if not self._state.done:
            text = "沒有標記過「我交了」的作業。"
        else:
            self._state = replace(self._state, done=self._state.done[:-1])
            save_state(self._state)
            text = "好，那份作業我會繼續提醒。"
        self._current = None
        self._bubble.say(text, self._pet.anchor(), can_open=False, can_snooze=False, seconds=5)

    def _set_paused(self, paused: bool) -> None:
        self._paused = paused
        if paused:
            self._bubble.hide()
            self._quiet()


def main() -> int:
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    DEFAULT_DIR.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(DEFAULT_DIR / "benbird.lock"))  # one bird per desktop
    if not lock.tryLock(100):
        return 0
    controller = Controller(app)
    controller.start()
    return app.exec()
