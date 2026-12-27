"""Dos piezas dibujadas de Ajustes: el plano de las pantallas, que se arrastran, y la carga de la batería."""
import time

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF
from PyQt6.QtWidgets import QSizePolicy, QWidget

import equipo_motor as equipo
import vitral
import vitral_ciudad as ciudad
from vitral_piezas import PALETTE, ink, plate, soft


class Plano(QWidget):
    """Tus pantallas vistas desde arriba. Se arrastran con el ratón o se empujan con las flechas; se pegan solas."""
    moved = pyqtSignal()

    def __init__(self, rows, names):
        super().__init__()
        self.rows, self.names, self.held, self.chosen, self.grab_ = [dict(r) for r in rows], names, None, rows[0]['id'], QPointF()
        self.setMinimumHeight(210)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setAccessibleName('Plano de las pantallas')
        self.setAccessibleDescription('Con la barra espaciadora eliges una y con las flechas la mueves')
        self.frame = None

    def sizeHint(self):
        return QSize(420, 210)

    def view(self):
        """Escala y origen. Mientras se arrastra no cambia, para que nada salte."""
        if self.held and self.frame:
            return self.frame
        left, top = min(r['x'] for r in self.rows), min(r['y'] for r in self.rows)
        wide, tall = max(r['x'] + r['w'] for r in self.rows) - left, max(r['y'] + r['h'] for r in self.rows) - top
        scale = min((self.width() - 60) / max(1, wide), (self.height() - 44) / max(1, tall)) * .86
        self.frame = scale, (self.width() - wide * scale) / 2 - left * scale, (self.height() - tall * scale) / 2 - top * scale
        return self.frame

    def box(self, r):
        s, x, y = self.view()
        return QRectF(x + r['x'] * s, y + r['y'] * s, r['w'] * s, r['h'] * s)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for k, r in enumerate(sorted(self.rows, key=lambda r: r['id'] == self.held)):
            box = self.box(r).adjusted(1.5, 1.5, -1.5, -1.5)
            seed = sum(map(ord, r['id']))
            plate(p, box, PALETTE[seed % len(PALETTE)], seed % 97, 1.3, r['id'] == self.held or self.hasFocus() and r['id'] == self.chosen, 9)
            p.setPen(ink())
            p.setFont(ciudad.font(13, 700))
            p.drawText(box.adjusted(8, 0, -8, -9), Qt.AlignmentFlag.AlignCenter, p.fontMetrics().elidedText(self.names.get(r['id'], r['id']), Qt.TextElideMode.ElideRight, int(box.width() - 16)))
            p.setPen(soft())
            p.setFont(ciudad.font(11, 500))
            p.drawText(box.adjusted(8, 22, -8, 9), Qt.AlignmentFlag.AlignCenter, f"{r['w']} × {r['h']}")

    def mousePressEvent(self, event):
        for r in reversed(self.rows):
            if self.box(r).contains(event.position()):
                self.view()
                self.held = self.chosen = r['id']
                self.grab_ = event.position() - self.box(r).topLeft()
                self.setCursor(Qt.CursorShape.ClosedHandCursor)
                return self.update()
        return None

    def mouseMoveEvent(self, event):
        r = next((r for r in self.rows if r['id'] == self.held), None)
        if r:
            s, x, y = self.view()
            at = event.position() - self.grab_
            r['x'], r['y'] = (at.x() - x) / s, (at.y() - y) / s
            self.update()

    def mouseReleaseEvent(self, _event):
        if self.held:
            self.settle(self.held)
            self.held = None
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            self.update()

    def settle(self, ident):
        self.rows = equipo.snap(self.rows, ident)
        self.moved.emit()

    def keyPressEvent(self, event):
        way = {Qt.Key.Key_Left: (-1, 0), Qt.Key.Key_Right: (1, 0), Qt.Key.Key_Up: (0, -1), Qt.Key.Key_Down: (0, 1)}.get(event.key())
        r = next(r for r in self.rows if r['id'] == self.chosen)
        if event.key() == Qt.Key.Key_Space:
            names = [r['id'] for r in self.rows]
            self.chosen = names[(names.index(self.chosen) + 1) % len(names)]
        elif way:                                        # de un salto pasa al otro lado
            other = next((b for b in self.rows if b is not r), r)
            r['x'] = other['x'] + way[0] * (other['w'] if way[0] > 0 else r['w']) if way[0] else r['x']
            r['y'] = other['y'] + way[1] * (other['h'] if way[1] > 0 else r['h']) if way[1] else r['y']
            self.settle(self.chosen)
        else:
            return super().keyPressEvent(event)
        return self.update()


class Carga(QWidget):
    """La batería de las últimas horas: una ladera de vidrio."""

    def __init__(self, story):
        super().__init__()
        self.story = story
        self.setFixedHeight(118)
        self.setAccessibleName(f'Batería de las últimas horas: de {story[0][1]:.0f} a {story[-1][1]:.0f} por ciento')

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        first, last = self.story[0][0], max(self.story[-1][0], self.story[0][0] + 60)
        foot, top, wide = self.height() - 20, 6, self.width() - 40
        spot = lambda at, n: QPointF(36 + wide * (at - first) / (last - first), foot - (foot - top) * n / 100)
        p.setFont(ciudad.font(11, 500))
        for n in (100, 50, 0):
            y = spot(first, n).y()
            p.setPen(QPen(QColor(255, 255, 255, 40) if vitral.dark() else QColor(16, 38, 45, 34), 1))
            p.drawLine(QPointF(36, y), QPointF(36 + wide, y))
            p.setPen(soft())
            p.drawText(QRectF(0, y - 8, 30, 16), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f'{n}')
        points = [spot(*x) for x in self.story]
        hill = QPainterPath()
        hill.addPolygon(QPolygonF([QPointF(points[0].x(), foot), *points, QPointF(points[-1].x(), foot)]))
        hill.closeSubpath()
        p.save()
        p.setClipPath(hill)
        cuts = max(4, wide // 46)
        for k in range(cuts):
            x = 36 + wide * k / cuts
            tint = QColor('#7cc043').lighter((100, 122, 88)[k % 3])
            tint.setAlpha(170)
            p.setPen(QPen(QColor(255, 255, 255, 80), .8))
            p.setBrush(tint)
            p.drawPolygon(QPolygonF([QPointF(x + (k % 2) * 14, top - 4), QPointF(x + wide / cuts + 14 - (k % 2) * 14, top - 4), QPointF(x + wide / cuts, foot), QPointF(x, foot)]))
        p.restore()
        p.setPen(soft())
        for at, side in ((first, Qt.AlignmentFlag.AlignLeft), (last, Qt.AlignmentFlag.AlignRight)):
            p.drawText(QRectF(36, foot + 3, wide, 16), side, time.strftime('%H:%M', time.localtime(at)))
