"""The pet itself: a small transparent, frameless, always-on-top window."""
from __future__ import annotations

import math
import random

from PySide6.QtCore import QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QCursor, QPainter, QPixmap
from PySide6.QtWidgets import QWidget

from benbird.pet import art
from benbird.pet.growth import Stage
from benbird.pet.logic import look_vector

TICK_MS = 50
SLEEP_AFTER_TICKS = 60 * 1000 // TICK_MS
DRAG_THRESHOLD = 6


class PetWindow(QWidget):
    clicked = Signal()
    menu_requested = Signal(QPoint)

    def __init__(self) -> None:
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(art.CANVAS_W, art.CANVAS_H)
        self.setCursor(Qt.OpenHandCursor)

        self._look = (0.0, 0.0)
        self._last_cursor = QCursor.pos()
        self._still_ticks = 0
        self._blink_ticks = 0
        self._ticks = 0
        self._excited_until = 0  # tick count until which the bird flaps / the bell swings
        self._bell = False
        self.stage = Stage.ADULT
        self._facing_right = False
        self._press: QPoint | None = None
        self._dragging = False

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(TICK_MS)

    def move_to_corner(self) -> None:
        area = self.screen().availableGeometry()
        self.move(area.right() - self.width() - 24, area.bottom() - self.height() - 4)

    def anchor(self) -> QPoint:
        top = 200 - (200 - 30) * art.LOOKS[self.stage].scale
        return self.mapToGlobal(QPoint(self.width() // 2, int(top) - 12))

    def excite(self, seconds: float, *, bell: bool) -> None:
        self._bell = bell
        self._excited_until = self._ticks + int(seconds * 1000 / TICK_MS)
        self._still_ticks = 0

    def calm(self) -> None:
        self._bell = False
        self._excited_until = 0

    @property
    def asleep(self) -> bool:
        return self._still_ticks >= SLEEP_AFTER_TICKS and self._ticks >= self._excited_until

    def _tick(self) -> None:
        self._ticks += 1
        cursor = QCursor.pos()  # polling: no global input hooks needed
        self._still_ticks = 0 if cursor != self._last_cursor else self._still_ticks + 1
        self._last_cursor = cursor
        scale = art.LOOKS[self.stage].scale
        head_y = 200 - (200 - art.HEAD_CENTER[1]) * scale
        head = self.mapToGlobal(QPoint(int(art.HEAD_CENTER[0]), int(head_y)))
        self._look = look_vector((head.x(), head.y()), (cursor.x(), cursor.y()))
        if abs(self._look[0]) > 0.12:  # dead zone so the bird does not flip-flop under the cursor
            self._facing_right = self._look[0] > 0
        if self._blink_ticks > 0:
            self._blink_ticks -= 1
        elif random.random() < TICK_MS / 4000:
            self._blink_ticks = 3
        if self._bell and self._ticks >= self._excited_until:
            self._bell = False
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        painter = QPainter(self)
        excited = self._ticks < self._excited_until
        wave = math.sin(self._ticks * TICK_MS / 1000 * 9)
        if self._bell:
            art.paint_bell(painter, wave if excited else 0.0)
        else:
            closed = self.asleep or self._blink_ticks > 0
            look = (0.0, 0.9) if self.asleep else self._look
            art.paint_bird(painter, look, closed, abs(wave) if excited else 0.0, self.stage, self._facing_right)

    def icon_pixmap(self) -> QPixmap:
        pixmap = QPixmap(art.CANVAS_W, art.CANVAS_H)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        art.paint_bird(painter, (0.0, 0.0), False, 0.0, Stage.ADULT)
        painter.end()
        return pixmap.copy(15, 30, 150, 150)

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
                self.clicked.emit()
            self._press = None
            self._dragging = False
