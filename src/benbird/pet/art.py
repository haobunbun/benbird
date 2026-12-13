"""Placeholder vector art drawn with QPainter until real sprites exist."""
from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPainterPath, QPen, QPolygonF

from benbird.pet.growth import Stage

CANVAS_W, CANVAS_H = 180, 210
HEAD_CENTER = (90.0, 62.0)  # gaze origin: horizontally centred so flipping does not move it

RUFOUS, CREAM, NAVY = QColor("#d9744b"), QColor("#f6d7b4"), QColor("#1f3a6e")
TEAL, EYE, INK = QColor("#2f9fc0"), QColor("#ffd23f"), QColor("#343a46")
SPOT = QColor("#ffffff")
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
    throat: QColor
    crown: QColor | None
    crest: float  # length of the plume behind the head, 0 = none
    bill: float  # bill length relative to the adult
    spots: bool  # white speckles of the juvenile
    fluff: bool  # downy tuft of the chick


LOOKS = {
    Stage.CHICK: Look(0.62, 1.25, QColor("#fff3dc"), QColor("#f2c48a"), QColor("#ffe2b0"), QColor("#fff3dc"),
                      crown=None, crest=0.0, bill=0.6, spots=False, fluff=True),
    Stage.JUVENILE: Look(0.84, 1.1, QColor("#eef0f3"), QColor("#8a93a6"), QColor("#8a93a6"), QColor("#eef0f3"),
                         crown=QColor("#4a556e"), crest=0.55, bill=0.85, spots=True, fluff=False),
    Stage.ADULT: Look(1.0, 1.0, CREAM, RUFOUS, RUFOUS, CREAM,
                      crown=NAVY, crest=1.0, bill=1.0, spots=False, fluff=False),
}


def _paint_head(p: QPainter, style: Look, look: tuple[float, float], eyes_closed: bool) -> None:
    """Drawn around (0, 0), facing left."""
    lx, ly = look
    circle = QPainterPath()
    circle.addEllipse(QPointF(0, 0), 25, 25)
    _ellipse(p, 0, 0, 25, 25, style.face)
    throat = QPainterPath()
    throat.addEllipse(QPointF(6, 17), 24, 14)
    p.setBrush(QBrush(style.throat))
    p.drawPath(circle.intersected(throat))

    if style.crown is not None:
        top = QPainterPath()
        top.addRect(QRectF(-30, -30, 60, 20))
        p.setBrush(QBrush(style.crown))
        p.drawPath(circle.intersected(top))
        if style.crest:
            k = style.crest
            plume = QPainterPath()
            plume.moveTo(2, -23)
            plume.cubicTo(18, -32, 22 + 14 * k, -20, 24 + 26 * k, -32)
            plume.cubicTo(22 + 16 * k, -12, 20, -12, 10, -10)
            plume.closeSubpath()
            p.drawPath(plume)
    if style.spots:
        for x, y in ((-10, -18), (0, -21), (10, -17)):
            _ellipse(p, x, y, 1.8, 1.8, SPOT)
    if style.fluff:
        p.setPen(QPen(style.wing, 3.5, Qt.SolidLine, Qt.RoundCap))
        for x, tip_x in ((-4, -9), (2, 3), (8, 14)):
            p.drawLine(QPointF(x, -23), QPointF(tip_x, -35))

    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(INK))
    p.drawPolygon(QPolygonF([QPointF(-20, -8), QPointF(-20, 8), QPointF(-22 - 28 * style.bill, 3)]))
    _ellipse(p, -15, 1, 9, 7, TEAL)
    if eyes_closed:
        p.setPen(QPen(INK, 2.5, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(-13, -1), QPointF(-3, -1))
    else:
        _ellipse(p, -8, -2, 7.5, 7.5, EYE)
        _ellipse(p, -8 - abs(lx) * 2.5, -2 + ly * 2.5, 3.6, 3.6, INK)


def paint_bird(p: QPainter, look: tuple[float, float], eyes_closed: bool, flap: float,
               stage: Stage = Stage.ADULT, facing_right: bool = False) -> None:
    """Flat side view. look: -1..1 on each axis. flap: 0 (wing folded) .. 1 (wing raised)."""
    style = LOOKS[stage]
    p.setRenderHint(QPainter.Antialiasing)
    p.save()
    if facing_right:
        p.translate(CANVAS_W, 0)
        p.scale(-1, 1)
    p.translate(90, 200)
    p.scale(style.scale, style.scale)
    p.translate(-90, -200)

    p.setPen(QPen(INK, 4, Qt.SolidLine, Qt.RoundCap))
    for x_top, x_foot in ((84, 80), (106, 110)):
        p.drawLine(QPointF(x_top, 166), QPointF(x_foot, 197))
        p.drawLine(QPointF(x_foot, 197), QPointF(x_foot - 13, 199))

    p.save()
    p.translate(94, 124)
    p.rotate(-20)
    _ellipse(p, 0, 0, 39, 50, style.body)
    p.restore()

    p.save()
    p.translate(96, 96)  # shoulder
    p.rotate(-28 - 30 * flap)
    _ellipse(p, 4, 44, 26, 50, style.wing)
    if style.spots:
        for x, y in ((-6, 24), (10, 34), (-2, 48), (12, 58), (2, 70)):
            _ellipse(p, x, y, 2.4, 2.4, SPOT)
    p.restore()

    p.translate(64, 62)
    p.scale(style.head, style.head)
    p.rotate(-look[1] * 14)
    _paint_head(p, style, look, eyes_closed)
    p.restore()


BELL_W = 120  # width of the strip the bell scene adds to the left of the bird
VERMILION, STONE = QColor("#e0402f"), QColor("#f6f1e7")
BELL_BODY, BELL_TRIM = QColor("#cfd5dd"), QColor("#98a2b0")  # light grey bell, darker lip and clapper
_BELL_TOP, _BELL_BOTTOM, _BELL_NARROW, _BELL_WIDE = 50.0, 132.0, 10.0, 26.0


def paint_bell(p: QPainter, swing: float) -> None:
    """The Fu Bell in flat colours: vermilion frame, light grey bell. swing: -1..1."""
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(STONE))
    p.drawRoundedRect(QRectF(10, 186, 100, 14), 3, 3)
    p.setBrush(QBrush(VERMILION))
    for x in (22, 90):
        p.drawRect(QRectF(x, 38, 8, 148))
    p.drawRoundedRect(QRectF(10, 30, 100, 11), 3, 3)

    p.save()
    p.translate(60, 41)
    p.rotate(swing * 14)
    top, bottom = _BELL_TOP - 41, _BELL_BOTTOM - 41
    p.setPen(QPen(BELL_TRIM, 4, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(0, 0), QPointF(0, top))
    body = QPainterPath()
    body.moveTo(-_BELL_NARROW, top)
    body.cubicTo(-_BELL_NARROW - 4, top + 40, -_BELL_WIDE + 4, bottom - 24, -_BELL_WIDE, bottom)
    body.lineTo(_BELL_WIDE, bottom)
    body.cubicTo(_BELL_WIDE - 4, bottom - 24, _BELL_NARROW + 4, top + 40, _BELL_NARROW, top)
    body.closeSubpath()
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(BELL_BODY))
    p.drawPath(body)
    p.setBrush(QBrush(BELL_TRIM))
    p.drawRoundedRect(QRectF(-_BELL_WIDE - 2, bottom - 7, 2 * _BELL_WIDE + 4, 9), 3, 3)
    p.rotate(-swing * 24)
    _ellipse(p, 0, bottom + 9, 5.5, 5.5, BELL_TRIM)
    p.restore()


def peck_reach(stage: Stage) -> float:
    """How far the bird must lean left for its bill tip to touch the bell, in window pixels."""
    style = LOOKS[stage]
    tip_x = 90 - (90 - 64) * style.scale + (-22 - 28 * style.bill) * style.head * style.scale
    tip_y = 200 - (200 - 65) * style.scale
    t = min(max((tip_y - _BELL_TOP) / (_BELL_BOTTOM - _BELL_TOP), 0.0), 1.0)
    half_width = _BELL_NARROW + (_BELL_WIDE - _BELL_NARROW) * t
    return BELL_W + tip_x - (60 + half_width)
