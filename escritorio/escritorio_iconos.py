"""Tus carpetas y archivos sobre el fondo. Es la carpeta Escritorio de siempre: lo que hagas aquí sale en Archivos, y al revés.

Estante: qué hay y en qué sitio va cada cosa; uno para las dos pantallas.
Rejilla: lo que enseña una pantalla. Icono: cada cosa.
"""
import contextlib
import json
import os
import time
from pathlib import Path

from PyQt6 import sip
from PyQt6.QtCore import QFileSystemWatcher, QObject, QPoint, QPointF, QRect, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QDrag, QImage, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import QApplication, QLineEdit, QMenu, QPushButton, QWidget

import archivos_motor as motor
import archivos_piezas as piezas
import carpetas_color
import vitral
import vitral_ciudad as ciudad
from vitral_piezas import ink

HERE = Path(__file__).resolve().parent
FILE = Path.home() / '.config/nimbo/escritorio.json'
SIDES = {'pequeno': 46, 'normal': 70, 'grande': 108}
CORAL = QColor('#ff8f6b')
APP = 'org.nimbo.Archivos'
MOST = 600                                               # sitios que se recuerdan, también los de lo que ya no está


# ---------- las cuentas, sin pantalla ----------
def nearest(want, taken, cols, rows):
    """El hueco libre más cercano a esa celda; None si no queda ninguno."""
    c, r = min(max(0, want[0]), cols - 1), min(max(0, want[1]), rows - 1)
    free = [(abs(x - c) + abs(y - r), x, y) for x in range(cols) for y in range(rows) if (x, y) not in taken]
    return min(free)[1:] if free else None


def spread(names, spots, cols, rows, own=lambda spot: True):
    """Quién va en cada celda. Primero los que tienen aquí su sitio; los demás, donde quepan. Devuelve ({nombre: celda}, los que no caben)."""
    out, taken, later = {}, set(), []
    for name in names:
        s = spots.get(name)
        at = (s['c'], s['r']) if s else None
        if s and own(s) and at not in taken and 0 <= at[0] < cols and 0 <= at[1] < rows:
            out[name] = at
            taken.add(at)
        else:
            later.append((name, at))
    left = []
    for name, want in later:
        at = nearest(want, taken, cols, rows) if want else next(((c, r) for c in range(cols) for r in range(rows) if (c, r) not in taken), None)
        if at is None:
            left.append(name)
        else:
            out[name] = at
            taken.add(at)
    return out, left


def clean(value):
    """Lo guardado, sin nada raro dentro."""
    value = value if isinstance(value, dict) else {}
    rows = value.get('sitios') if isinstance(value.get('sitios'), dict) else {}
    good = {n: {'p': 'hdmi' if s.get('p') == 'hdmi' else 'pc', 'c': s['c'], 'r': s['r'], 'i': s.get('i', 0)} for n, s in rows.items() if isinstance(s, dict) and all(isinstance(s.get(k), int) and 0 <= s[k] < 200 for k in 'cr')}
    return {'tamano': value.get('tamano') if value.get('tamano') in SIDES else 'normal', 'ver': value.get('ver') is not False, 'sitios': good}


def _desktop():
    import nimbo_marea
    return next((p for p in (nimbo_marea._xdg('DESKTOP', 'Escritorio'), Path.home() / 'Escritorio') if p.is_dir()), '')


# ---------- lo que hay ----------
class Estante(QObject):
    changed = pyqtSignal()

    def __init__(self, folder=None):
        super().__init__()
        self.folder = str(folder or _desktop())
        try:
            self.data = clean(json.loads(FILE.read_text()))
        except (OSError, ValueError):
            self.data = clean(None)
        self.rows, self.inodes, self.cut, self.loaded, self.name_it, self.turn = [], {}, set(), False, '', 0
        self.minis = piezas.Minis()
        self.stir = QTimer(self, singleShot=True, interval=180)
        self.stir.timeout.connect(self.read)
        self.watch = QFileSystemWatcher(self)
        self.watch.directoryChanged.connect(lambda _: self.stir.start())
        self.read()

    @property
    def spots(self):
        return self.data['sitios']

    def read(self):
        if not self.folder:
            return
        if self.folder not in self.watch.directories():
            self.watch.addPath(self.folder)
        self.turn += 1
        turn, folder = self.turn, self.folder

        def look():
            rows = piezas.ordered(piezas.read_folder(folder))
            return rows, {r.name: os.lstat(r.path).st_ino for r in rows if os.path.lexists(r.path)}

        def got(value):
            if turn != self.turn:
                return
            self.rows, self.inodes = value if isinstance(value, tuple) else ([], {})
            self.loaded = isinstance(value, tuple)
            self.follow()
            self.changed.emit()
        piezas.behind(self, look, got, 'escritorio', 1)

    def follow(self):
        """Lo que ha cambiado de nombre en otro sitio conserva su hueco."""
        gone = {s['i']: n for n, s in self.spots.items() if n not in self.inodes and s.get('i')}
        moved = False
        for name, ino in self.inodes.items():
            if name not in self.spots and ino in gone:
                self.spots[name] = self.spots.pop(gone[ino])
                moved = True
            elif name in self.spots and self.spots[name].get('i') != ino:
                self.spots[name]['i'], moved = ino, True
        if moved:
            self.save()

    def put(self, name, screen, cell):
        self.spots.pop(name, None)
        self.spots[name] = {'p': screen, 'c': int(cell[0]), 'r': int(cell[1]), 'i': self.inodes.get(name, 0)}

    def save(self):
        for name in [n for n in self.spots if n not in self.inodes][:max(0, len(self.spots) - MOST)]:
            del self.spots[name]
        with contextlib.suppress(OSError):
            FILE.parent.mkdir(parents=True, exist_ok=True)
            half = FILE.with_suffix('.parte')
            half.write_text(json.dumps(self.data, ensure_ascii=False))
            half.replace(FILE)

    def set(self, key, value):
        self.data[key] = value
        self.save()
        self.changed.emit()


_shelf = None


def shelf():
    global _shelf
    if _shelf is None:
        _shelf = Estante()
    return _shelf


# ---------- cada cosa ----------
class Icono(QWidget):
    def __init__(self, grid, row):
        super().__init__(grid.mesa)
        self.grid, self.row, self.on, self.hot, self.start, self.late = grid, row, False, False, None, False
        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.dress(row)

    def dress(self, row):
        self.row = row
        kind = piezas.kind_of(row)[2]
        self.setAccessibleName(f'{row.name}, {kind}')
        self.setToolTip(row.name + ('' if row.folder else f'\n{motor.size(row.size)}, {piezas.moment(row.mtime, True)}'))
        self.update()

    def paintEvent(self, _event):
        p, side, night = QPainter(self), self.grid.side, vitral.dark()
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        box = QRectF(self.rect()).adjusted(3, 3, -3, -3)
        if self.on or self.hot or self.underMouse():
            shape = QPainterPath()
            shape.addRoundedRect(box, 13, 13)
            fill = QColor(CORAL) if self.on else QColor('#ffffff')
            fill.setAlpha((110 if night else 130) if self.on else 46 if night else 110)
            p.fillPath(shape, fill)
            if self.on or self.hot:
                p.setPen(QPen(CORAL, 2.2 if self.hot else 1.2))
                p.drawPath(shape)
        p.setOpacity(.45 if self.row.path in self.grid.shelf.cut else 1)
        self.grid.pen.image(p, QRectF(box.center().x() - side / 2, box.y() + 5, side, side), self.row)
        p.setFont(ciudad.font(self.grid.font, 600))
        m = p.fontMetrics()
        lines, high = piezas.Pincel.wrap(self.row.name, m, box.width() - 14), m.height()
        y = box.y() + side + 9
        for text in lines:                               # cada renglón sobre su esquirla: se lee encima de cualquier vidriera
            wide = m.horizontalAdvance(text) + 12
            at = QRectF(box.center().x() - wide / 2, y, wide, high + 1)
            shape = QPainterPath()
            shape.addRoundedRect(at, 6, 6)
            p.fillPath(shape, QColor(6, 28, 40, 190) if night else QColor(255, 255, 255, 215))
            p.setPen(ink())
            p.drawText(at, Qt.AlignmentFlag.AlignCenter, text)
            y += high

    # Los menús, el arrastre y abrir van después del clic: pueden cambiar o quitar este mismo icono.
    def mousePressEvent(self, event):
        event.accept()
        more = event.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
        self.start, self.late = event.position().toPoint(), False
        self.grid.mesa.setFocus(Qt.FocusReason.MouseFocusReason)
        if more:
            self.grid.pick([self.row.path], True, not self.on)
        elif self.on:
            self.late = event.button() == Qt.MouseButton.LeftButton          # quizá va a arrastrar todo lo elegido
        else:
            self.grid.pick([self.row.path])

    def mouseMoveEvent(self, event):
        event.accept()
        if self.start is not None and event.buttons() & Qt.MouseButton.LeftButton and (event.position().toPoint() - self.start).manhattanLength() >= QApplication.startDragDistance():
            self.start = None
            grid, path = self.grid, self.row.path
            grid.pick([path], True)
            QTimer.singleShot(0, lambda: sip.isdeleted(grid) or grid.drag(path))

    def mouseReleaseEvent(self, event):
        event.accept()
        if self.start is not None and self.late:
            self.grid.pick([self.row.path])
        self.start = None

    def mouseDoubleClickEvent(self, event):
        event.accept()
        self.start = None
        if event.button() == Qt.MouseButton.LeftButton:
            grid, row = self.grid, self.row
            QTimer.singleShot(0, lambda: sip.isdeleted(grid) or grid.open([row]))

    def wheelEvent(self, event):
        event.accept()
        self.grid.wheel(event)

    def contextMenuEvent(self, event):
        event.accept()
        grid, at = self.grid, event.globalPos()
        QTimer.singleShot(0, lambda: sip.isdeleted(grid) or grid.menu(at))


# ---------- lo que enseña una pantalla ----------
class Rejilla(QObject):
    carried = None                                       # lo que se arrastra desde un escritorio: (agarrado, {nombre: celda})

    def __init__(self, mesa):
        super().__init__(mesa)
        self.mesa, self.screen, self.shelf = mesa, mesa.screen, shelf()
        self.icons, self.cells, self.shown, self.band, self.edit, self.click = {}, {}, False, None, None, None
        self.pen = piezas.Pincel(mesa, self.shelf.minis)
        self.more = QPushButton(mesa)
        self.more.setObjectName('mini')
        self.more.setCursor(Qt.CursorShape.PointingHandCursor)
        self.more.clicked.connect(lambda _=False: self.browse())
        self.more.hide()
        mesa.setAcceptDrops(True)
        self.shelf.changed.connect(self.lay)
        self.shelf.minis.fresh.connect(self.redraw)

    # ----- medidas -----
    @property
    def side(self):
        return SIDES[self.shelf.data['tamano']]

    @property
    def font(self):
        return {'pequeno': 11.5, 'normal': 12.5, 'grande': 14}[self.shelf.data['tamano']]

    def key(self):
        return 'hdmi' if self.screen.walls()[0] == 'hdmi' else 'pc'

    def cell(self):
        return max(96, self.side + 38), self.side + 54

    def room(self):
        return self.mesa.view.room().adjusted(4, 6, -4, -6)

    def grid(self):
        (w, h), room = self.cell(), self.room()
        return max(1, room.width() // w), max(1, room.height() // h)

    def spot(self, cell):
        (w, h), room = self.cell(), self.room()
        return QRect(room.x() + cell[0] * w, room.y() + cell[1] * h, w, h)

    def cell_at(self, pos):
        (w, h), room = self.cell(), self.room()
        return (pos.x() - room.x()) // w, (pos.y() - room.y()) // h

    # ----- colocar -----
    def mine(self):
        """Lo que toca aquí. Con una sola pantalla, todo."""
        key, alone = self.key(), not self.screen.hub.dual
        return [r for r in self.shelf.rows if alone or self.shelf.spots.get(r.name, {}).get('p', 'pc') == key]

    def lay(self):
        rows, key, (cols, high) = self.mine(), self.key(), self.grid()
        self.cells, left = spread([r.name for r in rows], self.shelf.spots, cols, high, lambda s: s['p'] == key)
        new = [n for n in self.cells if n not in self.shelf.spots]
        for n in new:                                    # lo recién llegado ya se queda en ese hueco
            self.shelf.put(n, key, self.cells[n])
        if new:
            self.shelf.save()
        want = {r.path: r for r in rows if r.name in self.cells}
        for path in [p for p in self.icons if p not in want]:
            icon = self.icons.pop(path)
            icon.hide()
            icon.deleteLater()
        for path, row in want.items():
            icon = self.icons.get(path)
            if icon is None:
                icon = self.icons[path] = Icono(self, row)
                icon.setVisible(self.shown)
            else:
                icon.dress(row)
            icon.setGeometry(self.spot(self.cells[row.name]))
        self.more.setText(f'y {len(left)} más en Archivos')
        self.more.adjustSize()
        room = self.room()
        self.more.move(room.right() - self.more.width(), room.bottom() - self.more.height())
        self.more.setProperty('n', len(left))
        self.sync(True)
        if self.edit is not None and self.edit.property('ruta') not in self.icons:
            self.stop_edit()
        elif self.shelf.name_it in self.icons and self.shown:
            path, self.shelf.name_it = self.shelf.name_it, ''
            self.pick([path])
            self.mesa.setFocus()
            self.rename(path)

    def sync(self, force=False):
        """A la vista solo con el escritorio libre: ni ventanas ni ciudad."""
        on = self.mesa.free() and not self.screen.glass.town and self.shelf.data['ver']
        if on == self.shown and not force:
            return
        if on and not self.shown and self.shelf.loaded:
            self.shelf.stir.start()                      # por si algo cambió por dentro mientras no se veía
        self.shown = on
        for icon in self.icons.values():
            icon.setVisible(on)
        self.more.setVisible(on and bool(self.more.property('n')))
        if not on:
            self.stop_edit()
            self.band = None

    def wheel(self, event):
        """Ctrl y la rueda: más grandes o más pequeños, como en Archivos."""
        if not self.shown or not event.modifiers() & Qt.KeyboardModifier.ControlModifier or not event.angleDelta().y():
            return False
        names = list(SIDES)
        k = names.index(self.shelf.data['tamano']) + (1 if event.angleDelta().y() > 0 else -1)
        if 0 <= k < len(names) and time.monotonic() - getattr(self, 'turned', 0) > .25:
            self.turned = time.monotonic()
            self.shelf.set('tamano', names[k])
        return True

    def redraw(self, path):
        if path in self.icons:
            self.icons[path].update()

    # ----- elegir -----
    def picked(self):
        return [i.row for i in sorted(self.icons.values(), key=lambda i: self.cells.get(i.row.name, (0, 0))) if i.on]

    def pick(self, paths, add=False, on=True):
        for path, icon in self.icons.items():
            want = on if path in paths else icon.on and add
            if want != icon.on:
                icon.on = want
                icon.update()

    def icon_at(self, pos):
        return next((i for i in self.icons.values() if self.shown and i.geometry().contains(pos)), None)

    def press(self, event):
        """Un clic en el fondo: soltar lo elegido y, si arrastra, rodear varias cosas."""
        if not self.shown:
            return
        self.click = event.position().toPoint()
        self.mesa.setFocus(Qt.FocusReason.MouseFocusReason)
        if event.button() == Qt.MouseButton.LeftButton:
            if not event.modifiers() & Qt.KeyboardModifier.ControlModifier:
                self.pick([])
            self.band = QRect(self.click, self.click)

    def pull(self, pos):
        if self.band is None:
            return False
        old = self.band.normalized()
        self.band.setBottomRight(pos)
        new = self.band.normalized()
        self.mesa.update(old.united(new).adjusted(-3, -3, 3, 3))
        if new.width() + new.height() > 8:
            self.pick([p for p, i in self.icons.items() if i.geometry().adjusted(12, 8, -12, -8).intersects(new)])
        return True

    def release(self):
        if self.band is not None:
            box, self.band = self.band.normalized(), None
            self.mesa.update(box.adjusted(-3, -3, 3, 3))

    def paint(self, p):
        if self.band is not None and self.band.normalized().width() + self.band.normalized().height() > 8:
            fill = QColor(CORAL)
            fill.setAlpha(50)
            p.setBrush(fill)
            p.setPen(QPen(CORAL, 1.2))
            p.drawRoundedRect(QRectF(self.band.normalized()), 7, 7)

    def keys(self, event):
        """True si la tecla era para los iconos."""
        if not self.shown:
            return False
        key, mods, rows = event.key(), event.modifiers() & ~Qt.KeyboardModifier.KeypadModifier, self.picked()
        K, ctrl = Qt.Key, mods == Qt.KeyboardModifier.ControlModifier
        steps = {K.Key_Left: (-1, 0), K.Key_Right: (1, 0), K.Key_Up: (0, -1), K.Key_Down: (0, 1)}
        if ctrl and key in (K.Key_A, K.Key_V, K.Key_Z):
            self.pick(list(self.icons)) if key == K.Key_A else self.paste() if key == K.Key_V else self.undo()
        elif ctrl and key in (K.Key_C, K.Key_X) and rows:
            self.copy(key == K.Key_X)
        elif mods:
            return False
        elif key in steps and self.icons:
            self.walk(steps[key], rows)
        elif not rows:
            return False
        elif key in (K.Key_Return, K.Key_Enter):
            self.open(rows)
        elif key == K.Key_F2 and len(rows) == 1:
            self.rename(rows[0].path)
        elif key == K.Key_Delete:
            self.discard(rows)
        elif key == K.Key_Escape:
            self.pick([])
        else:
            return False
        return True

    def walk(self, step, rows):
        by = {self.cells[i.row.name]: p for p, i in self.icons.items()}
        if not rows:
            return self.pick([by[min(by)]])
        c, r = self.cells[rows[-1].name]
        dx, dy = step
        ahead = [((x - c) * dx + (y - r) * dy + 3 * (abs(x - c) * abs(dy) + abs(y - r) * abs(dx)), (x, y)) for x, y in by if (x - c) * dx + (y - r) * dy > 0]
        return self.pick([by[min(ahead)[1]]]) if ahead else None

    # ----- hacer -----
    def say(self, title, text):
        self.screen.toast(title, text)

    def work(self, fn, done=lambda value: None, title='No ha sido posible'):
        """Fuera del hilo de la pantalla; los fallos se cuentan."""
        def end(value):
            if isinstance(value, Exception):
                self.say(title, motor.plain(value)[:1].upper() + motor.plain(value)[1:])
            else:
                if isinstance(value, dict) and value.get('fallos'):
                    self.say(title, '; '.join(value['fallos'][:3]))
                done(value)
            self.shelf.stir.start()
        piezas.behind(self.shelf, fn, end, 'escritorio-obras', 2)

    def browse(self, folder='', pick=None):
        args = [folder or self.shelf.folder]
        if pick:                                         # que la enseñe señalada
            from PyQt6.QtCore import QUrl
            uri = QUrl.fromLocalFile(pick).toString(QUrl.ComponentFormattingOption.FullyEncoded)
            return self.screen.command_app(['gdbus', 'call', '--session', '--dest', 'org.freedesktop.FileManager1', '--object-path', '/org/freedesktop/FileManager1', '--method', 'org.freedesktop.FileManager1.ShowItems', json.dumps([uri]), ''], APP)
        return self.screen.command_app(['/usr/bin/python', str(HERE / 'archivos.py'), *args], APP)

    def open(self, rows):
        for r in rows[:8]:
            if not os.path.exists(r.path):
                self.say('No se puede abrir', f'«{r.name}» ya no está o apunta a algo que falta.')
            elif r.folder:
                self.browse(r.path)
            else:
                self.screen.command_app(['gio', 'open', r.path], r.name)
        if len(rows) > 8:
            self.say('Escritorio', 'He abierto las ocho primeras.')

    def recolor(self, paths, color):
        failed = carpetas_color.paint(paths, color)
        if failed:
            self.say('No ha sido posible', '; '.join(failed[:3]))
        self.shelf.read()

    def discard(self, rows):
        paths = [r.path for r in rows]
        self.work(lambda: motor.discard(paths), lambda r: r['hechos'] and self.say('A la papelera', f'{motor.tell(paths)}. Con Ctrl+Z vuelve a su sitio.'))

    def undo(self):
        self.work(motor.undo, lambda r: self.say('Deshecho', r[0] if not r[1] else '; '.join(r[1][:3])), 'Deshacer')

    def copy(self, cut=False):
        paths = [r.path for r in self.picked()]
        QApplication.clipboard().setMimeData(piezas.parcel(paths, cut))
        self.shelf.cut = set(paths) if cut else set()
        self.shelf.changed.emit()

    def paste(self, folder=''):
        data = QApplication.clipboard().mimeData()
        paths, cut = piezas.opened(data)
        cell = self.cell_at(self.click) if self.click else None
        if paths:
            self.carry(paths, folder or self.shelf.folder, cut, cell)
            if cut:
                QApplication.clipboard().clear()
                self.shelf.cut = set()
        elif data.hasImage():
            image = QImage(data.imageData())

            def keep():
                target = str(motor.free_name(Path(folder or self.shelf.folder) / time.strftime('Imagen %Y-%m-%d %H.%M.png')))
                if not image.save(target):
                    raise ValueError('No se ha podido guardar la imagen.')
                motor.write_down('Pegar una imagen', [['crear', '', target]])
                return target
            self.work(keep, lambda path: folder or self.settle([path], cell))
        elif data.hasText() and data.text().strip():
            text = data.text()

            def write():
                target = motor.free_name(Path(folder or self.shelf.folder) / 'Texto pegado.txt')
                target.write_text(text)
                motor.write_down('Pegar un texto', [['crear', '', str(target)]])
                return str(target)
            self.work(write, lambda path: folder or self.settle([path], cell))

    def make(self, fn, *args):
        cell = self.cell_at(self.click) if self.click else None

        def made(path):
            self.shelf.name_it = path
            self.settle([path], cell)
        self.work(lambda: fn(self.shelf.folder, *args), made)

    def carry(self, paths, folder, moving, cell=None):
        """Copiar o mover. Si hay otro con el mismo nombre, se guardan los dos."""
        here = os.path.realpath(folder) == os.path.realpath(self.shelf.folder)
        if moving and here:                              # ya están en el escritorio: solo cambian de sitio
            home = [p for p in paths if os.path.realpath(os.path.dirname(p)) == os.path.realpath(folder)]
            self.settle(home, cell)
            paths = [p for p in paths if p not in home]
        paths = [p for p in paths if motor.exists(p)]
        if paths:
            self.work(lambda: motor.carry(paths, folder, moving), lambda r: self.settle(r['puestos'], cell) if here else None)

    def settle(self, paths, cell):
        """Dejar esas cosas aquí, desde esa celda."""
        if sip.isdeleted(self) or not paths:
            return
        names = [os.path.basename(p) for p in paths]
        for n in names:
            self.cells.pop(n, None)
        self.arrange({n: cell or (0, 0) for n in names})

    def arrange(self, wanted):
        """Cada una en su celda, o en la libre más cercana, sin echar a nadie."""
        cols, high = self.grid()
        taken = {at for n, at in self.cells.items() if n not in wanted}
        for name, want in wanted.items():
            at = nearest(want, taken, cols, high)
            if at is None:
                at = (0, 0)
            taken.add(at)
            self.shelf.put(name, self.key(), at)
        self.shelf.save()
        self.shelf.changed.emit()
        self.shelf.stir.start()

    def tidy(self, key):
        """Otra vez en columnas."""
        cols, high = self.grid()
        for k, r in enumerate(piezas.ordered(self.mine(), key)):
            if k < cols * high:
                self.shelf.put(r.name, self.shelf.spots.get(r.name, {}).get('p', self.key()), divmod(k, high))
        self.shelf.save()
        self.shelf.changed.emit()

    def send(self, rows):
        """A la otra pantalla, a los mismos huecos si están libres."""
        other = next((w.pages['workspace'].port.icons for w in self.screen.hub.windows if w is not self.screen), None)
        if other:
            other.arrange({r.name: self.cells.get(r.name, (0, 0)) for r in rows})

    # ----- el nombre -----
    def rename(self, path):
        self.stop_edit()
        icon = self.icons.get(path)
        if icon is None:
            return
        e = self.edit = QLineEdit(icon.row.name, self.mesa)
        e.setProperty('ruta', path)
        e.setAccessibleName('Nombre nuevo')
        c, t = ('#143645', '#f6f4ee') if vitral.dark() else ('#ffffff', '#10262d')
        e.setStyleSheet(f'QLineEdit{{background:{c};color:{t};border:1.5px solid #ff8f6b;border-radius:7px;padding:1px 5px;font-size:13px;}}')
        box, wide = icon.geometry(), max(180, icon.width())
        e.setGeometry(max(2, min(box.center().x() - wide // 2, self.mesa.width() - wide - 2)), box.y() + self.side + 10, wide, 28)
        e.show()
        e.raise_()
        e.setFocus()
        e.setSelection(0, len(icon.row.name) if icon.row.folder else len(os.path.splitext(icon.row.name)[0]))
        e.editingFinished.connect(lambda: self.renamed(e))

    def stop_edit(self):
        e, self.edit = self.edit, None
        if e is not None and not sip.isdeleted(e):
            e.blockSignals(True)
            e.hide()
            e.deleteLater()

    def renamed(self, e):
        if e is not self.edit:
            return
        path, name = e.property('ruta'), e.text()
        self.stop_edit()
        self.mesa.setFocus()
        if name.strip() and name != os.path.basename(path):
            try:
                new = motor.call_it(path, name)
            except (OSError, ValueError) as error:
                return self.say('No se ha cambiado el nombre', motor.plain(error))
            old = self.shelf.spots.pop(os.path.basename(path), None)
            if old:
                self.shelf.spots[os.path.basename(new)] = old
                self.shelf.save()
            self.shelf.read()

    # ----- arrastrar -----
    def drag(self, path):
        rows = self.picked()
        if not rows or path not in self.icons:
            return
        drag = QDrag(self.mesa)
        drag.setMimeData(piezas.parcel([r.path for r in rows]))
        ratio, side = self.mesa.devicePixelRatioF(), min(self.side, 72)
        pm = QPixmap(round((side + 26) * ratio), round((side + 16) * ratio))
        pm.setDevicePixelRatio(ratio)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        for k, row in reversed(list(enumerate(rows[:3]))):
            self.pen.image(p, QRectF(k * 9, 12 - k * 5, side, side), row)
        if len(rows) > 1:
            piezas.Pincel.badge(p, QRectF(0, 12, side + 8, side), str(min(99, len(rows))), '#ff8f6b')
        p.end()
        drag.setPixmap(pm)
        drag.setHotSpot(QPoint(side // 2, side // 2 + 8))
        Rejilla.carried = self.icons[path].row.name, {r.name: self.cells[r.name] for r in rows}
        try:
            drag.exec(Qt.DropAction.CopyAction | Qt.DropAction.MoveAction, Qt.DropAction.MoveAction)
        finally:
            Rejilla.carried = None

    def into(self, event):
        """La carpeta sobre la que se va a soltar, si no es una de las que se arrastran."""
        icon = self.icon_at(event.position().toPoint())
        return icon if icon and icon.row.folder and icon.row.path not in piezas.opened(event.mimeData())[0] else None

    def glow(self, icon):
        for i in self.icons.values():
            if i.hot != (i is icon):
                i.hot = i is icon
                i.update()

    def drag_move(self, event):
        if not self.shown or not piezas.opened(event.mimeData())[0]:
            return event.ignore()
        icon = self.into(event)
        self.glow(icon)
        return piezas.how(event, icon.row.path if icon else self.shelf.folder)

    def drop(self, event):
        icon, paths = self.into(event), piezas.opened(event.mimeData())[0]
        self.glow(None)
        if not self.shown or not paths:
            return event.ignore()
        moving = piezas.how(event, icon.row.path if icon else self.shelf.folder) == Qt.DropAction.MoveAction
        cell, own = self.cell_at(event.position().toPoint()), Rejilla.carried
        if icon:
            self.carry(paths, icon.row.path, moving)
        elif own and moving:                             # de este escritorio o del de la otra pantalla: se conserva el dibujo que formaban
            held = own[1][own[0]]
            self.arrange({n: (cell[0] + c - held[0], cell[1] + r - held[1]) for n, (c, r) in sorted(own[1].items(), key=lambda x: x[0] != own[0])})
            self.pick([os.path.join(self.shelf.folder, n) for n in own[1]])
        else:
            self.carry(paths, self.shelf.folder, moving, cell)
        return None

    # ----- menús -----
    def menu(self, at):
        rows = self.picked()
        if not rows:
            return
        menu, paths, one = QMenu(self.mesa), [r.path for r in rows], len(rows) == 1
        folders, add = [r.path for r in rows if r.folder], menu.addAction
        add('Abrir', lambda: self.open(rows))
        if folders:
            carpetas_color.menu(menu, folders, lambda c: self.recolor(folders, c))
        if one:
            add('Enseñar en Archivos', lambda: self.browse(pick=paths[0]))
        if self.screen.hub.dual:
            add('Pasar a la otra pantalla', lambda: self.send(rows))
        menu.addSeparator()
        ask = menu.addMenu('Pedir algo con esto')
        for text, who in (('A quien piensa ahora', ''), ('A Claude', 'claude'), ('A ChatGPT', 'gpt'), ('A la IA de este PC', 'local')):
            ask.addAction(text, lambda w=who: self.screen.hub.bridge.Adjuntar(json.dumps(paths), w))
        add('A la bandeja', lambda: self.screen.hub.bridge.Bandeja(json.dumps(paths)))
        menu.addSeparator()
        add('Cortar', lambda: self.copy(True))
        add('Copiar', self.copy)
        if one and rows[0].folder and QApplication.clipboard().mimeData().hasUrls():
            add('Pegar dentro', lambda: self.paste(paths[0]))
        if one:
            add('Cambiar el nombre', lambda: self.rename(paths[0]))
        menu.addSeparator()
        add('A la papelera', lambda: self.discard(rows))
        menu.exec(at)

    def desk(self, menu):
        """Lo del escritorio, en el menú del fondo."""
        if self.mesa.free() and not self.screen.glass.town and self.shelf.folder:
            if self.shelf.data['ver']:
                new, data = menu.addMenu('Crear'), QApplication.clipboard().mimeData()
                new.addAction('Carpeta', lambda: self.make(motor.new_folder))
                new.addAction('Documento de texto', lambda: self.make(motor.new_file))
                new.addAction('Nota', lambda: self.make(motor.new_file, 'Nota.md'))
                menu.addAction('Pegar', self.paste).setEnabled(data.hasUrls() or data.hasImage() or data.hasText())
            sub = menu.addMenu('Iconos del escritorio')
            for key, text in carpetas_color.SIZES:
                a = sub.addAction(text, lambda k=key: self.shelf.set('tamano', k))
                a.setCheckable(True)
                a.setChecked(self.shelf.data['tamano'] == key)
            sub.addSeparator()
            sub.addAction('Ordenar por nombre', lambda: self.tidy('nombre'))
            sub.addAction('Ordenar por tipo', lambda: self.tidy('tipo'))
            sub.addAction('Lo último primero', lambda: self.tidy('fecha'))
            sub.addSeparator()
            a = sub.addAction('Enseñarlos', lambda: self.shelf.set('ver', not self.shelf.data['ver']))
            a.setCheckable(True)
            a.setChecked(self.shelf.data['ver'])
            sub.addAction('Abrir el Escritorio en Archivos', self.browse)
            menu.addSeparator()
