#!/usr/bin/env python3
"""Pizarra: dibujar y pensar sin límites de papel. Mantén quieto el lápiz al acabar un círculo y se hace redondo.

    pizarra.py            la abre donde la dejaste
"""
import copy
import math
import sys
import time

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QPolygonF
from PyQt6.QtWidgets import QApplication, QFileDialog, QHBoxLayout, QPlainTextEdit, QSizePolicy, QVBoxLayout, QWidget

import casa
import pizarra_motor as motor
import vitral
import vitral_ciudad as ciudad
from casa import button
from piezas_vida import Rio

APP = 'org.nimbo.Pizarra'
COLORS = (('tinta', 'Tinta'), ('#ff8f6b', 'Coral'), ('#f5b21d', 'Ámbar'), ('#1fbf83', 'Verde'), ('#25c0c8', 'Turquesa'), ('#5a8df0', 'Azul'), ('#9b6be0', 'Violeta'), ('#ee4f86', 'Rosa'))
TOOLS = (('trazo', 'Lápiz', 'P'), ('marca', 'Rotulador', 'M'), ('linea', 'Línea', 'L'), ('flecha', 'Flecha', 'F'), ('caja', 'Caja', 'C'), ('ovalo', 'Óvalo', 'O'), ('texto', 'Texto', 'T'), ('goma', 'Goma', 'G'), ('mano', 'Mover', 'V'))


def real(color, night):
    return QColor('#f6f4ee' if night else '#10262d') if color == 'tinta' else QColor(color)


def path_of(pts):
    """Una curva suave que pasa por los trazos."""
    path = QPainterPath(QPointF(*pts[0]))
    if len(pts) == 1:
        path.lineTo(pts[0][0] + .1, pts[0][1])
    for a, b in zip(pts[1:], pts[2:]):
        path.quadTo(QPointF(*a), QPointF((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))
    if len(pts) > 1:
        path.lineTo(QPointF(*pts[-1]))
    return path


def paint(p, r, night):
    color = real(r['c'], night)
    kind, pts, g = r['t'], r['p'], r['g']
    if kind == 'marca':
        color.setAlpha(96)
        g *= 4
    p.setPen(QPen(color, g, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    if kind in ('trazo', 'marca'):
        p.drawPath(path_of(pts))
    elif kind in ('linea', 'flecha'):
        a, b = QPointF(*pts[0]), QPointF(*pts[-1])
        if kind == 'flecha':
            turn, head = math.atan2(b.y() - a.y(), b.x() - a.x()), 9 + g * 2.6
            tip = QPolygonF([b, *(b - QPointF(math.cos(turn + s) * head, math.sin(turn + s) * head) for s in (.46, -.46))])
            p.drawLine(a, b - QPointF(math.cos(turn), math.sin(turn)) * head * .6)
            p.setBrush(color)
            p.setPen(Qt.PenStyle.NoPen)
            p.drawPolygon(tip)
        else:
            p.drawLine(a, b)
    elif kind == 'texto':
        p.setFont(ciudad.font(round(g * 4 + 10), 600))
        x, y = pts[0]
        p.drawText(QRectF(x, y, 4000, 4000), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, r['x'])
    else:                                                # las formas llevan su vidrio dentro
        x, y, u, v = motor.box(pts)
        box = QRectF(x, y, u - x, v - y)
        shape = QPainterPath()
        if kind == 'caja':
            shape.addRoundedRect(box, min(10, box.width() / 6), min(10, box.height() / 6))
        elif kind == 'ovalo':
            shape.addEllipse(box)
        else:
            shape.addPolygon(QPolygonF([QPointF(*q) for q in motor.outline(r)]))
        p.save()
        p.setClipPath(shape, Qt.ClipOperation.IntersectClip)
        p.setPen(Qt.PenStyle.NoPen)
        c, spots = box.center(), [box.topLeft(), QPointF(c0 := box.center().x(), box.top()), box.topRight(), QPointF(box.right(), box.center().y()), box.bottomRight(), QPointF(c0, box.bottom()), box.bottomLeft(), QPointF(box.left(), box.center().y())]
        for k, spot in enumerate(spots):
            tint = QColor(color)
            tint.setAlpha((30, 48, 22, 60, 36, 26, 54, 40)[k])
            p.setBrush(tint)
            p.drawPolygon(QPolygonF([c, spot, spots[(k + 1) % 8]]))
        p.restore()
        p.setPen(QPen(color, g, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawPath(shape)


def picture(rows, night, back=True, scale=2.0):
    x, y, u, v = motor.extent(rows)
    scale = min(scale, 7000 / max(1, u - x, v - y))
    img = QImage(max(1, round((u - x) * scale)), max(1, round((v - y) * scale)), QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(QColor('#10303f' if night else '#ffffff') if back else Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    p.scale(scale, scale)
    p.translate(-x, -y)
    for r in rows:
        paint(p, r, night)
    p.end()
    return img


class Hoja(QWidget):
    """Donde se dibuja. No tiene bordes: se arrastra con la mano, el botón central o dos dedos."""

    def __init__(self, window):
        super().__init__()
        self.window_, self.rows, self.past, self.next = window, motor.load(), [], []
        self.zoom, self.off, self.live, self.grip, self.pan, self.pix, self.held = 1.0, QPointF(0, 0), None, None, None, None, None
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setAttribute(Qt.WidgetAttribute.WA_TabletTracking)
        self.setAccessibleName('Pizarra')
        self.still = QTimer(self, singleShot=True, interval=520)       # quieto al acabar: «hazlo bien»
        self.still.timeout.connect(self.tidy)
        self.saver = QTimer(self, singleShot=True, interval=1200)
        self.saver.timeout.connect(self.save)
        self.edit = None

    # ---------- coordenadas ----------
    def world(self, at):
        q = (at - self.off) / self.zoom
        return [round(q.x(), 1), round(q.y(), 1)]

    def look(self, zoom=None, at=None):
        zoom, at = min(6.0, max(.15, zoom or 1.0)), at or QPointF(self.rect().center())
        here = (at - self.off) / self.zoom
        self.zoom = zoom
        self.off = at - here * zoom
        self.fresh()
        self.window_.b_zoom.setText(f'{zoom * 100:.0f} %')

    def all(self):
        if not self.rows:
            self.off = QPointF(0, 0)
            return self.look(1.0)
        x, y, u, v = motor.extent(self.rows)
        self.zoom = min(1.6, max(.15, min(self.width() / (u - x), self.height() / (v - y))))
        self.off = QPointF(self.width() / 2 - (x + u) / 2 * self.zoom, self.height() / 2 - (y + v) / 2 * self.zoom)
        return self.look(self.zoom)

    # ---------- cambios ----------
    def mark(self):
        self.past = [*self.past[-60:], copy.deepcopy(self.rows)]
        self.next = []

    def changed(self):
        self.fresh()
        self.saver.start()
        self.window_.sync()

    def fresh(self):
        self.pix = None
        self.update()

    def save(self):
        try:
            motor.keep(self.rows)
        except OSError:
            self.window_.say('No he podido guardar la pizarra. Mira si queda sitio en el disco.')

    def undo(self):
        self.step(self.past, self.next)

    def redo(self):
        self.step(self.next, self.past)

    def step(self, one, other):
        if one:
            other.append(copy.deepcopy(self.rows))
            self.rows = one.pop()
            self.changed()

    def tidy(self):
        r = self.live
        if r and r['t'] == 'trazo' and (got := motor.guess(r['p'])):
            r['t'], r['p'] = got
            r['listo'] = True
            self.update()

    # ---------- dibujar ----------
    def hit(self, at):
        spot = self.world(at)
        return next((k for k in range(len(self.rows) - 1, -1, -1) if motor.touches(self.rows[k], spot, 7 / self.zoom)), None)

    def mousePressEvent(self, event):
        self.close_text()
        at, tool = event.position(), self.window_.tool
        if event.button() == Qt.MouseButton.MiddleButton or tool == 'mano' and event.button() == Qt.MouseButton.LeftButton and self.hit(at) is None:
            self.pan = (at, QPointF(self.off))
            return self.setCursor(Qt.CursorShape.ClosedHandCursor)
        if event.button() != Qt.MouseButton.LeftButton:
            return None
        if tool == 'mano':
            self.mark()
            self.grip = (self.hit(at), self.world(at))
        elif tool == 'goma':
            self.mark()
            self.grip = 'goma'
            self.rub(at)
        elif tool == 'texto':
            self.write(at)
        else:
            self.live = {'t': tool, 'c': self.window_.color, 'g': float(self.window_.wide), 'p': [self.world(at)], 'x': ''}
            self.held = at
        return None

    def mouseMoveEvent(self, event):
        at = event.position()
        if self.pan:
            self.off = self.pan[1] + at - self.pan[0]
            return self.fresh()
        if self.grip == 'goma':
            return self.rub(at)
        if self.grip:
            k, was = self.grip
            now = self.world(at)
            self.rows[k]['p'] = [[x + now[0] - was[0], y + now[1] - was[1]] for x, y in self.rows[k]['p']]
            self.grip = (k, now)
            return self.fresh()
        r = self.live
        if not r or r.get('listo'):
            return None
        now = self.world(at)
        if r['t'] in ('trazo', 'marca'):
            if math.dist(now, r['p'][-1]) * self.zoom >= 1.5:
                r['p'].append(now)
            if (at - self.held).manhattanLength() > 4:
                self.held = at
                self.still.start()
        else:
            a = r['p'][0]
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:      # recta de verdad, cuadrado o círculo
                dx, dy = now[0] - a[0], now[1] - a[1]
                if r['t'] in ('linea', 'flecha'):
                    turn, long = round(math.atan2(dy, dx) / (math.pi / 4)) * math.pi / 4, math.hypot(dx, dy)
                    now = [a[0] + math.cos(turn) * long, a[1] + math.sin(turn) * long]
                else:
                    side = max(abs(dx), abs(dy))
                    now = [a[0] + math.copysign(side, dx), a[1] + math.copysign(side, dy)]
            r['p'] = [a, now]
        return self.update()

    def mouseReleaseEvent(self, _event):
        self.still.stop()
        if self.pan:
            self.pan = None
            return self.window_.pick(self.window_.tool)
        if self.grip:
            self.grip = None
            if self.past and self.past[-1] == self.rows:
                self.past.pop()
            return self.changed()
        r, self.live = self.live, None
        if r:
            r.pop('listo', None)
            if r['t'] in ('trazo', 'marca'):
                r['p'] = motor.thin(r['p'], .6 / self.zoom)
            elif len(r['p']) < 2 or math.dist(*r['p'][:2]) < 3:
                return self.update()
            self.mark()
            self.rows.append(r)
            self.changed()
        return None

    def rub(self, at):
        k = self.hit(at)
        if k is not None:
            self.rows.pop(k)
            self.fresh()

    def mouseDoubleClickEvent(self, event):
        k = self.hit(event.position())
        if self.window_.tool == 'mano' and k is not None and self.rows[k]['t'] == 'texto':
            self.grip = None
            return self.write(event.position(), k)
        return self.mousePressEvent(event)

    def write(self, at, k=None):
        """Se escribe encima, donde se ha tocado."""
        old = self.rows[k] if k is not None else {'t': 'texto', 'c': self.window_.color, 'g': float(self.window_.wide), 'p': [self.world(at)], 'x': ''}
        self.edit = QPlainTextEdit(old['x'], self)
        self.edit.row, self.edit.k = old, k
        size = max(9, round((old['g'] * 4 + 10) * self.zoom))
        self.edit.setFont(ciudad.font(size, 600))
        self.edit.setStyleSheet(f"QPlainTextEdit{{background:rgba(128,150,160,40);border:1px dashed #25c0c8;border-radius:6px;color:{real(old['c'], vitral.dark()).name()};font-size:{size}px;font-weight:600;}}")
        self.edit.setAccessibleName('Texto en la pizarra')
        x, y = old['p'][0]
        spot = QPointF(x, y) * self.zoom + self.off
        self.edit.setGeometry(round(spot.x()) - 5, round(spot.y()) - 5, max(180, min(520, self.width() - round(spot.x()))), max(size * 3, 60))
        self.edit.show()
        self.edit.setFocus()

    def close_text(self):
        if not self.edit:
            return
        e, self.edit = self.edit, None
        text = e.toPlainText().rstrip()
        if text != e.row['x']:
            self.mark()
            if e.k is not None:
                self.rows.pop(e.k)
            if text:
                self.rows.append({**e.row, 'x': text})
            self.changed()
        e.deleteLater()
        self.setFocus()

    def wheelEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            return self.look(self.zoom * 1.0015 ** event.angleDelta().y(), event.position())
        step = event.pixelDelta() if not event.pixelDelta().isNull() else event.angleDelta() / 2
        if event.modifiers() & Qt.KeyboardModifier.ShiftModifier and not step.x():
            step = step.transposed()
        self.off += QPointF(step)
        return self.fresh()

    # ---------- pintar ----------
    def resizeEvent(self, event):
        self.pix = None
        super().resizeEvent(event)

    def paintEvent(self, _):
        night, ratio = vitral.dark(), self.devicePixelRatioF()
        if self.pix is None:                             # lo hecho se pinta una vez; el trazo vivo va encima
            self.pix = QImage(round(self.width() * ratio), round(self.height() * ratio), QImage.Format.Format_ARGB32_Premultiplied)
            self.pix.setDevicePixelRatio(ratio)
            self.pix.fill(QColor(8, 32, 44, 150) if night else QColor(255, 255, 255, 190))
            p = QPainter(self.pix)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            step = 40 * self.zoom
            while step < 24:
                step *= 2
            p.setPen(QPen(QColor(255, 255, 255, 36) if night else QColor(16, 38, 45, 36), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            dots = [QPointF(self.off.x() % step + step * a, self.off.y() % step + step * b) for a in range(int(self.width() / step) + 1) for b in range(int(self.height() / step) + 1)]
            p.drawPoints(QPolygonF(dots))
            p.translate(self.off)
            p.scale(self.zoom, self.zoom)
            for k, r in enumerate(self.rows):
                if not (self.edit and self.edit.k == k):
                    paint(p, r, night)
            p.end()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        shape = QPainterPath()
        shape.addRoundedRect(QRectF(self.rect()), 16, 16)
        p.setClipPath(shape)
        p.drawImage(0, 0, self.pix)
        if not self.rows and not self.live and not self.edit:
            p.setPen(QColor(255, 255, 255, 130) if night else QColor(16, 38, 45, 130))
            p.setFont(ciudad.font(15, 500))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, 'Dibuja lo que quieras.\nSi al acabar un círculo dejas quieto el lápiz, se hace redondo.')
        if self.live:
            p.translate(self.off)
            p.scale(self.zoom, self.zoom)
            paint(p, self.live, night)


class Color(QWidget):
    """Un vidrio de color. Tocarlo lo elige."""

    def __init__(self, window, key, name):
        super().__init__()
        self.window_, self.key = window, key
        self.setFixedSize(26, 30)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(name)
        self.setAccessibleName(name)

    def mousePressEvent(self, _event):
        self.window_.color = self.key
        self.window_.sync()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        on = self.window_.color == self.key
        c, r = QPointF(13, 15), 11 if on else 8
        for k, (a, b) in enumerate((((0, -1), (1, 0)), ((1, 0), (0, 1)), ((0, 1), (-1, 0)), ((-1, 0), (0, -1)))):
            p.setPen(QPen(QColor(255, 255, 255, 200 if on else 90), 1))
            p.setBrush(real(self.key, vitral.dark()).lighter((116, 100, 90, 106)[k]))
            p.drawPolygon(QPolygonF([c, c + QPointF(*a) * r, c + QPointF(*b) * r]))


class Ventana(casa.Ventana):
    least = (460, 340)

    def __init__(self, shell):
        super().__init__(shell, 'Pizarra', (1080, 720))
        self.tool, self.color, self.wide = 'trazo', 'tinta', 3
        box = QVBoxLayout(self)
        box.setContentsMargins(14, 12, 14, 14)
        box.setSpacing(8)
        top = QHBoxLayout()
        top.setSpacing(4)
        river, self.tools = self.rio(top), {}
        for key, name, letter in TOOLS:
            b = self.tools[key] = button(name, lambda k=key: self.pick(k), f'{name} ({letter})', 'mini', True)
            river.addWidget(b)
        self.b_undo = button('↶', lambda: self.page.undo(), 'Deshacer (Ctrl+Z)')
        self.b_redo = button('↷', lambda: self.page.redo(), 'Rehacer (Ctrl+Mayús+Z)')
        self.b_more = button('⋯', self.more, 'Guardar, copiar y empezar otra')
        for b in (self.b_undo, self.b_redo, self.b_more):
            top.addWidget(b, 0, Qt.AlignmentFlag.AlignTop)
        box.addLayout(top)
        low = QHBoxLayout()
        river = self.rio(low)
        self.colors = [Color(self, *c) for c in COLORS]
        for w in self.colors:
            river.addWidget(w)
        self.wides = {}
        for n, name in ((2, 'Fino'), (3, 'Normal'), (6, 'Grueso'), (12, 'Muy grueso')):
            b = self.wides[n] = button(name, lambda n=n: self.thick(n), '', 'mini', True)
            river.addWidget(b)
        self.b_zoom = button('100 %', lambda: self.page.all(), 'Ver todo el dibujo (Ctrl+0)')
        low.addWidget(self.b_zoom)
        self.page = Hoja(self)
        box.addLayout(low)
        box.addWidget(self.page, 1)
        self.keys((('Ctrl+Z', self.page.undo), (['Ctrl+Shift+Z', 'Ctrl+Y'], self.page.redo), ('Ctrl+S', self.export), ('Ctrl+C', self.copy), ('Ctrl+0', self.page.all), ('Ctrl++', lambda: self.page.look(self.page.zoom * 1.2)), ('Ctrl+-', lambda: self.page.look(self.page.zoom / 1.2)), ('Ctrl+W', self.close)))
        self.pick('trazo')
        if self.page.rows:
            QTimer.singleShot(60, self.page.all)

    @staticmethod
    def rio(row):
        """Botones que bajan de línea cuando la ventana es estrecha."""
        w = QWidget()
        policy = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        policy.setHeightForWidth(True)
        w.setSizePolicy(policy)
        row.addWidget(w, 1)
        return Rio(w, 3)

    def dressed(self):
        super().dressed()
        self.page.fresh()

    def keyPressEvent(self, event):
        key = next((k for k, _n, letter in TOOLS if event.text().upper() == letter), None)
        if key and not event.modifiers() & ~Qt.KeyboardModifier.ShiftModifier:
            self.pick(key)
        elif event.key() == Qt.Key.Key_Escape:
            self.page.close_text()
        else:
            super().keyPressEvent(event)

    def pick(self, tool):
        self.page.close_text()
        self.tool = tool
        self.page.setCursor({'mano': Qt.CursorShape.OpenHandCursor, 'texto': Qt.CursorShape.IBeamCursor, 'goma': Qt.CursorShape.PointingHandCursor}.get(tool, Qt.CursorShape.CrossCursor))
        self.sync()

    def thick(self, n):
        self.wide = n
        self.sync()

    def sync(self):
        for k, b in self.tools.items():
            b.setChecked(k == self.tool)
        for n, b in self.wides.items():
            b.setChecked(n == self.wide)
        for w in self.colors:
            w.update()
        self.b_undo.setEnabled(bool(self.page.past))
        self.b_redo.setEnabled(bool(self.page.next))

    def more(self):
        some = bool(self.page.rows)
        casa.under(self.b_more, [('Guardar como imagen…', self.export if some else None), ('Guardar sin fondo…', (lambda: self.export(False)) if some else None), ('Copiar como imagen', self.copy if some else None), None, ('Empezar de cero', self.fresh if some else None)])

    def fresh(self):
        self.page.mark()
        self.page.rows = []
        self.page.changed()
        self.say('Pizarra vacía.', 'Deshacer', self.page.undo)

    def copy(self):
        if self.page.rows:
            QApplication.clipboard().setImage(picture(self.page.rows, vitral.dark()))
            self.say('Copiada como imagen.')

    def export(self, back=True):
        self.page.close_text()
        if not self.page.rows:
            return self.say('Todavía no hay nada que guardar.')
        name, _ = QFileDialog.getSaveFileName(self, 'Guardar la pizarra', str(casa.special('Imágenes') / f'Pizarra {time.strftime("%Y-%m-%d %H.%M")}.png'), 'Imagen (*.png)')
        if not name:
            return None
        name = name if name.lower().endswith('.png') else name + '.png'
        if picture(self.page.rows, vitral.dark(), back).save(name, 'PNG'):
            return self.say('Guardada.', 'Verla', lambda: casa.show_in_folder(name))
        return self.say('No he podido guardarla ahí. Prueba en otra carpeta.')

    def leaving(self):
        self.page.close_text()
        if self.page.saver.isActive():
            self.page.saver.stop()
            self.page.save()
        return True

    def state(self):
        return {'abre': []}

    def on_view(self):
        rows = self.page.rows
        texts = [r['x'] for r in rows if r['t'] == 'texto']
        return {'titulo': 'Pizarra', 'texto': f'Un dibujo con {len(rows)} trazos y formas. ' + ('Pone: ' + ' | '.join(texts) if texts else 'No tiene texto.')}


class Programa(casa.Programa):
    app_id, key, name = APP, 'pizarra', 'Pizarra'

    def open(self, what=()):
        w = self.windows[0] if self.windows else self.add(Ventana(self))
        w.activateWindow()
        return w


if __name__ == '__main__':
    sys.exit(casa.start(Programa))
