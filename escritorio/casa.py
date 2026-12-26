"""Lo que comparten los programas pequeños de Ágora: ventana de vidrio, avisos, un solo proceso y su puerta de D-Bus."""
import contextlib
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [p for p in (str(HERE), str(Path.home() / '.local/share/taller')) if p not in sys.path]
from PyQt6 import sip  # noqa: E402
from PyQt6.QtCore import QEvent, QMetaType, QObject, QPointF, Qt, QTimer, pyqtClassInfo, pyqtSlot  # noqa: E402
from PyQt6.QtDBus import QDBusArgument, QDBusConnection, QDBusInterface  # noqa: E402
from PyQt6.QtGui import QAction, QColor, QIcon, QKeySequence, QPainter, QPen, QPolygonF  # noqa: E402
from PyQt6.QtWidgets import QApplication, QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QMenu, QPushButton, QVBoxLayout, QWidget  # noqa: E402

import vitral  # noqa: E402
import vitral_ciudad as ciudad  # noqa: E402
from vitral_tono import Tono, backdrop  # noqa: E402

HOME = Path.home()
CACHE, STATE, CONF = HOME / '.cache/nimbo', HOME / '.local/state/nimbo', HOME / '.config/nimbo'
TINTS = ('#ff8f6b', '#25c0c8', '#f5b21d', '#5a8df0', '#9b6be0')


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


def run(args):
    """Un programa suelto, que sigue aunque se cierre este."""
    return subprocess.Popen(['systemd-run', '--user', '--scope', '--quiet', '--collect', *map(str, args)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def hub_call(name, *args):
    bus = QDBusInterface('org.nimbo.Centro', '/Centro', 'org.nimbo.Centro', QDBusConnection.sessionBus())
    if not bus.isValid():
        return False
    bus.asyncCall(name, *args)
    return True


def show_in_folder(path):
    run(['/usr/bin/python', HERE / 'archivos.py', path])


def open_path(path):
    """Con el programa que toque, como un doble clic en Archivos."""
    run(['gio', 'open', str(path)])


def special(name):
    from archivos_piezas import own_places
    return Path(next((p for n, p, _c in own_places() if n == name), str(HOME)))


def read_json(path, base):
    with contextlib.suppress(OSError, ValueError):
        value = json.loads(Path(path).read_text())
        if isinstance(value, type(base)):
            return {**base, **value} if isinstance(base, dict) else value
    return base


def write_json(path, value):
    from nimbo_permisos import _atomic
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    _atomic(Path(path), value)


def fill(menu, rows):
    """(texto, acción) | (texto, acción, marcado) | (texto, [filas]) | None como raya."""
    for row in rows:
        if row is None:
            menu.addSeparator()
        elif isinstance(row[1], list):
            fill(menu.addMenu(row[0]), row[1])
        else:
            act = menu.addAction(row[0], lambda _=False, f=row[1]: f and f())
            act.setEnabled(row[1] is not None)
            if len(row) > 2:
                act.setCheckable(True)
                act.setChecked(bool(row[2]))
    return menu


def under(widget, rows):
    """Un menú colgado de ese botón."""
    menu = fill(QMenu(widget), rows)
    menu.exec(widget.mapToGlobal(widget.rect().bottomLeft()))


class Ask(QDialog):
    """Una pregunta con vidrio. fields: [(clave, etiqueta, valor, secreto)]."""

    def __init__(self, parent, title, text='', fields=(), buttons=(('no', 'Cancelar', ''), ('si', 'Aceptar', 'primary'))):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setStyleSheet(vitral.sheet() + 'QDialog{background:%s;}' % ('#143645' if vitral.dark() else '#f6faf7'))
        self.said, self.inputs = buttons[0][0], {}
        box = QVBoxLayout(self)
        box.setContentsMargins(20, 16, 20, 16)
        box.setSpacing(9)
        box.addWidget(label(title, 'laminaTitulo', True))
        if text:
            box.addWidget(label(text, 'muted', True))
        for key, name, value, secret in fields:
            box.addWidget(label(name))
            line = self.inputs[key] = QLineEdit(str(value))
            line.setAccessibleName(name)
            if secret:
                line.setEchoMode(QLineEdit.EchoMode.Password)
            box.addWidget(line)
        row = QHBoxLayout()
        row.addStretch()
        for key, name, look in buttons:
            b = button(name, lambda k=key: self.answer(k), '', look)
            b.setDefault(look == 'primary')
            row.addWidget(b)
        box.addLayout(row)
        self.setMinimumWidth(380)

    def answer(self, key):
        self.said = key
        self.accept()

    def value(self, key):
        return self.inputs[key].text()


def ask(parent, title, text='', fields=(), buttons=(('no', 'Cancelar', ''), ('si', 'Aceptar', 'primary'))):
    box = Ask(parent, title, text, fields, buttons)
    box.exec()
    return (box.said, {k: w.text() for k, w in box.inputs.items()}) if fields else box.said


class Aviso(QFrame):
    """Abajo: lo que acaba de pasar, y si se puede, un botón."""

    def __init__(self, window):
        super().__init__(window)
        self.setObjectName('opaco')
        self.act = None
        row = QHBoxLayout(self)
        row.setContentsMargins(16, 8, 10, 8)
        self.text = label('', 'tejaTexto')
        row.addWidget(self.text)
        self.go = button('', self.fire)
        row.addWidget(self.go)
        row.addWidget(button('✕', self.hide, 'Quitar el aviso'))
        self.timer = QTimer(self, singleShot=True)
        self.timer.timeout.connect(self.hide)
        self.hide()

    def fire(self):
        self.hide()
        if self.act:
            self.act()

    def say(self, text, action='', fn=None, seconds=7):
        self.text.setText(self.text.fontMetrics().elidedText(' '.join(text.split()), Qt.TextElideMode.ElideRight, max(200, self.window().width() - 260)))
        self.text.setToolTip(text)
        self.act = fn
        self.go.setText(action)
        self.go.setVisible(bool(action))
        self.layout().activate()
        self.resize(self.sizeHint())
        self.put()
        self.show()
        self.raise_()
        self.timer.start(seconds * 1000)

    def put(self):
        w = self.parentWidget()
        self.move((w.width() - self.width()) // 2, w.height() - self.height() - 62)


HANDS = Path(os.environ.get('XDG_RUNTIME_DIR', '/tmp')) / 'nimbo-manos.json'


class Ventana(QWidget):
    """Ventana de vidrio con su fondo, su aviso y sus atajos."""
    least = (460, 340)
    phase = 0.0                                          # por dónde van las manchas de color de la música

    def hands(self):
        """Lo que hacen aquí los gestos de la cámara mientras la tienes delante: {gesto: (lo que dice, función)}."""
        return {}

    def tell_hands(self, on):
        rows = self.hands() if on and self.isVisible() else {}
        with contextlib.suppress(OSError, ValueError):
            if rows:
                write_json(HANDS, {'app': self.shell.app_id, 'name': self.shell.name, 'pid': os.getpid(), 'gestos': {k: v[0] for k, v in rows.items()}})
            elif json.loads(HANDS.read_text()).get('pid') == os.getpid():
                HANDS.unlink()

    def __init__(self, shell, title, size=(1080, 720)):
        super().__init__()
        self.shell = shell
        self.setObjectName('archivos')
        self.setWindowTitle(title)
        self.setStyleSheet(vitral.sheet())
        self.resize(*size)
        self.setMinimumSize(*self.least)
        self.aviso = Aviso(self)

    def keys(self, rows):
        for keys, fn in rows:
            act = QAction(self)
            act.setShortcuts([QKeySequence(k) for k in ([keys] if isinstance(keys, str) else keys)])
            act.triggered.connect(lambda _=False, f=fn: f())
            self.addAction(act)

    def say(self, *args, **more):
        self.aviso.say(*args, **more)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        night, w, h = vitral.dark(), self.width(), self.height()
        p.fillRect(self.rect(), QColor('#10303f' if night else '#eef5f2'))
        hues = self.shell.tono.rows
        if hues:
            backdrop(p, self.rect(), hues, night, self.phase)
        p.setPen(QPen(QColor(255, 255, 255, 18 if night else 150), 1))
        at = [QPointF(0, h), QPointF(0, h * .5), QPointF(130, h * .72), QPointF(90, h), QPointF(260, h * .9), QPointF(0, 0), QPointF(210, 0), QPointF(80, 120), QPointF(0, 210), QPointF(w, 0), QPointF(w - 260, 0), QPointF(w - 90, 90), QPointF(w, 190)]
        for k, tri in enumerate(((0, 1, 2), (0, 2, 3), (3, 2, 4), (5, 6, 7), (5, 7, 8), (10, 9, 11), (9, 12, 11))):
            c = QColor(hues[k % 4][0] if hues else TINTS[k % 5])
            c.setAlpha(46 if night else 48)
            p.setBrush(c)
            p.drawPolygon(QPolygonF([at[i] for i in tri]))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.aviso.isVisible():
            self.aviso.put()

    def dressed(self):
        """Ha cambiado la hora del vidrio."""
        self.setStyleSheet(vitral.sheet())
        self.update()

    def leaving(self):
        """False para no cerrarse."""
        return True

    def state(self):
        return None

    def on_view(self):
        """Lo que se ve, para la IA que hayas encendido a tu lado."""
        return {}

    def do(self, what):
        """Algo que propone la IA. Un texto que empieza por ! es que no se ha hecho."""
        return '!Aquí no se puede hacer eso.'

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.ActivationChange:
            if self.isActiveWindow():
                self.shell.last = self
            self.tell_hands(self.isActiveWindow())

    def closeEvent(self, event):
        if not self.leaving():
            return event.ignore()
        if state := self.state():                        # para poder recuperarla desde los pedazos
            hub_call('Rota', self.shell.app_id, json.dumps(state))
        event.accept()
        self.tell_hands(False)
        self.tell_hands = lambda _on: None               # al irse aún llega algún «activada»
        return self.shell.closing(self)


class Programa(QObject):
    """Un proceso con todas sus ventanas. Cada programa dice cómo abre las suyas."""
    app_id = key = name = ''
    last = None                                          # la ventana que se tocó la última
    stays = False                                        # sigue sin ventanas (el correo, que mira si llega algo)

    def __init__(self, app):
        super().__init__()
        self.app, self.windows, self.hour = app, [], vitral.hour()
        self.clock = QTimer(self, interval=30000)
        self.clock.timeout.connect(self.beat)
        self.clock.start()
        self.tono = Tono(self)
        self.tono.changed.connect(lambda: [w.update() for w in self.windows])
        self.door = door(self)
        bus = QDBusConnection.sessionBus()
        bus.registerObject('/' + self.name, self.door, QDBusConnection.RegisterOption.ExportAllSlots)
        bus.registerService(self.app_id)

    def open(self, what):
        raise NotImplementedError

    def add(self, window):
        self.windows.append(window)
        window.show()
        window.activateWindow()
        return window

    def order(self, text):
        """Algo que pide otro programa, además de abrir."""

    def state(self):
        return [s for w in self.windows if (s := w.state())]

    def facing(self, title=''):
        """La ventana de la que se habla: por su título o, si no, la última que tocaste."""
        named = [w for w in self.windows if title and w.windowTitle() and w.windowTitle() in title]
        return self.last if self.last in (named or self.windows) else next(iter(named or self.windows[::-1]), None)

    def restore(self, rows):
        for row in rows[:8]:
            if isinstance(row, dict):
                self.open(row.get('abre') or [])

    def beat(self):
        if vitral.hour() != self.hour:
            self.hour = vitral.hour()
            vitral.paint(self.app)
            for w in self.windows:
                w.dressed()

    def closing(self, window):
        if window in self.windows:
            self.windows.remove(window)
            window.deleteLater()
        if not self.windows and not self.stays:
            QTimer.singleShot(300, lambda: self.windows or self.app.quit())


def door(shell):
    @pyqtClassInfo('D-Bus Interface', shell.app_id)
    class Puerta(QObject):
        @pyqtSlot('QStringList')
        def Abrir(self, what):
            shell.open([str(w) for w in what][:40])

        @pyqtSlot(str)
        def Orden(self, text):
            shell.order(text)

        @pyqtSlot(result=str)
        def Estado(self):
            return json.dumps(shell.state())

        @pyqtSlot(str, result=str)
        def Mirar(self, title):
            w = shell.facing(title)
            return json.dumps(w.on_view() if w else {})

        @pyqtSlot(str, result=str)
        def Hacer(self, text):
            try:
                what = json.loads(text)
                w = shell.facing(str(what.get('titulo', '')))
                return w.do(what) if w else '!Ya no hay ninguna ventana.'
            except (ValueError, TypeError, AttributeError, KeyError) as error:
                return '!' + (str(error) if type(error) is ValueError else 'No he entendido eso.')

        @pyqtSlot(str, result=str)
        def Gesto(self, name):
            """Un gesto delante de la cámara, para la ventana que tienes delante. Devuelve lo que ha hecho."""
            w = shell.last if alive(shell.last) and shell.last.isActiveWindow() else None
            row = w.hands().get(name) if w else None
            if not row:
                return ''
            return str(row[1]() or row[0])

        @pyqtSlot(str)
        def Montar(self, text):
            with contextlib.suppress(ValueError, TypeError, AttributeError):
                shell.restore(json.loads(text))
    return Puerta(shell)


def texts(rows):
    """Una lista de textos para D-Bus. Vacía a secas viajaría sin tipo y al otro lado no la reconocerían."""
    box = QDBusArgument()
    box.add([str(r) for r in rows], QMetaType.Type.QStringList.value)
    return box


def start(kind, web=False):
    """El arranque de todos: si ya hay uno en marcha, se lo pide a él."""
    argv, what, order, mount, k = sys.argv[1:], [], '', '', 0
    while k < len(argv):
        if argv[k] in ('--montar', '--orden') and k + 1 < len(argv):
            mount, order = (argv[k + 1], order) if argv[k] == '--montar' else (mount, argv[k + 1])
            k += 1
        elif argv[k] == '--servicio':
            order = order or 'servicio'
        else:
            what.append(argv[k])
        k += 1
    bus = QDBusConnection.sessionBus()
    if bus.interface().isServiceRegistered(kind.app_id).value():
        far = QDBusInterface(kind.app_id, '/' + kind.name, kind.app_id, bus)
        far.call('Montar', mount) if mount else far.call('Orden', order) if order else far.call('Abrir', texts(what))
        return 0
    os.umask(0o077)
    if web:
        QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    app = QApplication([kind.name.lower()])
    app.setApplicationName(kind.name)
    app.setDesktopFileName(kind.app_id)
    app.setQuitOnLastWindowClosed(False)
    QIcon.setThemeSearchPaths([str(HOME / '.local/share/icons'), '/usr/share/icons'])
    QIcon.setThemeName('ÁgoraGlass')
    app.setWindowIcon(ciudad.icon(kind.key))
    vitral.install(app)
    shell = app.shell = kind(app)
    if mount:
        shell.door.Montar(mount)
    elif order:
        shell.order(order)
    if not shell.windows and not order:
        shell.open(what)
    if not shell.windows and not shell.stays:
        QTimer.singleShot(15000, lambda: shell.windows or app.quit())
    return app.exec()


def alive(*widgets):
    return all(w is not None and not sip.isdeleted(w) for w in widgets)
