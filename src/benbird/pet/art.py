"""Placeholder vector art drawn with QPainter until real sprites exist."""
from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPainterPath, QPen, QPolygonF

from benbird.pet.growth import Stage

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


@dataclass(frozen=True)
class Look:
    scale: float  # whole bird, anchored at the feet
    head: float  # head size relative to the adult
    body: QColor
    wing: QColor
    face: QColor
    belly: QColor
    crown: bool
    streaks: bool
    spots: bool  # white speckles of the juvenile
    fluff: bool  # downy tuft of the chick


LOOKS = {
    Stage.CHICK: Look(0.62, 1.22, QColor("#d8cfbd"), QColor("#bfb39c"), QColor("#e4dccb"), QColor("#f4efe3"),
                      crown=False, streaks=False, spots=False, fluff=True),
    Stage.JUVENILE: Look(0.84, 1.08, QColor("#6d5c4b"), QColor("#55473a"), QColor("#7d6a55"), QColor("#e6dcc6"),
                         crown=True, streaks=True, spots=True, fluff=False),
    Stage.ADULT: Look(1.0, 1.0, BROWN, WING, RUFOUS, BELLY, crown=True, streaks=True, spots=False, fluff=False),
}
SPOT = QColor("#f3efe6")


def paint_bird(p: QPainter, look: tuple[float, float], eyes_closed: bool, flap: float,
               stage: Stage = Stage.ADULT) -> None:
    """look: -1..1 on each axis. flap: 0 (wings down) .. 1 (wings up)."""
    style = LOOKS[stage]
    p.setRenderHint(QPainter.Antialiasing)
    lx, ly = look
    p.save()
    p.translate(90, 200)
    p.scale(style.scale, style.scale)
    p.translate(-90, -200)

    p.setPen(QPen(LEG, 5, Qt.SolidLine, Qt.RoundCap))
    for x_top, x_foot in ((76, 72), (104, 108)):
        p.drawLine(QPointF(x_top, 168), QPointF(x_foot, 198))
        p.drawLine(QPointF(x_foot - 9, 200), QPointF(x_foot + 9, 200))

    _ellipse(p, 90, 135, 48, 45, style.body)
    _ellipse(p, 90, 146, 27, 30, style.belly)
    if style.streaks:
        p.setPen(QPen(style.body, 2.5, Qt.SolidLine, Qt.RoundCap))
        for x, y in ((80, 132), (92, 128), (101, 138), (84, 150), (96, 154), (90, 142)):
            p.drawLine(QPointF(x, y), QPointF(x, y + 8))
    if style.spots:
        for x, y in ((52, 120), (58, 140), (50, 152), (128, 122), (122, 142), (131, 154), (66, 108), (114, 108)):
            _ellipse(p, x, y, 2.4, 2.4, SPOT)

    for side in (-1, 1):
        p.save()
        p.translate(90 + side * 44, 118)
        p.rotate(side * (-8 - 70 * flap))
        _ellipse(p, 0, 22, 13, 32, style.wing)
        if style.spots:
            for y in (10, 24, 38):
                _ellipse(p, 0, y, 2.2, 2.2, SPOT)
        p.restore()

    p.translate(HEAD_CENTER[0] + lx * 6, HEAD_CENTER[1] + ly * 4)
    p.scale(style.head, style.head)
    _ellipse(p, 0, 0, 34, 32, style.face)
    if style.crown:
        cap = QPainterPath()
        cap.addEllipse(QPointF(0, 0), 34, 32)
        cut = QPainterPath()
        cut.addRect(QRectF(-40, -40, 80, 26))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(CROWN))
        p.drawPath(cap.intersected(cut))
        if style.spots:
            for x, y in ((-16, -22), (-4, -26), (9, -23), (20, -19)):
                _ellipse(p, x, y, 1.8, 1.8, SPOT)
    if style.fluff:
        p.setPen(QPen(style.wing, 3, Qt.SolidLine, Qt.RoundCap))
        for dx, tip in ((-8, -14), (0, 0), (8, 14)):
            p.drawLine(QPointF(dx, -30), QPointF(tip * 0.9, -44))

    for side in (-1, 1):
        ex, ey = side * 15, 1
        _ellipse(p, ex, ey, 11, 11, LORES)
        if eyes_closed:
            p.setPen(QPen(CROWN, 2.5, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(ex - 6, ey + 1), QPointF(ex + 6, ey + 1))
        else:
            _ellipse(p, ex, ey, 8, 8, EYE)
            _ellipse(p, ex + lx * 3.5, ey + ly * 3.5, 4, 4, CROWN)

    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(BILL))
    bill = 0.7 if style.fluff else 1.0
    tip = QPointF(lx * 5, 13 + 19 * bill + ly * 3)
    p.drawPolygon(QPolygonF([QPointF(-8 * bill, 13), QPointF(8 * bill, 13), tip]))
    p.restore()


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
