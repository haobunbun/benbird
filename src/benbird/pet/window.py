"""The pet itself: a small transparent, frameless, always-on-top window."""
from __future__ import annotations

import math
import random

from PySide6.QtCore import QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QCursor, QPainter, QPixmap
from PySide6.QtWidgets import QWidget

from benbird.pet import art
from benbird.pet.growth import Stage
from benbird.pet.logic import (HOP_SECONDS, ORBIT_SECONDS, PECK_HIT_AT, PECK_SECONDS, SPOT_OF, hop_offset,
                               look_vector, next_action, orbit_pose, palm_segment_at, palm_top, peck_pose)

TICK_MS = 50
SLEEP_AFTER_TICKS = 60 * 1000 // TICK_MS
DRAG_THRESHOLD = 6
PECK_TICKS = int(PECK_SECONDS * 1000 / TICK_MS)
LINGER_TICKS = 1200 // TICK_MS  # the bell stays a moment after the last strike
HOP_TICKS = int(HOP_SECONDS * 1000 / TICK_MS)
ORBIT_TICKS = int(ORBIT_SECONDS * 1000 / TICK_MS)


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
        self.setFixedSize(art.BASE_W, art.CANVAS_H + art.SKY)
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
        self._action = "home"  # last thing a click made the bird do
        self._hop_from: tuple[float, float] | None = None  # mid-flight between two spots
        self._hop_start = 0
        self._orbit_start: int | None = None  # mid-lap around the palm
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
        return self.width() - art.BASE_W  # layout: [bell] [bird, the palm overlapping its right]

    def anchor(self) -> QPoint:
        scale = art.LOOKS[self.stage].scale
        dx, dy = self._spot_offset()
        top = art.SKY + dy + 200 - (200 - 30) * scale + (art.TUCK_DROP * scale if self._spot != "home" else 0)
        return self.mapToGlobal(QPoint(self._bird_left() + art.CANVAS_W // 2 + int(dx), int(top) - 12))

    # --- where the bird is ---
    @property
    def _spot(self) -> str:
        return SPOT_OF[self._action]

    def _spot_offset(self) -> tuple[float, float]:
        """Where the bird ends up, relative to standing at home."""
        scale = art.LOOKS[self.stage].scale
        if self._spot == "perch":  # belly in the crown of the palm
            return (art.TREE_X - 90, palm_top(len(self._todos)) - 2 - 200 + (26 - art.TUCK_DROP) * scale)
        if self._spot == "rest":  # sitting with its back against the trunk
            return (art.TREE_X - 62 * scale - 90, 0.0)
        return (0.0, 0.0)

    def _pose(self) -> tuple[float, float, bool, bool | None, bool]:
        """(dx, dy, behind the palm, forced facing or None, in flight)."""
        target = self._spot_offset()
        if self._orbit_start is not None:
            dx, dy, behind, right = orbit_pose((self._ticks - self._orbit_start) / ORBIT_TICKS)
            return (target[0] + dx, target[1] + dy, behind, right, True)
        if self._hop_from is not None:
            x, y = hop_offset(self._hop_from, target, (self._ticks - self._hop_start) / HOP_TICKS)
            return (x, y, False, target[0] > self._hop_from[0], True)
        return (target[0], target[1], False, None, False)

    def act_next(self) -> None:
        """A click on the bird: fly onto the palm, lap around it, rest under it, walk back."""
        if self.ringing:
            return
        action = next_action(self._action)
        here = self._pose()[:2]
        self._orbit_start = None
        self._action = action
        if action == "circle":
            self._orbit_start, self._hop_from = self._ticks, None
        else:
            self._hop_from, self._hop_start = here, self._ticks
        self._still_ticks = 0

    def _go_home(self) -> None:
        self._action, self._hop_from, self._orbit_start = "home", None, None

    def set_todos(self, urgencies: list[int], selected: int | None = None) -> None:
        self._todos = list(urgencies)
        self._selected = selected if selected is not None and selected < len(urgencies) else None
        self.update()

    def _palm_hit(self, pos: QPoint) -> tuple[bool, int | None]:
        """(on the crown of the palm, trunk segment index if on one)."""
        x = pos.x() - self._bird_left() - art.TREE_X
        y = pos.y() - art.SKY
        if abs(x) <= 14:
            segment = palm_segment_at(y, len(self._todos))
            if segment is not None:
                return False, segment
        top = palm_top(len(self._todos))
        perched = self._spot == "perch"  # then the bird covers the crown, and a click there is for the bird
        return (not perched and abs(x) <= 36 and top - 36 <= y <= top + 12), None

    # --- moods ---
    def excite(self, seconds: float) -> None:
        self._flap_until = self._ticks + int(seconds * 1000 / TICK_MS)
        self._still_ticks = 0

    def ring(self, strikes: int) -> None:
        """Bring out the Fu Bell on the left and strike it with the bill `strikes` times."""
        self._go_home()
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
        width = art.BASE_W + (art.BELL_W if visible else 0)
        self.setFixedSize(width, art.CANVAS_H + art.SKY)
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
        if self._hop_from is not None and self._ticks - self._hop_start >= HOP_TICKS:
            self._hop_from = None
        if self._orbit_start is not None and self._ticks - self._orbit_start >= ORBIT_TICKS:
            self._orbit_start = None
        scale = art.LOOKS[self.stage].scale
        dx, dy = self._pose()[:2]
        head_y = art.SKY + dy + 200 - (200 - art.HEAD_CENTER[1]) * scale
        head = self.mapToGlobal(QPoint(self._bird_left() + int(art.HEAD_CENTER[0] + dx), int(head_y)))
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

    def _paint_palm(self, painter: QPainter, trunk: bool = True, crown: bool = True) -> None:
        painter.save()
        painter.translate(self._bird_left() + art.TREE_X - art.PALM_X, 0)
        art.paint_palm(painter, self._todos, self._selected, trunk, crown)
        painter.restore()

    def paintEvent(self, _event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.translate(0, art.SKY)
        closed = self.asleep or self._blink_ticks > 0
        if self._ring_start is not None:
            self._paint_palm(painter)
            elapsed = self._ticks - self._ring_start
            striking = elapsed < self._ring_strikes * PECK_TICKS
            lean, swing = peck_pose((elapsed % PECK_TICKS) / PECK_TICKS) if striking else (0.0, 0.0)
            art.paint_bell(painter, swing)
            painter.translate(art.BELL_W - lean * art.peck_reach(self.stage), 0)
            art.paint_bird(painter, (-1.0, 0.5 * lean), closed, 0.0, self.stage, False)
            return
        dx, dy, behind, facing, flying = self._pose()
        spot = self._spot
        resting = spot == "rest" and not flying
        flapping = flying or self._ticks < self._flap_until
        flap = abs(math.sin(self._ticks * TICK_MS / 1000 * 9)) if flapping else 0.0
        look = (0.0, 0.9) if (self.asleep or resting) else self._look
        if facing is None:
            facing = False if resting else self._facing_right

        def bird() -> None:
            painter.save()
            painter.translate(self._bird_left() + dx, dy)
            art.paint_bird(painter, look, closed or resting, flap, self.stage, facing,
                           tucked=flying or spot != "home")
            painter.restore()

        if behind:
            bird()
            self._paint_palm(painter)
        elif spot == "perch" and not flying:  # sitting in the crown: fronds in front of the belly
            self._paint_palm(painter, crown=False)
            bird()
            self._paint_palm(painter, trunk=False)
        else:
            self._paint_palm(painter)
            bird()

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
                on_crown, segment = self._palm_hit(event.position().toPoint())
                if segment is not None:
                    self.segment_clicked.emit(segment)
                elif on_crown:
                    self.palm_clicked.emit()
                else:
                    self.clicked.emit()
            self._press = None
            self._dragging = False
