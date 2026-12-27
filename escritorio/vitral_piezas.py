"""Las piezas con las que se montan las estancias: placas talladas, losas, aros y el carril de colores.

Todo se pinta con vidrio teñido unido por juntas finas. Nada se anima solo.
"""
import random

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF
from PyQt6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QListView, QPushButton, QScrollArea, QSizePolicy, QStyle, QStyledItemDelegate, QVBoxLayout,
                             QWidget)

import vitral
import vitral_ciudad as ciudad

PALETTE = ('#7cc4f0', '#ee4f9b', '#f5b21d', '#2fd3a0', '#9b6be0', '#ff8f6b', '#5a8df0', '#7cc043')


def ink():
    return QColor('#f6f4ee' if vitral.dark() else '#10262d')


def soft():
    return QColor('#c9d6d8' if vitral.dark() else '#3d565c')


def readable(color):
    """Tinta que se lee encima de ese vidrio."""
    c = QColor(color)
    return QColor('#10262d' if c.red() * .3 + c.green() * .59 + c.blue() * .11 > 132 else '#ffffff')


def shards(p, box, color, seed=0, strength=1.0):
    """Unas esquirlas de ese color entrando por la derecha; en las piezas altas, un abanico en la esquina."""
    dice, night, tall = random.Random(seed), vitral.dark(), box.height() > 150
    if tall:
        reach, drop = min(box.width() * .5, 230), min(box.height() * .62, 190)
        edge = [QPointF(box.right() - reach * k / 4 + dice.uniform(-9, 9), box.top()) for k in range(5)]
        foot = [QPointF(box.right() - 14 * (4 - k) * (k > 0) - (0 if k in (0, 4) else dice.uniform(0, 26)), box.top() + drop * (1 - k / 4) + 2) for k in range(5)]
        foot[4] = edge[4]
    else:
        reach = min(box.width() * .55, box.height() * 2.2, 260)
        edge = [QPointF(box.right() - reach * k / 4 + dice.uniform(-8, 8), box.top()) for k in range(5)]
        foot = [QPointF(box.right() - reach * .72 * k / 4 + dice.uniform(-10, 6), box.bottom()) for k in range(5)]
    edge[0].setX(box.right())
    foot[0].setX(box.right())
    lead = QColor('#ffffff')
    lead.setAlpha(34 if night else 120)
    for k in range(4):
        corners = (edge[k], edge[k + 1], foot[k + 1], foot[k])
        middle = QPointF(sum(c.x() for c in corners) / 4, sum(c.y() for c in corners) / 4 + (0 if tall else dice.uniform(-.2, .2) * box.height()))
        for one, two in zip(corners, corners[1:] + corners[:1]):
            tint = QColor(color).lighter(dice.choice((92, 108, 128)))
            tint.setAlphaF(min(1.0, max(0.0, (.40 if night else .46) * strength * (1 - k / 4.2) * dice.uniform(.6, 1))))
            p.setPen(QPen(lead, .8))
            p.setBrush(tint)
            p.drawPolygon(QPolygonF([one, two, middle]))


def plate(p, box, color, seed=0, strength=1.0, hot=False, radius=15):
    """El fondo de una pieza: vidrio oscuro (o claro), sus esquirlas y el canto teñido."""
    night, shape = vitral.dark(), QPainterPath()
    shape.addRoundedRect(box, radius, radius)
    p.save()
    p.setClipPath(shape, Qt.ClipOperation.IntersectClip)
    p.fillPath(shape, QColor(6, 28, 40, 92 if not hot else 60) if night else QColor(255, 255, 255, 120 if not hot else 180))
    shards(p, box, color, seed, strength * (1.35 if hot else 1))
    p.restore()
    rim = QColor(color)
    rim.setAlpha(255 if hot else 96)
    p.setPen(QPen(rim, 1.4 if hot else 1))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(shape)


def tint_of(card):
    """El color de una tarjeta sale de su título, así que siempre es el mismo."""
    from PyQt6.QtCore import Qt as _Qt
    first = card.findChild(QLabel, options=_Qt.FindChildOption.FindChildrenRecursively)
    seed = sum(map(ord, first.text())) if first is not None and first.text() else 5
    return PALETTE[seed % len(PALETTE)], seed % 97


def glaze(card):
    """Pinta como lámina de vidrio cualquier tarjeta de las de antes (QFrame#card)."""
    if not hasattr(card, 'vidrio'):
        card.vidrio = tint_of(card)
    p = QPainter(card)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    plate(p, QRectF(card.rect()).adjusted(.7, .7, -.7, -.7), *card.vidrio, .7)
    p.end()


def glaze_box(box):
    """El fondo de un cuadro de diálogo: opaco, que debajo hay otra cosa, con sus esquirlas."""
    card = box.objectName() == 'opaco'
    if not card and not box.isWindow():
        return                                           # va dentro de una tarjeta de Ágora, que ya trae el suyo
    if not hasattr(box, 'vidrio'):
        box.vidrio = tint_of(box)
    p, area, shape = QPainter(box), QRectF(box.rect()).adjusted(.7, .7, -.7, -.7), QPainterPath()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    shape.addRoundedRect(area, 18, 18) if card else shape.addRect(QRectF(box.rect()))
    p.fillPath(shape, QColor('#143645' if vitral.dark() else '#f6faf7'))
    p.setClipPath(shape)
    shards(p, area, *box.vidrio, .7)
    if card:
        rim = QColor(box.vidrio[0])
        rim.setAlpha(150)
        p.setClipping(False)
        p.setPen(QPen(rim, 1.2))
        p.drawPath(shape)
    p.end()


def glaze_view(port):
    """Unas esquirlas al fondo de una tabla o de un texto grande. Los pequeños se quedan lisos, que se leen mejor."""
    if port.height() < 130 or port.width() < 200 or port.parent().property('liso'):
        return
    view = port.parent()
    if not hasattr(view, 'vidrio'):
        seed = sum(map(ord, view.accessibleName() or type(view.parent()).__name__))
        view.vidrio = PALETTE[seed % len(PALETTE)], seed % 97
    p = QPainter(port)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    shards(p, QRectF(port.rect()), *view.vidrio, .6)
    p.end()


class Filas(QStyledItemDelegate):
    """Cada fila de una lista, sobre su lasca de vidrio."""

    def sizeHint(self, option, index):
        s = super().sizeHint(option, index)
        return QSize(s.width(), s.height() + 6)

    def paint(self, p, option, index):
        if self.parent().viewMode() == QListView.ViewMode.ListMode:
            on = option.state & QStyle.StateFlag.State_Selected
            hot = bool(on or option.state & QStyle.StateFlag.State_MouseOver)
            row = index.row()
            p.save()
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            plate(p, QRectF(option.rect).adjusted(1, 2, -2, -2), PALETTE[row * 3 % len(PALETTE)], row * 7 + 3, .5, hot, 11)
            p.restore()
            option.state &= ~(QStyle.StateFlag.State_Selected | QStyle.StateFlag.State_MouseOver | QStyle.StateFlag.State_HasFocus)
        super().paint(p, option, index)


def label(text='', name='', wrap=True):
    item = QLabel(text)
    item.setTextFormat(Qt.TextFormat.PlainText)
    item.setWordWrap(wrap)
    if name:
        item.setObjectName(name)
    return item


def button(text, fn, primary=False, tip=''):
    b = QPushButton(text)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    if primary:
        b.setObjectName('primary')
    if tip:
        b.setToolTip(tip)
    b.clicked.connect(lambda _=False: fn())
    return b


def column(margins=(0, 0, 8, 0), space=9):
    """Una zona que se desplaza, con su caja vertical dentro."""
    area, body = QScrollArea(), QWidget()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.Shape.NoFrame)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    box = QVBoxLayout(body)
    box.setContentsMargins(*margins)
    box.setSpacing(space)
    area.setWidget(body)
    vitral.clear_bars(area)
    return area, box


class Placa(QFrame):
    """Una lámina tallada con cosas dentro. El color dice de quién es."""

    def __init__(self, title='', color='#7cc4f0', seed=0, strength=.8, pad=(16, 12, 16, 13)):
        super().__init__()
        self.color, self.seed, self.strength = color, seed, strength
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(*pad)
        self.box.setSpacing(7)
        if title:
            self.head = QHBoxLayout()
            self.name = label(title, 'laminaTitulo')
            self.head.addWidget(self.name, 1)
            self.box.addLayout(self.head)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        plate(p, QRectF(self.rect()).adjusted(.7, .7, -.7, -.7), self.color, self.seed, self.strength)


class Losa(QPushButton):
    """Una losa que se pulsa: qué es, qué hace y, si lo tiene, su icono."""

    def __init__(self, title, detail='', color='#7cc4f0', fn=None, icon='', compact=False, seed=None):
        super().__init__()
        self.title, self.detail, self.color, self.sign, self.compact = title, detail, color, icon, compact
        self.seed = sum(map(ord, title)) if seed is None else seed
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(54 if compact else 68)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAccessibleName(title)
        self.setAccessibleDescription(detail)
        if fn:
            self.clicked.connect(lambda _=False: fn())

    def tell(self, detail, color=None):
        if (detail, color or self.color) != (self.detail, self.color):
            self.detail, self.color = detail, color or self.color
            self.setAccessibleDescription(detail)
            self.update()

    def sizeHint(self):
        return QSize(220, self.minimumHeight())

    def minimumSizeHint(self):
        return QSize(120, self.minimumHeight())

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        hot = self.underMouse() or self.hasFocus() or self.isChecked()
        plate(p, QRectF(self.rect()).adjusted(1, 1, -1, -1), self.color, self.seed, 1.0, hot)
        x, side = 15, 26 if self.compact else 32
        if self.sign:
            p.drawPixmap(QPointF(x, (self.height() - side) / 2), ciudad.pixmap(self.sign, side, self.devicePixelRatioF()))
            x += side + 12
        wide, middle = self.width() - x - 14, self.height() / 2
        p.setPen(ink())
        p.setFont(ciudad.font(13 if self.compact else 14, 650))
        words = p.fontMetrics().elidedText(self.title, Qt.TextElideMode.ElideRight, wide)
        if not self.detail:
            p.drawText(QRectF(x, 0, wide, self.height()), Qt.AlignmentFlag.AlignVCenter, words)
            return
        p.drawText(QRectF(x, middle - 20, wide, 20), Qt.AlignmentFlag.AlignVCenter, words)
        p.setPen(soft())
        p.setFont(ciudad.font(11 if self.compact else 12, 450))
        p.drawText(QRectF(x, middle + 1, wide, 18), Qt.AlignmentFlag.AlignVCenter, p.fontMetrics().elidedText(self.detail, Qt.TextElideMode.ElideRight, wide))


class Aro(QWidget):
    """Un aro de vidrios que se van encendiendo: cuánto hay gastado."""
    PIECES = 20

    def __init__(self, title, color='#7cc4f0', compact=False):
        super().__init__()
        self.title, self.color, self.text, self.value, self.compact = title, color, '…', 0.0, compact
        self.setMinimumSize(76 if compact else 98, 84 if compact else 112)
        self.setAccessibleName(title)

    def set(self, text, value):
        if (text, round(value)) != (self.text, round(self.value)):
            self.text, self.value = text, float(value)
            self.setAccessibleDescription(text)
            self.setToolTip(f'{self.title}: {text}')
            self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        side = min(self.width(), self.height() - 20) - 4
        box = QRectF((self.width() - side) / 2, 2, side, side)
        lit, thick = round(self.value / 100 * self.PIECES), side * .15
        for k in range(self.PIECES):
            path = QPainterPath()
            start, span = 90 - k * 360 / self.PIECES - 1.6, -360 / self.PIECES + 3.2
            inner = box.adjusted(thick, thick, -thick, -thick)
            path.arcMoveTo(box, start)
            path.arcTo(box, start, span)
            path.arcTo(inner, start + span, -span)
            path.closeSubpath()
            tint = QColor(self.color).lighter((100, 116, 90)[k % 3]) if k < lit else QColor(255, 255, 255, 34) if vitral.dark() else QColor(16, 60, 70, 28)
            p.fillPath(path, tint)
        short = self.text.split(' · ')[0]
        p.setPen(ink())
        p.setFont(ciudad.font(side * (.2 if len(short) < 6 else .13), 650))
        p.drawText(box, Qt.AlignmentFlag.AlignCenter, short)
        p.setPen(soft())
        p.setFont(ciudad.font(11 if self.compact else 12, 500))
        p.drawText(QRectF(0, box.bottom() + 2, self.width(), 17), Qt.AlignmentFlag.AlignCenter, self.title)


class Pieza(QPushButton):
    """Un vidrio del carril: el elegido se enciende entero."""

    def __init__(self, title, color, slope, compact, narrow):
        super().__init__()
        self.title, self.color, self.slope, self.narrow = title, color, slope, narrow
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(27 if compact else 37)
        self.setAccessibleName(title)
        if narrow:
            self.setToolTip(title)
        self.compact = compact

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h, on, hot = self.width() - 1.5, self.height() - 1.0, self.isChecked(), self.underMouse() or self.hasFocus()
        up, down = (5, 0) if self.slope else (0, 5)                      # los cantos encajan con el de al lado
        shape = QPolygonF([QPointF(1, 1 + up * .6), QPointF(w, 1 + down * .6), QPointF(w, h - up * .6), QPointF(1, h - down * .6)])
        base, night = QColor(self.color), vitral.dark()
        fill = QColor(base)
        fill.setAlphaF(.92 if on else .42 if hot else .2)
        p.setPen(QPen(QColor(255, 255, 255, 190 if on else 90 if hot else 38) if night else QColor(255, 255, 255, 230), 1.5 if on else 1))
        p.setBrush(fill)
        p.drawPolygon(shape)
        cut = w * (.70 if self.slope else .80)                           # dos cortes: es vidrio, no un botón
        p.save()
        path = QPainterPath()
        path.addPolygon(shape)
        p.setClipPath(path)
        for x, light in ((cut, 128), (cut + w * .13, 78)):
            tint = base.lighter(light)
            tint.setAlphaF(.62 if on else .34 if hot else .2)
            p.setPen(QPen(QColor(255, 255, 255, 46), .8))
            p.setBrush(tint)
            p.drawPolygon(QPolygonF([QPointF(x, -2), QPointF(w + 9, -2), QPointF(w + 9, h + 2), QPointF(x - 16, h + 2)]))
        p.restore()
        if self.narrow:
            return
        p.setPen(readable(self.color) if on else ink())
        p.setFont(ciudad.font(12 if self.compact else 13, 700 if on else 550))
        p.drawText(QRectF(13, 0, w - 18, self.height()), Qt.AlignmentFlag.AlignVCenter, p.fontMetrics().elidedText(self.title, Qt.TextElideMode.ElideRight, int(w - 20)))


class Carril(QWidget):
    """La vidriera vertical de cada estancia: todo lo que hay dentro, a la vista y a un toque."""
    chosen = pyqtSignal(object)

    def __init__(self, parent, compact):
        super().__init__(parent)
        self.compact, self.room, self.pieces, self.narrow = compact, None, {}, False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.area, self.box = column((0, 0, 5, 0), 2 if compact else 3)
        lay.addWidget(self.area)

    def wide(self):
        return 40 if self.narrow else 158 if self.compact else 196

    def fill(self, room, groups, narrow):
        if (room, narrow) == (self.room, self.narrow) and self.pieces:
            return
        self.room, self.narrow, self.pieces = room, narrow, {}
        while self.box.count():
            old = self.box.takeAt(0).widget()
            if old:
                old.hide()
                old.deleteLater()
        k = 0
        for name, rows in groups:
            if name and not narrow:
                head = label(name, 'muted')
                head.setContentsMargins(4, 0 if not k else (3 if self.compact else 9), 0, 1)
                self.box.addWidget(head)
            for where, title in rows:
                piece = Pieza(title, PALETTE[(k * 3 + len(room)) % len(PALETTE)], k % 2, self.compact, narrow)
                piece.clicked.connect(lambda _=False, w=where: self.chosen.emit(w))
                self.box.addWidget(piece)
                self.pieces[where] = piece
                k += 1
        self.box.addStretch()

    def mark(self, where):
        for key, piece in self.pieces.items():
            piece.setChecked(key == where)


def tiles(rows, across, compact=False):
    """Losas en rejilla: [(título, detalle, color, función, icono)]."""
    grid = QGridLayout()
    grid.setSpacing(8 if compact else 11)
    made = {}
    for k, (title, detail, color, fn, icon) in enumerate(rows):
        made[title] = Losa(title, detail, color, fn, icon, compact)
        grid.addWidget(made[title], k // across, k % across)
    for c in range(across):
        grid.setColumnStretch(c, 1)
    return grid, made
