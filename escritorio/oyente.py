"""Oye a Klipper, el portapapeles de KDE. Con la función apagada no pregunta qué has copiado."""
from PyQt6.QtCore import QObject, QTimer, pyqtSlot
from PyQt6.QtDBus import QDBusConnection, QDBusMessage

NAME, PATH, FACE = 'org.kde.klipper', '/klipper', 'org.kde.klipper.klipper'


class Clipboard(QObject):
    def __init__(self, hub):
        super().__init__()
        self.hub, self.bus = hub, QDBusConnection.sessionBus()
        self.wait = QTimer(self)
        self.wait.setSingleShot(True)
        self.wait.setInterval(400)                     # seleccionar varias veces seguidas cuenta una
        self.wait.timeout.connect(self.read)
        self.bus.connect(NAME, PATH, FACE, 'clipboardHistoryUpdated', self.moved)

    @pyqtSlot()
    def moved(self):
        self.wait.start()

    def read(self):
        import nimbo_extras
        if not nimbo_extras.on('portapapeles') or self.hub.locked:
            return
        reply = self.bus.call(QDBusMessage.createMethodCall(NAME, PATH, FACE, 'getClipboardContents'), timeout=1500)
        words = reply.arguments()
        if reply.type() == QDBusMessage.MessageType.ReplyMessage and words and isinstance(words[0], str):
            import nimbo_portapapeles
            self.hub.submit('copiado', lambda text=words[0]: nimbo_portapapeles.keep(text), lambda _: None)
