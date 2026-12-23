"""Pluma, la compañera que aparece cuando Nimbo piensa con Claude.

Es un personaje propio de Nimbo: un pájaro tintero con cola de plumín.
"""
import math
import random

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QWidget

BODY, SHADE, BELLY, INK, GOLD, BEAK = '#7d62ad', '#66509a', '#f3eafb', '#3a3056', '#d9ab5c', '#e59a5b'


def draw(p, x, y, s=1.0, t=0.0, squash=0.0, mood='idle', flip=False):
    """Dibuja a Pluma con los pies en (x, y). s=1 ocupa unos 64 px de alto."""
    p.save()
    p.translate(x, y)
    p.scale((-s if flip else s) * (1 + squash * .45), s * (1 - squash))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(40, 34, 70, 34))
    p.drawEllipse(QPointF(0, 1), 21, 4)
    wag = math.sin(t * (9 if mode_busy(mood) else 2.4)) * (9 if mode_busy(mood) else 4)
    # cola: plumín de estilográfica
    p.save()
    p.translate(-15, -19)
    p.rotate(-128 + wag)
    nib = QPainterPath(QPointF(0, -6))
    nib.cubicTo(12, -9, 21, -6, 31, 0)
    nib.cubicTo(21, 6, 12, 9, 0, 6)
    nib.closeSubpath()
    p.setBrush(QColor(GOLD))
    p.drawPath(nib)
    p.setPen(QPen(QColor(INK), 1.2))
    p.drawLine(QPointF(10, 0), QPointF(30, 0))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(INK))
    p.drawEllipse(QPointF(10, 0), 1.9, 1.9)
    p.restore()
    # patas
    p.setPen(QPen(QColor(BEAK), 2.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    for side in (-6, 6):
        p.drawLine(QPointF(side, -8), QPointF(side, 0))
        p.drawLine(QPointF(side, 0), QPointF(side + 5, 0))
    p.setPen(Qt.PenStyle.NoPen)
    # cuerpo
    p.setBrush(QColor(BODY))
    p.drawEllipse(QRectF(-21, -48, 42, 43))
    p.setBrush(QColor(BELLY))
    p.drawEllipse(QRectF(-9, -33, 27, 26))
    # ala
    p.save()
    p.translate(-8, -28)
    p.rotate(-math.sin(t * 16) * 38 if mood == 'jump' else math.sin(t * 2) * 4 + (18 * math.sin(t * 8) if mood == 'speak' else 0))
    p.setBrush(QColor(SHADE))
    p.drawRoundedRect(QRectF(-11, -4, 17, 22), 8.5, 8.5)
    p.restore()
    # copete, como una gota de tinta
    drop = QPainterPath(QPointF(1, -62 - math.sin(t * 3)))
    drop.cubicTo(10, -53, 8, -45, 1, -45)
    drop.cubicTo(-6, -45, -8, -53, 1, -62 - math.sin(t * 3))
    p.setBrush(QColor(INK))
    p.drawPath(drop)
    # ojos
    blink = (t % 4.1) < .13
    for ex in (3, 14):
        if blink:
            p.setPen(QPen(QColor(INK), 1.8))
            p.drawLine(QPointF(ex - 3, -35), QPointF(ex + 3, -35))
            p.setPen(Qt.PenStyle.NoPen)
            continue
        p.setBrush(QColor('#ffffff'))
        p.drawEllipse(QPointF(ex, -35), 4.6, 5.2)
        p.setBrush(QColor(INK))
        p.drawEllipse(QPointF(ex + 1.1 + (math.sin(t * 1.7) if mood == 'think' else 0), -35 - (1.6 if mood == 'think' else 0)), 2.5, 2.9)
    # pico
    gape = 3 + 3 * abs(math.sin(t * 13)) if mood == 'speak' else 1.4
    p.setBrush(QColor(BEAK))
    beak = QPainterPath(QPointF(17, -32))
    beak.lineTo(28, -29)
    beak.lineTo(17, -28)
    beak.closeSubpath()
    p.drawPath(beak)
    beak = QPainterPath(QPointF(17, -27))
    beak.lineTo(25, -27 + gape * .6)
    beak.lineTo(16, -26 + gape)
    beak.closeSubpath()
    p.drawPath(beak)
    p.restore()


def mode_busy(mood):
    return mood in ('jump', 'speak', 'think')


class Pluma(QWidget):
    """Capa transparente sobre el núcleo. No intercepta clics."""

    JUMP = 1.25

    def __init__(self, orb):
        super().__init__(orb)
        self.orb, self.on, self.since, self.sparks, self.greeting = orb, False, -99.0, [], ''
        self.clock = 0.0
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.timer = QTimer(self)
        self.timer.setInterval(33)
        self.timer.timeout.connect(self.tick)
        self.hide()

    def enter(self, animate=True):
        if self.on:
            return
        self.on, self.since, self.greeting = True, self.clock, 'Aquí Claude. ¿Por dónde empezamos?'
        if not animate or self.orb.low_power:
            self.since -= 60
        else:
            self.sparks = [(random.uniform(-1, 1), random.uniform(-1.6, -.5), random.uniform(0, 6)) for _ in range(12)]
        self.fit()
        self.show()
        self.raise_()
        if not self.orb.low_power:
            self.timer.start()

    def leave(self):
        self.on = False
        self.timer.stop()
        self.hide()

    def fit(self):
        self.setGeometry(self.orb.rect())

    def tick(self):
        if not self.isVisible() or not self.window().isVisible():
            return
        if self.orb.low_power:
            self.timer.stop()
        self.clock += self.timer.interval() / 1000
        jumping = self.clock - self.since < 6
        wanted = 33 if jumping or self.orb.visual_mode != 'idle' else 90
        if self.timer.interval() != wanted:
            self.timer.setInterval(wanted)
        self.update()

    def showEvent(self, event):
        if self.on and not self.orb.low_power:
            self.timer.start()
        super().showEvent(event)

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h, age = self.width(), self.height(), self.clock - self.since
        s = max(.7, min(1.35, h / 235))
        rad = min(w * .40, h * .40)
        end = QPointF(w / 2 + rad * .92 + 12 * s, h * .47 + rad * .93)
        squash, mood = 0.0, {'listen': 'think', 'think': 'think', 'speak': 'speak'}.get(self.orb.visual_mode, 'idle')
        if age < self.JUMP:
            f = age / self.JUMP
            if f < .16:                        # se agacha
                squash, pos = f / .16 * .28, QPointF(w / 2 - rad * 1.1, h - 6)
            else:                              # salta por encima del núcleo
                g = (f - .16) / .84
                start = QPointF(w / 2 - rad * 1.1, h - 6)
                pos = QPointF(start.x() + (end.x() - start.x()) * g, start.y() + (end.y() - start.y()) * g - math.sin(g * math.pi) * h * .62)
                pos.setY(max(66 * s, pos.y()))
                squash = -.12 * math.sin(g * math.pi)
            mood = 'jump'
        else:
            pos, after = end, age - self.JUMP
            if after < .5:
                squash = .3 * math.exp(-after * 7) * math.cos(after * 22)
            elif age < 60 and int(age) % 11 == 7:   # un saltito de vez en cuando
                pos = QPointF(end.x(), end.y() - abs(math.sin((age % 1) * math.pi * 2)) * 9)
        if self.JUMP < age < self.JUMP + 1.1:
            f = (age - self.JUMP) / 1.1
            for dx, dy, turn in self.sparks:
                c = QColor(GOLD if turn > 3 else BODY)
                c.setAlphaF(max(0, 1 - f))
                p.setPen(QPen(c, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                q = QPointF(pos.x() + dx * 62 * f, pos.y() - 24 + dy * 46 * f + 58 * f * f)
                p.drawLine(q, QPointF(q.x() + math.cos(turn + f * 5) * 6, q.y() + math.sin(turn + f * 5) * 6))
        draw(p, pos.x(), pos.y(), s, self.clock, squash, mood)
        if self.JUMP + .15 < age < 5.5:
            font = QFont('Noto Sans', 9)
            font.setBold(True)
            p.setFont(font)
            width = p.fontMetrics().horizontalAdvance(self.greeting) + 24
            box = QRectF(min(w - width - 4, pos.x() + 30 * s), max(3, pos.y() - 84 * s), width, 28)
            p.setPen(QPen(QColor(BODY), 1.3))
            p.setBrush(QColor('#ffffff'))
            p.drawRoundedRect(box, 13, 13)
            p.setPen(QColor(INK))
            p.drawText(box, Qt.AlignmentFlag.AlignCenter, self.greeting)
        p.end()
