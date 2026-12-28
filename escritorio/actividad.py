"""Contar en la isla algo que está en marcha, desde cualquier programa de Ágora en Qt.

    a = Actividad('org.nimbo.Archivos', 'Copiando', para=fn)
    a.va(parte=.4, detalle='fotos.zip')      las veces que haga falta: se manda como mucho cuatro por segundo
    a.acaba(True)                            o a.acaba(fallo='No hay sitio')
Si la isla no está, no pasa nada.
"""
import itertools
import json
import os
import time

from PyQt6.QtCore import QObject, QTimer, pyqtSlot
from PyQt6.QtDBus import QDBusConnection, QDBusMessage

FACE = ('org.nimbo.Isla', '/Isla', 'org.nimbo.Isla')
_next = itertools.count(1)


class Actividad(QObject):
    def __init__(self, app, titulo, para=None, pausa=None, parent=None, **more):
        super().__init__(parent)
        self.id, self.hooks, self.sent, self.over = f'{os.getpid()}-{next(_next)}', {'para': para, 'pausa': pausa}, 0.0, False
        self.now = {'id': self.id, 'app': app, 'titulo': titulo, 'para': bool(para), 'pausa': bool(pausa), **more}
        self.bus = QDBusConnection.sessionBus()
        self.bus.connect(*FACE, 'Pulsa', self.pulsa)
        self.wait = QTimer(self, singleShot=True, interval=250)
        self.wait.timeout.connect(self.send)
        self.send()

    def send(self):
        m = QDBusMessage.createMethodCall(*FACE, 'Actividad')
        m.setAutoStartService(False)
        m.setArguments([json.dumps(self.now, ensure_ascii=False)])
        self.bus.send(m)
        self.sent = time.monotonic()

    def va(self, **new):
        if self.over:
            return
        self.now.update(new)
        if time.monotonic() - self.sent >= .25:
            self.send()
        elif not self.wait.isActive():
            self.wait.start()

    def acaba(self, bien=False, fallo=None):
        if self.over:
            return
        self.over = True
        self.wait.stop()
        self.now = {'id': self.id, 'acaba': True, 'bien': bool(bien), 'fallo': fallo}
        self.send()
        self.bus.disconnect(*FACE, 'Pulsa', self.pulsa)

    @pyqtSlot(str, str)
    def pulsa(self, ident, key):
        if ident == self.id and self.hooks.get(key):
            self.hooks[key]()
