"""Un programa recién puesto entra en Ágora al momento: menú, lupa, barra e icono de vidrio, venga de donde venga. Y el que se quita, sale."""
import json
import subprocess
import sys
from pathlib import Path

from PyQt6.QtCore import QObject, QTimer

import vitral_iconos as iconos

CATALOG = Path.home() / '.local/share/taller/catalog.py'


def read():
    return json.loads(subprocess.check_output([sys.executable, str(CATALOG)], timeout=15))


class Estrenos(QObject):
    def __init__(self, hub):
        super().__init__()
        from gi.repository import Gio
        self.hub, self.touched = hub, set()
        self.wait = QTimer(self, singleShot=True, interval=1500)      # al instalar cambian muchos a la vez: se mira una sola vez, al final
        self.wait.timeout.connect(self.look)
        self.watch = Gio.AppInfoMonitor.get()
        self.watch.connect('changed', lambda *_: self.wait.start())
        Gio.AppInfo.get_all()                            # sin esta primera lectura no avisa de los cambios

    def soon(self, app):
        """La tienda acaba de tocar este."""
        self.touched.add(app)
        self.wait.start(300)
        self.wait.setInterval(1500)

    def look(self):
        self.hub.submit('estrenos', read, callback=self.came)

    def came(self, rows):
        if not isinstance(rows, list) or not self.hub.windows:
            return
        was = {a['id']: a for a in getattr(self.hub.windows[0], 'installed', ())}
        now = {a['id']: a for a in rows}
        moved = {a.removesuffix('.desktop') for a in was.keys() ^ now.keys()} | self.touched
        self.touched = set()
        if was == now and not moved:
            return
        iconos.forget(*moved) if moved else None
        for w in self.hub.windows:
            w.installed = rows
            if callable(getattr(w, 'app_fill', None)):
                w.app_fill(w.app_search.text())
            if w.pages.get('palette') is not None:
                w.pages['palette'].apps = rows
            w.fill_dock()
