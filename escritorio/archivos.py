#!/usr/bin/python
"""Archivos: el explorador de Ágora.

    archivos.py [carpeta o archivo…]      abre una ventana; un archivo se enseña elegido en su carpeta

Un solo proceso para todas las ventanas, aparte de Ágora: si Ágora se reinicia, lo que se esté copiando sigue.
Atiende a org.freedesktop.FileManager1, que es como los navegadores piden «mostrar en la carpeta».
"""
import contextlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path.home() / '.local/share/taller')]
from PyQt6 import sip  # noqa: E402
from PyQt6.QtCore import QEvent, QFileSystemWatcher, QItemSelectionModel, QObject, QPointF, QRectF, QSettings, QSize, Qt, QTimer, QUrl, pyqtClassInfo, pyqtSignal, pyqtSlot  # noqa: E402
from PyQt6.QtDBus import QDBusConnection, QDBusInterface, QDBusMessage  # noqa: E402
from PyQt6.QtGui import QAction, QColor, QCursor, QDrag, QIcon, QImage, QImageReader, QKeySequence, QPainter, QPen, QPixmap, QPolygonF  # noqa: E402
from PyQt6.QtWidgets import (QAbstractItemView, QApplication, QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QListView, QMenu, QPlainTextEdit, QProgressBar, QPushButton, QSizePolicy,  # noqa: E402
                             QStackedLayout, QTabBar, QVBoxLayout, QWidget)

import archivos_motor as motor  # noqa: E402
import archivos_piezas as piezas  # noqa: E402
import carpetas_color  # noqa: E402
import casa  # noqa: E402
import hilo  # noqa: E402
import vitral  # noqa: E402
import vitral_ciudad as ciudad  # noqa: E402
import vitral_tono  # noqa: E402
from archivos_piezas import PATH, ROW, behind, how, kind_of, moment, short  # noqa: E402
from vitral_piezas import column, ink, plate, soft  # noqa: E402

HOME, APP = Path.home(), 'org.nimbo.Archivos'
STRANGE = ('sftp', 'smb', 'mtp', 'ftp', 'fish', 'nfs', 'afc', 'dav', 'davs', 'webdav', 'gdrive', 'kdeconnect', 'bluetooth', 'recoll')


def far(place):
    """La carpeta de este PC por la que se ve ese sitio de fuera. La conexión y las claves las lleva el sistema (KIOFuse), no Ágora."""
    done = subprocess.run(['busctl', '--user', '--timeout=90', '--json=short', 'call', 'org.kde.KIOFuse', '/org/kde/KIOFuse', 'org.kde.KIOFuse.VFS', 'mountUrl', 's', place], capture_output=True, text=True, timeout=100)
    if done.returncode:
        raise OSError(done.stderr.strip()[-200:])
    got = json.loads(done.stdout)['data'][0]
    return got if os.path.isdir(got) else os.path.dirname(got)
SIDES = {'pequeno': 56, 'normal': 88, 'grande': 144}      # los tres tamaños con nombre; con Ctrl y la rueda hay más
minis = origen = None


def label(text='', name='', wrap=False):
    w = QLabel(text)
    w.setTextFormat(Qt.TextFormat.PlainText)
    w.setWordWrap(wrap)
    if name:
        w.setObjectName(name)
    return w


def button(text, fn, tip='', name='mini', check=False):
    b = QPushButton(text)
    b.setObjectName(name)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setCheckable(check)
    if tip:
        b.setToolTip(tip)
        b.setAccessibleName(tip if len(text) < 3 else text)
    b.clicked.connect(lambda _=False: fn())
    return b


def run(args, **more):
    """Lanza un programa suelto: que siga abierto aunque se cierre Archivos."""
    return subprocess.Popen(['systemd-run', '--user', '--scope', '--quiet', '--collect', *args], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, **more)


def hub_call(name, *args):
    bus = QDBusInterface('org.nimbo.Centro', '/Centro', 'org.nimbo.Centro', QDBusConnection.sessionBus())
    if not bus.isValid():
        return False
    bus.asyncCall(name, *args)
    return True


def cuts():
    return QSettings('Ágora', 'Archivos')


# ---------- lo que está en marcha ----------
class Obra(QObject):
    """Una operación larga: se ve cómo va y se puede parar."""
    going = pyqtSignal(object)
    ended = pyqtSignal(object)

    def __init__(self, title, fn):
        super().__init__()
        self.title, self.paso, self.began = title, motor.Paso(self.going.emit), time.monotonic()
        self.fn = fn
        from actividad import Actividad
        self.live = Actividad(APP, title, para=lambda: setattr(self.paso, 'halt', True), parent=self)      # también en la isla, por si te vas a otra ventana
        self.going.connect(self.tell)
        self.ended.connect(lambda got: self.live.acaba(not isinstance(got, Exception)))

    def tell(self, paso):
        spent = time.monotonic() - self.began
        self.live.va(total=paso.total, hecho=paso.done, prisa=int(paso.done / spent) if spent > 1 else 0, detalle=os.path.basename(str(paso.name or '')))

    def start(self):
        behind(self, lambda: self.fn(self.paso), self.ended.emit, 'obras', 2)


class Aviso(QFrame):
    """Abajo: lo que acaba de pasar, con Deshacer, o lo que va por la mitad, con Parar."""

    def __init__(self, window):
        super().__init__(window)
        self.window_ = window
        self.setObjectName('opaco')
        row = QHBoxLayout(self)
        row.setContentsMargins(16, 9, 10, 9)
        row.setSpacing(10)
        side = QVBoxLayout()
        side.setSpacing(5)
        self.text, self.bar = label('', 'tejaTexto'), QProgressBar()
        self.bar.setFixedWidth(300)
        self.bar.setTextVisible(False)
        side.addWidget(self.text)
        side.addWidget(self.bar)
        row.addLayout(side)
        self.go = button('', lambda: self.act and self.act())
        row.addWidget(self.go)
        self.off = button('✕', self.hide, 'Quitar el aviso')
        row.addWidget(self.off)
        self.act, self.work = None, None
        self.timer = QTimer(self, singleShot=True)
        self.timer.timeout.connect(self.hide)
        self.hide()

    def say(self, text, action='', fn=None, seconds=7):
        if self.work:
            return
        self.text.setText(self.text.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, max(200, self.window_.width() - 330)))
        self.text.setToolTip(text)
        self.act = lambda: (self.hide(), fn())
        self.go.setText(action)
        self.go.setVisible(bool(action))
        self.bar.hide()
        self.off.show()
        self.place()
        self.timer.start(seconds * 1000)

    def follow(self, obra):
        self.work = obra
        self.timer.stop()

        def step(paso):
            if self.work is not obra or time.monotonic() - obra.began < .5:
                return                                   # lo que acaba enseguida no necesita barra
            self.bar.setRange(0, 1000 if paso.total else 0)
            self.bar.setValue(round(1000 * min(1, paso.done / paso.total)) if paso.total else 0)
            spent = time.monotonic() - obra.began
            left = (paso.total - paso.done) / max(1, paso.done / spent) if paso.done else 0
            more = f' · {motor.size(paso.done)} de {motor.size(paso.total)}' + (f' · quedan {round(left)} s' if 3 < left < 90 else f' · quedan {round(left / 60)} min' if left >= 90 else '') if paso.total else ''
            self.text.setText(self.text.fontMetrics().elidedText(obra.title, Qt.TextElideMode.ElideRight, 380) + more)
            self.act = lambda: (setattr(paso, 'halt', True), self.text.setText('Parando…'))
            self.go.setText('Parar')
            self.go.show()
            self.bar.show()
            self.off.hide()
            self.place()

        def end(_):
            if self.work is obra:
                self.work = None
                self.hide()
        obra.going.connect(step)
        obra.ended.connect(end)

    def place(self):
        self.layout().invalidate()
        self.layout().activate()
        self.resize(self.sizeHint())
        w = self.window_
        self.move((w.width() - self.width()) // 2, w.height() - self.height() - 46)
        self.show()
        self.raise_()


# ---------- sitios ----------
class Sitio(QPushButton):
    """Un sitio de la izquierda. Se le pueden soltar cosas encima."""

    def __init__(self, window, name, path, color, sign='carpeta', extra='', menu=None):
        super().__init__()
        self.window_, self.name, self.path, self.color, self.sign, self.extra, self.make_menu, self.hot = window, name, path, color, sign, extra, menu, False
        self.setCheckable(True)
        self.setFixedHeight(36 if not extra else 46)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAcceptDrops(True)
        self.setAccessibleName(name)
        self.setToolTip(short(path) if str(path).startswith('/') else name)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        box = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        if self.isChecked() or self.underMouse() or self.hot or self.hasFocus():
            plate(p, box, self.color, sum(map(ord, self.name)), 1, self.isChecked() or self.hot, 10)
        side, y = 20, self.height() / 2
        at = QRectF(10, y - side / 2, side, side)
        if self.sign == 'carpeta':
            piezas.paint_folder(p, at, self.color)
        else:
            self.emblem(p, at)
        p.setPen(ink())
        p.setFont(ciudad.font(13, 600 if self.isChecked() else 500))
        wide = self.width() - 46
        p.drawText(QRectF(39, 0 if not self.extra else 6, wide, self.height() if not self.extra else 18), Qt.AlignmentFlag.AlignVCenter, p.fontMetrics().elidedText(self.name, Qt.TextElideMode.ElideRight, wide))
        if self.extra:
            p.setPen(soft())
            p.setFont(ciudad.font(11, 450))
            p.drawText(QRectF(39, 23, wide, 16), Qt.AlignmentFlag.AlignVCenter, p.fontMetrics().elidedText(self.extra, Qt.TextElideMode.ElideRight, wide))

    def emblem(self, p, r):
        """Reloj, disco, papelera o edificio, en vidrio."""
        p.setPen(QPen(QColor(6, 26, 36, 170), 1))
        c, at = QColor(self.color), lambda a, b: QPointF(r.x() + r.width() * a, r.y() + r.height() * b)
        if self.sign == 'reloj':
            p.setBrush(c)
            p.drawEllipse(r)
            p.setPen(QPen(QColor('#10262d'), 1.8, cap=Qt.PenCapStyle.RoundCap))
            p.drawLine(at(.5, .5), at(.5, .2))
            p.drawLine(at(.5, .5), at(.72, .6))
        elif self.sign == 'papelera':
            for cut, k in (((at(.14, .26), at(.5, .26), at(.5, 1), at(.24, 1)), 120), ((at(.5, .26), at(.86, .26), at(.76, 1), at(.5, 1)), 96), ((at(.06, .08), at(.94, .08), at(.94, .24), at(.06, .24)), 140)):
                p.setBrush(c.lighter(k))
                p.drawPolygon(QPolygonF(cut))
        elif self.sign == 'disco':
            for cut, k in (((at(.0, .3), at(1, .3), at(1, .62), at(0, .8)), 128), ((at(0, .8), at(1, .62), at(1, .8), at(0, .8)), 100)):
                p.setBrush(c.lighter(k))
                p.drawPolygon(QPolygonF(cut))
        else:
            for k, (a, b, top) in enumerate(((.02, .32, .45), (.34, .66, .04), (.68, .98, .3))):
                p.setBrush(QColor(('#ff8f6b', '#1fbf83', '#9b6be0')[k]))
                p.drawPolygon(QPolygonF([at(a, top), at(b, top + .1), at(b, 1), at(a, 1)]))

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        if self.path.startswith('/'):
            menu.addAction('Abrir en otra pestaña', lambda: self.window_.new_tab(self.path))
            menu.addAction('Abrir en otra ventana', lambda: self.window_.shell.open(self.path))
        if self.make_menu:
            self.make_menu(menu)
        if menu.actions():
            menu.exec(event.globalPos())

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls() and (self.path.startswith('/') or self.path in ('papelera:', 'ciudad:')):
            self.hot = True
            self.update()
            event.acceptProposedAction()

    def dragMoveEvent(self, event):
        how(event, self.path)

    def dragLeaveEvent(self, _event):
        self.hot = False
        self.update()

    def dropEvent(self, event):
        self.dragLeaveEvent(event)
        paths, _cut = piezas.opened(event.mimeData())
        action = how(event, self.path)
        event.accept()
        if self.path == 'ciudad:':
            self.window_.to_city(paths)
        elif self.path == 'papelera:':
            self.window_.discard(paths)
        else:
            self.window_.carry(paths, self.path, action == Qt.DropAction.MoveAction)


class Migas(QFrame):
    """El camino. Cada tramo se pulsa y admite que le suelten cosas; en el hueco se escribe la ruta."""

    def __init__(self, window):
        super().__init__()
        self.window_ = window
        self.setObjectName('card')
        self.setFixedHeight(38)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.pile = QStackedLayout(self)
        self.pile.setContentsMargins(4, 0, 4, 0)
        body = QWidget()
        self.row = QHBoxLayout(body)
        self.row.setContentsMargins(0, 0, 0, 0)
        self.row.setSpacing(0)
        self.edit = QLineEdit()
        self.edit.setAccessibleName('Ruta de la carpeta')
        self.edit.setFrame(False)
        self.edit.setStyleSheet('QLineEdit{background:transparent;border:0;padding:2px 8px;}')
        self.edit.returnPressed.connect(self.typed)
        self.edit.installEventFilter(self)
        self.pile.addWidget(body)
        self.pile.addWidget(self.edit)
        self.path = ''

    def show_path(self, path, title=''):
        self.path = path
        self.pile.setCurrentIndex(0)
        while self.row.count():
            item = self.row.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        if not path:
            self.row.addWidget(button(title, self.window_.refresh))
        else:
            parts, p = [], Path(path)
            while True:
                parts.insert(0, ('Carpeta personal' if p == HOME else 'Disco del PC' if str(p) == '/' else p.name, str(p)))
                if p in (HOME, p.parent):
                    break
                p = p.parent
            room, shown = self.width() - 90, []
            for name, at in reversed(parts):             # si no caben, sobran las del principio
                room -= self.fontMetrics().horizontalAdvance(name) + 34
                if room < 0 and shown:
                    shown.insert(0, ('…', at))
                    break
                shown.insert(0, (name, at))
            if len(shown) < 3 and room < 0:              # ni el último cabe entero
                shown = [(self.fontMetrics().elidedText(shown[-1][0], Qt.TextElideMode.ElideMiddle, max(40, self.width() - 50)), shown[-1][1])]
            for k, (name, at) in enumerate(shown):
                if k:
                    self.row.addWidget(label('›', 'muted'))
                self.row.addWidget(Miga(self.window_, name, at, k == len(shown) - 1))
        self.row.addStretch(1)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if event.oldSize().width() != event.size().width() and self.path:
            QTimer.singleShot(0, lambda: sip.isdeleted(self) or self.pile.currentIndex() or self.show_path(self.path))

    def write(self):
        self.edit.setText(self.path or str(HOME))
        self.pile.setCurrentIndex(1)
        self.edit.setFocus()
        self.edit.selectAll()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.write()

    def typed(self):
        self.pile.setCurrentIndex(0)
        self.window_.go(self.edit.text().strip())

    def eventFilter(self, _w, event):
        if event.type() == QEvent.Type.FocusOut or event.type() == QEvent.Type.KeyPress and event.key() == Qt.Key.Key_Escape:
            self.pile.setCurrentIndex(0)
        return False


class Miga(QPushButton):
    def __init__(self, window, name, path, last):
        super().__init__(name)
        self.window_, self.path = window, path
        self.setObjectName('mini')
        self.setAcceptDrops(True)
        self.setToolTip(short(path))
        if last:
            self.setStyleSheet('font-weight:700;')
        self.clicked.connect(lambda: window.go(path))

    dragMoveEvent, dropEvent = Sitio.dragMoveEvent, Sitio.dropEvent

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            self.setDown(True)
            event.acceptProposedAction()

    def dragLeaveEvent(self, _event):
        self.setDown(False)


# ---------- la vista ----------
class Vista(QListView):
    """Las cosas de la carpeta: en vidrios o en lista."""

    def __init__(self, window):
        super().__init__()
        self.window_ = window
        self.model_ = piezas.Filas(self)
        self.setModel(self.model_)
        self.pen = piezas.Pincel(self, minis)
        self.setItemDelegate(self.pen)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setUniformItemSizes(True)
        self.setLayoutMode(QListView.LayoutMode.Batched)
        self.setBatchSize(400)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setMouseTracking(True)
        self.setAccessibleName('Contenido de la carpeta')
        self.setStyleSheet('QListView{background:transparent;border:0;}QListView::item{border:0;}')
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.shape(True, 88)
        minis.fresh.connect(self.dress)

    def shape(self, tiles, side):
        self.pen.tiles, self.pen.side = tiles, side
        self.setViewMode(QListView.ViewMode.IconMode if tiles else QListView.ViewMode.ListMode)
        self.setMovement(QListView.Movement.Static)
        self.setFlow(QListView.Flow.LeftToRight if tiles else QListView.Flow.TopToBottom)
        self.setWrapping(tiles)
        self.setGridSize(self.pen.sizeHint(None, None) if tiles else QSize())
        self.setSpacing(0)
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.viewport().setAcceptDrops(True)             # setMovement(Static) lo apaga: sin esto no se podía soltar nada de fuera
        self.setDropIndicatorShown(False)
        self.setSelectionRectVisible(True)
        self.verticalScrollBar().setSingleStep(36)
        self.spread()

    def spread(self):
        """En vidrios, las columnas llenan el ancho."""
        if self.pen.tiles:
            hint = self.pen.sizeHint(None, None)
            wide = self.width() - 16                     # el sitio de la barra, esté o no: así no baila al salir
            each = wide // max(1, wide // hint.width())
            if self.gridSize().width() != each:
                self.setGridSize(QSize(each, hint.height()))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.spread()
        if not self.pen.tiles:
            self.scheduleDelayedItemsLayout()

    def dress(self, path):
        for k, row in enumerate(self.model_.rows):
            if row.path == path:
                self.update(self.model_.index(k))
                return

    def picked(self):
        return [i.data(ROW) for i in sorted(self.selectionModel().selectedIndexes(), key=lambda i: i.row())]

    def pick(self, paths, first=True):
        want, model = set(paths), self.selectionModel()
        model.clearSelection()
        for k, row in enumerate(self.model_.rows):
            if row.path in want:
                index = self.model_.index(k)
                model.select(index, QItemSelectionModel.SelectionFlag.Select)
                if first:
                    model.setCurrentIndex(index, QItemSelectionModel.SelectionFlag.NoUpdate)
                    self.scrollTo(index, QAbstractItemView.ScrollHint.EnsureVisible)
                    first = False

    def mousePressEvent(self, event):
        if event.button() in (Qt.MouseButton.BackButton, Qt.MouseButton.ForwardButton):
            return self.window_.back() if event.button() == Qt.MouseButton.BackButton else self.window_.forth()
        if event.button() == Qt.MouseButton.MiddleButton:
            row = self.indexAt(event.pos()).data(ROW)
            return self.window_.new_tab(row.path) if row and row.folder and not row.old else None
        return super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):
        row = self.indexAt(event.pos()).data(ROW)
        if row and event.button() == Qt.MouseButton.LeftButton:
            self.window_.open(row)

    def contextMenuEvent(self, event):
        index = self.indexAt(event.pos())
        if index.isValid() and not self.selectionModel().isSelected(index):
            self.setCurrentIndex(index)
        elif not index.isValid():
            self.clearSelection()
        self.window_.menu(event.globalPos())

    def wheelEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.window_.zoom(1 if event.angleDelta().y() > 0 else -1)
            return event.accept()
        return super().wheelEvent(event)

    def keyPressEvent(self, event):
        key = event.key()
        if self.state() != QAbstractItemView.State.EditingState and not event.modifiers() & ~Qt.KeyboardModifier.KeypadModifier:
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                return self.window_.open_picked()
            if key == Qt.Key.Key_Space:
                return self.window_.look()
            if key == Qt.Key.Key_Backspace:
                return self.window_.up()
            if key == Qt.Key.Key_Escape:
                return self.window_.escape()
        return super().keyPressEvent(event)

    # ----- arrastrar -----
    def startDrag(self, _actions):
        rows = self.picked()
        if not rows:
            return
        drag = QDrag(self)
        drag.setMimeData(self.model_.mimeData(self.selectionModel().selectedIndexes()))
        ratio, side = self.devicePixelRatioF(), 64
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
        both = Qt.DropAction.CopyAction if self.model_.frozen else Qt.DropAction.CopyAction | Qt.DropAction.MoveAction
        drag.exec(both, Qt.DropAction.CopyAction if self.model_.frozen else Qt.DropAction.MoveAction)

    def under(self, event):
        row = self.indexAt(event.position().toPoint()).data(ROW)
        if row and row.folder and not row.old and row.path not in piezas.opened(event.mimeData())[0]:
            return row.path
        return self.window_.folder()

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dragMoveEvent(self, event):
        folder = self.under(event)
        target = folder if folder != self.window_.folder() else ''
        if target != self.pen.target:
            self.pen.target = target
            self.viewport().update()
        if not folder:
            return event.ignore()
        how(event, folder)
        edge, y = 40, event.position().y()
        bar = self.verticalScrollBar()
        if y < edge or y > self.viewport().height() - edge:
            bar.setValue(bar.value() + (-14 if y < edge else 14))

    def dragLeaveEvent(self, _event):
        self.pen.target = ''
        self.viewport().update()

    def dropEvent(self, event):
        folder = self.under(event)
        self.dragLeaveEvent(event)
        if folder:
            action = how(event, folder)
            self.window_.carry(piezas.opened(event.mimeData())[0], folder, action == Qt.DropAction.MoveAction)


# ---------- la marea ----------
class Marea(QFrame):
    """Treinta días de la carpeta en una tira de vidrios. Se arrastra el sol y la carpeta vuelve a ese momento."""
    moved = pyqtSignal(float)
    DAYS = 30

    def __init__(self, window):
        super().__init__()
        self.window_, self.folder, self.rows, self.since, self.when, self.drag = window, '', [], 0, 0.0, False
        self.setFixedHeight(78)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName('Los últimos treinta días de esta carpeta')
        self.wait = QTimer(self, singleShot=True, interval=90)
        self.wait.timeout.connect(lambda: self.moved.emit(self.when))

    def load(self, folder):
        self.folder, self.now = folder, time.time()

        def look():
            import nimbo_marea as marea
            return marea.root_of(folder), marea.since(folder), marea.changes(folder, time.time() - self.DAYS * 86400, time.time()), marea.settings()['activa']

        def got(value):
            if not isinstance(value, Exception) and folder == self.folder:
                self.root, self.since, self.rows, self.on = value
                self.update()
        behind(self, look, got)

    root, on, now = None, True, time.time()

    def x_of(self, at):
        return 14 + (self.width() - 28) * (1 - (self.now - at) / (self.DAYS * 86400))

    def at_x(self, x):
        return self.now - (1 - (x - 14) / max(1, self.width() - 28)) * self.DAYS * 86400

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, night = self.width(), vitral.dark()
        p.setFont(ciudad.font(12, 550))
        if not self.since:
            p.setPen(soft())
            text = 'Esta carpeta no se recuerda. Toca aquí para empezar hoy.' if not self.root else 'La primera foto de esta carpeta se hace en unos minutos.' if self.on else 'La memoria de carpetas está apagada.'
            return p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, text)
        days, step = {}, (w - 28) / self.DAYS
        for at, a, b in self.rows:
            k = min(self.DAYS - 1, int((at - self.now + self.DAYS * 86400) / 86400))
            days[k] = days.get(k, 0) + a + b
        top = max(days.values(), default=1)
        colors = ('#7cc4f0', '#1fbf83', '#f5b21d', '#ff8f6b', '#ee4f9b', '#9b6be0')
        for k in range(self.DAYS):
            start = self.now - (self.DAYS - k) * 86400
            c = QColor(colors[k % 6])
            n = days.get(k, 0)
            c.setAlphaF(.10 if start + 86400 < self.since else .28 if not n else .55 + .45 * n / top)
            p.setPen(QPen(QColor(6, 26, 36, 150) if night else QColor(255, 255, 255, 210), 1.2))
            p.setBrush(c.lighter((108, 122, 100)[k % 3]))
            x, lean = 14 + k * step, ((k * 7) % 5 - 2) * 1.1
            p.drawPolygon(QPolygonF([QPointF(x + (lean if k else 0), 26), QPointF(x + step - (((k + 1) * 7) % 5 - 2) * -1.1 * (k < self.DAYS - 1), 26), QPointF(x + step, 58), QPointF(x, 58)]))
        p.setPen(soft())
        p.setFont(ciudad.font(11, 450))
        for back in (28, 21, 14, 7):
            t = time.localtime(self.now - back * 86400)
            p.drawText(QRectF(self.x_of(self.now - back * 86400) - 40, 60, 80, 16), Qt.AlignmentFlag.AlignCenter, f'{t.tm_mday} {piezas.MONTHS[t.tm_mon - 1]}')
        p.drawText(QRectF(w - 60, 60, 48, 16), Qt.AlignmentFlag.AlignRight, 'Ahora')
        at = self.when or self.now
        x = self.x_of(at)
        p.setPen(QPen(QColor('#ff8f6b'), 2))
        p.drawLine(QPointF(x, 22), QPointF(x, 60))
        p.setPen(QPen(QColor(6, 26, 36, 200), 1.4))
        p.setBrush(QColor('#ffd38a'))
        p.drawEllipse(QPointF(x, 16), 8, 8)
        text = moment(self.when, True) if self.when else 'Arrastra el sol para volver atrás'
        p.setPen(ink())
        p.setFont(ciudad.font(12.5, 650 if self.when else 500))
        wide = p.fontMetrics().horizontalAdvance(text) + 6
        p.drawText(QRectF(x + 14 if x + 20 + wide < w else x - 16 - wide, 6, wide, 20), Qt.AlignmentFlag.AlignVCenter, text)

    def put(self, at, now=False):
        at = max(self.since + 1, at)
        self.when = 0.0 if at > time.time() - self.DAYS * 86400 / max(300, self.width()) * 5 else at
        self.update()
        self.moved.emit(self.when) if now else self.wait.start()

    def step(self, side):
        """Al cambio anterior o al siguiente."""
        here = self.when or time.time()
        found = [at for at, _a, _b in self.rows if (at < here - 1 if side < 0 else at > here + 1)]
        if side < 0:
            before = found[-1] - 1 if found else 0       # justo antes de que cambiara
            self.put(before or self.since + 1, True)
        elif len(found) > 1:
            self.put(found[1] - 1, True)
        else:
            self.put(time.time(), True)

    def mousePressEvent(self, event):
        if not self.since:
            return self.window_.remember_folder() if not self.root else None
        self.drag = True
        return self.put(self.at_x(event.position().x()))

    def mouseMoveEvent(self, event):
        if self.drag:
            self.put(self.at_x(event.position().x()))
        elif self.since:
            k = self.at_x(event.position().x())
            day = [r for r in self.rows if time.localtime(r[0])[:3] == time.localtime(k)[:3]]
            a, b = sum(r[1] for r in day), sum(r[2] for r in day)
            t = time.localtime(k)
            self.setToolTip(f'{t.tm_mday} {piezas.MONTHS[t.tm_mon - 1]}: ' + (f'{a} nuevos o cambiados, {b} quitados' if day else 'sin cambios'))

    def mouseReleaseEvent(self, _event):
        self.drag = False

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Left, Qt.Key.Key_Right):
            return self.step(-1 if event.key() == Qt.Key.Key_Left else 1)
        return super().keyPressEvent(event)


# ---------- mirar sin abrir ----------
class Mirada(QFrame):
    """Con la barra espaciadora: el archivo en grande, sin abrir ningún programa."""

    def __init__(self, window):
        super().__init__(window)
        self.window_, self.row, self.page, self.pages, self.player, self.full = window, None, 1, 0, None, None
        self.setObjectName('opaco')
        box = QVBoxLayout(self)
        box.setContentsMargins(18, 12, 18, 14)
        head = QHBoxLayout()
        self.title, self.more = label('', 'laminaTitulo'), label('', 'muted')
        head.addWidget(self.title)
        head.addWidget(self.more, 1)
        self.before, self.after = button('‹', lambda: self.turn(-1), 'Página anterior'), button('›', lambda: self.turn(1), 'Página siguiente')
        self.play = button('Pausa', self.pause)
        for b in (self.before, self.after, self.play, button('Abrir', lambda: self.window_.open(self.row)), button('✕', self.shut, 'Cerrar (Esc)')):
            head.addWidget(b)
        box.addLayout(head)
        self.body = QStackedLayout()
        self.image = label()
        self.image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.text = QPlainTextEdit(readOnly=True)
        self.body.addWidget(self.image)
        self.body.addWidget(self.text)
        box.addLayout(self.body, 1)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        for w in (self.text, self):
            w.installEventFilter(self)
        self.hide()

    def show_row(self, row):
        self.silence()
        self.row, self.page, self.pages, self.full = row, 1, 0, None
        kind = kind_of(row)[0]
        self.title.setText(self.title.fontMetrics().elidedText(row.name, Qt.TextElideMode.ElideMiddle, max(160, self.window_.width() // 2)))
        self.more.setText(('' if row.folder else motor.size(row.size) + ', ') + moment(row.mtime, True))
        for b in (self.before, self.after, self.play):
            b.hide()
        self.image.setPixmap(piezas.picture(row, 128, self.devicePixelRatioF()))
        self.body.setCurrentIndex(0)
        self.setGeometry(self.window_.rect().adjusted(28, 28, -28, -28))
        self.show()
        self.raise_()
        self.setFocus()
        if kind == 'imagen':
            behind(self, lambda: self.read_image(row.real), lambda i: self.got(row, i))
        elif kind == 'pdf':
            behind(self, lambda: piezas.pdf_pages(row.real), lambda n: self.counted(row, n))
            self.draw_page()
        elif kind in ('video', 'musica'):
            self.sound(row, kind)
        else:
            behind(self, lambda: self.read_text(row, kind), lambda t: self.wrote(row, t))

    def read_image(self, path):
        reader = QImageReader(path)
        reader.setDecideFormatFromContent(True)
        reader.setAutoTransform(True)
        full = reader.size()
        if full.isValid() and max(full.width(), full.height()) > 3000:
            reader.setScaledSize(full.scaled(3000, 3000, Qt.AspectRatioMode.KeepAspectRatio))
        return reader.read(), (full.width(), full.height())

    def got(self, row, value):
        if row is not self.row or isinstance(value, Exception):
            return
        self.full, (w, h) = value
        if w > 0:
            self.more.setText(f'{w} × {h}, {motor.size(row.size)}, {moment(row.mtime, True)}')
        self.fit()

    def fit(self):
        if self.full is not None and not self.full.isNull():
            ratio = self.devicePixelRatioF()
            room = self.image.size() * ratio
            shown = self.full.scaled(room, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation) if self.full.width() > room.width() or self.full.height() > room.height() else self.full
            pm = QPixmap.fromImage(shown)
            pm.setDevicePixelRatio(ratio)
            self.image.setPixmap(pm)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit()

    def counted(self, row, n):
        if row is self.row and isinstance(n, int) and n > 1:
            self.pages = n
            self.before.show()
            self.after.show()
            self.more.setText(f'Página {self.page} de {n}')

    def draw_page(self):
        row, page, side = self.row, self.page, round(max(self.window_.height(), 700) * self.devicePixelRatioF())
        behind(self, lambda: piezas.pdf_page(row.real, page, side), lambda i: row is self.row and page == self.page and isinstance(i, QImage) and (setattr(self, 'full', i), self.fit()))

    def turn(self, step):
        page = min(max(1, self.page + step), self.pages or 1)
        if page != self.page:
            self.page = page
            self.more.setText(f'Página {page} de {self.pages}')
            self.draw_page()

    def read_text(self, row, kind):
        if row.folder:
            rows = piezas.ordered(piezas.read_folder(row.path))
            return '\n'.join(('▸ ' if r.folder else '   ') + r.name for r in rows[:400]) or 'Está vacía.'
        if kind == 'paquete':
            done = subprocess.run(['bsdtar', '-tf', row.real], capture_output=True, text=True, timeout=15, stdin=subprocess.DEVNULL, errors='replace')
            return done.stdout[:60000] or None
        if row.name.lower().endswith(('.docx', '.odt', '.xlsx', '.pptx')):
            import nimbo_capacidades
            return str(nimbo_capacidades.office(Path(row.real)))[:200000]
        with open(row.real, 'rb') as f:
            data = f.read(300_000)
        if b'\0' in data[:8000]:
            return None
        return data.decode('utf-8', 'replace') + ('\n…' if row.size > len(data) else '')

    def wrote(self, row, text):
        if row is self.row and isinstance(text, str):
            self.text.setPlainText(text)
            self.body.setCurrentIndex(1)

    def sound(self, row, kind):
        from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer
        from PyQt6.QtMultimediaWidgets import QVideoWidget
        self.player, self.out = QMediaPlayer(self), QAudioOutput(self)
        self.player.setAudioOutput(self.out)
        if kind == 'video':
            self.film = QVideoWidget()
            self.body.addWidget(self.film)
            self.body.setCurrentWidget(self.film)
            self.player.setVideoOutput(self.film)
        self.player.setSource(QUrl.fromLocalFile(row.real))
        self.player.play()
        self.play.setText('Pausa')
        self.play.show()

    def pause(self):
        from PyQt6.QtMultimedia import QMediaPlayer
        going = self.player and self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState
        if self.player:
            self.player.pause() if going else self.player.play()
            self.play.setText('Seguir' if going else 'Pausa')

    def silence(self):
        if self.player:
            self.player.stop()
            self.player.deleteLater()
            self.out.deleteLater()
            self.player = None
        film = getattr(self, 'film', None)
        if film is not None:
            self.body.removeWidget(film)
            film.deleteLater()
            self.film = None

    def shut(self):
        self.silence()
        self.hide()
        self.window_.view.setFocus()

    def eventFilter(self, w, event):
        if event.type() == QEvent.Type.KeyPress:
            key = event.key()
            if key in (Qt.Key.Key_Escape, Qt.Key.Key_Space):
                self.shut()
                return True
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                row = self.row
                self.shut()
                self.window_.open(row)
                return True
            if key in (Qt.Key.Key_Left, Qt.Key.Key_Right):
                self.window_.look_next(-1 if key == Qt.Key.Key_Left else 1)
                return True
            if key in (Qt.Key.Key_PageUp, Qt.Key.Key_PageDown) and self.pages:
                self.turn(-1 if key == Qt.Key.Key_PageUp else 1)
                return True
        return super().eventFilter(w, event)


# ---------- la ficha ----------
class Ficha(QFrame):
    """A la derecha: qué es, de dónde salió y sus versiones de antes."""

    def __init__(self, window):
        super().__init__()
        self.window_, self.mark = window, None
        self.setObjectName('card')
        self.setFixedWidth(270)
        out = QVBoxLayout(self)
        out.setContentsMargins(14, 12, 6, 12)
        area, self.box = column((0, 0, 8, 0), 8)
        out.addWidget(area)

    def clean(self):
        while self.box.count():
            item = self.box.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()

    def show_rows(self, rows):
        mark = [(r.path, r.mtime, r.size) for r in rows]
        if mark == self.mark:
            return
        self.mark = mark
        self.clean()
        add = self.box.addWidget
        if not rows:
            add(label('Elige algo para ver qué es, de dónde salió y cómo estaba antes.', 'muted', True))
            return self.box.addStretch()
        row = rows[0]
        pic = label()
        pic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mini = minis.get(row) if len(rows) == 1 else None
        ratio = self.devicePixelRatioF()
        if mini is not None:
            pm = mini.scaled(round(220 * ratio), round(170 * ratio), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            pm.setDevicePixelRatio(ratio)
        else:
            pm = piezas.picture(row, 96, ratio)
        pic.setPixmap(pm)
        add(pic)
        add(label(row.name if len(rows) == 1 else f'{len(rows)} cosas elegidas', 'laminaTitulo', True))
        self.facts = label('', 'muted', True)
        add(self.facts)
        if len(rows) == 1 and not row.folder:
            self.facts.setText(f'{kind_of(row)[2]}, {motor.size(row.size)}\n{moment(row.mtime, True)}')
        else:
            self.facts.setText('Contando…')
            halt = mark
            behind(self, lambda: motor.weigh([r.real for r in rows], lambda: self.mark is not halt), lambda v: self.mark is halt and self.facts.setText(self.count(row, rows, v)))
        if len(rows) > 1 or row.old:
            return self.box.addStretch()
        thread = [] if row.folder else hilo.tell(row.path)
        said = origen.tell(row.path, any(r['kind'] == 'web' for r in thread))
        if said:
            add(label(said, '', True))
        made = origen.made.get(row.path)
        if made and made.get('conv'):
            add(button('Seguir esa conversación', lambda: casa.hub_call('Charla', made['conv']), 'Abrir la conversación de la que salió'))
        for r in thread[:3]:
            add(label(f'{hilo.said(r)} {moment(r["at"], True)}.', '', True))
            names = {'web': 'Volver a esa web', 'correo': 'Abrir ese correo', 'charla': 'Seguir esa conversación', 'archivo': 'Ver el original'}
            if r['ref'] and r['kind'] in names:
                add(button(names[r['kind']], lambda r=r: self.follow(r)))
            others = hilo.same(r, row.path)
            if others:
                add(button(f'Lo demás de ahí  {len(others)}', lambda o=others: self.others(o), 'Otros archivos que salieron del mismo sitio'))
        if not row.folder and self.window_.kind == 'dir':
            spot = QVBoxLayout()
            holder = QWidget()
            holder.setLayout(spot)
            spot.setContentsMargins(0, 4, 0, 0)
            spot.setSpacing(6)
            add(holder)
            behind(self, lambda: self.versions(row.path), lambda v: self.mark is mark and not isinstance(v, Exception) and self.list_versions(spot, row, v))
        self.box.addStretch()
        return None

    def follow(self, r):
        """Tirar del hilo: a la web, al correo, a la conversación o al original."""
        if r['kind'] == 'web':
            casa.run(['/usr/bin/python', casa.HERE / 'navegador.py', r['ref']])
        elif r['kind'] == 'correo':
            casa.run(['/usr/bin/python', casa.HERE / 'correo.py', '--orden', json.dumps({'abre': r['ref']})])
        elif r['kind'] == 'charla':
            casa.hub_call('Charla', r['ref'])
        elif os.path.exists(r['ref']):
            casa.open_path(r['ref'])
        else:
            self.window_.say('El original ya no está en su sitio.')

    def others(self, paths):
        menu = QMenu(self)
        for p in paths[:20]:
            menu.addAction(os.path.basename(p), lambda p=p: casa.show_in_folder(p))
        menu.exec(QCursor.pos())

    @staticmethod
    def count(row, rows, value):
        if isinstance(value, Exception):
            return ''
        n, size = value
        return f'{n} archivo{"s" * (n != 1)}, {motor.size(size)}' + (f'\n{moment(row.mtime, True)}' if len(rows) == 1 else '')

    @staticmethod
    def versions(path):
        import nimbo_tiempo
        return nimbo_tiempo.versions(path)[:12]

    def list_versions(self, spot, row, rows):
        if not rows:
            return
        spot.addWidget(label('Cómo estaba antes', 'eyebrow'))
        for v in rows:
            line = QHBoxLayout()
            line.setSpacing(4)
            text = label(f'{moment(v.get("mtime") or v["at"], True)}\n{v["de"].split(" · ")[0]}, {motor.size(v["bytes"])}', 'muted')
            line.addWidget(text, 1)
            line.addWidget(button('Ver', lambda v=v: self.window_.look_old(row, v), 'Mirarla sin tocar nada'))
            line.addWidget(button('Traer', lambda v=v: self.window_.bring_version(row, v), 'La deja al lado; la de ahora no se toca'))
            spot.addLayout(line)


# ---------- preguntas ----------
def ask(window, title, text, options):
    """Una pregunta con sus botones. Devuelve la clave elegida o ''. options: [(clave, texto, tipo)]."""
    d = QDialog(window)
    d.setWindowTitle(title)
    d.setStyleSheet(vitral.sheet())
    box = QVBoxLayout(d)
    box.setContentsMargins(22, 18, 22, 18)
    box.setSpacing(12)
    box.addWidget(label(title, 'laminaTitulo', True))
    body = label(text, '', True)
    body.setMinimumWidth(380)
    box.addWidget(body)
    row, got = QHBoxLayout(), ['']
    row.addStretch()
    for key, words, name in options:
        b = button(words, lambda k=key: (got.__setitem__(0, k), d.accept()), name=name)
        row.addWidget(b)
    box.addLayout(row)
    d.exec()
    return got[0]


class Nombres(QDialog):
    """Cambiar el nombre a varios, viendo cómo quedan."""

    def __init__(self, window, paths):
        super().__init__(window)
        self.paths = paths
        self.setWindowTitle('Cambiar varios nombres')
        self.setStyleSheet(vitral.sheet())
        box = QVBoxLayout(self)
        box.setContentsMargins(22, 18, 22, 18)
        box.setSpacing(9)
        box.addWidget(label(f'Cambiar {len(paths)} nombres', 'laminaTitulo'))
        self.fields = {}
        for key, title, value in (('molde', 'Cómo se llaman. {nombre} es el de ahora, {n} los numera y {fecha} pone el día', '{nombre}'), ('busca', 'Cambiar esto del nombre', ''), ('pone', 'Por esto', '')):
            box.addWidget(label(title, 'muted', True))
            self.fields[key] = QLineEdit(value)
            self.fields[key].setAccessibleName(title)
            self.fields[key].textChanged.connect(self.show_names)
            box.addWidget(self.fields[key])
        self.sample = QPlainTextEdit(readOnly=True)
        self.sample.setMinimumSize(460, 170)
        self.sample.setAccessibleName('Cómo quedarán')
        box.addWidget(self.sample)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(button('Dejarlo', self.reject, name=''))
        row.addWidget(button('Cambiar nombres', self.accept, name='primary'))
        box.addLayout(row)
        self.show_names()

    def names(self):
        f = self.fields
        return motor.names_for(self.paths, f['molde'].text(), f['busca'].text(), f['pone'].text())

    def show_names(self):
        self.sample.setPlainText('\n'.join(f'{Path(p).name}   →   {n}' for p, n in self.names()[:200]))


# ---------- la ventana ----------
class Ventana(QWidget):
    def __init__(self, shell, place=None, pick=()):
        super().__init__()
        self.shell, self.tabs, self.kind, self.at, self.hidden, self.obras, self.busca = shell, [], 'dir', str(HOME), False, [], None
        self.loading, self.want, self.then_when, self.name_it = 0, list(pick), 0.0, ''
        self.setWindowTitle('Archivos')
        self.setAcceptDrops(False)
        self.resize(1080, 680)
        self.setMinimumSize(420, 340)
        self.setObjectName('archivos')
        self.setStyleSheet(vitral.sheet())
        root = QHBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 10)
        root.setSpacing(12)
        self.rail = QFrame()
        self.rail.setFixedWidth(196)
        side = QVBoxLayout(self.rail)
        side.setContentsMargins(0, 0, 0, 0)
        area, self.places = column((0, 0, 6, 0), 3)
        side.addWidget(area, 1)
        self.city = Sitio(self, 'Dáselo a la ciudad', 'ciudad:', '#ff8f6b', 'ciudad', 'Suelta algo y di qué hacer')
        self.city.clicked.connect(lambda: self.to_city([r.real for r in self.view.picked()]))
        side.addWidget(self.city)
        root.addWidget(self.rail)
        main = QVBoxLayout()
        main.setSpacing(8)
        root.addLayout(main, 1)
        self.bar = QTabBar()
        self.bar.setTabsClosable(True)
        self.bar.setMovable(True)
        self.bar.setExpanding(False)
        self.bar.setDrawBase(False)
        self.bar.currentChanged.connect(self.tab_changed)
        self.bar.tabCloseRequested.connect(self.close_tab)
        self.bar.tabMoved.connect(lambda a, b: self.tabs.insert(b, self.tabs.pop(a)))
        self.bar.hide()
        main.addWidget(self.bar)
        top = QHBoxLayout()
        top.setSpacing(4)
        self.b_back, self.b_forth, self.b_up = button('‹', self.back, 'Atrás (Alt+←)'), button('›', self.forth, 'Adelante (Alt+→)'), button('↑', self.up, 'Subir una carpeta (Retroceso)')
        for b in (self.b_back, self.b_forth, self.b_up):
            b.setStyleSheet('font-size:18px;padding:2px 9px;')
            top.addWidget(b)
        self.crumbs = Migas(self)
        top.addWidget(self.crumbs, 1)
        self.find = QLineEdit()
        self.find.setPlaceholderText('Buscar aquí')
        self.find.setToolTip('Por nombre y por lo que pone dentro, también en PDF y documentos (Ctrl+F)')
        self.find.setAccessibleName('Buscar en esta carpeta')
        self.find.setClearButtonEnabled(True)
        self.find.setFixedWidth(190)
        self.find_wait = QTimer(self, singleShot=True, interval=380)
        self.find_wait.timeout.connect(self.search)
        self.find.textChanged.connect(lambda t: self.find_wait.start() if len(t.strip()) > 1 else self.end_search() if not t else None)
        self.find.returnPressed.connect(self.search)
        self.find.installEventFilter(self)
        top.addWidget(self.find)
        self.b_shape = button('Lista', self.flip, 'Ver en lista o en vidrios (Ctrl+1, Ctrl+2)')
        self.b_time = button('Tiempo', self.toggle_time, 'Cómo estaba esta carpeta otros días (F8)', check=True)
        self.b_info = button('Ficha', self.toggle_card, 'Qué es, de dónde salió y sus versiones (F11)', check=True)
        self.b_more = button('⋯', lambda: self.more_menu(self.b_more.mapToGlobal(self.b_more.rect().bottomLeft())), 'Más')
        for b in (self.b_shape, self.b_time, self.b_info, self.b_more):
            top.addWidget(b)
        main.addLayout(top)
        self.band = QFrame()
        self.band.setObjectName('card')
        line = QHBoxLayout(self.band)
        line.setContentsMargins(14, 6, 8, 6)
        self.band_text = label('', '', True)
        line.addWidget(self.band_text, 1)
        self.band_buttons = QHBoxLayout()
        line.addLayout(self.band_buttons)
        self.band.hide()
        main.addWidget(self.band)
        self.head = QWidget()
        cells = QHBoxLayout(self.head)
        cells.setContentsMargins(34, 0, 16, 0)
        cells.setSpacing(0)
        self.columns = {}
        for key, text in (('nombre', 'Nombre'), ('fecha', 'Cambiado'), ('tamano', 'Tamaño'), ('tipo', 'Tipo')):
            b = button(text, lambda k=key: self.sort_by(k), 'Ordenar por ' + text.lower())
            b.setStyleSheet('text-align:left;padding:4px 6px;' if key != 'tamano' else 'text-align:right;padding:4px 6px;')
            cells.addWidget(b, 1 if key == 'nombre' else 0)
            self.columns[key] = b
        middle = QHBoxLayout()
        middle.setSpacing(10)
        self.pile_box = QWidget()
        self.pile = QVBoxLayout(self.pile_box)
        self.pile.setContentsMargins(0, 0, 0, 0)
        self.pile.setSpacing(2)
        self.pile.addWidget(self.head)
        self.view = Vista(self)
        self.view.model_.renamed.connect(self.rename)
        self.view.selectionModel().selectionChanged.connect(lambda *_: self.count_soon.start())
        self.nothing = label('', 'muted', True)
        self.nothing.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.nothing.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self.pile.addWidget(self.view, 1)
        self.nothing.setParent(self.view.viewport())
        self.nothing.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        middle.addWidget(self.pile_box, 1)
        self.card = Ficha(self)
        middle.addWidget(self.card)
        main.addLayout(middle, 1)
        self.tide = Marea(self)
        self.tide.moved.connect(self.time_to)
        self.tide.hide()
        main.addWidget(self.tide)
        foot = QHBoxLayout()
        self.status, self.space = label('', 'muted'), label('', 'muted')
        foot.addWidget(self.status, 1)
        foot.addWidget(self.space)
        main.addLayout(foot)
        self.count_soon = QTimer(self, singleShot=True, interval=60)
        self.count_soon.timeout.connect(self.count)
        self.aviso, self.mirada = Aviso(self), Mirada(self)
        vitral.clear_bars(self)
        self.watch, self.stir = QFileSystemWatcher(self), QTimer(self, singleShot=True, interval=260)
        self.watch.directoryChanged.connect(lambda _: self.stir.start())
        self.stir.timeout.connect(self.refresh)
        self.disks, self.disk_timer = None, QTimer(self, interval=4000)
        self.disk_timer.timeout.connect(self.look_disks)
        self.keys()
        self.fill_places()
        s = cuts()
        self.card_on = s.value('ficha', True, bool)
        self.new_tab(place or str(HOME))
        self.look_disks()

    # ----- teclado -----
    def keys(self):
        for keys, fn in ((('Alt+Left', 'Back'), self.back), (('Alt+Right', 'Forward'), self.forth), (('Alt+Up',), self.up), (('Ctrl+L',), self.crumbs.write), (('Ctrl+F',), lambda: (self.find.setFocus(), self.find.selectAll())), (('F5', 'Ctrl+R'), self.refresh),
                         (('Ctrl+H',), self.toggle_hidden), (('Ctrl+T',), lambda: self.new_tab(self.folder() or str(HOME))), (('Ctrl+W',), lambda: self.close_tab(self.bar.currentIndex())), (('Ctrl+N', 'F3'), lambda: self.shell.open(self.folder() or str(HOME))),
                         (('Ctrl+Tab',), lambda: self.bar.setCurrentIndex((self.bar.currentIndex() + 1) % max(1, self.bar.count()))), (('Ctrl+1',), lambda: self.shape(True)), (('Ctrl+2',), lambda: self.shape(False)), (('Ctrl++', 'Ctrl+='), lambda: self.zoom(1)), (('Ctrl+-',), lambda: self.zoom(-1)),
                         (('Ctrl+Z',), self.undo), (('Ctrl+Shift+N', 'F10'), self.new_folder), (('Ctrl+Home', 'Alt+Home'), lambda: self.go(str(HOME))), (('F11',), self.toggle_card), (('F8',), self.toggle_time), (('F4', 'Shift+F4'), self.terminal), (('Ctrl+Q',), self.close)):
            act = QAction(self)
            act.setShortcuts([QKeySequence(k) for k in keys])
            act.triggered.connect(lambda _=False, f=fn: f())
            self.addAction(act)
        # Estas solo valen con la lista delante: al escribir en una casilla, copiar es copiar letras.
        for keys, fn in ((('Ctrl+C',), self.copy), (('Ctrl+X',), lambda: self.copy(True)), (('Ctrl+V',), self.paste), (('Delete',), self.discard), (('Shift+Delete',), self.destroy), (('F2',), self.begin_rename), (('Ctrl+A',), self.view.selectAll), (('Ctrl+D',), self.duplicate),
                         (('Alt+Return', 'Ctrl+I'), self.toggle_card)):
            act = QAction(self.view)
            act.setShortcuts([QKeySequence(k) for k in keys])
            act.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            act.triggered.connect(lambda _=False, f=fn: f())
            self.view.addAction(act)

    def eventFilter(self, w, event):
        if w is self.find and event.type() == QEvent.Type.KeyPress and event.key() in (Qt.Key.Key_Escape, Qt.Key.Key_Down):
            if event.key() == Qt.Key.Key_Escape:
                self.find.clear()
            self.view.setFocus()
            return True
        return False

    def escape(self):
        if self.then_when:
            self.tide.put(time.time(), True)
        elif self.find.text():
            self.find.clear()
        else:
            self.view.clearSelection()

    # ----- fondo -----
    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        night, w, h = vitral.dark(), self.width(), self.height()
        p.fillRect(self.rect(), QColor('#10303f' if night else '#eef5f2'))
        hues = vitral_tono.shared().rows                 # los colores de lo que suena, si suena algo
        vitral_tono.backdrop(p, self.rect(), hues, night)
        colors = [hues[k % 4][0] for k in range(5)] if hues else ('#1fbf83', '#5a8df0', '#ff8f6b', '#f5b21d', '#9b6be0')
        lead = QPen(QColor(255, 255, 255, 16 if night else 150), 1)
        points = [QPointF(0, h), QPointF(0, h * .62), QPointF(w * .13, h * .74), QPointF(w * .10, h), QPointF(w * .30, h * .86), QPointF(w * .27, h), QPointF(w, 0), QPointF(w * .74, 0), QPointF(w * .86, h * .12), QPointF(w, h * .20), QPointF(w * .9, h * .3), QPointF(w, h * .42)]
        for k, tri in enumerate(((0, 1, 2), (0, 2, 3), (3, 2, 4), (3, 4, 5), (6, 7, 8), (6, 8, 9), (9, 8, 10), (9, 10, 11))):
            c = QColor(colors[k % 5])
            c.setAlpha(40 if night else 44)
            p.setPen(lead)
            p.setBrush(c)
            p.drawPolygon(QPolygonF([points[i] for i in tri]))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit()

    def fit(self):
        """En estrecho sobran primero la ficha y después los sitios."""
        w = self.width()
        self.rail.setVisible(w >= 640)
        self.card.setVisible(self.card_on and w >= 900)
        self.b_info.setChecked(self.card_on)
        self.b_info.setVisible(w >= 900)
        self.b_forth.setVisible(w >= 560)
        self.find.setFixedWidth(190 if w >= 900 else 130 if w >= 640 else 84)
        self.fit_head()
        self.nothing.setGeometry(self.view.viewport().rect().adjusted(20, 20, -20, -20))
        if self.aviso.isVisible():
            self.aviso.place()
        if self.mirada.isVisible():
            self.mirada.setGeometry(self.rect().adjusted(28, 28, -28, -28))

    def fit_head(self):
        when, size, kind = piezas.Pincel.columns(self.view.viewport().width() - 10)
        for key, wide in (('fecha', when), ('tamano', size), ('tipo', kind)):
            self.columns[key].setFixedWidth(max(1, wide))
            self.columns[key].setVisible(bool(wide))

    def showEvent(self, event):
        super().showEvent(event)
        self.disk_timer.start()
        QTimer.singleShot(0, lambda: sip.isdeleted(self) or self.fit())

    def hideEvent(self, event):
        self.disk_timer.stop()
        super().hideEvent(event)

    # ----- sitios -----
    def fill_places(self):
        while self.places.count():
            item = self.places.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        self.spots = []

        def spot(*args, **more):
            s = Sitio(self, *args, **more)
            s.clicked.connect(lambda _=False, p=s.path: self.go(p))
            self.places.addWidget(s)
            self.spots.append(s)
            return s
        for name, path, color in piezas.own_places():
            spot(name, path, color)
        spot('Recientes', 'recientes:', '#7cc4f0', 'reloj')
        spot('Papelera', 'papelera:', '#1fbf83', 'papelera', menu=lambda m: m.addAction('Vaciar la papelera…', self.empty_bin))
        mine = self.favourites()
        if mine:
            self.places.addWidget(label('Tuyos', 'eyebrow'))
            for path in mine:
                spot(Path(path).name or path, path, carpetas_color.color_of(path) or '#ee4f9b', menu=lambda m, p=path: m.addAction('Quitar de aquí', lambda: self.favourite(p, False)))
        if self.disks:
            self.places.addWidget(label('Discos', 'eyebrow'))
            for d in self.disks:
                extra = f'{motor.size(d["free"])} libres' if d['at'] else 'Toca para abrirlo'
                s = Sitio(self, d['name'], d['at'] or 'disco:' + d['dev'], '#f5b21d', 'disco', extra, menu=lambda m, d=d: d['at'] and m.addAction('Sacar sin peligro', lambda: self.eject(d)))
                s.clicked.connect(lambda _=False, d=d: self.go(d['at']) if d['at'] else self.mount(d))
                self.places.addWidget(s)
                self.spots.append(s)
        self.places.addStretch()
        self.light_spot()

    def light_spot(self):
        here = self.at if self.kind in ('dir', 'then') else {'trash': 'papelera:', 'recent': 'recientes:'}.get(self.kind, '')
        for s in self.spots:
            s.setChecked(s.path == here)

    def favourites(self):
        rows = cuts().value('tuyos')
        if rows is None:
            rows = [p for _n, p in piezas.dolphin_places()]
        return [r for r in ([rows] if isinstance(rows, str) else rows or []) if os.path.isdir(r)]

    def favourite(self, path, on=True):
        rows = [r for r in self.favourites() if r != path] + ([path] if on else [])
        cuts().setValue('tuyos', rows)
        for w in self.shell.windows:
            w.fill_places()

    def look_disks(self):
        def got(rows):
            if isinstance(rows, list) and rows != self.disks:
                changed = self.disks is None and not rows or [(d['dev'], d['at']) for d in rows] == [(d['dev'], d['at']) for d in self.disks or []]
                self.disks = rows
                if not changed:
                    self.fill_places()
        behind(self, piezas.drives, got, 'discos', 1)

    def mount(self, disk):
        self.aviso.say('Abriendo ' + disk['name'] + '…')
        behind(self, lambda: piezas.mount(disk['dev']), lambda at: self.aviso.say(str(at)) if isinstance(at, Exception) else (self.look_disks(), at and self.go(at)), 'discos', 1)

    def eject(self, disk):
        for w in self.shell.windows:                     # que no sea Archivos quien lo tenga ocupado
            if w.kind == 'dir' and motor.inside(w.at, disk['at']):
                w.go(str(HOME))
        behind(self, lambda: (os.sync(), piezas.mount(disk['dev'], False)), lambda r: (self.look_disks(), self.aviso.say(str(r) if isinstance(r, Exception) else f'Ya puedes desenchufar «{disk["name"]}».')), 'discos', 1)

    # ----- pestañas e ir -----
    def new_tab(self, place):
        self.tabs.append({'back': [], 'forth': [], 'place': None})
        self.bar.blockSignals(True)
        self.bar.addTab('')
        self.bar.setCurrentIndex(len(self.tabs) - 1)
        self.bar.blockSignals(False)
        self.bar.setVisible(len(self.tabs) > 1)
        self.go(place)

    def tab(self):
        return self.tabs[max(0, self.bar.currentIndex())]

    def tab_changed(self, k):
        if 0 <= k < len(self.tabs) and self.tabs[k]['place']:
            self.go(self.tabs[k]['place'], False)

    def close_tab(self, k):
        if len(self.tabs) < 2:
            return self.close()
        self.tabs.pop(k)
        self.bar.removeTab(k)
        self.bar.setVisible(len(self.tabs) > 1)
        return None

    def state(self):
        return {'titulo': self.windowTitle(), 'tabs': [t['place'] for t in self.tabs if t['place']], 'at': max(0, self.bar.currentIndex())}

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.ActivationChange and self.isActiveWindow():
            self.shell.last = self

    def on_view(self):
        rows, chosen = self.view.model_.rows, self.view.picked()
        name = lambda r: r.name + ('/' if r.folder else f', {motor.size(r.size)}') + (f', {moment(r.mtime, True)}' if r.mtime else '')      # noqa: E731
        return {'titulo': self.windowTitle(), 'sitio': self.at, 'texto': '\n'.join(name(r) for r in rows[:400]) + (f'\n… y {len(rows) - 400} más' if len(rows) > 400 else ''), 'seleccion': '\n'.join(r.path for r in chosen[:60])}

    def do(self, what):
        path = str(what.get('ruta', ''))
        if what.get('op') != 'ensenar' or not os.path.isabs(path) or not os.path.exists(path):
            return '!Ese archivo no existe.'
        self.go(path if os.path.isdir(path) else os.path.dirname(path), pick=() if os.path.isdir(path) else [path])
        return 'A la vista.'

    def folder(self):
        """La carpeta donde se puede guardar, o '' si lo que se ve no es una."""
        return self.at if self.kind == 'dir' else ''

    def go(self, place, note=True, pick=()):
        place = str(place)
        if place.startswith('file://'):
            place = QUrl(place).toLocalFile()
        if ':' in place and place.split(':')[0] in STRANGE:
            self.aviso.say('Conectando. Si pide un usuario y una clave, son los de la otra máquina.', seconds=30)
            return behind(self, lambda: far(place), lambda got: self.arrived(place, got), 'lejos', 2)
        if place in ('trash:/', 'trash:'):
            place = 'papelera:'
        kind = {'papelera:': 'trash', 'recientes:': 'recent'}.get(place, 'dir')
        if kind == 'dir':
            place = os.path.normpath(os.path.expanduser(place)) if place else str(HOME)
            if os.path.isfile(place):
                pick, place = [place], os.path.dirname(place)
            if not os.path.isdir(place):
                near = Path(place)
                while not near.is_dir():
                    near = near.parent
                self.aviso.say(f'«{Path(place).name}» ya no está. Te llevo a la carpeta más cercana.')
                place = str(near)
        self.stop_search()
        self.find.blockSignals(True)
        self.find.clear()
        self.find.blockSignals(False)
        t = self.tab()
        if note and t['place'] and t['place'] != place:
            t['back'] = [*t['back'], t['place']][-60:]
            t['forth'] = []
        from_ = t['place']
        t['place'] = place
        self.kind, self.at, self.then_when = kind, place, 0.0
        self.tide.when = 0.0
        if not pick and from_ and from_ != place and os.path.dirname(from_) == place:
            pick = [from_]                               # al subir, queda elegida la carpeta de la que vienes
        self.want = list(pick)
        name = {'trash': 'Papelera', 'recent': 'Recientes'}.get(kind) or ('Carpeta personal' if place == str(HOME) else Path(place).name or 'Disco del PC')
        self.bar.setTabText(self.bar.currentIndex(), name)
        self.setWindowTitle(name + ' - Archivos')
        self.crumbs.show_path(place if kind == 'dir' else '', name)
        self.b_back.setEnabled(bool(t['back']))
        self.b_forth.setEnabled(bool(t['forth']))
        self.b_up.setEnabled(kind == 'dir' and place != '/')
        old = self.watch.directories()
        if old:
            self.watch.removePaths(old)
        if kind == 'dir':
            self.watch.addPath(place)
        elif kind == 'trash':
            self.watch.addPaths([str(b / 'files') for b in motor.bins()])
        way = self.way()
        self.view.shape(way['vidrios'], way['lado'])
        self.b_shape.setText('Lista' if way['vidrios'] else 'Vidrios')
        self.b_time.setEnabled(kind == 'dir')
        if self.b_time.isChecked():
            self.tide.setVisible(kind == 'dir')
            if kind == 'dir':
                self.tide.load(place)
        self.view.model_.put([])
        self.view.verticalScrollBar().setValue(0)
        self.light_spot()
        self.set_band()
        self.refresh(True)
        return None

    def back(self):
        self.turn('back', 'forth')

    def forth(self):
        self.turn('forth', 'back')

    def turn(self, a, b):
        t = self.tab()
        if t[a]:
            t[b].append(t['place'])
            self.go(t[a].pop(), False)

    def up(self):
        if self.kind == 'dir' and self.at != '/':
            self.go(os.path.dirname(self.at))

    # ----- forma y orden -----
    def ways(self):
        try:
            return json.loads(cuts().value('formas') or '{}')
        except ValueError:
            return {}

    def way(self):
        """Cómo se ve esta carpeta: cada una recuerda lo suyo."""
        base = {'vidrios': True, 'lado': 88, 'orden': 'fecha' if self.kind in ('trash', 'recent') or self.at == self.shell.downloads else 'nombre', 'vuelta': False}
        rows = self.ways()
        return {**base, **rows.get('*', {}), **rows.get(self.at, {})}

    def set_way(self, **changes):
        rows = self.ways()
        rows[self.at] = {**rows.pop(self.at, {}), **changes}
        rows['*'] = {**rows.get('*', {}), **{k: v for k, v in changes.items() if k in ('vidrios', 'lado')}}
        while len(rows) > 200:
            rows.pop(next(k for k in rows if k != '*'))
        cuts().setValue('formas', json.dumps(rows))

    def size_to(self, key):
        """Pequeños, normales o grandes, de una vez."""
        self.set_way(lado=SIDES[key])
        self.shape(True)

    def recolor(self, paths, color):
        failed = carpetas_color.paint(paths, color)
        if failed:
            self.aviso.say('No ha sido posible: ' + '; '.join(failed[:3]) + '.')
        for w in self.shell.windows:
            for row in w.view.model_.rows:               # también lo encontrado al buscar, que no se vuelve a leer
                if row.path in paths and not row.old:
                    row.color = carpetas_color.color_of(row.path)
            w.view.viewport().update()
            w.fill_places()

    def shape(self, tiles):
        self.set_way(vidrios=tiles)
        keep = [r.path for r in self.view.picked()]
        self.view.shape(tiles, self.way()['lado'])
        self.b_shape.setText('Lista' if tiles else 'Vidrios')
        self.show_head()
        self.view.pick(keep)

    def flip(self):
        self.shape(not self.view.pen.tiles)

    def zoom(self, step):
        sizes = (56, 72, 88, 112, 144, 192)
        near = min(range(len(sizes)), key=lambda k: abs(sizes[k] - self.view.pen.side))
        side = sizes[min(max(0, near + step), len(sizes) - 1)]
        if not self.view.pen.tiles:
            return self.shape(True) if step > 0 else None
        self.set_way(lado=side)
        return self.view.shape(True, side)

    def show_head(self):
        self.head.setVisible(not self.view.pen.tiles and self.kind != 'search')
        way = self.way()
        for key, b in self.columns.items():
            b.setText({'nombre': 'Nombre', 'fecha': 'Cambiado' if self.kind != 'trash' else 'Tirado', 'tamano': 'Tamaño', 'tipo': 'Tipo'}[key] + ((' ↑' if way['vuelta'] else ' ↓') if way['orden'] == key else ''))
        self.fit_head()

    def sort_by(self, key):
        way = self.way()
        self.set_way(orden=key, vuelta=not way['vuelta'] if way['orden'] == key else False)
        self.refresh()

    def toggle_hidden(self):
        self.hidden = not self.hidden
        self.refresh()

    # ----- leer -----
    def refresh(self, fresh=False):
        if self.kind == 'search':
            return
        self.loading += 1
        turn, kind, at, hidden, when = self.loading, self.kind, self.at, self.hidden, self.then_when
        way = self.way()

        def read():
            rows = piezas.read_then(at, when) if when else piezas.read_folder(at, hidden) if kind == 'dir' else piezas.read_trash() if kind == 'trash' else piezas.read_recent()
            return rows if kind == 'recent' else piezas.ordered(rows, way['orden'], way['vuelta'])

        def got(rows):
            if turn != self.loading:
                return
            if isinstance(rows, Exception):
                gone = isinstance(rows, FileNotFoundError)
                if gone and kind == 'dir':
                    return self.go(os.path.dirname(at))
                self.view.model_.put([])
                self.nothing.setText('No tienes permiso para ver esta carpeta.' if isinstance(rows, PermissionError) else 'No se ha podido leer: ' + motor.plain(rows))
                return self.nothing.show()
            keep = self.want or [r.path for r in self.view.picked()]
            here = self.view.currentIndex().data(PATH)
            scroll = self.view.verticalScrollBar().value()
            if self.view.state() == QAbstractItemView.State.EditingState and not fresh:
                return self.stir.start()                 # no quitar la casilla mientras escribes
            self.view.model_.frozen = bool(when) or kind != 'dir'
            self.view.model_.put(rows)
            if keep:
                self.view.pick(keep, bool(self.want) or fresh)
                if here and not self.want:
                    k = next((k for k, r in enumerate(rows) if r.path == here), None)
                    if k is not None:
                        self.view.selectionModel().setCurrentIndex(self.view.model_.index(k), QItemSelectionModel.SelectionFlag.NoUpdate)
            if not fresh and not self.want:
                self.view.doItemsLayout()
                self.view.verticalScrollBar().setValue(scroll)
            self.want = []
            self.nothing.setText({'trash': 'La papelera está vacía.', 'recent': 'Aquí saldrá lo último que abras.'}.get(kind, 'Entonces no había nada aquí.' if when else 'Está vacía. Suelta algo aquí o pulsa Ctrl+Mayús+N para crear una carpeta.'))
            self.nothing.setVisible(not rows)
            self.show_head()
            self.count()
            if fresh and self.isActiveWindow() and not self.find.hasFocus():
                self.view.setFocus()
            if when:
                self.tell_then(rows)
            if self.name_it and [r.path for r in self.view.picked()] == [self.name_it]:
                self.name_it = ''
                self.view.setFocus()
                self.begin_rename()
            return None
        behind(self, read, got)

    def count(self):
        rows, picked = self.view.model_.rows, self.view.picked()
        n = len(rows)
        text = 'Nada' if not n else '1 cosa' if n == 1 else f'{n} cosas'
        if picked:
            size = sum(r.size for r in picked if not r.folder)
            text += f', {len(picked)} elegida{"s" * (len(picked) > 1)}' + (f' ({motor.size(size)})' if size else '')
        self.status.setText(text)
        with contextlib.suppress(OSError):
            self.space.setText(motor.size(shutil.disk_usage(self.at if self.kind == 'dir' else HOME).free) + ' libres')
        if self.card.isVisible():
            self.card.show_rows(picked)

    def set_band(self, text='', *buttons):
        while self.band_buttons.count():
            w = self.band_buttons.takeAt(0).widget()
            w.hide()
            w.deleteLater()
        if not text and self.kind == 'trash':
            text, buttons = 'Lo que tiras espera aquí hasta que lo devuelvas o la vacíes.', (button('Devolver a su sitio', self.give_back), button('Vaciar…', self.empty_bin))
        self.band_text.setText(text)
        for b in buttons:
            self.band_buttons.addWidget(b)
        self.band.setVisible(bool(text))

    # ----- buscar -----
    def search(self):
        text = self.find.text().strip()
        self.find_wait.stop()
        if len(text) < 2 or self.kind == 'search' and getattr(self, 'searched', '') == text:
            return
        self.stop_search()
        if self.kind != 'search':
            self.before = self.kind, self.at
        kind, at = self.before
        folder = at if kind == 'dir' else str(HOME)
        self.kind, self.searched, self.then_when = 'search', text, 0.0
        self.loading += 1
        turn = self.loading
        self.view.model_.put([])
        self.view.model_.frozen = True
        self.view.shape(False, self.view.pen.side)
        self.show_head()
        self.nothing.setText('Buscando…')
        self.nothing.show()
        self.tide.hide()

        relay = self.relay = Relevo(self)

        def found(rows):
            if turn == self.loading:
                self.nothing.hide()
                self.view.model_.add(rows)
                self.count_soon.start()
        relay.rows.connect(found)
        work = self.busca = piezas.Busca(folder, text, self.hidden, relay.rows.emit)

        def done(n):
            if turn == self.loading:
                n = len(self.view.model_.rows)
                self.nothing.setText(f'No hay nada con «{text}» en {short(folder)}.')
                self.nothing.setVisible(not n)
                self.set_band((f'{n} resultado{"s" * (n != 1)} de «{text}» en {short(folder)}' + ('. Hay más: afina la búsqueda.' if n >= 600 else '')) if n else '')
        self.set_band(f'Buscando «{text}» en {short(folder)}…')
        behind(self, work.run, done, 'buscar', 2)

    def stop_search(self):
        if self.busca:
            self.busca.halt()
            self.busca = None

    def end_search(self):
        self.stop_search()
        if self.kind == 'search':
            _kind, at = self.before
            self.go(at, False)

    # ----- tiempo -----
    def toggle_time(self):
        on = self.b_time.isChecked() if self.sender() is self.b_time else not self.b_time.isChecked()
        self.b_time.setChecked(on and self.kind in ('dir', 'search'))
        if self.kind == 'search':
            self.find.clear()
        self.tide.setVisible(self.b_time.isChecked())
        if self.b_time.isChecked():
            self.tide.load(self.at)
            self.tide.setFocus()
        elif self.then_when:
            self.tide.when = 0.0
            self.time_to(0.0)

    def time_to(self, when):
        self.then_when = when
        self.view.model_.frozen = bool(when)
        if not when:
            self.set_band()
        self.refresh()

    def tell_then(self, rows):
        gone, other = sum(r.state == 'borrado' for r in rows), sum(r.state == 'cambiado' for r in rows)
        parts = [f'{gone} que ya no {"está" if gone == 1 else "están"}'] * bool(gone) + [f'{other} que {"ha" if other == 1 else "han"} cambiado'] * bool(other)
        self.set_band(f'Así estaba el {moment(self.then_when, True).lower()}. ' + ('Hay ' + ' y '.join(parts) + '.' if parts else 'Todo sigue igual.'), button('Traer lo elegido', self.bring, 'A su sitio si está libre; si no, al lado. Lo de ahora no se toca'),
                      button('‹ Cambio anterior', lambda: self.tide.step(-1)), button('Siguiente ›', lambda: self.tide.step(1)), button('Volver a ahora', lambda: self.tide.put(time.time(), True)))

    def bring(self):
        import nimbo_marea as marea
        rows, when = self.view.picked(), self.then_when
        if not rows:
            return self.aviso.say('Elige primero qué quieres traer.')

        def work():
            made = []
            for r in rows:
                if r.old:
                    made.append(marea.bring(r.old))
                else:                                    # una carpeta: lo que falta de ella
                    todo = [r.path]
                    while todo:
                        folder = todo.pop()
                        files, folders = marea.then(folder, when)
                        todo += [os.path.join(folder, n) for n in folders]
                        made += [marea.bring(f) for f in files if not os.path.exists(f['path'])]
            motor.write_down('Traer ' + motor.tell([r.path for r in rows]) + ' de otro día', [['crear', '', m] for m in made])
            return made

        def done(made):
            if isinstance(made, Exception):
                return self.aviso.say(motor.plain(made))
            self.refresh()
            return self.aviso.say(f'He traído {len(made)} archivo{"s" * (len(made) != 1)}.' if made else 'Ya está todo: no faltaba nada.', 'Deshacer' if made else '', self.undo)
        return behind(self, work, done, 'obras', 2)

    def bring_version(self, row, version):
        import nimbo_tiempo

        def done(path):
            if isinstance(path, Exception):
                return self.aviso.say(motor.plain(path))
            motor.write_down(f'Traer otra versión de «{row.name}»', [['crear', '', str(path)]])
            self.want = [str(path)]
            self.refresh()
            return self.aviso.say('La tienes al lado, con la fecha en el nombre.', 'Deshacer', self.undo)
        behind(self, lambda: nimbo_tiempo.bring(row.path, version), done)

    def look_old(self, row, version):
        import nimbo_tiempo

        def work():
            if 'archivo' in version:
                return version['archivo']
            place = motor.STATE / 'miradas'
            place.mkdir(mode=0o700, parents=True, exist_ok=True)
            for f in place.iterdir():
                f.unlink()
            file = place / ('v' + Path(row.name).suffix)
            file.write_bytes(nimbo_tiempo.content(Path(row.path), version))
            return str(file)
        behind(self, work, lambda f: self.aviso.say(motor.plain(f)) if isinstance(f, Exception) else self.mirada.show_row(piezas.Fila(row.path, row.name, size=version['bytes'], mtime=version.get('mtime') or version['at'], old=version, real=f)))

    def remember_folder(self):
        import nimbo_marea as marea
        try:
            marea.add_root(self.at)
        except ValueError as error:
            return self.aviso.say(str(error))
        self.aviso.say('Desde hoy recuerdo cómo está esta carpeta cada día.')
        return behind(self, marea.scan, lambda _: self.tide.load(self.at), 'obras', 2)

    def toggle_card(self):
        self.card_on = not self.card_on
        cuts().setValue('ficha', self.card_on)
        self.fit()
        self.count()

    # ----- abrir -----
    def open_picked(self):
        rows = self.view.picked()
        if len(rows) > 8 and ask(self, f'¿Abrir {len(rows)} cosas a la vez?', 'Se abrirá una ventana por cada una.', (('', 'No', ''), ('si', 'Abrirlas', 'primary'))) != 'si':
            return
        for r in rows:
            self.open(r)

    def open(self, row):
        if row.old or self.then_when:
            if row.folder:
                when = self.then_when
                self.go(row.path) if os.path.isdir(row.path) else self.aviso.say('Esa carpeta ya no existe. Tráela para verla por dentro.')
                if os.path.isdir(row.path):
                    self.tide.when = when
                    self.time_to(when)
                return
            return self.mirada.show_row(row)
        if self.kind == 'trash':
            return self.mirada.show_row(row)
        if row.folder:
            return self.go(row.path)
        return self.launch(row.path)

    def arrived(self, place, got):
        if isinstance(got, Exception) or not got:
            said = str(got or '')
            return self.aviso.say('No se ha podido conectar con ' + place.split('@')[-1][:60] + ('. Falta su complemento.' if 'protocol' in said.lower() else '. Mira que esté encendido y en la misma red.'), seconds=12)
        self.aviso.hide()
        self.go(got)

    def connect_far(self):
        said, got = casa.ask(self, 'Conectar con otra máquina', 'Escribe su dirección. Por ejemplo: smb://servidor/carpeta, sftp://usuario@servidor o ftp://servidor', [('sitio', 'Dirección', '', False)], (('no', 'Cancelar', ''), ('si', 'Conectar', 'primary')))
        place = got['sitio'].strip()
        if said == 'si' and place:
            if place.split(':')[0] not in STRANGE or '://' not in place:
                return self.aviso.say('Esa dirección tiene que empezar por smb://, sftp:// o ftp://')
            self.go(place)

    def launch(self, path):
        def work():
            return subprocess.run(['gio', 'open', path], capture_output=True, text=True, timeout=20, start_new_session=True, stdin=subprocess.DEVNULL).returncode == 0
        behind(self, work, lambda ok: None if ok is True else self.open_with(path, True), 'abrir', 4)

    def apps_for(self, path):
        from gi.repository import Gio
        kind = Gio.content_type_guess(path, None)[0]
        with contextlib.suppress(Exception):
            kind = Gio.File.new_for_path(path).query_info('standard::content-type', 0, None).get_content_type()
        seen, rows = set(), []
        for a in [Gio.AppInfo.get_default_for_type(kind, False), *Gio.AppInfo.get_recommended_for_type(kind), *Gio.AppInfo.get_fallback_for_type(kind)]:
            if a and a.get_id() and a.get_id() not in seen:
                seen.add(a.get_id())
                rows.append(a)
        return kind, rows

    def open_with(self, path, missing=False):
        import conque
        kind, rows = self.apps_for(path)

        def done(ident, always):
            app = conque.info(ident) if ident else None
            if app:
                if always:
                    app.set_as_default_for_type(kind)
                self.start_app(app, [path])
        conque.pop(self, ('Nadie se encarga aún de ' if missing else '') + os.path.basename(path), [a.get_id().removesuffix('.desktop') for a in rows], done, always=True)

    def start_app(self, app, paths):
        file = app.get_filename()
        run(['gio', 'launch', file, *paths]) if file else None

    def look(self):
        rows = self.view.picked()
        if rows:
            self.mirada.show_row(rows[0])

    def look_next(self, step):
        rows = self.view.model_.rows
        k = next((k for k, r in enumerate(rows) if self.mirada.row and r.path == self.mirada.row.path), -1) + step
        if 0 <= k < len(rows):
            self.view.setCurrentIndex(self.view.model_.index(k))
            self.mirada.show_row(rows[k])

    def terminal(self):
        place = self.folder() or str(HOME)
        if not hub_call('Terminal', place):
            run(['/usr/bin/python', HERE / 'terminal.py', place])

    # ----- hacer -----
    def work(self, title, fn, done):
        """Una operación, con su barra. done recibe el resultado."""
        obra = Obra(title, fn)
        self.shell.obras.add(obra)

        def end(value):
            self.shell.obras.discard(obra)
            if not sip.isdeleted(self):
                done(value)
            self.shell.rest()
        self.aviso.follow(obra)
        obra.ended.connect(end)
        obra.start()

    def tell(self, result, good):
        if isinstance(result, Exception):
            return self.aviso.say(motor.plain(result), seconds=10)
        failed = result['fallos']
        text = ('Parado. ' if result.get('parado') else '') + (good if result['hechos'] else 'No se ha hecho nada.' if not failed else '')
        if failed:
            text = (text + ' ' if result['hechos'] else '') + ('No he podido con ' if result['hechos'] else 'No ha sido posible: ') + '; '.join(failed[:3]) + (f' y {len(failed) - 3} más' if len(failed) > 3 else '') + '.'
        return text and self.aviso.say(text, 'Deshacer' if result.get('id') else '', lambda i=result.get('id'): self.undo(i), 10 if failed else 7)

    def carry(self, paths, folder, moving=False):
        paths = [p for p in paths if motor.exists(p)]
        if moving:
            paths = [p for p in paths if os.path.realpath(os.path.dirname(p)) != os.path.realpath(folder)]
        if not paths:
            return
        same, policy = motor.clashes(paths, folder), 'dos'
        if same:
            both = all(os.path.isdir(p) for p in same)
            policy = ask(self, f'Ya hay {motor.tell(same)} en «{Path(folder).name or folder}»', 'Las carpetas se juntan; lo que se repita dentro va a la papelera.' if both else 'Si la cambias, la de antes va a la papelera y se puede deshacer.',
                         (('saltar', 'Dejar la que hay', ''), ('dos', 'Guardar las dos', ''), ('cambiar', 'Juntar' if both else 'Cambiarla', 'primary')))
            if not policy:
                return
        name, verb = Path(folder).name or folder, 'Mover' if moving else 'Copiar'

        def done(r):
            if isinstance(r, dict) and folder == self.at:
                self.want = r['puestos']
            self.refresh()
            n = r['hechos'] if isinstance(r, dict) else 0
            self.tell(r, f'{"Movida" if moving else "Copiada"}{"s" * (n != 1)} {n} cosa{"s" * (n != 1)} a «{name}».')
        self.work(f'{verb} {motor.tell(paths)} a «{name}»', lambda paso: motor.carry(paths, folder, moving, policy, paso), done)

    def copy(self, cut=False):
        rows = self.view.picked()
        if not rows:
            return
        cut = cut and self.kind == 'dir' and not self.then_when
        paths = [r.real for r in rows]
        if self.then_when and all(r.old for r in rows):  # del pasado se copia con su nombre, no con el de la pieza
            return self.aviso.say('Del pasado se trae, no se copia: usa «Traer lo elegido».')
        QApplication.clipboard().setMimeData(piezas.parcel(paths, cut))
        for w in self.shell.windows:
            w.view.model_.cut = set(paths) if cut else set()
            w.view.viewport().update()
        self.aviso.say(f'{motor.tell(paths)} para {"mover" if cut else "copiar"}: pégalo donde quieras.', seconds=3)

    def paste(self):
        folder, data = self.folder(), QApplication.clipboard().mimeData()
        if not folder:
            return self.aviso.say('Aquí no se puede pegar.')
        paths, cut = piezas.opened(data)
        if paths:
            self.carry(paths, folder, cut)
            if cut:
                QApplication.clipboard().clear()
                for w in self.shell.windows:
                    w.view.model_.cut = set()
            return None
        if data.hasImage():                              # una captura copiada se guarda como imagen
            target = str(motor.free_name(Path(folder) / time.strftime('Imagen %Y-%m-%d %H.%M.png')))
            if QImage(data.imageData()).save(target):
                motor.write_down('Pegar una imagen', [['crear', '', target]])
                self.want = [target]
                self.refresh()
        elif data.hasText() and data.text().strip():
            target = motor.free_name(Path(folder) / 'Texto pegado.txt')
            target.write_text(data.text())
            motor.write_down('Pegar un texto', [['crear', '', str(target)]])
            self.want = [str(target)]
            self.refresh()
        return None

    def discard(self, paths=None):
        if paths is None:
            if self.then_when or self.kind == 'trash':
                return self.destroy() if self.kind == 'trash' else None
            paths = [r.path for r in self.view.picked()]
        if not paths:
            return None
        k = self.view.currentIndex().row()

        def done(r):
            rows = [x.path for x in self.view.model_.rows if x.path not in set(paths)]
            self.want = rows[min(k, len(rows) - 1):][:1] if rows and self.kind != 'search' else []
            if self.kind == 'search':
                self.view.model_.put([x for x in self.view.model_.rows if os.path.lexists(x.path)])
            self.refresh()
            self.tell(r, f'{motor.tell(paths)} a la papelera.')
        return self.work('Tirar ' + motor.tell(paths), lambda _p: motor.discard(paths), done)

    def destroy(self):
        """Borrar del todo: siempre pregunta, y se lleva también lo que recordaba la marea."""
        rows = self.view.picked()
        if not rows or self.then_when:
            return
        n = motor.tell([r.name for r in rows])
        if ask(self, f'¿Borrar {n} para siempre?', 'No va a la papelera y no se puede deshacer. También se borran sus versiones de antes.', (('', 'No', ''), ('si', 'Borrar para siempre', 'danger'))) != 'si':
            return
        binned = self.kind == 'trash'
        paths = [r.path for r in rows]

        def work(_paso):
            import nimbo_marea as marea
            failed = []
            for p in paths:
                try:
                    where = motor.origin(p)[0] if binned else p
                    motor.purge(p if binned else motor.trash(p))
                    if where:
                        marea.forget(where)
                except (OSError, ValueError) as error:
                    failed.append(f'{Path(p).name}: {motor.plain(error)}')
            return {'hechos': len(paths) - len(failed), 'fallos': failed, 'id': 0}
        self.work('Borrar ' + n, work, lambda r: (self.refresh(), self.tell(r, f'{n}: borrado para siempre.')))

    def empty_bin(self):
        rows = motor.in_trash()
        if not rows:
            return self.aviso.say('La papelera ya está vacía.')
        if ask(self, f'¿Vaciar la papelera? Hay {len(rows)} cosa{"s" * (len(rows) != 1)}', 'No se puede deshacer. También se borran sus versiones de antes.', (('', 'No', ''), ('si', 'Vaciar', 'danger'))) != 'si':
            return None

        def work(paso):
            import nimbo_marea as marea
            failed = []
            for p in rows:
                paso.check()
                try:
                    where = motor.origin(p)[0]
                    motor.purge(p)
                    if where and not os.path.lexists(where):
                        marea.forget(where)
                except (OSError, ValueError) as error:
                    failed.append(f'{Path(p).name}: {motor.plain(error)}')
            return {'hechos': len(rows) - len(failed), 'fallos': failed, 'id': 0}
        return self.work('Vaciar la papelera', work, lambda r: (self.refresh(), self.tell(r, 'Papelera vacía.')))

    def give_back(self):
        paths = [r.path for r in self.view.picked()]
        if not paths:
            return self.aviso.say('Elige primero qué quieres devolver.')

        def work(_paso):
            made, failed = [], []
            for p in paths:
                try:
                    made.append(motor.restore(p))
                except (OSError, ValueError) as error:
                    failed.append(f'{Path(p).name}: {motor.plain(error)}')
            return {'hechos': len(made), 'fallos': failed, 'id': 0}
        return self.work('Devolver', work, lambda r: (self.refresh(), self.tell(r, 'Devuelto a su sitio.')))

    def undo(self, ident=None):
        def done(r):
            for w in self.shell.windows:
                w.refresh()
            if isinstance(r, Exception):
                return self.aviso.say(motor.plain(r))
            what, failed = r
            return self.aviso.say(f'Deshecho: {what[:1].lower() + what[1:]}.' if not failed else 'No he podido deshacerlo todo: ' + '; '.join(failed[:3]) + '.', seconds=9 if failed else 5)
        self.work('Deshacer', lambda _p: motor.undo(ident if isinstance(ident, int) and ident else None), done)

    def begin_rename(self):
        rows = self.view.picked()
        if self.kind not in ('dir', 'search') or self.then_when or not rows:
            return
        if len(rows) > 1:
            d = Nombres(self, [r.path for r in rows])
            if d.exec():
                try:
                    self.want = motor.call_them(d.names())
                    self.aviso.say(f'{len(rows)} nombres cambiados.', 'Deshacer', self.undo)
                except (OSError, ValueError) as error:
                    self.aviso.say(motor.plain(error))
                self.refresh()
            return
        index = self.view.selectionModel().selectedIndexes()[0]
        self.view.model_.frozen = False
        self.view.scrollTo(index)
        self.view.edit(index)

    def rename(self, path, name):
        try:
            new = motor.call_it(path, name)
        except (OSError, ValueError) as error:
            return self.aviso.say(motor.plain(error))
        if self.kind == 'search':
            row = next(r for r in self.view.model_.rows if r.path == path)
            row.path = row.real = new
            row.name = os.path.basename(new)
            return self.view.viewport().update()
        self.want = [new]
        QTimer.singleShot(0, self.refresh)
        return self.aviso.say(f'Ahora se llama «{Path(new).name}».', 'Deshacer', self.undo, 5)

    def make(self, fn, *args):
        """Crear algo y dejar el nombre listo para escribir."""
        if not self.folder() or self.then_when:
            return self.aviso.say('Aquí no se puede crear nada.')
        try:
            path = fn(self.folder(), *args)
        except (OSError, ValueError) as error:
            return self.aviso.say(motor.plain(error))
        self.want, self.name_it = [path], path
        self.refresh()
        return path

    def new_folder(self):
        self.make(motor.new_folder)

    def duplicate(self):
        rows = [r.path for r in self.view.picked()]
        if rows and self.folder():
            self.carry(rows, self.folder())

    def pack(self):
        paths = [r.path for r in self.view.picked()]
        self.work('Comprimir ' + motor.tell(paths), lambda _p: motor.pack(paths), lambda r: self.made(r, 'Comprimido'))

    def unpack(self, path):
        self.work(f'Extraer «{Path(path).name}»', lambda _p: motor.unpack(path), lambda r: self.made(r, 'Extraído'))

    def convert(self, paths, job):
        import nimbo_convertir as convertir
        fresh = []

        def go(paso):
            try:
                return convertir.convert(paths, job, paso, fresh)
            finally:                                     # si falla el tercero, los dos primeros también se pueden deshacer
                motor.write_down(f'Convertir {motor.tell(paths)}', [['crear', '', str(p)] for p in fresh])

        def done(got):
            self.want = [str(p) for p in fresh]
            self.refresh()
            bad = isinstance(got, Exception)
            text = (str(got) if isinstance(got, RuntimeError) and not isinstance(got, motor.Parado) else motor.plain(got)) if bad else f'Hecho: «{fresh[0].name}»' + (f' y {len(fresh) - 1} más' if len(fresh) > 1 else '')
            self.aviso.say(text[:1].upper() + text[1:] + '.' * (not text.endswith('.')), 'Deshacer' if fresh else '', self.undo, 12 if bad else 7)
        self.work('Convertir ' + motor.tell(paths), go, done)

    def convert_menu(self, menu, paths):
        import nimbo_convertir as convertir
        rows = convertir.offers(paths)
        if rows:
            into = menu.addMenu('Convertir a')
            for job, text in rows:
                into.addAction(text, lambda j=job: self.convert(paths, j))

    def made(self, path, word):
        if isinstance(path, Exception):
            return self.aviso.say(motor.plain(path))
        self.want = [path]
        self.refresh()
        return self.aviso.say(f'{word} en «{Path(path).name}».', 'Deshacer', self.undo)

    def to_city(self, paths, who=''):
        paths = [p for p in paths if os.path.exists(p)][:12]
        if not paths:
            return self.aviso.say('Elige o suelta algo, y dile a la ciudad qué hacer con ello.')
        return None if hub_call('Adjuntar', json.dumps(paths), who) else self.aviso.say('Ágora no está abierta ahora mismo.')

    def to_phone(self, path):
        import paloma
        try:
            paloma.offer(path)
            self.aviso.say('Listo: ábrelo en el mando del móvil y pulsa «Recoger». Espera una hora.')
        except (OSError, ValueError) as error:
            self.aviso.say(motor.plain(error))

    # ----- menús -----
    def pop(self, menu, at):
        """Sin salirse por abajo: en Wayland la ventana no sabe a qué altura de la pantalla está."""
        low = self.mapToGlobal(self.rect().bottomLeft()).y() - menu.sizeHint().height()
        at.setY(max(self.mapToGlobal(self.rect().topLeft()).y(), min(at.y(), low)))
        menu.exec(at)

    def menu(self, at):
        rows, menu = self.view.picked(), QMenu(self)
        add = menu.addAction
        if self.then_when:
            if rows:
                add('Mirar', self.look)
                add('Traer a hoy', self.bring)
                self.pop(menu, at)
            return
        if self.kind == 'trash':
            if rows:
                add('Devolver a su sitio', self.give_back)
                add('Mirar', self.look)
                menu.addSeparator()
                add('Borrar para siempre…', self.destroy)
            else:
                add('Vaciar la papelera…', self.empty_bin)
            self.pop(menu, at)
            return
        if not rows:
            if self.folder():
                new = menu.addMenu('Crear')
                new.addAction('Carpeta', self.new_folder)
                new.addAction('Documento de texto', lambda: self.make(motor.new_file))
                new.addAction('Nota', lambda: self.make(motor.new_file, 'Nota.md'))
                add('Pegar', self.paste).setEnabled(bool(QApplication.clipboard().mimeData().hasUrls() or QApplication.clipboard().mimeData().hasImage() or QApplication.clipboard().mimeData().hasText()))
                menu.addSeparator()
                add('Terminal aquí', self.terminal)
                add('Poner entre los tuyos', lambda: self.favourite(self.at))
                add('Pedir algo sobre esta carpeta', lambda: self.to_city([self.at]))
                menu.addSeparator()
            self.common(menu)
            self.pop(menu, at)
            return
        row, one, paths = rows[0], len(rows) == 1, [r.path for r in rows]
        add('Abrir', self.open_picked)
        if one and row.folder:
            add('Abrir en otra pestaña', lambda: self.new_tab(row.path))
            add('Abrir en otra ventana', lambda: self.shell.open(row.path))
        elif one:
            with_ = menu.addMenu('Abrir con')
            _kind, apps = self.apps_for(row.path)
            for a in apps[:12]:
                with_.addAction(a.get_name(), lambda a=a: self.start_app(a, paths))
            if not apps:
                with_.addAction('Elegir programa…', lambda: self.open_with(row.path))
        folders = [r.path for r in rows if r.folder]
        if folders:
            carpetas_color.menu(menu, folders, lambda c: self.recolor(folders, c))
        add('Mirar sin abrir', self.look)
        if self.kind != 'dir':
            add('Ir a su carpeta', lambda: self.go(os.path.dirname(row.path), pick=[row.path]))
        menu.addSeparator()
        ask_ = menu.addMenu('Pedir algo con esto')
        for text, who in (('A quien piensa ahora', ''), ('A Claude', 'claude'), ('A ChatGPT', 'gpt'), ('A la IA de este PC', 'local')):
            ask_.addAction(text, lambda w=who: self.to_city(paths, w))
        add('Compartir cerca…', lambda: casa.run(['/usr/bin/python', casa.HERE / 'cerca.py', *paths]))
        add('A la bandeja', lambda: casa.hub_call('Bandeja', json.dumps(paths)))
        if one and not row.folder:
            add('Mandar al móvil', lambda: self.to_phone(row.path))
        menu.addSeparator()
        add('Cortar', lambda: self.copy(True))
        add('Copiar', self.copy)
        if one and row.folder and QApplication.clipboard().mimeData().hasUrls():
            add('Pegar dentro', lambda: self.carry(*(lambda d: (d[0], row.path, d[1]))(piezas.opened(QApplication.clipboard().mimeData()))))
        add('Duplicar', self.duplicate).setEnabled(bool(self.folder()))
        add('Cambiar el nombre' if one else 'Cambiar los nombres…', self.begin_rename)
        menu.addSeparator()
        if not folders:
            self.convert_menu(menu, paths)
        add('Comprimir', self.pack)
        if one and row.name.lower().endswith(motor.PACKED):
            add('Extraer aquí', lambda: self.unpack(row.path))
        add('Copiar la ruta', lambda: QApplication.clipboard().setText('\n'.join(paths)))
        if one and row.folder:
            add('Poner entre los tuyos', lambda: self.favourite(row.path))
        menu.addSeparator()
        add('A la papelera', self.discard)
        self.pop(menu, at)

    def common(self, menu):
        sizes = menu.addMenu('Tamaño')
        for key, text in carpetas_color.SIZES:
            a = sizes.addAction(text, lambda k=key: self.size_to(k))
            a.setCheckable(True)
            a.setChecked(self.view.pen.tiles and self.view.pen.side == SIDES[key])
        sort, way = menu.addMenu('Ordenar por'), self.way()
        for key, text in (('nombre', 'Nombre'), ('fecha', 'Lo último primero'), ('tamano', 'Lo más grande primero'), ('tipo', 'Tipo')):
            a = sort.addAction(text, lambda k=key: self.sort_by(k))
            a.setCheckable(True)
            a.setChecked(way['orden'] == key)
        a = menu.addAction('Enseñar lo oculto', self.toggle_hidden)
        a.setCheckable(True)
        a.setChecked(self.hidden)

    def more_menu(self, at):
        menu = QMenu(self)
        last = motor.last()
        a = menu.addAction(f'Deshacer: {last["que"][:46]}' if last else 'Deshacer', self.undo)
        a.setEnabled(bool(last))
        menu.addSeparator()
        self.common(menu)
        menu.addSeparator()
        menu.addAction('Pestaña nueva', lambda: self.new_tab(self.folder() or str(HOME)))
        menu.addAction('Ventana nueva', lambda: self.shell.open(self.folder() or str(HOME)))
        menu.addAction('Terminal aquí', self.terminal)
        menu.addSeparator()
        menu.addAction('Memoria de carpetas…', self.tide_menu)
        menu.addAction('Conectar con otra máquina…', self.connect_far)
        menu.exec(at)

    def tide_menu(self):
        import nimbo_marea as marea
        n, size = marea.weight()
        on, rows = marea.settings()['activa'], marea.roots()
        got = ask(self, 'Memoria de carpetas', f'Cada diez minutos guarda lo que cambia en {", ".join(short(r) for r in rows) or "ninguna carpeta"}, durante treinta días. No sale de este PC.\n\nHay {n} versiones; las que ya no están ocupan como mucho {motor.size(size)}.' + ('' if on else '\n\nAhora está apagada.'),
                  (('olvidar', 'Olvidar esta carpeta', 'danger'), ('cambiar', 'Apagarla' if on else 'Encenderla', ''), ('', 'Cerrar', 'primary')))
        if got == 'cambiar':
            marea.configure(activa=not on)
            self.tide.load(self.at)
        elif got == 'olvidar' and self.kind == 'dir' and ask(self, f'¿Olvidar cómo estaba «{Path(self.at).name}»?', 'Se borran las versiones guardadas de lo que hay dentro. Tus archivos de ahora no se tocan. No se puede deshacer.', (('', 'No', ''), ('si', 'Olvidar', 'danger'))) == 'si':
            marea.configure(carpetas=[c for c in marea.settings()['carpetas'] if os.path.abspath(c) != self.at])
            behind(self, lambda: marea.forget(self.at), lambda _: self.tide.load(self.at), 'obras', 2)

    def closeEvent(self, event):
        hub_call('Rota', APP, json.dumps(self.state()))
        self.stop_search()
        self.mirada.silence()
        self.shell.gone(self)
        super().closeEvent(event)


class Relevo(QObject):
    rows = pyqtSignal(list)


# ---------- el programa ----------
@pyqtClassInfo('D-Bus Interface', 'org.freedesktop.FileManager1')
class Puerta(QObject):
    def __init__(self, shell):
        super().__init__()
        self.shell = shell

    @pyqtSlot('QStringList', str)
    def ShowFolders(self, uris, _startup):
        for u in uris[:6]:
            self.shell.open(u)

    @pyqtSlot('QStringList', str)
    def ShowItems(self, uris, _startup):
        rows = {}
        for u in uris:
            path = QUrl(u).toLocalFile() if u.startswith('file:') else u
            rows.setdefault(os.path.dirname(path), []).append(path)
        for folder, items in list(rows.items())[:6]:
            self.shell.open(folder, items)

    @pyqtSlot('QStringList', str)
    def ShowItemProperties(self, uris, startup):
        self.ShowItems(uris, startup)


@pyqtClassInfo('D-Bus Interface', APP)
class Mando(QObject):
    def __init__(self, shell):
        super().__init__()
        self.shell = shell

    def facing(self, title):
        rows = self.shell.windows
        named = [w for w in rows if title and w.windowTitle() and w.windowTitle() in title]
        last = getattr(self.shell, 'last', None)
        return last if last in (named or rows) else next(iter(named or rows[::-1]), None)

    @pyqtSlot(str, result=str)
    def Mirar(self, title):
        w = self.facing(title)
        return json.dumps(w.on_view() if w else {})

    @pyqtSlot(str, result=str)
    def Hacer(self, text):
        try:
            what = json.loads(text)
            w = self.facing(str(what.get('titulo', '')))
            return w.do(what) if w else '!Ya no hay ninguna ventana.'
        except (ValueError, TypeError, AttributeError):
            return '!No he entendido eso.'

    @pyqtSlot(result=str)
    def Estado(self):
        """Qué carpetas hay abiertas, para las mesas."""
        return json.dumps([w.state() for w in self.shell.windows])

    @pyqtSlot(str)
    def Montar(self, text):
        with contextlib.suppress(ValueError, TypeError, AttributeError):
            for row in json.loads(text)[:8]:
                self.shell.mount(row)

    @pyqtSlot('QStringList')
    def Abrir(self, places):
        for p in places or [str(HOME)]:
            self.shell.open(p)


class Programa(QObject):
    def __init__(self, app):
        super().__init__()
        global minis, origen
        minis, origen = piezas.Minis(), piezas.Origen()
        self.app, self.windows, self.obras = app, [], set()
        self.downloads = next((p for n, p, _c in piezas.own_places() if n == 'Descargas'), '')
        self.nap = QTimer(self, singleShot=True, interval=25000)
        self.nap.timeout.connect(self.leave)
        bus = QDBusConnection.sessionBus()
        self.doors = Puerta(self), Mando(self)
        bus.registerObject('/org/freedesktop/FileManager1', self.doors[0], QDBusConnection.RegisterOption.ExportAllSlots)
        bus.registerObject('/Archivos', self.doors[1], QDBusConnection.RegisterOption.ExportAllSlots)
        self.owner = bus.registerService(APP)
        bus.registerService('org.freedesktop.FileManager1')
        QTimer.singleShot(1200, self.learn)
        self.hour = vitral.hour()
        self.clock = QTimer(self, interval=60000)
        self.clock.timeout.connect(self.dress)
        self.clock.start()

    def learn(self):
        behind(self, origen.load, lambda _: QTimer.singleShot(120000, self.learn), 'origen', 1)

    def dress(self):
        if vitral.hour() != self.hour:
            self.hour = vitral.hour()
            vitral.paint(self.app)
            for w in self.windows:
                w.setStyleSheet(vitral.sheet())
                w.update()

    def open(self, place=None, pick=()):
        self.nap.stop()
        w = Ventana(self, place, pick)
        if pick:
            w.want = list(pick)
        self.windows.append(w)
        w.show()
        w.activateWindow()
        return w

    def mount(self, row):
        places = [str(p) for p in row.get('tabs', [])][:30] or [str(HOME)]
        w = self.open(places[0])
        for p in places[1:]:
            w.new_tab(p)
        at = row.get('at', 0)
        w.bar.setCurrentIndex(at if isinstance(at, int) and 0 <= at < w.bar.count() else 0)

    def gone(self, window):
        if window in self.windows:
            self.windows.remove(window)
            window.deleteLater()
        self.rest()

    def rest(self):
        """Sin ventanas y sin nada a medias, se apaga al rato."""
        if not self.windows and not self.obras:
            self.nap.start()

    def leave(self):
        if not self.windows and not self.obras:
            self.app.quit()


def main():
    mount = sys.argv[sys.argv.index('--montar') + 1] if '--montar' in sys.argv[:-1] else ''
    places = [a for a in sys.argv[1:] if a not in ('--servicio', '--montar') and a != mount]
    places = [p if ':' in p.split('/')[0] else os.path.abspath(os.path.expanduser(p)) for p in places]
    app = QApplication(sys.argv[:1])
    app.setApplicationName('Archivos')
    app.setDesktopFileName(APP)
    app.setQuitOnLastWindowClosed(False)
    bus = QDBusConnection.sessionBus()
    if bus.interface().isServiceRegistered(APP).value():  # ya hay uno: que abra él la ventana
        answer = QDBusInterface(APP, '/Archivos', APP, bus).call('Montar', mount or json.dumps([{'tabs': [p]} for p in places or [str(HOME)]]))
        if answer.type() == QDBusMessage.MessageType.ErrorMessage:       # en texto: una lista de Python llega como «av» y Abrir la rechaza
            print('Archivos no ha podido abrirlo: ' + answer.errorMessage(), file=sys.stderr)
            return 1
        return 0
    QIcon.setThemeSearchPaths([str(HOME / '.local/share/icons'), '/usr/share/icons'])
    QIcon.setThemeName('ÁgoraGlass')
    app.setWindowIcon(ciudad.icon('archivos'))
    vitral.install(app)
    os.umask(0o022)
    shell = app.shell = Programa(app)
    if mount:
        shell.doors[1].Montar(mount)
    elif '--servicio' in sys.argv:
        shell.rest()
    else:
        for p in places or [str(HOME)]:
            shell.open(p)
    return app.exec()


if __name__ == '__main__':
    sys.exit(main())
