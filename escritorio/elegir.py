#!/usr/bin/env python3
"""Abrir y guardar archivos, en vidrio: la ventana que piden Chrome y los demás programas a través del portal del escritorio.

    elegir.py       lo arranca D-Bus cuando un programa pregunta por un archivo; se apaga solo al rato de no usarse
"""
import fnmatch
import os
import sys

import casa
from gi.repository import Gio, GLib
from PyQt6.QtCore import QEvent, QSize, Qt, QTimer
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QAbstractItemView, QApplication, QComboBox, QHBoxLayout, QLineEdit, QListView, QVBoxLayout, QWidget

import archivos_piezas as piezas
import control_pc
import vitral
import vitral_ciudad as ciudad
from archivos_piezas import behind
from casa import button, label
from piezas_vida import Rio, empty
from vitral_piezas import column

APP = 'org.nimbo.Elegir'
NAME, PLACE = 'org.freedesktop.impl.portal.desktop.nimbo', '/org/freedesktop/portal/desktop'
FACE = '''<node><interface name="org.freedesktop.impl.portal.FileChooser">
<method name="OpenFile"><arg type="o" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="a{sv}" direction="in"/><arg type="u" direction="out"/><arg type="a{sv}" direction="out"/></method>
<method name="SaveFile"><arg type="o" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="a{sv}" direction="in"/><arg type="u" direction="out"/><arg type="a{sv}" direction="out"/></method>
<method name="SaveFiles"><arg type="o" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="a{sv}" direction="in"/><arg type="u" direction="out"/><arg type="a{sv}" direction="out"/></method>
</interface><interface name="org.freedesktop.impl.portal.Request"><method name="Close"/></interface><interface name="org.freedesktop.impl.portal.AppChooser">
<method name="ChooseApplication"><arg type="o" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="as" direction="in"/><arg type="a{sv}" direction="in"/><arg type="u" direction="out"/><arg type="a{sv}" direction="out"/></method>
<method name="UpdateChoices"><arg type="o" direction="in"/><arg type="as" direction="in"/></method>
</interface></node>'''
KEPT = casa.STATE / 'elegir.json'
minis = None


def text_of(raw):
    """Una ruta del portal: bytes con un cero al final."""
    return os.fsdecode(bytes(raw).rstrip(b'\0')) if raw else ''


def fits(name, kind, rules):
    """rules: [(0, '*.png') | (1, 'image/png')]"""
    for how, rule in rules:
        if how == 0 and fnmatch.fnmatchcase(name.lower(), rule.lower()) or how == 1 and (rule in ('*/*', 'application/octet-stream') or fnmatch.fnmatchcase(kind(), rule)):
            return True
    return not rules


def clean(name):
    return name.replace('/', '-').replace('\0', '').strip()[:240]


def tie(widget, parent):
    """La ata a la ventana que pregunta: KWin la deja siempre delante de ella y Ágora no la reparte como una más."""
    if not parent.startswith('wayland:') or not parent[8:]:
        return False
    import ctypes
    from PyQt6 import sip

    class Texto(ctypes.Structure):                       # un QString que apunta a nuestras letras (sin dueño: d vacío)
        _fields_ = [('d', ctypes.c_void_p), ('ptr', ctypes.c_void_p), ('size', ctypes.c_ssize_t)]
    try:
        fn = ctypes.CDLL('libKF6WindowSystem.so.6')['_ZN13KWindowSystem13setMainWindowEP7QWindowRK7QString']
    except (OSError, AttributeError):
        return False
    raw = parent[8:].encode('utf-16-le')
    widget._parent = ctypes.create_string_buffer(raw + b'\0\0')      # vive lo que la ventana
    widget.winId()
    fn.argtypes, fn.restype = [ctypes.c_void_p, ctypes.POINTER(Texto)], None
    fn(sip.unwrapinstance(widget.windowHandle()), ctypes.byref(Texto(None, ctypes.addressof(widget._parent), len(raw) // 2)))
    return True


def front():
    from bridge import run
    return run("for(const w of workspace.windowList())if(String(w.desktopFileName)==='" + APP + "'){w.keepAbove=true;workspace.activeWindow=w;}return [];")


class Vista(QListView):
    def __init__(self):
        super().__init__()
        self.model_ = piezas.Filas(self)
        self.model_.frozen = True
        self.setModel(self.model_)
        self.pen = piezas.Pincel(self, minis)
        self.setItemDelegate(self.pen)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setUniformItemSizes(True)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setMouseTracking(True)
        self.setAccessibleName('Contenido de la carpeta')
        self.setStyleSheet('QListView{background:transparent;border:0;}QListView::item{border:0;}')
        self.setResizeMode(QListView.ResizeMode.Adjust)
        minis.fresh.connect(self.dress)

    def dress(self, _path):
        self.viewport().update()

    def shape(self, tiles):
        self.pen.tiles, self.pen.side = tiles, 88
        self.setViewMode(QListView.ViewMode.IconMode if tiles else QListView.ViewMode.ListMode)
        self.setMovement(QListView.Movement.Static)
        self.setFlow(QListView.Flow.LeftToRight if tiles else QListView.Flow.TopToBottom)
        self.setWrapping(tiles)
        self.setDragEnabled(False)
        self.spread()

    def spread(self):
        hint = self.pen.sizeHint(None, None)
        wide = self.width() - 16
        self.setGridSize(QSize(wide // max(1, wide // hint.width()), hint.height()) if self.pen.tiles else QSize())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.spread()

    def picked(self):
        return [self.model_.rows[i.row()] for i in sorted(self.selectionModel().selectedIndexes(), key=lambda i: i.row()) if i.row() < len(self.model_.rows)]


class Ventana(casa.Ventana):
    """what: abrir | guardar | varios. done(rutas o None, {filtro, opciones})."""
    least = (460, 380)

    def __init__(self, shell, what, title, options, done):
        super().__init__(shell, title or ('Guardar' if what != 'abrir' else 'Abrir'), (940, 640))
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        kept = casa.read_json(KEPT, {'vidrios': True, 'carpeta': '', 'por': 'nombre'})
        self.what, self.done, self.answered = what, done, False
        self.many = bool(options.get('multiple')) and what == 'abrir'
        self.folders = bool(options.get('directory')) or what == 'varios'
        self.names = [text_of(f) for f in options.get('files', [])]
        self.filters = [(n, [tuple(r) for r in rules]) for n, rules in options.get('filters', [])]
        self.folder, self.all, self.past, self.sort = '', [], [], kept['por']
        box = QVBoxLayout(self)
        box.setContentsMargins(16, 12, 16, 14)
        box.setSpacing(9)
        head = QHBoxLayout()
        head.addWidget(label(self.windowTitle(), 'laminaTitulo'), 1)
        head.addWidget(button('✕', self.close, 'Cancelar'))
        box.addLayout(head)
        top = QHBoxLayout()
        self.b_back = button('‹', self.go_back, 'Atrás', '')
        self.b_up = button('↑', lambda: self.go(os.path.dirname(self.folder)), 'Subir a la carpeta de arriba', '')
        top.addWidget(self.b_back)
        top.addWidget(self.b_up)
        self.path_box = QWidget()
        self.path = QHBoxLayout(self.path_box)
        self.path.setContentsMargins(4, 0, 0, 0)
        self.path.setSpacing(0)
        top.addWidget(self.path_box, 1)
        self.find = QLineEdit()
        self.find.setPlaceholderText('Buscar aquí')
        self.find.setAccessibleName('Buscar en esta carpeta')
        self.find.setClearButtonEnabled(True)
        self.find.setFixedWidth(180)
        self.find.textChanged.connect(self.sieve)
        top.addWidget(self.find)
        self.b_shape = button('', self.turn, 'Cambiar entre vidrios y lista', '')
        top.addWidget(self.b_shape)
        self.b_sort = button('Orden', self.order, 'Ordenar', '')
        top.addWidget(self.b_sort)
        box.addLayout(top)
        mid = QHBoxLayout()
        mid.setSpacing(12)
        self.side, self.places = column((0, 0, 4, 0), 2)
        self.side.setFixedWidth(178)
        mid.addWidget(self.side)
        self.view = Vista()
        self.view.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection if self.many else QAbstractItemView.SelectionMode.SingleSelection)
        self.view.doubleClicked.connect(lambda i: self.enter(self.view.model_.rows[i.row()]))
        self.view.selectionModel().selectionChanged.connect(lambda *_: self.chosen())
        self.view.installEventFilter(self)
        self.none = label('', 'muted', True)
        self.none.setAlignment(Qt.AlignmentFlag.AlignCenter)
        right = QVBoxLayout()
        right.addWidget(self.view, 1)
        right.addWidget(self.none)
        mid.addLayout(right, 1)
        box.addLayout(mid, 1)
        self.extra = self.choices(options.get('choices', []))
        if self.extra:
            holder = QWidget()
            river = Rio(holder, 12)
            for w, _get in self.extra.values():
                river.addWidget(w)
            box.addWidget(holder)
        foot = QHBoxLayout()
        foot.setSpacing(8)
        self.name = QLineEdit(clean(str(options.get('current_name', ''))) if what == 'guardar' else '')
        self.name.setPlaceholderText('Nombre del archivo')
        self.name.setAccessibleName('Nombre del archivo')
        self.name.textChanged.connect(lambda _: self.chosen(False))
        self.name.returnPressed.connect(self.accept)
        self.said = label('', 'muted')
        if what == 'guardar':
            foot.addWidget(self.name, 1)
        else:
            foot.addWidget(self.said, 1)
        self.kinds = QComboBox()
        self.kinds.setAccessibleName('Qué archivos se ven')
        for n, _r in self.filters:
            self.kinds.addItem(n)
        if self.filters and not self.folders:
            now = options.get('current_filter')
            self.kinds.setCurrentIndex(next((k for k, f in enumerate(self.filters) if now and f[0] == now[0]), 0))
            self.kinds.setMaximumWidth(230)
            self.kinds.currentIndexChanged.connect(lambda _: self.sieve())
            foot.addWidget(self.kinds)
        if what != 'abrir' or self.folders:
            foot.addWidget(button('Carpeta nueva', self.new_folder, 'Ctrl + Mayús + N', ''))
        foot.addWidget(button('Cancelar', self.close, 'Esc', ''))
        self.b_go = button(str(options.get('accept_label') or '').replace('_', '') or ('Elegir' if self.folders and what == 'abrir' else 'Abrir' if what == 'abrir' else 'Guardar'), self.accept, 'Intro', 'primary')
        foot.addWidget(self.b_go)
        box.addLayout(foot)
        self.keys([('Esc', self.escape), ('Alt+Left', self.go_back), ('Alt+Up', self.b_up.click), ('Ctrl+F', self.find.setFocus), ('Ctrl+L', self.write_path), ('Ctrl+Shift+N', self.new_folder), ('F5', lambda: self.go(self.folder, False)), ('Alt+Home', lambda: self.go(str(casa.HOME)))])
        self.look(kept['vidrios'])
        self.fill_places()
        start = text_of(options.get('current_folder')) or os.path.dirname(text_of(options.get('current_file')))
        if what == 'guardar' and options.get('current_file'):
            self.name.setText(os.path.basename(text_of(options['current_file'])))
        self.go(next((p for p in (start, kept['carpeta'], str(casa.special('Descargas')) if what != 'abrir' else str(casa.HOME)) if p and os.path.isdir(p)), str(casa.HOME)))
        if what == 'guardar':
            self.name.setFocus()
            self.name.setSelection(0, len(os.path.splitext(self.name.text())[0]))
        else:
            self.view.setFocus()

    def mousePressEvent(self, event):
        """Se arrastra por cualquier hueco y se estira por los bordes."""
        if event.button() == Qt.MouseButton.LeftButton and self.windowHandle():
            at, edges = event.position(), Qt.Edge(0)
            edges |= Qt.Edge.LeftEdge if at.x() < 8 else Qt.Edge.RightEdge if at.x() > self.width() - 8 else Qt.Edge(0)
            edges |= Qt.Edge.TopEdge if at.y() < 8 else Qt.Edge.BottomEdge if at.y() > self.height() - 8 else Qt.Edge(0)
            self.windowHandle().startSystemResize(edges) if edges else self.windowHandle().startSystemMove()

    # ---------- lo que pide el programa ----------
    def choices(self, rows):
        """Opciones propias del programa: una casilla o un desplegable."""
        from PyQt6.QtWidgets import QCheckBox
        out = {}
        for ident, name, options, first in rows:
            if options:
                w, inner = QWidget(), QComboBox()
                lay = QHBoxLayout(w)
                lay.setContentsMargins(0, 0, 0, 0)
                lay.addWidget(label(name))
                for key, words in options:
                    inner.addItem(words, key)
                inner.setCurrentIndex(max(0, next((k for k, o in enumerate(options) if o[0] == first), 0)))
                lay.addWidget(inner)
                out[ident] = w, inner.currentData
            else:
                w = QCheckBox(name)
                w.setChecked(first == 'true')
                out[ident] = w, lambda w=w: 'true' if w.isChecked() else 'false'
        return out

    # ---------- sitios ----------
    def fill_places(self):
        rows = piezas.own_places()
        known = {p for _n, p, _c in rows}
        rows += [(n, p, '#7d93a0') for n, p in piezas.dolphin_places() if p not in known]
        for name, path, color in rows:
            self.place(name, path, color)
        self.place('Lo último', 'recientes:', '#f5b21d')
        self.places.addStretch()

        def came(found):
            for d in found if isinstance(found, list) else []:
                if d['at']:
                    self.place(d['name'], d['at'], '#2fd3a0', self.places.count() - 1)
            self.mark()
        behind(self, piezas.drives, came)

    def place(self, name, path, color, at=None):
        from PyQt6.QtCore import QRectF
        from PyQt6.QtGui import QPainter, QPixmap
        b = button(name, lambda: self.go(path), piezas.short(path) if path[0] == '/' else 'Los archivos que has abierto hace poco', 'mini', True)
        ratio = self.devicePixelRatioF()
        pix = QPixmap(int(20 * ratio), int(20 * ratio))
        pix.setDevicePixelRatio(ratio)
        pix.fill(Qt.GlobalColor.transparent)
        p = QPainter(pix)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        piezas.paint_folder(p, QRectF(0, 0, 20, 20), color)
        p.end()
        b.setIcon(QIcon(pix))
        b.setIconSize(QSize(20, 20))
        b.setStyleSheet('text-align:left;padding:6px 8px;font-size:13px;')
        b.setProperty('ruta', path)
        self.places.insertWidget(self.places.count() if at is None else at, b)

    def mark(self):
        for k in range(self.places.count()):
            w = self.places.itemAt(k).widget()
            if w:
                w.setChecked(w.property('ruta') == self.folder)

    def go(self, folder, remember=True):
        if folder != 'recientes:':
            folder = os.path.abspath(folder)
        if remember and self.folder and folder != self.folder:
            self.past = [*self.past, self.folder][-50:]
        old, self.folder = self.folder, folder
        self.b_back.setEnabled(bool(self.past))
        self.b_up.setEnabled(folder.startswith('/') and folder != '/')
        self.find.blockSignals(True)
        self.find.clear()
        self.find.blockSignals(False)
        self.trail()
        self.mark()

        def came(rows):
            if folder != self.folder:
                return
            if isinstance(rows, Exception):
                self.say('No tienes permiso para ver esa carpeta.' if isinstance(rows, PermissionError) else 'Esa carpeta ya no está.')
                self.folder = ''
                self.go(old if old and old != folder else str(casa.HOME), False)
                return
            self.all = rows
            self.sieve()
        behind(self, piezas.read_recent if folder == 'recientes:' else lambda: piezas.read_folder(folder), came)

    def go_back(self):
        if self.past:
            self.go(self.past.pop(), False)

    def trail(self):
        """El camino, con cada carpeta como botón."""
        empty(self.path)
        while self.path.count():
            self.path.takeAt(0)
        if self.folder == 'recientes:':
            self.path.addWidget(label('  Lo último', 'laminaTitulo'))
        else:
            home, parts, at = str(casa.HOME), [], self.folder
            while at not in (home, '/'):
                parts.append(at)
                at = os.path.dirname(at)
            parts.append(at)
            shown = parts[:4][::-1]
            for k, p in enumerate(shown):
                name = 'Carpeta personal' if p == home else 'Equipo' if p == '/' else os.path.basename(p)
                b = button(self.fontMetrics().elidedText(name, Qt.TextElideMode.ElideMiddle, 170), lambda p=p: self.go(p), p)
                b.setStyleSheet('font-size:13px;padding:5px 6px;' + ('font-weight:750;' if k == len(shown) - 1 else ''))
                if k or len(parts) > 4:
                    self.path.addWidget(label('›', 'muted'))
                self.path.addWidget(b)
        self.path.addStretch()

    def write_path(self):
        said, got = casa.ask(self, 'Ir a una carpeta', '', [('ruta', 'Ruta', self.folder if self.folder[0] == '/' else '/', False)], (('no', 'Cancelar', ''), ('si', 'Ir', 'primary')))
        path = os.path.expanduser(got['ruta'].strip()) if said == 'si' else ''
        if os.path.isdir(path):
            self.go(path)
        elif os.path.isfile(path):
            self.go(os.path.dirname(path))
        elif path:
            self.say('Esa carpeta no existe.')

    # ---------- lo que se ve ----------
    def sieve(self, *_):
        import mimetypes
        words, rules = control_pc.normalize(self.find.text()).split(), self.filters[self.kinds.currentIndex()][1] if self.filters and not self.folders and self.kinds.currentIndex() >= 0 else []
        rows = [r for r in self.all if (r.folder or not self.folders and fits(r.name, lambda n=r.name: mimetypes.guess_type(n)[0] or 'application/octet-stream', rules)) and all(w in control_pc.normalize(r.name) for w in words)]
        self.view.model_.put(rows if self.folder == 'recientes:' else piezas.ordered(rows, self.sort))
        hidden = len(self.all) - len(rows)
        self.none.setVisible(not rows)
        self.none.setText('' if rows else 'Nada con ese nombre aquí.' if words else f"Esta carpeta tiene {hidden} {'cosa que no vale' if hidden == 1 else 'cosas que no valen'} para esto." if hidden else 'Carpeta vacía.')
        self.chosen(False)

    def look(self, tiles):
        self.tiles = tiles
        self.view.shape(tiles)
        self.b_shape.setText('Lista' if tiles else 'Vidrios')

    def turn(self):
        self.look(not self.tiles)
        self.keep()

    def order(self):
        def by(key):
            self.sort = key
            self.keep()
            self.sieve()
        casa.under(self.b_sort, [(n, lambda k=k: by(k), k == self.sort) for k, n in (('nombre', 'Por nombre'), ('fecha', 'Lo más nuevo'), ('tamano', 'Lo más grande'), ('tipo', 'Por tipo'))])

    def keep(self):
        casa.write_json(KEPT, {'vidrios': self.tiles, 'por': self.sort, 'carpeta': self.folder if self.folder.startswith('/') else ''})

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.side.setVisible(self.width() > 640)

    # ---------- elegir ----------
    def chosen(self, touched=True):
        rows = self.view.picked()
        files = [r for r in rows if not r.folder]
        if self.what == 'guardar':
            if touched and files:
                self.name.setText(files[0].name)
            self.b_go.setEnabled(bool(clean(self.name.text())) and self.folder.startswith('/') or bool(rows and rows[0].folder))
            return
        if self.folders:
            name = rows[0].name if rows else os.path.basename(self.folder) or 'esta carpeta'
            self.said.setText(f'Se usará «{name}»' if self.folder.startswith('/') else '')
            self.b_go.setEnabled(bool(rows) or self.folder.startswith('/'))
        else:
            self.said.setText('' if not files else files[0].name if len(files) == 1 else f'{len(files)} archivos')
            self.b_go.setEnabled(bool(rows))

    def eventFilter(self, obj, event):
        if obj is self.view and event.type() == QEvent.Type.KeyPress:
            if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                rows = self.view.picked()
                self.enter(rows[0]) if len(rows) == 1 and rows[0].folder else self.accept()
                return True
            if event.key() == Qt.Key.Key_Backspace and self.b_up.isEnabled():
                self.b_up.click()
                return True
        return super().eventFilter(obj, event)

    def enter(self, row):
        if row.folder:
            self.go(row.path)
        else:
            self.accept()

    def new_folder(self):
        if not self.folder.startswith('/') or not self.folders and self.what == 'abrir':
            return
        said, got = casa.ask(self, 'Carpeta nueva', '', [('nombre', 'Nombre', 'Carpeta nueva', False)], (('no', 'Cancelar', ''), ('si', 'Crear', 'primary')))
        name = clean(got['nombre'])
        if said == 'si' and name not in ('', '.', '..'):
            try:
                os.mkdir(os.path.join(self.folder, name))
            except FileExistsError:
                self.say('Ya hay algo con ese nombre.')
            except OSError:
                self.say('Aquí no se puede crear una carpeta.')
            else:
                self.go(os.path.join(self.folder, name))

    def accept(self):
        rows = self.view.picked()
        if self.what == 'guardar':
            if rows and rows[0].folder and self.view.hasFocus():
                self.go(rows[0].path)
                return
            name = clean(self.name.text())
            if name in ('', '.', '..') or not self.folder.startswith('/'):
                return
            path = os.path.join(self.folder, name)
            if os.path.isdir(path):
                self.go(path)
                return
            if not os.access(self.folder, os.W_OK):
                self.say('En esa carpeta no puedes guardar. Elige otra.')
                return
            if os.path.exists(path) and casa.ask(self, f'Ya existe «{name}»', 'Si sigues, lo de antes se pierde.', buttons=(('no', 'Elegir otro nombre', ''), ('si', 'Cambiarlo por este', 'primary'))) != 'si':
                return
            self.answer([path])
        elif self.folders:
            folder = rows[0].path if rows else self.folder
            if not folder.startswith('/'):
                return
            self.answer([os.path.join(folder, clean(os.path.basename(n))) for n in self.names] if self.what == 'varios' else [folder])
        elif rows and all(not r.folder for r in rows):
            self.answer([r.path for r in rows])
        elif rows:
            self.go(rows[0].path)

    def answer(self, paths):
        if not self.answered:
            self.answered = True
            self.keep()
            k = self.kinds.currentIndex()
            self.done(paths, {'filtro': self.filters[k] if self.filters and k >= 0 else None, 'opciones': [(i, get()) for i, (_w, get) in self.extra.items()]})
            self.close()

    def escape(self):
        self.find.clear() if self.find.text() else self.close()

    def leaving(self):
        if not self.answered:
            self.answered = True
            self.done(None, {})
        return True


class Programa(casa.Programa):
    app_id, key, name, stays = APP, 'archivos', 'Elegir', True

    def __init__(self, app):
        super().__init__(app)
        global minis
        minis = minis or piezas.Minis()
        self.node, self.asks = Gio.DBusNodeInfo.new_for_xml(FACE), {}
        self.rest = QTimer(self, singleShot=True, interval=180_000)
        self.rest.timeout.connect(lambda: None if self.windows else app.quit())
        self.rest.start()
        Gio.bus_own_name(Gio.BusType.SESSION, NAME, Gio.BusNameOwnerFlags.NONE, self.ready, None, lambda *_: app.quit())

    def open(self, what=()):
        return None

    def ready(self, bus, _name):
        self.bus = bus
        bus.register_object(PLACE, self.node.interfaces[0], self.asked, None, None)
        bus.register_object(PLACE, self.node.interfaces[2], self.which, None, None)

    def which(self, bus, _who, _path, _face, method, args, reply):
        """«¿Con qué lo abro?»"""
        if method == 'UpdateChoices':
            handle, choices = args.unpack()
            w = self.asks.get(handle)
            if w and casa.alive(w):
                w.renew(choices)
            return reply.return_value(None)
        import conque
        handle, _app, parent, choices, options = args.unpack()
        self.rest.stop()
        ident = bus.register_object(handle, self.node.interfaces[1], lambda *a: (a[-1].return_value(None), w.close()), None, None)

        def done(app, _always):
            bus.unregister_object(ident)
            self.asks.pop(handle, None)
            self.rest.start()
            reply.return_value(GLib.Variant('(ua{sv})', (0, {'choice': GLib.Variant('s', app)}) if app else (1, {})))
        what = str(options.get('filename') or options.get('uri') or '')
        w = self.asks[handle] = conque.Ventana(self, what, [c.removesuffix('.desktop') for c in choices], done, str(options.get('last_choice') or ''))
        self.bring(w, tie(w, parent))

    def asked(self, bus, _who, _path, _face, method, args, reply):
        handle, _app, parent, title, options = args.unpack()
        self.rest.stop()
        # Quien pregunta puede arrepentirse: Close sobre esa petición cierra la ventana.
        ident = bus.register_object(handle, self.node.interfaces[1], lambda *a: (a[-1].return_value(None), w.close()), None, None)

        def done(paths, more):
            bus.unregister_object(ident)
            self.rest.start()
            out = {}
            if paths:
                out['uris'] = GLib.Variant('as', [GLib.filename_to_uri(p, None) for p in paths])
                if more['opciones']:
                    out['choices'] = GLib.Variant('a(ss)', more['opciones'])
                if more['filtro']:
                    out['current_filter'] = GLib.Variant('(sa(us))', more['filtro'])
                if method == 'OpenFile':
                    out['writable'] = GLib.Variant('b', True)
            reply.return_value(GLib.Variant('(ua{sv})', (0 if paths else 1, out)))
        try:
            w = Ventana(self, {'OpenFile': 'abrir', 'SaveFile': 'guardar'}.get(method, 'varios'), title, options, done)
        except Exception as error:                       # antes contestar que no que dejar al otro programa colgado
            print('Elegir:', repr(error), file=sys.stderr, flush=True)
            bus.unregister_object(ident)
            reply.return_value(GLib.Variant('(ua{sv})', (2, {})))
            return
        self.bring(w, tie(w, parent))

    def bring(self, w, tied):
        self.add(w)
        w.raise_()
        if not tied:                                     # quien no dice cuál es su ventana (programas antiguos): delante de todas
            for ms in (250, 1500):                       # la segunda, por si Ágora estaba colocando justo entonces
                QTimer.singleShot(ms, lambda: casa.alive(w) and behind(self, front))


if __name__ == '__main__':
    sys.argv = [sys.argv[0], '--servicio']
    sys.exit(casa.start(Programa))
