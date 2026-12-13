"""Placeholder vector art drawn with QPainter until real sprites exist."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPainterPath, QPen, QPolygonF

CANVAS_W, CANVAS_H = 180, 210
HEAD_CENTER = (90.0, 72.0)

BROWN, WING, RUFOUS = QColor("#7a4a2a"), QColor("#5e3a22"), QColor("#a5512b")
BELLY, CROWN, LORES = QColor("#ead9b5"), QColor("#1d1a1a"), QColor("#6fa8c7")
EYE, BILL, LEG = QColor("#f2d94e"), QColor("#2b2b2b"), QColor("#9aa04a")
BRONZE, BRONZE_DARK = QColor("#6f8f7a"), QColor("#3e5a4a")


def _ellipse(p: QPainter, cx: float, cy: float, rx: float, ry: float, color: QColor) -> None:
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(color))
    p.drawEllipse(QPointF(cx, cy), rx, ry)


def paint_bird(p: QPainter, look: tuple[float, float], eyes_closed: bool, flap: float) -> None:
    """look: -1..1 on each axis. flap: 0 (wings down) .. 1 (wings up)."""
    p.setRenderHint(QPainter.Antialiasing)
    lx, ly = look

    p.setPen(QPen(LEG, 5, Qt.SolidLine, Qt.RoundCap))
    for x_top, x_foot in ((76, 72), (104, 108)):
        p.drawLine(QPointF(x_top, 168), QPointF(x_foot, 198))
        p.drawLine(QPointF(x_foot - 9, 200), QPointF(x_foot + 9, 200))

    _ellipse(p, 90, 135, 48, 45, BROWN)
    _ellipse(p, 90, 146, 27, 30, BELLY)
    p.setPen(QPen(BROWN, 2.5, Qt.SolidLine, Qt.RoundCap))
    for x, y in ((80, 132), (92, 128), (101, 138), (84, 150), (96, 154), (90, 142)):
        p.drawLine(QPointF(x, y), QPointF(x, y + 8))

    for side in (-1, 1):
        p.save()
        p.translate(90 + side * 44, 118)
        p.rotate(side * (-8 - 70 * flap))
        _ellipse(p, 0, 22, 13, 32, WING)
        p.restore()

    hx, hy = HEAD_CENTER[0] + lx * 6, HEAD_CENTER[1] + ly * 4
    _ellipse(p, hx, hy, 34, 32, RUFOUS)
    cap = QPainterPath()
    cap.addEllipse(QPointF(hx, hy), 34, 32)
    cut = QPainterPath()
    cut.addRect(QRectF(hx - 40, hy - 40, 80, 26))
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(CROWN))
    p.drawPath(cap.intersected(cut))

    for side in (-1, 1):
        ex, ey = hx + side * 15, hy + 1
        _ellipse(p, ex, ey, 11, 11, LORES)
        if eyes_closed:
            p.setPen(QPen(CROWN, 2.5, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(ex - 6, ey + 1), QPointF(ex + 6, ey + 1))
        else:
            _ellipse(p, ex, ey, 8, 8, EYE)
            _ellipse(p, ex + lx * 3.5, ey + ly * 3.5, 4, 4, CROWN)

    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(BILL))
    tip = QPointF(hx + lx * 5, hy + 32 + ly * 3)
    p.drawPolygon(QPolygonF([QPointF(hx - 8, hy + 13), QPointF(hx + 8, hy + 13), tip]))


def paint_bell(p: QPainter, swing: float) -> None:
    """swing: -1..1, how far the bell is tilted."""
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(BRONZE_DARK, 7, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(38, 30), QPointF(142, 30))
    for x in (44, 136):
        p.drawLine(QPointF(x, 30), QPointF(x, 200))

    p.save()
    p.translate(90, 34)
    p.rotate(swing * 16)
    body = QPainterPath()
    body.moveTo(-14, 10)
    body.cubicTo(-22, 40, -30, 90, -44, 118)
    body.lineTo(44, 118)
    body.cubicTo(30, 90, 22, 40, 14, 10)
    body.closeSubpath()
    p.setPen(QPen(BRONZE_DARK, 3))
    p.setBrush(QBrush(BRONZE))
    p.drawPath(body)
    p.drawLine(QPointF(-36, 100), QPointF(36, 100))
    p.drawLine(QPointF(0, 0), QPointF(0, 10))
    p.rotate(-swing * 30)
    _ellipse(p, 0, 128, 7, 7, BRONZE_DARK)
    p.restore()
