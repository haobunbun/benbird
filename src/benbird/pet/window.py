"""The pet itself: a small transparent, frameless, always-on-top window."""
from __future__ import annotations

import math
import random

from PySide6.QtCore import QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QCursor, QPainter, QPixmap
from PySide6.QtWidgets import QWidget

from benbird.pet import art
from benbird.pet.growth import Stage
from benbird.pet.logic import PECK_HIT_AT, PECK_SECONDS, look_vector, palm_segment_at, peck_pose

TICK_MS = 50
SLEEP_AFTER_TICKS = 60 * 1000 // TICK_MS
DRAG_THRESHOLD = 6
PECK_TICKS = int(PECK_SECONDS * 1000 / TICK_MS)
LINGER_TICKS = 1200 // TICK_MS  # the bell stays a moment after the last strike


class PetWindow(QWidget):
    clicked = Signal()
    menu_requested = Signal(QPoint)
    struck = Signal()  # the bill just hit the bell
    segment_clicked = Signal(int)  # a trunk segment of the palm, 0 = bottom
    palm_clicked = Signal()  # the palm, but not on a segment

    def __init__(self) -> None:
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(art.CANVAS_W + art.PALM_W, art.CANVAS_H)
        self.setCursor(Qt.OpenHandCursor)

        self.stage = Stage.ADULT
        self._look = (0.0, 0.0)
        self._facing_right = False
        self._todos: list[int] = []  # urgency of each palm segment, bottom first
        self._selected: int | None = None
        self._last_cursor = QCursor.pos()
        self._still_ticks = 0
        self._blink_ticks = 0
        self._ticks = 0
        self._flap_until = 0
        self._ring_start: int | None = None  # tick at which the bell scene began
        self._ring_strikes = 0
        self._press: QPoint | None = None
        self._dragging = False

        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.PreciseTimer)  # the default coarse timer runs ~25% slow on Windows
        self._timer.timeout.connect(self._tick)
        self._timer.start(TICK_MS)

    # --- placement ---
    def move_to_corner(self) -> None:
        area = self.screen().availableGeometry()
        self.move(area.right() - self.width() - 24, area.bottom() - self.height() - 4)

    def _bird_left(self) -> int:
        return self.width() - art.CANVAS_W - art.PALM_W  # layout: [bell] [bird] [palm]

    def anchor(self) -> QPoint:
        top = 200 - (200 - 30) * art.LOOKS[self.stage].scale
        return self.mapToGlobal(QPoint(self._bird_left() + art.CANVAS_W // 2, int(top) - 12))

    def set_todos(self, urgencies: list[int], selected: int | None = None) -> None:
        self._todos = list(urgencies)
        self._selected = selected if selected is not None and selected < len(urgencies) else None
        self.update()

    def _palm_hit(self, pos: QPoint) -> tuple[bool, int | None]:
        """(inside the palm strip, segment index if on one)."""
        x = pos.x() - (self.width() - art.PALM_W)
        if x < 0:
            return False, None
        on_trunk = abs(x - art.PALM_X) <= 14
        return True, palm_segment_at(pos.y(), len(self._todos)) if on_trunk else None

    # --- moods ---
    def excite(self, seconds: float) -> None:
        self._flap_until = self._ticks + int(seconds * 1000 / TICK_MS)
        self._still_ticks = 0

    def ring(self, strikes: int) -> None:
        """Bring out the Fu Bell on the left and strike it with the bill `strikes` times."""
        if self._ring_start is None:
            self._set_bell_visible(True)
        self._ring_start = self._ticks
        self._ring_strikes = strikes
        self._still_ticks = 0

    def calm(self) -> None:
        self._flap_until = 0
        if self._ring_start is not None:
            self._ring_start = None
            self._set_bell_visible(False)

    @property
    def ringing(self) -> bool:
        return self._ring_start is not None

    def _set_bell_visible(self, visible: bool) -> None:
        """Grow or shrink the window to the left so the bird itself does not move."""
        right = self.x() + self.width()
        width = art.CANVAS_W + art.PALM_W + (art.BELL_W if visible else 0)
        self.setFixedSize(width, art.CANVAS_H)
        left_limit = self.screen().availableGeometry().left()
        self.move(max(right - width, left_limit), self.y())

    @property
    def asleep(self) -> bool:
        busy = self.ringing or self._ticks < self._flap_until
        return self._still_ticks >= SLEEP_AFTER_TICKS and not busy

    # --- animation ---
    def _tick(self) -> None:
        self._ticks += 1
        cursor = QCursor.pos()  # polling: no global input hooks needed
        self._still_ticks = 0 if cursor != self._last_cursor else self._still_ticks + 1
        self._last_cursor = cursor
        scale = art.LOOKS[self.stage].scale
        head_y = 200 - (200 - art.HEAD_CENTER[1]) * scale
        head = self.mapToGlobal(QPoint(self._bird_left() + int(art.HEAD_CENTER[0]), int(head_y)))
        self._look = look_vector((head.x(), head.y()), (cursor.x(), cursor.y()))
        if abs(self._look[0]) > 0.12:  # dead zone so the bird does not flip-flop under the cursor
            self._facing_right = self._look[0] > 0
        if self._blink_ticks > 0:
            self._blink_ticks -= 1
        elif random.random() < TICK_MS / 4000:
            self._blink_ticks = 3
        if self._ring_start is not None:
            elapsed = self._ticks - self._ring_start
            if elapsed < self._ring_strikes * PECK_TICKS and elapsed % PECK_TICKS == round(PECK_HIT_AT * PECK_TICKS):
                self.struck.emit()
            if elapsed >= self._ring_strikes * PECK_TICKS + LINGER_TICKS:
                self.calm()
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.save()
        painter.translate(self.width() - art.PALM_W, 0)
        art.paint_palm(painter, self._todos, self._selected)
        painter.restore()
        closed = self.asleep or self._blink_ticks > 0
        if self._ring_start is not None:
            elapsed = self._ticks - self._ring_start
            striking = elapsed < self._ring_strikes * PECK_TICKS
            lean, swing = peck_pose((elapsed % PECK_TICKS) / PECK_TICKS) if striking else (0.0, 0.0)
            art.paint_bell(painter, swing)
            painter.translate(art.BELL_W - lean * art.peck_reach(self.stage), 0)
            art.paint_bird(painter, (-1.0, 0.5 * lean), closed, 0.0, self.stage, False)
            return
        flapping = self._ticks < self._flap_until
        flap = abs(math.sin(self._ticks * TICK_MS / 1000 * 9)) if flapping else 0.0
        look = (0.0, 0.9) if self.asleep else self._look
        art.paint_bird(painter, look, closed, flap, self.stage, self._facing_right)

    def icon_pixmap(self) -> QPixmap:
        pixmap = QPixmap(art.CANVAS_W, art.CANVAS_H)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        art.paint_bird(painter, (0.0, 0.0), False, 0.0, Stage.ADULT)
        painter.end()
        return pixmap.copy(15, 30, 150, 150)

    # --- mouse ---
    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton:
            self._press = event.globalPosition().toPoint() - self.pos()
            self._dragging = False
        elif event.button() == Qt.RightButton:
            self.menu_requested.emit(event.globalPosition().toPoint())

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._press is None:
            return
        target = event.globalPosition().toPoint() - self._press
        if self._dragging or (target - self.pos()).manhattanLength() > DRAG_THRESHOLD:
            self._dragging = True
            self.move(target)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton and self._press is not None:
            if not self._dragging:
                in_palm, segment = self._palm_hit(event.position().toPoint())
                if segment is not None:
                    self.segment_clicked.emit(segment)
                elif in_palm:
                    self.palm_clicked.emit()
                else:
                    self.clicked.emit()
            self._press = None
            self._dragging = False
