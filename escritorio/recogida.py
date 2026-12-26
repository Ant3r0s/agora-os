"""Lo que se acaba de cerrar, por si lo quieres otra vez. Vive en memoria: al apagar no queda nada."""
import json
import subprocess
import time
import uuid
from pathlib import Path

import nimbo_mesas as mesas

HERE = Path(__file__).resolve().parent
MOST = 20


class Recogida:
    def __init__(self, hub):
        self.hub, self.rows, self.told = hub, [], []

    def tell(self, app, text):
        """Un programa de Ágora cuenta, al cerrarse una ventana, qué tenía dentro."""
        if app in mesas.OWN and len(text) < 200000:
            state = json.loads(text)
            if isinstance(state, dict):
                self.told = [t for t in self.told if time.monotonic() - t[2] < 30][-10:] + [(app, state, time.monotonic())]

    def broke(self, meta, rect):
        app = str(meta.get('app') or '').removesuffix('.desktop')
        if not app or time.time() - meta.get('born', 0) < 4:
            return                                       # un diálogo que pasa no es una ventana que se pierde
        from espacio_vista import tint
        from vitral_escritorio import app_name
        mine = [t for t in self.told if t[0] == app and time.monotonic() - t[2] < 30]
        best = next((t for t in mine if t[1].get('titulo') == meta.get('title')), mine[-1] if mine else None)
        if best:
            self.told.remove(best)
        elif app in mesas.OWN:
            return                                       # una ventana privada no deja pedazos
        name = app_name(app) or app
        title = str(meta.get('title') or name)
        row = {'id': uuid.uuid4().hex[:8], 'app': app, 'nombre': name, 'titulo': title, 'at': time.time(), 'pantalla': meta.get('screen', ''), 'espacio': meta.get('space', 0), 'dentro': {k: v for k, v in best[1].items() if k != 'titulo'} if best else None}
        self.rows = [row] + self.rows[:MOST - 1]
        if self.hub.glass_breaks:
            x, y, w, h = (int(v) for v in rect or (0, 0, 0, 0))
            if not rect:                                 # no se veía: solo el pedazo, en su pantalla
                g = next((s.geometry() for s in self.hub.app.screens() if s.name() == row['pantalla']), None)
                if g is None:
                    return
                x, y, w, h = g.x() + 10, g.y() + 10, 20, 20
            subprocess.Popen(['busctl', '--user', 'call', 'org.nimbo.Isla', '/Isla', 'org.nimbo.Isla', 'Romper', 'iiiisss', '--', str(x), str(y), str(w), str(h), tint(app), title[:80], row['id']], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def back(self, ident=''):
        """Vuelve a abrirla donde estaba. Sin decir cuál, la última."""
        row = next((r for r in self.rows if not ident or r['id'] == ident), None)
        if row is None or not self.hub.windows:
            return False
        self.rows.remove(row)
        window = next((w for w in self.hub.windows if w.output_name == row['pantalla']), self.hub.windows[0])
        self.hub.native.current[window.output_name] = row['espacio']
        view = window.pages.get('workspace')
        if view:
            view.change(row['espacio'])
        own = mesas.OWN.get(row['app'])
        argv = ['/usr/bin/python', str(HERE / own)] + (['--montar', json.dumps([row['dentro']])] if row['dentro'] else []) if own else ['gtk-launch', row['app'] + '.desktop']
        self.hub.native.launch({'id': row['app'] + '.desktop', 'name': row['nombre'], 'argv': argv, 'any_new': True}, window)
        return True
