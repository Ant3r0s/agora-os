#!/usr/bin/python
"""Las Fotos de Ágora: toda la colección por fechas, álbumes y sitios; se busca también por las letras que salen. No sale nada de este PC.

    fotos.py [foto o carpeta]
    fotos.py --orden '{"abre": "/ruta/foto.jpg"}' | '{"busca": "playa 2023"}' | '{"pase": "playa"}' | '{"recuerdos": true}'
"""
import contextlib
import json
import os
import sys
from datetime import datetime
from pathlib import Path

from PyQt6.QtCore import QMimeData, QPointF, QRectF, QSize, Qt, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import QColor, QDrag, QFont, QImage, QImageReader, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PyQt6.QtWidgets import QAbstractScrollArea, QFileDialog, QHBoxLayout, QLineEdit, QMenu, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget

import casa
import fotos_motor as motor
import lazos
import vitral
from archivos_piezas import behind
from casa import alive, ask, button, fill, label, under
from piezas_vida import Rio, Unidas, carry_rows
from vitral_piezas import ink, soft

APP = 'org.nimbo.Fotos'
LEAD = ('#ff8f6b', '#f5b21d', '#25c0c8', '#5a8df0', '#9b6be0', '#ee4f9b')


class Mural(QAbstractScrollArea):
    """Las fotos en hileras que llenan el ancho, separadas por meses. Solo pinta lo que se ve, haya cien o cincuenta mil."""
    opened, asked, chosen = pyqtSignal(int), pyqtSignal(int, object), pyqtSignal()

    def __init__(self):
        super().__init__()
        self.rows, self.boxes, self.heads, self.high, self.tall = [], [], [], 0, 168
        self.pics, self.asking, self.over, self.now, self.marked, self.cards, self.grip = {}, set(), -1, -1, set(), False, None
        self.setAccessibleName('Fotos')
        self.viewport().setMouseTracking(True)
        self.viewport().setAutoFillBackground(False)
        self.setStyleSheet('QAbstractScrollArea{background:transparent;border:0;}')
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumWidth(200)

    def put(self, rows, cards=False):
        same = [r['ruta'] for r in rows] == [r['ruta'] for r in self.rows] and cards == self.cards
        self.rows, self.cards = rows, cards
        if not same:
            self.now, self.marked = -1, set()
            self.verticalScrollBar().setValue(0)
        self.lay()
        self.chosen.emit()

    def lay(self):
        wide, gap, self.boxes, self.heads, y, month = self.viewport().width() - 4, 6, [], [], 2, None
        if self.cards:
            cols = max(1, wide // 210)
            w = (wide - gap * (cols - 1)) / cols
            for k in range(len(self.rows)):
                self.boxes.append(QRectF(k % cols * (w + gap), y + k // cols * (w * .78 + gap), w, w * .78))
            y = self.boxes[-1].bottom() if self.boxes else 0
        else:
            tall, groups = min(self.tall, wide * .6), []
            for r in self.rows:
                d = datetime.fromtimestamp(r['at'])
                if (d.year, d.month) != month:
                    month = d.year, d.month
                    groups.append((f'{motor.MONTHS[d.month - 1].capitalize()} de {d.year}', []))
                groups[-1][1].append(max(.45, min(2.6, (r['ancho'] or 4) / (r['alto'] or 3))))
            x = 0.0                                      # los meses con pocas fotos comparten hilera
            for name, shapes in groups:
                need = max(178.0, sum(shapes) * tall + gap * (len(shapes) - 1))
                if x and x + need > wide:
                    x, y = 0.0, y + 34 + tall + gap
                self.heads.append((x, y, name))
                if need <= wide:
                    at = x
                    for shape in shapes:
                        self.boxes.append(QRectF(at, y + 34, shape * tall, tall))
                        at += shape * tall + gap
                    x += need + 22
                    continue
                y, line, total = y + 34, [], 0.0
                for n, shape in enumerate(shapes):
                    line.append(shape)
                    total += shape
                    full = total * tall + gap * (len(line) - 1) >= wide
                    if full or n == len(shapes) - 1:
                        high, at = (wide - gap * (len(line) - 1)) / total if full else tall, 0.0
                        for s in line:
                            self.boxes.append(QRectF(at, y, s * high, high))
                            at += s * high + gap
                        y, line, total = y + high + gap, [], 0.0
            if x:
                y += 34 + tall + gap
        self.high = y
        self.verticalScrollBar().setRange(0, max(0, int(y - self.viewport().height()) + 8))
        self.verticalScrollBar().setPageStep(self.viewport().height())
        self.verticalScrollBar().setSingleStep(60)
        self.viewport().update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        top = self.first()
        self.lay()
        if 0 < top < len(self.boxes):
            self.verticalScrollBar().setValue(int(self.boxes[top].y()) - 40)

    def first(self):
        """La primera que se ve."""
        import bisect
        return bisect.bisect_left(self.boxes, self.verticalScrollBar().value(), key=lambda b: b.bottom())

    def paintEvent(self, _):
        p = QPainter(self.viewport())
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        off, bottom = self.verticalScrollBar().value(), self.viewport().height()
        f = QFont(self.font())
        f.setPixelSize(16)
        f.setWeight(QFont.Weight.Bold)
        p.setFont(f)
        p.setPen(ink())
        for x, y, text in self.heads:
            if -40 < y - off < bottom:
                p.drawText(QRectF(x + 4, y - off + 6, 400, 24), Qt.AlignmentFlag.AlignVCenter, text)
        for k in range(self.first(), len(self.boxes)):
            box = self.boxes[k].translated(0, -off)
            if box.y() > bottom:
                break
            self.paint_one(p, k, box)

    def paint_one(self, p, k, box):
        r, pix = self.rows[k], self.picture(self.rows[k])
        shape = QPainterPath()
        shape.addRoundedRect(box, 8, 8)
        p.save()
        p.setClipPath(shape)
        if pix is None or pix.isNull():
            c = QColor(LEAD[k % 6])
            c.setAlpha(70)
            p.fillRect(box, c)
            p.setPen(QPen(QColor(255, 255, 255, 40), 1))
            p.drawLine(box.topLeft(), box.bottomRight())
            p.drawLine(QPointF(box.center().x(), box.y()), QPointF(box.x(), box.bottom()))
        else:
            scale = max(box.width() / pix.width(), box.height() / pix.height())
            w, h = box.width() / scale, box.height() / scale
            p.drawPixmap(box, pix, QRectF((pix.width() - w) / 2, (pix.height() - h) / 2, w, h))
        if self.cards:                                   # álbumes y sitios: su nombre sobre un vidrio
            foot = QRectF(box.x(), box.bottom() - 46, box.width(), 46)
            p.fillRect(foot, QColor(6, 28, 40, 185))
            p.setPen(QColor('#ffffff'))
            f = QFont(self.font())
            f.setPixelSize(13)
            f.setWeight(QFont.Weight.Bold)
            p.setFont(f)
            p.drawText(foot.adjusted(10, 5, -8, -22), Qt.AlignmentFlag.AlignVCenter, p.fontMetrics().elidedText(r['titulo'], Qt.TextElideMode.ElideRight, int(box.width() - 18)))
            f.setWeight(QFont.Weight.Normal)
            p.setFont(f)
            p.setPen(QColor('#c9d6d8'))
            p.drawText(foot.adjusted(10, 22, -8, -4), Qt.AlignmentFlag.AlignVCenter, r['detalle'])
        elif r['gusta'] or r['video']:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(6, 28, 40, 170))
            p.drawEllipse(QPointF(box.right() - 17, box.bottom() - 17), 12, 12)
            p.setPen(QColor('#ffffff'))
            p.drawText(QRectF(box.right() - 29, box.bottom() - 29, 24, 24), Qt.AlignmentFlag.AlignCenter, '▶' if r['video'] else '♥')
        p.restore()
        if k in self.marked or k == self.now or k == self.over:
            p.setPen(QPen(QColor('#ff8f6b' if k in self.marked or k == self.now else '#ffffff'), 3 if k in self.marked else 2))
            p.setBrush(QColor(255, 143, 107, 60) if k in self.marked else Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(box.adjusted(1, 1, -1, -1), 8, 8)

    def picture(self, r):
        key = r['ruta']
        if key in self.pics:
            return self.pics[key]
        if key not in self.asking and len(self.asking) < 60:
            self.asking.add(key)

            def load():
                path = motor.thumb(r)
                return QImage(path) if path else QImage()

            def done(image):
                self.asking.discard(key)
                if len(self.pics) > 700:                 # unas pocas pantallas; lo demás está en el disco
                    self.pics = dict(list(self.pics.items())[-350:])
                self.pics[key] = QPixmap.fromImage(image) if isinstance(image, QImage) else QPixmap()
                self.viewport().update()
            behind(self, load, done, 'miniaturas', 2)
        return None

    def at(self, pos):
        y = pos.y() + self.verticalScrollBar().value()
        for k in range(self.first(), len(self.boxes)):
            if self.boxes[k].contains(QPointF(pos.x(), y)):
                return k
            if self.boxes[k].y() > y:
                break
        return -1

    def show_row(self, k):
        self.now = k
        if 0 <= k < len(self.boxes):
            box, off = self.boxes[k], self.verticalScrollBar().value()
            if box.y() < off:
                self.verticalScrollBar().setValue(int(box.y()) - 40)
            elif box.bottom() > off + self.viewport().height():
                self.verticalScrollBar().setValue(int(box.bottom() - self.viewport().height()) + 8)
        self.viewport().update()

    def mousePressEvent(self, event):
        k = self.at(event.position())
        if event.button() == Qt.MouseButton.LeftButton and k >= 0:
            many = event.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
            if many and not self.cards:
                if event.modifiers() & Qt.KeyboardModifier.ShiftModifier and self.now >= 0:
                    self.marked |= set(range(min(k, self.now), max(k, self.now) + 1))
                else:
                    self.marked ^= {k}
                self.chosen.emit()
            else:
                self.grip = event.position(), k
            self.now = k
            self.viewport().update()

    def mouseMoveEvent(self, event):
        if self.grip and (event.position() - self.grip[0]).manhattanLength() > 14 and not self.cards:
            rows = self.picked(self.grip[1])
            self.grip = None
            drag, data = QDrag(self), QMimeData()
            data.setUrls([QUrl.fromLocalFile(r['ruta']) for r in rows])
            drag.setMimeData(data)
            if pix := self.pics.get(rows[0]['ruta']):
                drag.setPixmap(pix.scaledToHeight(80, Qt.TransformationMode.SmoothTransformation))
            drag.exec(Qt.DropAction.CopyAction)
            return
        k = self.at(event.position())
        if k != self.over:
            self.over = k
            self.viewport().setCursor(Qt.CursorShape.PointingHandCursor if k >= 0 else Qt.CursorShape.ArrowCursor)
            self.viewport().update()

    def mouseReleaseEvent(self, event):
        if self.grip:
            k, self.grip = self.grip[1], None
            if self.marked:
                self.marked = set()
                self.chosen.emit()
                self.viewport().update()
            else:
                self.opened.emit(k)

    def leaveEvent(self, _):
        self.over = -1
        self.viewport().update()

    def picked(self, k=None):
        ks = sorted(self.marked) if self.marked and (k is None or k in self.marked) else [k if k is not None else self.now]
        return [self.rows[i] for i in ks if 0 <= i < len(self.rows)]

    def contextMenuEvent(self, event):
        k = self.at(QPointF(event.pos()))
        if k >= 0:
            self.now = k
            self.viewport().update()
            self.asked.emit(k, event.globalPos())

    def wheelEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.tall = max(90, min(420, self.tall + (24 if event.angleDelta().y() > 0 else -24)))
            top = self.first()
            self.lay()
            if 0 <= top < len(self.boxes):
                self.verticalScrollBar().setValue(int(self.boxes[top].y()) - 40)
        else:
            super().wheelEvent(event)

    def keyPressEvent(self, event):
        k, n = max(0, self.now), len(self.boxes)
        if not n:
            return super().keyPressEvent(event)
        step = {Qt.Key.Key_Right: 1, Qt.Key.Key_Left: -1}.get(event.key())
        if step:
            return self.show_row(max(0, min(n - 1, k + step)) if self.now >= 0 else 0)
        if event.key() in (Qt.Key.Key_Up, Qt.Key.Key_Down):
            way, box = 1 if event.key() == Qt.Key.Key_Down else -1, self.boxes[k]
            rows = [j for j in (range(k + 1, min(n, k + 40)) if way > 0 else range(k - 1, max(-1, k - 40), -1)) if abs(self.boxes[j].y() - box.y()) > 4]
            line = [j for j in rows if abs(self.boxes[j].y() - self.boxes[rows[0]].y()) < 4] if rows else []
            return self.show_row(min(line, key=lambda j: abs(self.boxes[j].center().x() - box.center().x()))) if line else None
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space) and self.now >= 0:
            return self.opened.emit(self.now)
        return super().keyPressEvent(event)


class Lienzo(QWidget):
    """Una foto grande: rueda para acercar, arrastrar para moverla, doble clic para verla a su tamaño."""

    def __init__(self):
        super().__init__()
        self.pix, self.old, self.mix, self.zoom, self.off, self.grip, self.video, self.dark = QPixmap(), QPixmap(), 1.0, 1.0, QPointF(), None, False, False
        self.setMinimumSize(160, 120)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setAccessibleName('Foto')
        self.fade = QTimer(self, interval=40)
        self.fade.timeout.connect(self.step)

    def put(self, image, video=False, soft_=False):
        self.old, self.mix = (self.pix, 0.0) if soft_ and not self.pix.isNull() else (QPixmap(), 1.0)
        self.pix, self.video, self.zoom, self.off = QPixmap.fromImage(image), video, 1.0, QPointF()
        self.fade.start() if self.mix < 1 else self.update()

    def step(self):
        self.mix = min(1.0, self.mix + .08)
        if self.mix >= 1:
            self.fade.stop()
            self.old = QPixmap()
        self.update()

    def scale(self, pix):
        return min(self.width() / max(1, pix.width()), self.height() / max(1, pix.height()), 1.0 if self.zoom == 1 and not self.dark else 99)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        if self.dark:
            p.fillRect(self.rect(), QColor('#06141b'))
        for pix, alpha in ((self.old, 1.0), (self.pix, self.mix)):
            if pix.isNull():
                continue
            s = self.scale(pix) * (self.zoom if pix is self.pix else 1)
            w, h = pix.width() * s, pix.height() * s
            box = QRectF((self.width() - w) / 2 + self.off.x(), (self.height() - h) / 2 + self.off.y(), w, h)
            p.setOpacity(alpha if pix is self.pix else 1 - self.mix)
            p.drawPixmap(box, pix, QRectF(pix.rect()))
        p.setOpacity(1)
        if self.video:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            c = QPointF(self.width() / 2, self.height() / 2)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 143, 107, 230))
            p.drawEllipse(c, 38, 38)
            p.setBrush(QColor('#10262d'))
            p.drawPolygon(QPolygonF([c + QPointF(-11, -17), c + QPointF(19, 0), c + QPointF(-11, 17)]))

    def closer(self, by, at=None):
        old, self.zoom = self.zoom, max(1.0, min(12.0, self.zoom * by))
        if self.zoom == 1:
            self.off = QPointF()
        elif at is not None:
            c = QPointF(self.width() / 2, self.height() / 2)
            self.off = (self.off - (at - c)) * (self.zoom / old) + (at - c)
        self.update()

    def wheelEvent(self, event):
        self.closer(1.2 if event.angleDelta().y() > 0 else 1 / 1.2, event.position())

    def mousePressEvent(self, event):
        self.grip = event.position()

    def mouseMoveEvent(self, event):
        if self.grip and self.zoom > 1:
            self.off += event.position() - self.grip
            self.grip = event.position()
            self.update()

    def mouseReleaseEvent(self, _):
        self.grip = None

    def mouseDoubleClickEvent(self, event):
        self.closer(1 / 99 if self.zoom > 1 else max(2.0, 1 / max(.01, self.scale(self.pix))), event.position())


class Grande(QWidget):
    """Una foto con lo que se sabe de ella."""

    def __init__(self, window):
        super().__init__()
        self.window_, self.rows, self.k, self.turn = window, [], 0, 0
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        self.top = QWidget()
        line = QHBoxLayout(self.top)
        line.setContentsMargins(0, 0, 0, 0)
        line.addWidget(button('‹ Todas', window.back, 'Volver (Esc)'))
        self.name = label('', 'laminaTitulo')
        self.name.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        line.addWidget(self.name, 1)
        self.b_like = button('♡', self.like, 'Me gusta (L)')
        self.b_more = button('⋯', lambda: window.menu([self.row()]).exec(self.b_more.mapToGlobal(self.b_more.rect().bottomLeft())), 'Más')
        for b in (button('⏮', lambda: self.step(-1), 'Anterior (←)'), button('⏭', lambda: self.step(1), 'Siguiente (→)'), self.b_like, button('Pase', window.show_all, 'Pasarlas solas a pantalla completa (F5)'), self.b_more):
            line.addWidget(b)
        col.addWidget(self.top)
        self.view = Lienzo()
        self.view.mouseReleaseEvent = self.tapped
        col.addWidget(self.view, 1)
        self.foot = QWidget()
        low = QVBoxLayout(self.foot)
        low.setContentsMargins(4, 0, 4, 0)
        low.setSpacing(3)
        self.fact = label('', 'muted', True)
        low.addWidget(self.fact)
        self.tied = Unidas(window)
        low.addWidget(self.tied)
        col.addWidget(self.foot)

    def tapped(self, _event):
        self.view.grip = None
        if self.view.video:
            casa.open_path(self.row()['ruta'])

    def row(self):
        return self.rows[self.k]

    def put(self, rows, k):
        self.rows = rows
        self.go(k)

    def step(self, way):
        if self.rows:
            self.go((self.k + way) % len(self.rows))

    def go(self, k, soft_=False):
        self.k, self.turn = k, self.turn + 1
        r, turn = motor.one(self.rows[k]['ruta']) or self.rows[k], self.turn
        self.rows[k] = r
        self.name.setText(motor.when(r['at']))
        self.b_like.setText('♥' if r['gusta'] else '♡')
        where = motor.place_of(r)
        self.fact.setText(' · '.join(x for x in (r['nombre'], f"{r['ancho']}×{r['alto']}" if r['ancho'] else '', r['camara'], where, r['album'], r['texto']) if x))
        self.tied.show_of(('foto', r['ruta'], r['nombre']))
        side = self.screen().size() * self.screen().devicePixelRatio()

        def load():
            if r['video']:
                return QImage(motor.thumb(r) or '')
            reader = QImageReader(r['ruta'])
            reader.setAutoTransform(True)
            size = reader.size()
            if size.isValid() and (size.width() > side.width() * 2 or size.height() > side.height() * 2):
                reader.setScaledSize(size.scaled(side * 2, Qt.AspectRatioMode.KeepAspectRatio))
            return reader.read()
        behind(self, load, lambda v: turn == self.turn and self.view.put(v if isinstance(v, QImage) else QImage(), bool(r['video']), soft_), 'grande', 1)

    def like(self):
        r = self.row()
        motor.like(r['ruta'], not r['gusta'])
        r['gusta'] = int(not r['gusta'])
        self.b_like.setText('♥' if r['gusta'] else '♡')
        return 'Me gusta' if r['gusta'] else 'Ya no me gusta'

    def bare(self, on):
        self.top.setVisible(not on)
        self.foot.setVisible(not on)
        self.view.dark = on
        self.view.update()


class Ventana(casa.Ventana):
    least = (360, 380)

    def __init__(self, shell):
        super().__init__(shell, 'Fotos', (1160, 760))
        self.place, self.inside, self.busy, self.going, self.sized = 'fotos', None, False, True, None
        box = QVBoxLayout(self)
        box.setContentsMargins(12, 10, 12, 10)
        box.setSpacing(8)
        self.box = box
        self.pile = QStackedWidget()
        page = QWidget()
        col = QVBoxLayout(page)
        col.setContentsMargins(0, 0, 0, 0)
        line = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText('Agosto 2024, un sitio, alguien, o algo escrito en la foto')
        self.search.setAccessibleName('Buscar fotos')
        self.search.setClearButtonEnabled(True)
        self.wait = QTimer(self, singleShot=True, interval=250)
        self.wait.timeout.connect(self.look)
        self.search.textChanged.connect(lambda _: self.wait.start())
        self.search.returnPressed.connect(lambda: (self.look(), self.wall.setFocus()))
        line.addWidget(self.search, 1)
        self.b_bring = button('Traer', self.bring_menu, 'De Google Fotos, del móvil o de otra carpeta', 'primary')
        line.addWidget(self.b_bring)
        col.addLayout(line)
        chips = QWidget()
        policy = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        policy.setHeightForWidth(True)
        chips.setSizePolicy(policy)
        rio = Rio(chips, 4)
        self.chips = {}
        for key, name, tip in (('fotos', 'Todas', ''), ('albumes', 'Álbumes', 'Por carpetas y álbumes'), ('sitios', 'Sitios', 'Por dónde se hicieron'), ('gusta', '♥ Me gustan', ''), ('recuerdos', 'Un día como hoy', 'Este mismo día, otros años')):
            self.chips[key] = button(name, lambda k=key: self.go(k), tip, check=True)
            rio.addWidget(self.chips[key])
        self.b_show = button('Pase', self.show_all, 'Pasarlas solas a pantalla completa (F5)')
        rio.addWidget(self.b_show)
        col.addWidget(chips)
        self.head = button('', lambda: self.go(self.place), 'Volver', 'mini')
        self.head.hide()
        col.addWidget(self.head)
        self.wall = Mural()
        self.wall.opened.connect(self.open_row)
        self.wall.asked.connect(lambda k, at: self.card_menu(k, at) if self.wall.cards else self.menu(self.wall.picked(k)).exec(at))
        self.wall.chosen.connect(self.count)
        col.addWidget(self.wall, 1)
        self.fact = label('', 'muted', True)
        col.addWidget(self.fact)
        self.pile.addWidget(page)
        self.big = Grande(self)
        self.pile.addWidget(self.big)
        box.addWidget(self.pile, 1)
        self.keys([('Ctrl+F', lambda: (self.back(), self.search.setFocus())), ('F5', self.show_all), ('F11', self.show_all), ('Ctrl+W', self.close), ('Ctrl+Q', self.close)])
        self.tour = QTimer(self, interval=5000)
        self.tour.timeout.connect(lambda: self.big.go((self.big.k + 1) % len(self.big.rows), True) if self.big.rows else None)
        self.go('fotos')
        self.scan()
        self.letters = QTimer(self, singleShot=True, interval=1500)
        self.letters.timeout.connect(self.read_some)

    # ----- ver -----
    def go(self, place, inside=None):
        self.place, self.inside = place, inside
        for k, b in self.chips.items():
            b.setChecked(k == place)
        self.head.setVisible(bool(inside))
        self.head.setText(f'‹ {inside[1]}' if inside else '')
        self.look()

    def look(self):
        words = self.search.text().strip()
        if self.place in ('albumes', 'sitios') and not self.inside and not words:
            if self.place == 'albumes':
                rows = [{**(motor.one(a['ruta']) or {}), 'titulo': a['album'], 'detalle': f"{a['n']} fotos", 'clave': a['album']} for a in motor.albums()]
            else:
                rows = [{**(motor.one(s['ruta']) or {}), 'titulo': s['nombre'], 'detalle': f"{s['n']} fotos", 'clave': s['clave'], 'puesto': s['puesto']} for s in motor.places()]
            self.wall.put([r for r in rows if r.get('ruta')], True)
            self.fact.setText('' if rows else 'Las fotos del móvil suelen llevar el sitio dentro. Las tuyas de aquí, de momento, no.' if self.place == 'sitios' else 'Cada carpeta de Imágenes es un álbum.')
            return
        rows = motor.memories() if self.place == 'recuerdos' and not words else motor.everything(words, self.inside[0] if self.inside and self.place == 'albumes' else None, self.place == 'gusta', self.inside[0] if self.inside and self.place == 'sitios' else None)
        self.wall.put(rows)
        self.count()

    def count(self):
        if self.wall.cards:
            return
        n, some = len(self.wall.rows), len(self.wall.marked)
        if some:
            text = f'{some} elegidas. Botón derecho para hacer algo con todas.'
        elif n:
            text = f'{n} fotos' if n != 1 else 'Una foto'
        else:
            text = {'gusta': 'Marca una foto con ♡ y aparecerá aquí.', 'recuerdos': 'Ningún otro año hay fotos de este día.'}.get(self.place, 'Nada con esas palabras.' if self.search.text().strip() else 'Aún no hay fotos. «Traer» las busca en Google Fotos, en el móvil o en otra carpeta.')
        self.fact.setText(text)

    def scan(self, then=None):
        if self.busy:
            return
        self.busy = True

        def tell(done, all_):
            if all_ > 60:
                self.shell.told.emit(f'Mirando fotos: {done} de {all_}')

        def done(v):
            self.busy = False
            if isinstance(v, int) and v or then:
                self.look()
            if then:
                then()
            self.letters.start()
        behind(self, lambda: motor.scan(tell, lambda: not self.going), done, 'coleccion', 1)

    def read_some(self):
        """Mientras no se haga otra cosa, lee las letras de las capturas."""
        if self.going and not self.isMinimized():
            behind(self, lambda: motor.read_letters(3), lambda left: isinstance(left, int) and left and self.letters.start(), 'letras', 1)

    def open_row(self, k):
        r = self.wall.rows[k]
        if self.wall.cards:
            return self.go(self.place, (r['clave'], r['titulo']))
        self.big.put(self.wall.rows, k)
        self.pile.setCurrentIndex(1)
        self.setWindowTitle(r['nombre'] + ' — Fotos')
        self.big.setFocus()
        return None

    def back(self):
        if self.isFullScreen():
            return self.end_show()
        if self.pile.currentIndex():
            self.pile.setCurrentIndex(0)
            self.setWindowTitle('Fotos')
            if not self.wall.cards:
                self.wall.show_row(min(self.big.k, len(self.wall.boxes) - 1))
            self.wall.setFocus()
        elif self.wall.marked:
            self.wall.marked = set()
            self.wall.viewport().update()
            self.count()
        elif self.inside:
            self.go(self.place)
        return None

    # ----- pase -----
    def show_all(self):
        if self.isFullScreen():
            return self.end_show()
        if self.wall.cards or not self.wall.rows:
            return self.say('Abre un álbum o busca algo para pasarlo.')
        if not self.pile.currentIndex():
            self.open_row(max(0, self.wall.now))
        self.big.bare(True)
        self.box.setContentsMargins(0, 0, 0, 0)
        self.aviso.hide()
        self.showFullScreen()
        self.tour.start()
        self.big.view.setCursor(Qt.CursorShape.BlankCursor)
        return 'Pase'

    def end_show(self):
        self.tour.stop()
        self.big.bare(False)
        self.box.setContentsMargins(12, 10, 12, 10)
        self.big.view.unsetCursor()
        self.showNormal()

    # ----- hacer -----
    def menu(self, rows):
        r, one = rows[0], len(rows) == 1
        thing = ('foto', r['ruta'], r['nombre'])
        words = motor.when(r['at']) + (f'\n![{r["nombre"]}]({r["ruta"].replace(" ", "%20")})')
        carry = carry_rows(self, thing, words, lambda: self.pile.currentIndex() and self.big.go(self.big.k)) if one else []
        return fill(QMenu(self), [*([('Ver', lambda: self.open_path(r['ruta']))] if one else []), ('Me gusta' if not all(x['gusta'] for x in rows) else 'Ya no me gusta', lambda: self.like(rows)), *([('Quién sale…', lambda: self.people(r)), ('Escribir algo sobre ella…', lambda: self.describe(r))] if one else []), *([('Llevar a', carry)] if carry else []),
                                  ('Enviar por correo…', lambda: lazos.orden('correo.py', {'escribe': {'adjuntos': [x['ruta'] for x in rows[:20]]}})), ('Copiar a…', lambda: self.copy(rows)), None,
                                  *([('Retocar en el Visor', lambda: casa.run(['/usr/bin/python', casa.HERE / 'visor.py', r['ruta']])), ('Ver en Archivos', lambda: casa.show_in_folder(r['ruta']))] if one else []),
                                  *([('Ver el sitio en el mapa', lambda: casa.open_path(f"https://www.openstreetmap.org/?mlat={r['lat']:.5f}&mlon={r['lon']:.5f}#map=15/{r['lat']:.5f}/{r['lon']:.5f}"))] if one and r['lat'] is not None else []), None, (f'A la papelera ({len(rows)})' if not one else 'A la papelera', lambda: self.bin(rows))])

    def card_menu(self, k, at):
        r = self.wall.rows[k]
        rows = [('Abrir', lambda: self.open_row(k))]
        if self.place == 'sitios':
            rows += [('Ponerle nombre…', lambda: self.name_place(r)), ('Ver en el mapa', lambda: casa.open_path(f"https://www.openstreetmap.org/#map=12/{r['lat']:.3f}/{r['lon']:.3f}"))]
        fill(QMenu(self), rows).exec(at)

    def name_place(self, r):
        said, got = ask(self, 'Cómo se llama este sitio', f"{r['detalle']}. {motor.near(r['lat'], r['lon'])}.", [('n', 'Nombre', r['titulo'] if r['puesto'] else '', False)])
        if said == 'si':
            motor.name_place(r['clave'], got['n'])
            self.look()

    def like(self, rows):
        on = not all(r['gusta'] for r in rows)
        for r in rows:
            motor.like(r['ruta'], on)
            r['gusta'] = int(on)
        self.wall.viewport().update()
        if self.pile.currentIndex():
            self.big.b_like.setText('♥' if on else '♡')

    def people(self, r):
        from piezas_vida import pick_one
        if got := pick_one(self, '¿Quién sale?', ['persona']):
            lazos.une(('foto', r['ruta'], r['nombre']), got)
            self.say(f'Sale {got[2]}. Búscala por su nombre.')
            if self.pile.currentIndex():
                self.big.go(self.big.k)

    def describe(self, r):
        said, got = ask(self, 'Sobre esta foto', 'También servirá para encontrarla.', [('t', 'Texto', r['texto'], False)])
        if said == 'si':
            motor.describe(r['ruta'], got['t'])
            r['texto'] = got['t']
            if self.pile.currentIndex():
                self.big.go(self.big.k)

    def copy(self, rows):
        import shutil
        to = QFileDialog.getExistingDirectory(self, 'Copiar a', str(casa.HOME))
        if not to:
            return

        def work():
            n = 0
            for r in rows:
                path, k = Path(to) / r['nombre'], 2
                while path.exists():
                    path, k = Path(to) / f"{Path(r['nombre']).stem} ({k}){Path(r['nombre']).suffix}", k + 1
                shutil.copy2(r['ruta'], path)
                n += 1
            return n
        behind(self, work, lambda v: self.say('No he podido copiarlas todas.' if isinstance(v, Exception) else f'{v} copiadas', '' if isinstance(v, Exception) else 'Verlas', lambda: casa.show_in_folder(to)), 'coleccion', 1)

    def bin(self, rows):
        import subprocess
        gone = [r for r in rows if not subprocess.run(['gio', 'trash', r['ruta']], capture_output=True, timeout=20).returncode]
        self.say(f'{len(gone)} en la papelera. Se recuperan desde Archivos.' if gone else 'No he podido moverla a la papelera.', 'Ver la papelera' if gone else '', lambda: casa.run(['/usr/bin/python', casa.HERE / 'archivos.py', 'trash:///']))
        left = [r for r in self.wall.rows if r not in gone]
        k = self.big.k
        self.wall.put(left)
        if self.pile.currentIndex():
            self.big.put(left, min(k, len(left) - 1)) if left else self.back()
        self.scan()

    # ----- traer -----
    def bring_menu(self):
        def google():
            import fotos_google
            state = fotos_google.ready()
            return [('Elegir fotos en Google…' if state == 'permiso' else 'Conectar para elegir fotos sueltas…', self.picker), ('Traer toda la colección (Takeout)…', self.takeout), *([None, ('Desconectar', lambda: (fotos_google.forget(), self.say('Desconectado. Las fotos que trajiste siguen aquí.')))] if state == 'permiso' else [])]
        try:
            rows = google()
        except Exception:                                # sin cartera abierta, el otro camino sigue valiendo
            rows = [('Traer toda la colección (Takeout)…', self.takeout)]
        own = [f for f in motor.folders()[1:]]
        under(self.b_bring, [('Google Fotos', rows), ('Mirar también otra carpeta…', self.other_folder), *([('Dejar de mirar', [(str(f).replace(str(Path.home()), '~'), lambda f=f: (motor.drop_folder(f), self.look())) for f in own])] if own else []), ('Del móvil…', lambda: ask(self, 'Del móvil', 'Con KDE Connect, comparte las fotos con este PC desde la galería del móvil: llegan a Imágenes/Recibidas y aparecen aquí solas.', (), (('si', 'Vale', 'primary'),))), None, ('Mirar si hay nuevas', lambda: (self.say('Mirando…'), self.scan(lambda: self.say('Al día'))))])

    def other_folder(self):
        if to := QFileDialog.getExistingDirectory(self, 'Mirar también', str(casa.HOME)):
            motor.add_folder(to)
            self.say('Mirando esa carpeta…')
            self.scan(lambda: self.say('Al día'))

    def working(self, fn, text):
        """Algo largo de Google, contado abajo mientras se hace."""
        if self.busy:
            return self.say('Espera a que acabe lo que está haciendo.')
        self.busy = True
        self.shell.told.emit(text)

        def done(v):
            self.busy = False
            self.look()
            if isinstance(v, Exception):
                return self.say(str(v) if isinstance(v, ValueError) else 'Se ha cortado. Lo que ha llegado ya está aquí.', seconds=16)
            self.say(('Una foto nueva' if v[0] == 1 else f'{v[0]} fotos nuevas') + (f'; {v[1]} ya las tenías' if v[1] else ''), seconds=12)
            self.letters.start()
        behind(self, fn, done, 'coleccion', 1)
        return None

    def takeout(self, path=''):
        here = motor.takeouts()
        rows = (('no', 'Cancelar', ''), ('web', 'Pedírselas a Google', ''), ('archivo', 'Tengo el archivo…', 'primary' if not here else ''), *((('aqui', f'Traer las {len(here)} de Descargas' if len(here) > 1 else 'Traer la de Descargas', 'primary'),) if here else ()))
        said = 'archivo' if path else ask(self, 'Toda tu colección de Google Fotos', 'Google las prepara en uno o varios .zip y te avisa por correo cuando estén; con muchas, puede tardar horas.\n\n1. En la página que se abre, deja marcado solo «Google Fotos» y pide la exportación.\n2. Descarga los .zip cuando lleguen.\n3. Vuelve aquí: se copian a Imágenes/Google Fotos por años, con su fecha, su sitio, sus álbumes y tus favoritas. Las repetidas no se copian otra vez.', (), rows)
        if said == 'web':
            return casa.run(['google-chrome-stable', 'https://takeout.google.com/settings/takeout/custom/photos'])
        files = here if said == 'aqui' else [path] if path else QFileDialog.getOpenFileNames(self, 'Archivos de Takeout', str(casa.special('Descargas')), 'Takeout (*.zip)')[0] if said == 'archivo' else []
        if files:
            def work():
                new = again = 0
                for k, f in enumerate(files):
                    a, b = motor.bring_takeout(f, lambda d, n, k=k: self.shell.told.emit(f'Trayendo {d} de {n}' + (f' (archivo {k + 1} de {len(files)})' if len(files) > 1 else '')), lambda: not self.going)
                    new, again = new + a, again + b
                return new, again
            self.working(work, 'Abriendo lo de Google…')
        return None

    def picker(self):
        import fotos_google as google
        state = google.ready()
        if not state:
            said = ask(self, 'Elegir fotos en Google Fotos', 'Google solo deja entrar a programas con su propia llave, y la llave la creas tú, gratis, una vez:\n\n1. En Google Cloud, crea un proyecto y activa «Google Photos Picker API».\n2. En «Pantalla de consentimiento», tipo Externo, añade tu correo como usuario de prueba.\n3. En «Credenciales», crea un «ID de cliente OAuth» de tipo App de escritorio y descarga el archivo .json.\n4. Vuelve aquí con ese archivo. Queda en la cartera del sistema.\n\nSi lo que quieres es tenerlas todas, Takeout es más fácil y no necesita llave.',
                       (), (('no', 'Cancelar', ''), ('takeout', 'Mejor Takeout', ''), ('web', 'Abrir Google Cloud', ''), ('archivo', 'Ya tengo el archivo…', 'primary')))
            if said == 'takeout':
                return self.takeout()
            if said == 'web':
                return casa.run(['google-chrome-stable', 'https://console.cloud.google.com/apis/library/photospicker.googleapis.com'])
            path = QFileDialog.getOpenFileName(self, 'La llave de Google Cloud', str(casa.special('Descargas')), 'Llave (*.json)')[0] if said == 'archivo' else ''
            if not path:
                return None
            try:
                google.take_key(path)
            except ValueError as error:
                return self.say(str(error), seconds=14)
        chrome = lambda url: casa.run(['google-chrome-stable', url])
        tell, stop = (lambda d, n: self.shell.told.emit(f'Trayendo {d} de {n}')), lambda: not self.going

        def work():
            if google.ready() != 'permiso':
                google.permit(chrome, stop)
            self.shell.told.emit('Elige las fotos en la web de Google y pulsa «Listo». Llegarán solas.')
            return google.choose(chrome, tell, stop)
        return self.working(work, 'Abriendo Google en Chrome…')

    # ----- lo demás -----
    def open_path(self, path):
        path = str(path)
        k = next((k for k, r in enumerate(self.wall.rows) if r.get('ruta') == path), None) if not self.wall.cards else None
        if k is None:
            r = motor.one(path)
            if not r and os.path.isfile(path):
                with contextlib.suppress(Exception):
                    r = {**motor._look(path), 'leido': '', 'texto': '', 'gusta': 0}
            if not r:
                return self.say('Esa foto ya no está.')
            if not motor.one(path):
                self.big.put([r], 0)
                self.pile.setCurrentIndex(1)
                return None
            self.search.clear()
            self.go('fotos')
            k = next((k for k, x in enumerate(self.wall.rows) if x['ruta'] == path), 0)
        return self.open_row(k)

    def keyPressEvent(self, event):
        big = self.pile.currentIndex() == 1
        fn = {Qt.Key.Key_Escape: self.back, Qt.Key.Key_Delete: lambda: self.bin([self.big.row()] if big else self.wall.picked()) if big or self.wall.picked() and not self.wall.cards else None}.get(event.key())
        if big:
            fn = fn or {Qt.Key.Key_Right: lambda: self.big.step(1), Qt.Key.Key_Left: lambda: self.big.step(-1), Qt.Key.Key_Space: lambda: self.big.step(1), Qt.Key.Key_L: self.big.like, Qt.Key.Key_Plus: lambda: self.big.view.closer(1.3), Qt.Key.Key_Minus: lambda: self.big.view.closer(1 / 1.3)}.get(event.key())
        fn() if fn else super().keyPressEvent(event)

    def hands(self):
        """Pasar fotos con la mano desde el sofá."""
        def step(way):
            if self.pile.currentIndex():
                if self.tour.isActive():
                    self.tour.start()
                return self.big.step(way)
            if not self.wall.cards and self.wall.rows:
                self.open_row(max(0, self.wall.now))
            return None

        def pause():
            if not self.isFullScreen():
                return self.show_all()
            self.tour.stop() if self.tour.isActive() else self.tour.start()
            return 'Sigue' if self.tour.isActive() else 'Quieta'
        return {'siguiente': ('Foto siguiente', lambda: step(1)), 'anterior': ('Foto anterior', lambda: step(-1)), 'corazon': ('Me gusta', lambda: self.big.like() if self.pile.currentIndex() else None), 'palma': ('Empezar o parar el pase', pause), 'puno': ('Volver', self.back)}

    def on_view(self):
        if self.pile.currentIndex() and self.big.rows:
            r = self.big.row()
            return {'titulo': r['nombre'], 'archivo': r['ruta'], 'texto': f"{motor.when(r['at'])}\n{self.big.fact.text()}\nLetras que salen: {(r['leido'] or '')[:3000]}"}
        return {'titulo': 'Fotos', 'texto': self.fact.text() + '\n' + '\n'.join(f"- {r.get('titulo') or r['nombre']}: {motor.when(r['at'])}" for r in self.wall.rows[:60])}

    def do(self, what):
        if what['op'] == 'buscar':
            self.back()
            self.go('fotos')
            self.search.setText(str(what.get('texto', ''))[:200])
            self.look()
            return f'{len(self.wall.rows)} fotos.'
        return super().do(what)

    def dressed(self):
        super().dressed()
        self.wall.viewport().update()

    def leaving(self):
        self.going = False
        return True


class Programa(casa.Programa):
    app_id, key, name = APP, 'fotos', 'Fotos'
    told = pyqtSignal(str)

    def __init__(self, app):
        super().__init__(app)
        self.told.connect(lambda text: [w.say(text, seconds=1500) for w in self.windows])

    def open(self, what):
        w = self.windows[0] if self.windows else self.add(Ventana(self))
        w.activateWindow()
        for path in map(str, what):
            path = path.removeprefix('file://')
            if path.lower().endswith('.zip'):
                w.takeout(path)
            elif os.path.isdir(path):
                motor.add_folder(path)
                w.scan(lambda: w.go('fotos'))
            else:
                w.open_path(path)
                break
        return w

    def order(self, text):
        w = self.open([])
        with contextlib.suppress(ValueError, AttributeError):
            row = json.loads(text)
            if row.get('abre'):
                w.open_path(row['abre'])
            elif row.get('recuerdos'):
                w.go('recuerdos')
            elif row.get('busca') or row.get('pase'):
                w.back()
                w.go('fotos')
                w.search.setText(str(row.get('busca') or row['pase'])[:200])
                w.look()
                if row.get('pase'):
                    w.show_all()

    def restore(self, _rows):
        self.open([])


if __name__ == '__main__':
    sys.exit(casa.start(Programa))
