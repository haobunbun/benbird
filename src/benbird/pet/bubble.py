"""Speech bubble: its own frameless window so the pet window can stay small."""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

WIDTH, TAIL = 310, 14
PAD_X, PAD_Y = 48, 26  # text must stay inside the ellipse, so the padding is generous


class Bubble(QWidget):
    open_clicked = Signal()
    snooze_clicked = Signal()
    done_clicked = Signal()
    hidden = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedWidth(WIDTH)

        self._text = QLabel()
        self._text.setWordWrap(True)
        self._text.setAlignment(Qt.AlignCenter)
        self._text.setTextFormat(Qt.PlainText)  # calendar text is untrusted: never render it as HTML
        self._text.setStyleSheet("color:#1d1a1a; font-size:13px; font-family:'Microsoft JhengHei',sans-serif;")
        self._open = QPushButton("開啟作業")
        self._snooze = QPushButton("等等再說")
        self._done = QPushButton("我交了")
        for button in (self._open, self._snooze, self._done):
            button.setCursor(Qt.PointingHandCursor)
            button.setStyleSheet(
                "QPushButton{border:1px solid #7a4a2a;border-radius:4px;padding:3px 7px;"
                "background:#fffaf0;color:#1d1a1a;font-size:12px;font-family:'Microsoft JhengHei',sans-serif;}"
                "QPushButton:hover{background:#ead9b5;}"
            )
        self._open.clicked.connect(self.open_clicked)
        self._snooze.clicked.connect(self.snooze_clicked)
        self._done.clicked.connect(self.done_clicked)

        buttons = QHBoxLayout()
        buttons.setSpacing(6)
        buttons.addStretch(1)
        buttons.addWidget(self._snooze)
        buttons.addWidget(self._open)
        buttons.addWidget(self._done)
        buttons.addStretch(1)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(PAD_X, PAD_Y, PAD_X, PAD_Y + TAIL)
        layout.addWidget(self._text)
        layout.addLayout(buttons)

        self._hide_timer = QTimer(self, singleShot=True)
        self._hide_timer.timeout.connect(self.hide)

    def warm_up(self) -> None:
        """The first layout loads the CJK font (almost a second); do it before anything animates."""
        self._text.setText("作業提醒")
        self.adjustSize()

    def say(self, text: str, anchor: QPoint, *, can_open: bool, can_snooze: bool, seconds: int) -> None:
        """Show above `anchor` (the pet's top-centre, in screen coordinates)."""
        self._text.setText(text)
        self._open.setVisible(can_open)
        self._snooze.setVisible(can_snooze)
        self._done.setVisible(can_snooze)  # both only make sense for an assignment
        self.adjustSize()
        screen = self.screen().availableGeometry()
        x = min(max(anchor.x() - WIDTH // 2, screen.left() + 4), screen.right() - WIDTH - 4)
        y = max(anchor.y() - self.height(), screen.top() + 4)
        self._tail_x = min(max(anchor.x() - x, WIDTH * 0.35), WIDTH * 0.65)  # under the flat part of the ellipse
        self.move(x, y)
        self.show()
        self.update()
        self._hide_timer.start(seconds * 1000)

    def hideEvent(self, event) -> None:  # noqa: N802
        super().hideEvent(event)
        self.hidden.emit()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        box = QRectF(1, 1, self.width() - 2, self.height() - TAIL - 2)
        path = QPainterPath()
        path.addEllipse(box)
        tail = QPainterPath()
        tx = getattr(self, "_tail_x", WIDTH - 60)
        tail.moveTo(tx - 12, box.bottom() - 10)
        tail.lineTo(tx + 4, box.bottom() + TAIL)
        tail.lineTo(tx + 12, box.bottom() - 10)
        tail.closeSubpath()
        p.setPen(QPen(QColor("#7a4a2a"), 1.5))
        p.setBrush(QColor("#fffaf0"))
        p.drawPath(path.united(tail))
