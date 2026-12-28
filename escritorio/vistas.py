"""Vista previa de las ventanas al pasar por la barra, y el nombre de cada botón al señalarlo.

Los pinta KWin (vistas.qml), que es quien puede enseñar una ventana en directo y ponerse por encima de todas.
Él pregunta «¿hay algo nuevo?» y Ágora no contesta hasta que lo hay: así aparece al momento y sin preguntar mil veces.
"""
import json
from pathlib import Path

from PyQt6.QtCore import QEvent, QObject, QPoint, QTimer
from PyQt6.QtDBus import QDBusConnection, QDBusMessage

import vitral

FINGERS, NOT_FINGERS = 'nimbo-gestos-panel', Path.home() / '.config/nimbo/sin-gestos-panel'      # si existe, los del panel táctil están apagados
NAME, WAIT, NEXT, LINGER = 'nimbo-vistas', 380, 60, 280               # lo que hay que pararse encima; con una ya a la vista, casi nada



def fingers(on=None):
    """Los gestos del panel táctil (gestos.qml). on: encenderlos o apagarlos."""
    import subprocess

    import workspace
    asked = on is not None
    if asked:
        NOT_FINGERS.parent.mkdir(parents=True, exist_ok=True)
        NOT_FINGERS.unlink(missing_ok=True) if on else NOT_FINGERS.touch()
    on = not NOT_FINGERS.exists()
    workspace.unregister(FINGERS)
    if on:
        workspace.register(FINGERS, Path(__file__).with_name('gestos.qml'), declarative=True)
    if not on and not asked:
        return on
    # KWin desliza el escritorio entero con los mismos tres dedos: mientras los lleve Ágora, sin ese adorno.
    want = ['--key', 'slideEnabled', '--type', 'bool', 'false'] if on else ['--key', 'slideEnabled', '--delete']
    if want[-1] == 'false' and subprocess.run(['kreadconfig6', '--file', 'kwinrc', '--group', 'Plugins', '--key', 'slideEnabled'], capture_output=True, text=True, timeout=5, check=False).stdout.strip() == 'false':
        return on
    subprocess.run(['kwriteconfig6', '--file', 'kwinrc', '--group', 'Plugins', *want], capture_output=True, timeout=5, check=False)
    subprocess.run(['qdbus6', 'org.kde.KWin', '/Effects', 'unloadEffect' if on else 'loadEffect', 'slide'], capture_output=True, timeout=5, check=False)
    return on


class Vistas(QObject):
    def __init__(self):
        super().__init__()
        self.serial, self.said, self.asking = 1, {'clase': 'nada'}, None
        self.next, self.over, self.drawn = None, False, {}
        self.wait = QTimer(self, singleShot=True)
        self.wait.timeout.connect(self.go)
        self.beat = QTimer(self, singleShot=True, interval=18000)      # antes de que la pregunta caduque se contesta «nada nuevo»
        self.beat.timeout.connect(lambda: self.reply(''))
        self.quiet = QTimer(self, singleShot=True, interval=60000)     # si KWin deja de preguntar (se ha reiniciado), se vuelve a colocar
        self.quiet.timeout.connect(self.again)
        self.renew = None

    # ----- con KWin -----
    def install(self):
        """Deja la pieza en KWin, siempre la de esta versión."""
        import workspace
        workspace.unregister(NAME)
        workspace.register(NAME, Path(__file__).with_name('vistas.qml'), declarative=True)
        fingers()

    def again(self):
        if self.renew:
            self.renew()
        self.quiet.start()

    def asked(self, seen, message):
        self.quiet.start()
        message.setDelayedReply(True)
        if self.asking is not None:
            self.reply('')
        self.asking = QDBusMessage(message)              # copia propia: el original se destruye al volver de aquí
        if seen != self.serial:
            self.reply(self.text())
        else:
            self.beat.start()

    def text(self):
        return json.dumps({**self.said, 'n': self.serial, 'noche': vitral.dark()}, ensure_ascii=False)

    def reply(self, text):
        message, self.asking = self.asking, None
        self.beat.stop()
        if message is not None:
            QDBusConnection.sessionBus().send(message.createReply([text]))

    def say(self, row):
        if row != self.said:
            self.said, self.serial = row, self.serial % 1000000 + 1
            if self.asking is not None:
                self.reply(self.text())

    def faces(self, hub):
        """Para Alt+Tab (kwin_cambiar): el color y el icono de cada ventana."""
        import base64

        from PyQt6.QtCore import QBuffer, QIODevice

        import vitral_iconos
        rows = {}
        for key, meta in hub.native.clients.items():
            app = meta.get('app', '')
            if app not in self.drawn:
                raw = QBuffer()
                raw.open(QIODevice.OpenModeFlag.WriteOnly)
                vitral_iconos.app_icon(app).pixmap(48, 48).save(raw, 'PNG')
                self.drawn[app] = 'data:image/png;base64,' + base64.b64encode(bytes(raw.data())).decode()
            tone = vitral_iconos.main_color(app)
            rows[key] = {'color': tone if isinstance(tone, str) else tone.name(), 'icono': self.drawn[app]}
        return json.dumps({'noche': vitral.dark(), 'ventanas': rows})

    # ----- qué se enseña -----
    def plan(self, make, wait):
        self.next = make
        self.wait.start(wait)

    def go(self):
        row = self.next() if self.next else None
        self.next = None
        self.say(row or {'clase': 'nada'})

    def hide(self):
        self.wait.stop()
        self.next, self.over = None, False
        self.say({'clase': 'nada'})

    def leave(self):
        """El ratón sale del icono: un momento de margen para llegar hasta la vista."""
        if self.said['clase'] == 'vista':
            if not self.over:
                self.plan(None, LINGER)
        else:
            self.hide()

    def mouse(self, over):
        """El ratón entra en la vista, o sale."""
        self.over = over
        if over:
            self.wait.stop()
            self.next = None
        else:
            self.leave()

    def windows(self, screen, x, rows, color):
        """Las ventanas de un icono de la barra. rows: () -> [(clave, título, minimizada)]."""
        def make():
            found, box = rows(), screen.sc.geometry()
            if not found:
                return None
            side = min(230, int((box.width() - 60) / min(6, len(found))) - 8)
            return {'clase': 'vista', 'x': box.x() + x, 'y': box.y() + box.height() - screen.dock.high - screen.dock.over - 6, 'caja': list(box.getRect()), 'color': color, 'lado': side,
                    'filas': [{'id': k, 'titulo': t, 'baja': low} for k, t, low in found[:6]]}
        self.plan(make, NEXT if self.said['clase'] == 'vista' else WAIT)

    def name(self, screen, x, y, text):
        """Un nombre suelto, centrado en x y con su borde de abajo cerca de y."""
        def make():
            box = screen.sc.geometry()
            return {'clase': 'rotulo', 'x': box.x() + x, 'y': box.y() + y - 30, 'caja': list(box.getRect()), 'texto': text}
        self.plan(make, NEXT if self.said['clase'] == 'rotulo' else WAIT)

    def button(self, widget, screen):
        def make():
            from PyQt6 import sip
            if sip.isdeleted(widget) or not widget.isVisible() or not widget.toolTip():
                return None
            at = widget.mapToGlobal(QPoint(widget.width() // 2, widget.height() + 5))
            return {'clase': 'rotulo', 'x': at.x(), 'y': at.y(), 'caja': list(screen.sc.geometry().getRect()), 'texto': widget.toolTip()}
        self.plan(make, NEXT if self.said['clase'] == 'rotulo' else WAIT)


class Nombres(QObject):
    """En una cabecera: al señalar un botón, su nombre. Los rótulos de Qt quedarían debajo de la ventana."""

    def __init__(self, parent, vistas, screen):
        super().__init__(parent)
        self.vistas, self.screen = vistas, screen

    def eventFilter(self, widget, event):
        kind = event.type()
        if kind == QEvent.Type.Enter:
            self.vistas.button(widget, self.screen)
        elif kind in (QEvent.Type.Leave, QEvent.Type.MouseButtonPress, QEvent.Type.Hide):
            self.vistas.hide()
        return kind == QEvent.Type.ToolTip                 # el de Qt, no: saldrían dos
