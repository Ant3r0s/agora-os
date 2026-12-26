"""Las piezas que comparten Agenda, Notas, Contactos, Música, Fotos y Hoy: la lista de vidrio, lo unido y «Llevar a…»."""
from PyQt6.QtCore import QAbstractListModel, QModelIndex, QPointF, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPolygonF
from PyQt6.QtWidgets import QDialog, QHBoxLayout, QLayout, QLineEdit, QListView, QPushButton, QSizePolicy, QStyle, QStyledItemDelegate, QVBoxLayout, QWidget

import buscador_motor
import casa
import lazos
import vitral
import vitral_ciudad as ciudad
from archivos_piezas import behind
from casa import button, label
from vitral_piezas import ink, plate, soft

SHADES = ('#ff8f6b', '#25c0c8', '#f5b21d', '#5a8df0', '#9b6be0', '#2fb8a0', '#ee6fae', '#7cc043')


def shade(text):
    return SHADES[sum(map(ord, (text or '?').lower())) % len(SHADES)]


class Filas(QAbstractListModel):
    def __init__(self):
        super().__init__()
        self.items = []

    def rowCount(self, _parent=QModelIndex()):
        return len(self.items)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        r = self.items[index.row()] if 0 <= index.row() < len(self.items) else None
        if r and role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.AccessibleTextRole):
            return f"{r['titulo']}. {r.get('detalle', '')}"
        return r if role == Qt.ItemDataRole.UserRole else None

    def put(self, items):
        self.beginResetModel()
        self.items = items
        self.endResetModel()


class Pincel(QStyledItemDelegate):
    """titulo, detalle, derecha, color, pieza (icono de Ágora), letra, imagen (QPixmap), fuerte."""

    def sizeHint(self, _o, _i):
        return QSize(120, 58)

    def paint(self, p, option, index):
        r = index.data(Qt.ItemDataRole.UserRole)
        if not r:
            return
        p.save()
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        box = QRectF(option.rect).adjusted(2, 2, -4, -2)
        chosen, hot = bool(option.state & QStyle.StateFlag.State_Selected), bool(option.state & QStyle.StateFlag.State_MouseOver)
        color = QColor(r.get('color') or shade(r['titulo']))
        if chosen or hot or r.get('fuerte'):
            plate(p, box, color, sum(map(ord, r['titulo'])) % 97, .8 if chosen else .3, chosen, 12)
        spot = QRectF(box.x() + 9, box.center().y() - 18, 36, 36)
        if r.get('imagen') is not None and not r['imagen'].isNull():
            shape = QPainterPath()
            shape.addRoundedRect(spot, 8, 8)
            p.setClipPath(shape)
            pix = r['imagen']
            side = min(pix.width(), pix.height())
            p.drawPixmap(spot, pix, QRectF((pix.width() - side) / 2, (pix.height() - side) / 2, side, side))
            p.setClipping(False)
        elif r.get('pieza'):
            p.drawPixmap(spot.toRect(), ciudad.pixmap(r['pieza'], 36, 2))
        else:
            c = spot.center()
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(color)
            p.drawPolygon(QPolygonF([QPointF(c.x(), spot.top()), QPointF(spot.right(), c.y()), QPointF(c.x(), spot.bottom()), QPointF(spot.left(), c.y())]))
            f = QFont(option.font)
            f.setPixelSize(14)
            f.setWeight(QFont.Weight.Bold)
            p.setFont(f)
            p.setPen(QColor('#10262d'))
            p.drawText(spot, Qt.AlignmentFlag.AlignCenter, r.get('letra') or next((x for x in r['titulo'] if x.isalnum()), '?').upper())
        x, w = spot.right() + 11, box.right() - spot.right() - 21
        f = QFont(option.font)
        f.setPixelSize(12)
        p.setFont(f)
        p.setPen(soft())
        side = p.fontMetrics().horizontalAdvance(r.get('derecha') or '') + 6 if r.get('derecha') else 0
        up = box.center().y() - 19
        if side:
            p.drawText(QRectF(x + w - side, up, side, 18), Qt.AlignmentFlag.AlignRight, r['derecha'])
        p.drawText(QRectF(x, up + 20, w, 18), Qt.AlignmentFlag.AlignLeft, p.fontMetrics().elidedText(' '.join(str(r.get('detalle') or '').split()), Qt.TextElideMode.ElideRight, int(w)))
        f.setPixelSize(13)
        f.setWeight(QFont.Weight.DemiBold)
        p.setFont(f)
        p.setPen(ink())
        p.drawText(QRectF(x, up, w - side - 4, 18), Qt.AlignmentFlag.AlignLeft, p.fontMetrics().elidedText(r['titulo'], Qt.TextElideMode.ElideRight, int(w - side - 6)))
        p.restore()


class Lista(QListView):
    """Filas de vidrio. picked al elegir, opened con Intro o doble clic, asked con el botón derecho."""
    picked, opened, asked = pyqtSignal(object), pyqtSignal(object), pyqtSignal(object, object)

    def __init__(self, name):
        super().__init__()
        self.rows = Filas()
        self.setModel(self.rows)
        self.setItemDelegate(Pincel(self))
        self.setMouseTracking(True)
        self.setAccessibleName(name)
        self.setVerticalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setMinimumWidth(120)
        self.selectionModel().currentChanged.connect(lambda at, _: at.isValid() and self.picked.emit(self.rows.items[at.row()]))
        self.activated.connect(lambda at: self.opened.emit(self.rows.items[at.row()]))
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._ask)

    def _ask(self, at):
        k = self.indexAt(at).row()
        if k >= 0:
            self.asked.emit(self.rows.items[k], self.viewport().mapToGlobal(at))

    def put(self, items, key='ref'):
        was, spot = self.now(), self.verticalScrollBar().value()
        self.selectionModel().blockSignals(True)
        self.rows.put(items)
        k = next((k for k, r in enumerate(items) if was and r.get(key) == was.get(key)), None)
        if k is not None:
            self.setCurrentIndex(self.rows.index(k))
        self.selectionModel().blockSignals(False)
        self.verticalScrollBar().setValue(spot)

    def now(self):
        k = self.currentIndex().row()
        return self.rows.items[k] if 0 <= k < len(self.rows.items) else None

    def choose(self, ref, key='ref', quiet=True):
        k = next((k for k, r in enumerate(self.rows.items) if r.get(key) == ref), None)
        if k is None:
            return False
        self.selectionModel().blockSignals(quiet)
        self.setCurrentIndex(self.rows.index(k))
        self.selectionModel().blockSignals(False)
        self.scrollTo(self.rows.index(k))
        self.viewport().update()
        return True


class Rio(QLayout):
    """Cosas en fila que bajan a la línea siguiente cuando no caben."""

    def __init__(self, parent=None, gap=6):
        super().__init__(parent)
        self.items_, self.gap = [], gap
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self.items_.append(item)

    def count(self):
        return len(self.items_)

    def itemAt(self, k):
        return self.items_[k] if 0 <= k < len(self.items_) else None

    def takeAt(self, k):
        return self.items_.pop(k) if 0 <= k < len(self.items_) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        return self.lay(QRectF(0, 0, w, 0), False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        return QSize(40, max([i.sizeHint().height() for i in self.items_ if not i.isEmpty()] or [0]))

    def setGeometry(self, box):
        super().setGeometry(box)
        self.lay(QRectF(box), True)

    def lay(self, box, move):
        x, y, line = box.x(), box.y(), 0
        for i in self.items_:
            if i.isEmpty():
                continue
            size = i.sizeHint()
            wide = min(size.width(), int(box.width()))
            if x + wide > box.right() + 1 and line:
                x, y, line = box.x(), y + line + self.gap, 0
            if move:
                i.setGeometry(QRectF(x, y, wide, size.height()).toRect())
            x, line = x + wide + self.gap, max(line, size.height())
        return int(y + line - box.y())


def empty(layout):
    while layout.count():
        w = layout.takeAt(0).widget()
        if w:
            w.hide()
            w.deleteLater()


class Unidas(QWidget):
    """Lo que está unido a lo que miras. Clic: se abre. Botón derecho: se suelta."""

    def __init__(self, window):
        super().__init__()
        self.window_, self.thing = window, None
        policy = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)
        self.box = Rio(self)

    def show_of(self, thing):
        self.thing = thing
        empty(self.box)
        if not thing:
            return
        for r in lazos.de(*thing[:2]):
            name, piece, _ = lazos.KINDS[r['clase']]
            b = button(self.fontMetrics().elidedText(r['titulo'] or name, Qt.TextElideMode.ElideRight, 190), lambda r=r: lazos.abre(r['clase'], r['ref']), f"{name}: {r['titulo']} · botón derecho para soltarlo")
            b.setIcon(ciudad.icon(piece))
            b.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            b.customContextMenuRequested.connect(lambda _p, r=r, b=b: casa.under(b, [('Abrir', lambda: lazos.abre(r['clase'], r['ref'])), ('Soltar', lambda: self.cut(r))]))
            self.box.addWidget(b)
        self.b_more = button('+ Unir', lambda: casa.under(self.b_more, carry_rows(self.window_, self.thing, done=self.again)), 'Unir con una cita, una nota, una persona, un correo, una foto…')
        self.box.addWidget(self.b_more)
        self.updateGeometry()

    def again(self):
        self.show_of(self.thing)

    def cut(self, r):
        lazos.corta(self.thing, (r['clase'], r['ref']))
        self.again()
        self.window_.say('Soltado', 'Deshacer', lambda: (lazos.une(self.thing, (r['clase'], r['ref'], r['titulo'])), self.again()))


class Elige(QDialog):
    """Buscar en todo y quedarse con una cosa."""

    def __init__(self, parent, title='¿Con qué lo uno?', kinds=None, first=''):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setStyleSheet(vitral.sheet() + 'QDialog{background:%s;}' % ('#143645' if vitral.dark() else '#f6faf7'))
        self.kinds, self.got, self.turn, self.found = kinds or [k for k in buscador_motor.SOURCES if k != 'charla'], None, 0, {}
        box = QVBoxLayout(self)
        box.setContentsMargins(18, 14, 18, 14)
        box.addWidget(label(title, 'laminaTitulo'))
        self.line = QLineEdit(first)
        self.line.setPlaceholderText('Escribe parte del nombre')
        self.line.setAccessibleName('Buscar')
        self.list = Lista('Resultados')
        box.addWidget(self.line)
        box.addWidget(self.list, 1)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(button('Cancelar', self.reject))
        row.addWidget(button('Elegir', lambda: self.list.now() and self.take(self.list.now()), '', 'primary'))
        box.addLayout(row)
        self.list.opened.connect(self.take)
        self.wait = QTimer(self, singleShot=True, interval=220)
        self.wait.timeout.connect(self.look)
        self.line.textChanged.connect(lambda _: self.wait.start())
        self.resize(520, 440)
        if first:
            self.look()

    def take(self, row):
        self.got = row['clase'], row['ref'], row['titulo']
        self.accept()

    def look(self):
        self.turn += 1
        turn, self.found = self.turn, {}
        self.list.put([])
        for kind in self.kinds:
            behind(self, lambda k=kind, t=self.line.text(): buscador_motor.search(k, t, 6), lambda rows, k=kind: turn == self.turn and self.came(k, rows), 'buscar', 4)

    def came(self, kind, rows):
        self.found[kind] = dress(rows) if isinstance(rows, list) else []
        self.list.put([r for k in self.kinds for r in self.found.get(k, [])])


def dress(rows):
    """Resultados de buscar, listos para la lista."""
    return [{**r, 'pieza': lazos.KINDS[r['clase']][1], 'derecha': buscador_motor._day(r['at']) if r.get('at') else '', 'color': ciudad.TINT.get(lazos.KINDS[r['clase']][1], '#25c0c8')} for r in rows]


def pick_one(parent, title='¿Con qué lo uno?', kinds=None, first=''):
    box = Elige(parent, title, kinds, first)
    box.exec()
    return box.got


def carry_rows(window, thing, text='', done=lambda: None):
    """«Llevar a…»: hacer algo nuevo con esto en otro programa, ya unido, o unirlo con lo que ya tienes."""
    if not thing:
        return []
    title, words = thing[2] if len(thing) > 2 else '', text or (thing[2] if len(thing) > 2 else '')

    def join():
        got = pick_one(window)
        if got and lazos.une(thing, got):
            window.say(f'Unido a {got[2]}')
            done()
    rows = [('Unir con algo que ya tienes…', join), None]
    rows += [] if thing[0] == 'nota' else [('Una nota con esto', lambda: lazos.nueva('nota', {'titulo': title, 'texto': text}, thing))]
    rows += [] if thing[0] == 'cita' else [('Una cita con esto', lambda: lazos.nueva('cita', {'frase': words[:300] if thing[0] != 'nota' else title, 'notas': ''}, thing))]
    rows += [('Contárselo a la IA', lambda: casa.hub_call('Contar', words, ''))] if words else []
    return rows


class Losa(QPushButton):
    """Un botón grande de vidrio con título y una línea."""

    def __init__(self, title, text, color, fn, piece=''):
        super().__init__()
        self.title, self.text_, self.color, self.piece = title, text, color, piece
        self.setAccessibleName(f'{title}. {text}')
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumSize(110, 64)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.clicked.connect(lambda _=False: fn())

    def sizeHint(self):
        return QSize(210, 64)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        box = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        plate(p, box, QColor(self.color), sum(map(ord, self.title)) % 97, .8, self.underMouse() or self.hasFocus(), 13)
        x = 12
        if self.piece:
            p.drawPixmap(12, int(box.center().y() - 15), ciudad.pixmap(self.piece, 30, 2))
            x = 52
        f = QFont(self.font())
        f.setPixelSize(13)
        f.setWeight(QFont.Weight.Bold)
        p.setFont(f)
        p.setPen(ink())
        w = int(box.width() - x - 10)
        p.drawText(QRectF(x, box.y() + 11, w, 20), Qt.AlignmentFlag.AlignLeft, p.fontMetrics().elidedText(self.title, Qt.TextElideMode.ElideRight, w))
        f.setPixelSize(12)
        f.setWeight(QFont.Weight.Normal)
        p.setFont(f)
        p.setPen(soft())
        p.drawText(QRectF(x, box.y() + 32, w, 20), Qt.AlignmentFlag.AlignLeft, p.fontMetrics().elidedText(self.text_, Qt.TextElideMode.ElideRight, w))


def rim(p, box, color, radius=10, wide=1.5):
    p.setPen(QPen(QColor(color), wide))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(box, radius, radius)
