"""Láminas de las mesas (un proyecto entero, guardado y vuelto a montar) y de los recuerdos (dónde vi yo aquello)."""
import json
import subprocess
import threading
import time
from pathlib import Path

from PyQt6 import sip
from PyQt6.QtCore import QObject, Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import QApplication, QCheckBox, QComboBox, QHBoxLayout, QPushButton

import nimbo_mesas as mesas
import nimbo_hallar as recuerdos
from maravillas_vista import Lamina
from orquesta_vista import mini
from pedidos_vista import ago, label

HERE = Path(__file__).resolve().parent
SPOTS = {'org.nimbo.Archivos': '/Archivos', 'org.nimbo.Terminal': '/Terminal', 'org.nimbo.Navegador': '/Navegador', 'org.nimbo.Visor': '/Visor', 'org.nimbo.Editor': '/Editor', 'org.nimbo.Correo': '/Correo'}


def app_label(app):
    from vitral_escritorio import app_name
    return app_name(app)


def ask_programs():
    """Lo que tienen dentro los programas de Ágora que estén abiertos. Al que no esté no se le despierta."""
    out = {}
    for app, path in SPOTS.items():
        try:
            if subprocess.run(['busctl', '--user', 'status', app], capture_output=True, timeout=4).returncode:
                continue
            said = subprocess.run(['busctl', '--user', '--json=short', '--timeout=4', 'call', app, path, app, 'Estado'], capture_output=True, text=True, timeout=6)
            out[app] = [r for r in json.loads(json.loads(said.stdout)['data'][0]) if isinstance(r, dict)]
        except (OSError, subprocess.SubprocessError, ValueError, KeyError, IndexError, TypeError):
            pass
    return out


# ---------- montar ----------
class Montaje(QObject):
    """Coloca una mesa ventana a ventana: cada una espera a la anterior, y así cada cual acaba en su sitio."""

    def __init__(self, hub, mesa, done):
        super().__init__()
        self.hub, self.mesa, self.done, self.names, self.lost, self.wait, self.stop = hub, mesa, done, {}, [], None, False
        hub.submit('mesa-ver', ask_programs, self.begin)

    def screens(self):
        return [w.output_name for w in self.hub.windows]

    def begin(self, inside):
        if isinstance(inside, Exception) or not isinstance(inside, dict):
            inside = {}
        native = self.hub.native
        self.steps = mesas.plan(self.mesa, native.clients, inside, self.screens())
        mine = {key for _row, key in self.steps if key}
        # Lo que ya había y no es de la mesa se aparta al primer espacio libre, sin cerrar nada.
        used = {(r['pantalla'], r['espacio']) for r, _k in self.steps}
        for key, m in list(native.clients.items()):
            if key not in mine and (m['screen'], m['space']) in used:
                busy = used | {(x['screen'], x['space']) for k, x in native.clients.items() if k != key and k not in mine and (x['screen'], x['space']) not in used}
                free = next((n for n in range(4) if (m['screen'], n) not in busy), next((n for n in range(3, -1, -1) if (m['screen'], n) not in used), None))
                if free is not None:
                    m['space'] = free
        native.save()
        self.next()

    def next(self):
        if self.stop or sip.isdeleted(self):
            return None
        if not self.steps:
            return self.finish()
        row, key = self.steps.pop(0)
        native = self.hub.native
        if key in native.clients:
            native.clients[key].update(screen=row['pantalla'], preferred=row['pantalla'], space=row['espacio'])
            self.names[row['clave']] = key
            return self.next()
        window = next((w for w in self.hub.windows if w.output_name == row['pantalla']), self.hub.windows[0])
        native.current[window.output_name] = row['espacio']
        before = set(native.clients)
        app = {'id': row['app'] + '.desktop', 'name': app_label(row['app']) or row['app'], 'any_new': row['app'] in mesas.OWN}
        if row['app'] in mesas.OWN:
            app['argv'] = ['/usr/bin/python', str(HERE / mesas.OWN[row['app']])] + (['--montar', json.dumps([row['dentro']])] if row.get('dentro') else [])
        elif not app_label(row['app']):
            self.lost.append(row['app'])
            return self.next()
        native.launch(app, window)
        end = time.monotonic() + 14

        def look():
            if sip.isdeleted(self) or self.stop:
                return
            new = next((k for k in native.clients if k not in before and str(native.clients[k].get('app', '')).removesuffix('.desktop') == row['app']), None)
            if new:
                native.clients[new].update(screen=row['pantalla'], preferred=row['pantalla'], space=row['espacio'])
                self.names[row['clave']] = new
                QTimer.singleShot(250, self.next)
            elif time.monotonic() > end:
                self.lost.append(app['name'])
                self.next()
            else:
                native.hurry()
                QTimer.singleShot(300, look)
        look()
        return None

    def finish(self):
        native, names = self.hub.native, set(self.screens())
        for slot, tree in (self.mesa.get('reparto') or {}).items():
            screen = slot.split('|')[0]
            tree = mesas.swap(tree, self.names)
            if screen in names and tree:
                native.trees[slot] = tree
        for slot, ident in (self.mesa.get('delante') or {}).items():
            if ident in self.names and slot.split('|')[0] in names:
                native.selection[slot] = self.names[ident]
        native.save()
        for w in self.hub.windows:
            space = (self.mesa.get('espacios') or {}).get(w.output_name, 0)
            w.page('workspace')
            view = w.pages.get('workspace')
            if view:
                view.change(space if space in range(4) else 0)
                view.update_tabs()
                native.fit(view)
            for who, conv in (self.mesa.get('charlas') or {}).get(w.output_name, [])[:2]:
                compa = w.open_compa(who)
                if conv and hasattr(compa, 'session') and hasattr(compa.session, 'open'):
                    compa.session.open(conv)
        self.done(self.lost)
        self.deleteLater()


def photo(hub, then):
    """Fotografía lo abierto. then recibe la foto."""
    talks = {w.output_name: [(c.key, c.session.conv['id']) for c in w.compas if hasattr(c.session, 'conv')] or (getattr(w, 'talks_before', []) if any(c.key == 'mesas' for c in w.compas) else []) for w in hub.windows}

    def got(inside):
        inside = inside if isinstance(inside, dict) else {}
        n = hub.native
        then(mesas.picture(n.clients, n.trees, n.selection, n.current, inside, talks))
    hub.submit('mesa-foto', ask_programs, got)


def mount(hub, ident, tell):
    """Monta una mesa. Una sola a la vez."""
    mesa = next((m for m in mesas.load() if m['id'] == ident), None)
    if mesa is None:
        return tell('Esa mesa ya no está.')
    return mount_row(hub, mesa, tell)


def mount_row(hub, mesa, tell):
    if getattr(hub, 'mounting', None):
        return tell('Espera un momento: todavía estoy montando la anterior.')

    def done(lost):
        hub.mounting = None
        tell(f"«{mesa['nombre']}» lista." + (f" No he podido abrir {', '.join(lost)}." if lost else ''))
    tell(f"Montando «{mesa['nombre']}».")
    hub.mounting = Montaje(hub, mesa, done)
    return None


class Mesas(Lamina):
    def __init__(self, screen):
        super().__init__(screen, 'mesas', 'Mesas', '#f5b21d', 'Guarda lo que tienes abierto como un proyecto y vuelve a él con un toque: ventanas, carpetas, pestañas y conversaciones.', 'Nombre de la mesa, por ejemplo Bar')
        self.input.returnPressed.connect(self.keep)
        self.now = QPushButton('Guardar lo que tengo abierto')
        self.now.setObjectName('primary')
        self.now.clicked.connect(lambda _=False: self.keep())
        self.root.insertWidget(3, self.now)
        self.sure = ''
        self.paint()

    def mark(self):
        return [(m['id'], m['at'], bool(m.get('antes'))) for m in mesas.load()], self.sure, [r['id'] for r in self.hub.recogida.rows], self.hub.glass_breaks

    def keep(self, ident=None, name=''):
        name = name or self.input.text().strip()
        if not name:
            self.input.setFocus()
            return self.toast('Escribe antes cómo se llama.')

        def got(shot):
            try:
                row = mesas.save(name, shot, ident)
            except (ValueError, OSError) as error:
                return self.toast(str(error))
            if not sip.isdeleted(self):
                self.input.clear()
                self.update_quota(None)
            return self.toast(f"«{row['nombre']}» guardada: {mesas.told(row, app_label)}.")
        return photo(self.hub, got)

    def paint(self):
        self.empty()
        import vuelta
        rows, last = mesas.load(), vuelta.told()
        if last:
            box = self.card('Lo de la última vez', last, 'Lo que tenías abierto ' + ago(vuelta.seguir.before()['at']), color='#25c0c8')
            self.foot(box, mini('Ponerlo como estaba', lambda: vuelta.back(self.hub, self.toast)))
        if not rows:
            self.box.addWidget(label('Todavía no hay ninguna. Coloca las cosas como te gusten, ponle un nombre y guárdala.'))
        for m in rows:
            box = self.card(m['nombre'], mesas.told(m, app_label), 'Guardada ' + ago(m['at']))
            go = QPushButton('Montar')
            go.setObjectName('primary')
            go.clicked.connect(lambda _=False, i=m['id']: mount(self.hub, i, self.toast))
            if self.sure == m['id']:
                self.foot(box, mini('Sí, quitarla', lambda i=m['id']: (mesas.remove(i), self.ask(''))), mini('No', lambda: self.ask('')))
            else:
                self.foot(box, go, mini('Actualizar', lambda m=m: self.keep(m['id'], m['nombre']), 'Guardar encima lo que hay abierto ahora'), mini('La de antes', lambda i=m['id']: (mesas.back(i), self.update_quota(None)), 'Volver a la versión anterior') if m.get('antes') else None,
                          mini('Quitar', lambda i=m['id']: self.ask(i)))
        self.box.addWidget(label('Un juego o un documento sin guardar no pueden volver: esos se abren de nuevo. Al montar una mesa no se cierra nada; lo que estorba pasa a otro espacio.'))
        if self.hub.recogida.rows:
            self.head('Cerrado hace poco')
        for r in self.hub.recogida.rows[:8]:
            box = self.card(r['titulo'], f"{r['nombre']}, {ago(r['at'])}", color='#5ab8f0')
            self.foot(box, mini('Recuperar', lambda i=r['id']: (self.hub.recogida.back(i), self.update_quota(None))))
        breaks = QCheckBox('Las ventanas se rompen en cristales al cerrarse')
        breaks.setChecked(self.hub.glass_breaks)
        breaks.toggled.connect(self.glass)
        self.box.addWidget(breaks)
        again = QCheckBox('Al encender, ofrecer seguir donde lo dejé')
        again.setChecked(vuelta.offered())
        again.toggled.connect(vuelta.offer)
        self.box.addWidget(again)
        self.box.addStretch()

    @staticmethod
    def glass(on):
        from vitral_escritorio import settings
        settings().setValue('cristales', on)

    def ask(self, ident):
        self.sure = ident
        self.update_quota(None)


# ---------- recuerdos ----------
class Hallazgos(QObject):
    files = pyqtSignal(int, list)
    ended = pyqtSignal(int)


class Recuerdos(Lamina):
    """Una caja y una línea del tiempo con todo lo que pasó por aquí."""

    def __init__(self, screen, text=''):
        super().__init__(screen, 'recuerdos', 'Recuerdos', '#9b6be0', '', '¿Qué buscas? «la caldera», «presupuesto»…')
        self.turn, self.rows, self.busca, self.busy, self.only = 0, [], None, False, ''
        self.post = Hallazgos()
        self.post.files.connect(self.more)
        self.post.ended.connect(self.finished)
        self.pause = QTimer(self, singleShot=True, interval=320)
        self.pause.timeout.connect(self.look)
        self.input.textChanged.connect(lambda _: self.pause.start())
        self.input.returnPressed.connect(self.look)
        row = QHBoxLayout()
        self.pick = QComboBox()
        self.pick.addItem('Todo', '')
        for key, (name, _c) in recuerdos.KINDS.items():
            self.pick.addItem(name, key)
        self.pick.currentIndexChanged.connect(lambda _: self.paint())
        self.pick.setAccessibleName('Qué enseñar')
        row.addWidget(self.pick, 1)
        row.addWidget(mini('Qué se mira', self.sources, 'Elegir de dónde busco'))
        self.root.insertLayout(3, row)
        self.input.setText(text)
        self.paint()

    def sources(self):
        from PyQt6.QtGui import QCursor
        from PyQt6.QtWidgets import QMenu
        import nimbo_portapapeles as porta
        menu, on = QMenu(self), recuerdos.settings()
        for key, (name, _c) in recuerdos.KINDS.items():
            act = menu.addAction(name, lambda k=key: (recuerdos.configure(k, not on[k]), self.look()))
            act.setCheckable(True)
            act.setChecked(on[key])
        menu.addSeparator()
        if not porta.PATH.exists():
            menu.addAction('Lo copiado no se guarda: se enciende en Taller').setEnabled(False)
        menu.addAction('Nada sale de este PC').setEnabled(False)
        menu.exec(QCursor.pos())

    def look(self):
        text = self.input.text().strip()
        if self.busca:
            self.busca.halt()
        self.turn += 1
        turn, self.rows = self.turn, []
        if len(text) < 2:
            self.busy = False
            return self.paint()
        self.busy, on = True, recuerdos.settings()

        def got(rows):
            if turn == self.turn and isinstance(rows, list):
                self.rows += rows
                self.paint()
        self.hub.submit(f'recuerdos-{turn}', lambda: recuerdos.search(text, on), lambda rows: sip.isdeleted(self) or got(rows))
        if not on['archivos']:
            self.busy = False
            return None
        import archivos_piezas as piezas
        post = self.post

        def found(rows):
            post.files.emit(turn, [(r.name, r.path, r.mtime, r.note) for r in rows])
        self.busca = piezas.Busca(Path.home(), ' '.join(recuerdos.words(text)), False, found)

        def work(busca=self.busca):
            try:
                busca.run()
            finally:
                try:
                    post.ended.emit(turn)
                except RuntimeError:
                    pass                                 # la lámina ya se cerró
        threading.Thread(target=work, daemon=True).start()
        return None

    def more(self, turn, rows):
        if turn == self.turn:
            home = str(Path.home())
            self.rows += [recuerdos._row('archivos', name, (note + ' · ' if note == 'Lo pone dentro' else '') + str(Path(path).parent).replace(home, 'Carpeta personal', 1), at, ('archivo', path)) for name, path, at, note in rows]
            if not getattr(self, 'late', False):
                self.late = True
                QTimer.singleShot(400, lambda: sip.isdeleted(self) or (setattr(self, 'late', False), self.paint()))

    def finished(self, turn):
        if turn == self.turn:
            self.busy = False
            self.paint()

    def paint(self):
        self.empty()
        text, only = self.input.text().strip(), self.pick.currentData()
        if len(text) < 2:
            self.box.addWidget(label('Escribe un par de palabras. Miro archivos, conversaciones, webs del navegador de Ágora, lo que copiaste, las órdenes de la terminal y, si la tienes encendida en Extras, la memoria visual. Todo dentro de este PC.'))
            return self.box.addStretch()
        rows = sorted((r for r in self.rows if not only or r['kind'] == only), key=lambda r: -r['at'])
        last = ''
        for r in rows[:70]:
            when = recuerdos.day(r['at'])
            if when != last:
                self.head(when)
                last = when
            name, color = recuerdos.KINDS[r['kind']]
            stamp = time.strftime('%H:%M' if when in ('Hoy', 'Ayer') else '%d/%m/%Y', time.localtime(r['at'])) if r['at'] else ''
            box = self.card(r['title'], r['detail'], f'{name}, {stamp}' if stamp else name, color=color)
            kind = r['act'][0]
            self.foot(box, mini({'archivo': 'Abrir', 'web': 'Abrir', 'charla': 'Seguir', 'copiar': 'Copiar'}[kind], lambda a=r['act']: self.act(a)), mini('En su carpeta', lambda a=r['act']: self.act(('carpeta', a[1]))) if kind == 'archivo' else None)
        if self.busy:
            self.box.addWidget(label('Sigo mirando dentro de los archivos.'))
        elif not rows:
            self.box.addWidget(label('No lo encuentro. Prueba con menos palabras.'))
        elif len(rows) > 70:
            self.box.addWidget(label(f'Hay {len(rows)}. Añade una palabra para afinar.'))
        return self.box.addStretch()

    def act(self, act):
        kind, what = act[0], act[1]
        if kind == 'copiar':
            QApplication.clipboard().setText(what)
            self.toast('Copiado.')
        elif kind == 'archivo':
            self.open_path(what) if Path(what).exists() else self.toast('Ese archivo ya no está.')
        elif kind == 'carpeta':
            subprocess.Popen(['busctl', '--user', 'call', 'org.freedesktop.FileManager1', '/org/freedesktop/FileManager1', 'org.freedesktop.FileManager1', 'ShowItems', 'ass', '1', Path(what).as_uri(), ''], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif kind == 'web':
            self.hub.native.launch({'id': 'org.nimbo.Navegador.desktop', 'name': 'Navegador', 'argv': ['/usr/bin/python', str(HERE / 'navegador.py'), what], 'any_new': True}, self.screen)
        elif kind == 'charla':
            slot = (act[2] or '').removeprefix('vidrio-')
            compa = self.screen.open_compa(slot if slot in ('claude', 'gpt', 'local') or act[2] in __import__('nimbo_agente').TEAM else 'claude')
            if not compa.session.open(what):
                self.toast('Esa conversación está trabajando. Espera a que termine.')

    def leave(self):
        if self.busca:
            self.busca.halt()


SHEETS = {'mesas': Mesas, 'recuerdos': Recuerdos}
