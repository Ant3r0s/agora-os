"""Pluma, la compañera que aparece cuando Ágora piensa con Claude.

Es un personaje propio de Ágora: un pájaro tintero con cola de plumín.
"""
import math
import random

from PyQt6.QtCore import QEvent, QPointF, QRectF, Qt, QTimer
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


COD_BODY, COD_DARK, COD_SCREEN, COD_GREEN, COD_LEG = '#5b8f6a', '#3c6049', '#0d1710', '#5fd38a', '#2f3b47'


def codex_draw(p, x, y, s=1.0, t=0.0, squash=0.0, mood='idle', flip=False):
    """La mascota de Codex: robotito con cabeza de terminal que muestra «>_». Pies en (x, y)."""
    p.save()
    p.translate(x, y)
    p.scale((-s if flip else s) * (1 + squash * .45), s * (1 - squash))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(20, 30, 24, 40))
    p.drawEllipse(QPointF(0, 1), 20, 4)
    swing = math.sin(t * (12 if mode_busy(mood) else 2.4)) * (7 if mode_busy(mood) else 3)
    pen = QPen(QColor(COD_LEG), 3.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    p.setPen(pen)                                           # patas
    p.drawLine(QPointF(-6, -12), QPointF(-6 + swing, -1))
    p.drawLine(QPointF(6, -12), QPointF(6 - swing, -1))
    p.drawLine(QPointF(-11, -24), QPointF(-15, -14))       # brazos
    p.drawLine(QPointF(11, -24), QPointF(15, -14 - (swing if mood == 'speak' else 0)))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(COD_BODY))                            # cuerpo
    p.drawRoundedRect(QRectF(-13, -32, 26, 22), 6, 6)
    p.setPen(QPen(QColor(COD_DARK), 2))                     # antena
    p.drawLine(QPointF(0, -55), QPointF(0, -62))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(COD_GREEN))
    p.drawEllipse(QPointF(0, -63), 3, 3)
    p.setBrush(QColor(COD_BODY))                            # cabeza-pantalla
    p.drawRoundedRect(QRectF(-17, -56, 34, 26), 5, 5)
    p.setBrush(QColor(COD_SCREEN))                          # cristal
    p.drawRoundedRect(QRectF(-13.5, -53, 27, 20), 3, 3)
    asleep = mood == 'idle' and (t % 5.5) < .3
    p.setPen(QPen(QColor(COD_GREEN), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    if asleep:
        p.drawLine(QPointF(-8, -43), QPointF(-3, -43))
        p.drawLine(QPointF(2, -43), QPointF(7, -43))
    else:
        path = QPainterPath(QPointF(-9, -48))              # el prompt >
        path.lineTo(-4, -43)
        path.lineTo(-9, -38)
        p.drawPath(path)
        blink = (mood == 'speak') or (t % 1.0) < .55
        if blink:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(COD_GREEN))
            p.drawRoundedRect(QRectF(-1, -42, 9, 5), 1, 1)
    p.restore()


def mode_busy(mood):
    return mood in ('jump', 'speak', 'think')


class Pluma(QWidget):
    """Capa transparente sobre el núcleo. No intercepta clics."""

    JUMP = 1.25

    def __init__(self, orb):
        super().__init__(orb)
        self.orb, self.on, self.since, self.sparks, self.greeting = orb, False, -99.0, [], ''
        self.kind = 'pluma'
        self.clock, self.core = 0.0, QRectF(orb.rect())
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.timer = QTimer(self)
        self.timer.setInterval(33)
        self.timer.timeout.connect(self.tick)
        orb.installEventFilter(self)
        self.hide()

    def enter(self, animate=True, kind='pluma'):
        if self.on and self.kind == kind:
            return
        self.kind = kind
        self.on, self.since = True, self.clock
        self.greeting = 'Aquí Codex. ¿Por dónde empezamos?' if kind == 'codex' else 'Aquí Claude. ¿Por dónde empezamos?'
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

    ABOVE, BELOW, BESIDE = 26, 16, 300                       # lo que sobresale del núcleo: el salto, los pies y el globo

    def fit(self):
        """Vive en la página, no dentro del núcleo: si no, el pico y el globo salen cortados."""
        host = self.orb.parentWidget()
        if host is None:
            return self.setGeometry(self.orb.rect())
        if self.parentWidget() is not host:
            shown = self.on
            self.setParent(host)
            self.setVisible(shown)
        orb = self.orb.geometry()
        box = orb.adjusted(-self.BELOW, -self.ABOVE, self.BESIDE, self.BELOW).intersected(host.rect())
        self.core = QRectF(orb.translated(-box.topLeft()))
        self.setGeometry(box)
        return self.raise_()

    def eventFilter(self, _orb, event):
        if self.on and event.type() in (QEvent.Type.Move, QEvent.Type.Resize):
            self.fit()
        return False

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
        import vitral
        if not jumping and self.orb.visual_mode == 'idle' and vitral.unwatched(self):
            return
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
        core, age = self.core, self.clock - self.since
        p.translate(core.topLeft())
        w, h, room = core.width(), core.height(), QRectF(self.rect()).translated(-core.topLeft())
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
                pos.setY(max(room.top() + 66 * s, pos.y()))
                squash = -.12 * math.sin(g * math.pi)
            mood = 'jump'
        else:
            pos, after = end, age - self.JUMP
            if after < .5:
                squash = .3 * math.exp(-after * 7) * math.cos(after * 22)
            elif age < 60 and int(age) % 11 == 7:   # un saltito de vez en cuando
                pos = QPointF(end.x(), end.y() - abs(math.sin((age % 1) * math.pi * 2)) * 9)
        accent, accent2 = (COD_GREEN, COD_BODY) if self.kind == 'codex' else (GOLD, BODY)
        if self.JUMP < age < self.JUMP + 1.1:
            f = (age - self.JUMP) / 1.1
            for dx, dy, turn in self.sparks:
                c = QColor(accent if turn > 3 else accent2)
                c.setAlphaF(max(0, 1 - f))
                p.setPen(QPen(c, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                q = QPointF(pos.x() + dx * 62 * f, pos.y() - 24 + dy * 46 * f + 58 * f * f)
                p.drawLine(q, QPointF(q.x() + math.cos(turn + f * 5) * 6, q.y() + math.sin(turn + f * 5) * 6))
        (codex_draw if self.kind == 'codex' else draw)(p, pos.x(), pos.y(), s, self.clock, squash, mood)
        if self.JUMP + .15 < age < 5.5:
            font = QFont('Noto Sans', 9)
            font.setBold(True)
            p.setFont(font)
            width = p.fontMetrics().horizontalAdvance(self.greeting) + 24
            box = QRectF(min(room.right() - width - 4, pos.x() + 24 * s), h / 2 - 21, width, 32)              # justo encima del saludo, sin dejarlo a medias
            p.setPen(QPen(QColor(accent2), 1.3))
            p.setBrush(QColor('#ffffff'))
            p.drawRoundedRect(box, 13, 13)
            p.setPen(QColor(INK))
            p.drawText(box, Qt.AlignmentFlag.AlignCenter, self.greeting)
        p.end()
