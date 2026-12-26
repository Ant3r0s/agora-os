"""Los habitantes ayudan en tus programas: el Centro ve qué abres o qué hay de nuevo, y uno de ellos se acerca a ofrecerlo.

Mirar y preguntar sale de reglas de este PC (ayudantes_motor), sin IA. Solo se hace algo si tocas al que pregunta.
"""
import json
import subprocess
import time
import uuid

import ayudantes_motor as motor
import nimbo_extras
from PyQt6.QtCore import QPoint, QTimer

ICONS = {motor.FILES: ('org.nimbo.Archivos', 'org.kde.dolphin'), motor.WEB: ('org.nimbo.Navegador',)}
STAYS, WAITS = 26, 12                                    # segundos que espera el habitante, y lo que se espera a que abra un programa


def ask(app, method, *args):
    """Una orden a un programa propio que ya está abierto. Devuelve lo que contesta, o None si no está."""
    out = subprocess.run(['busctl', '--user', '--json=short', '--timeout=6', '--auto-start=no', 'call', app, '/' + app.rsplit('.', 1)[1], app, method, *(['s' * len(args), *args] if args else [])], capture_output=True, text=True, timeout=9)
    if out.returncode:
        return None
    return json.loads(out.stdout)['data'][0] if out.stdout.strip() and json.loads(out.stdout).get('data') else ''


def tabs(rows):
    """Las direcciones abiertas en el navegador, de lo que él mismo cuenta."""
    try:
        return [t['url'] for w in json.loads(rows or '[]') for t in w.get('tabs', [])]
    except (ValueError, TypeError, KeyError):
        return []


class Ayudantes:
    def __init__(self, hub):
        self.hub, self.now, self.last = hub, {}, 0.0

    def quiet(self):
        """Cuándo no se molesta a nadie."""
        h = self.hub
        return (not motor.settings()['activo'] or not nimbo_extras.on('habitantes') or h.locked or getattr(h, 'sleeping', False) or getattr(h, 'mounting', None) is not None
                or time.time() < getattr(h, 'dnd_until', 0) or not h.windows or time.monotonic() - self.last < 20)

    # ----- cuándo -----
    def opened(self, key):
        """Se acaba de abrir una ventana: se le deja respirar y se mira si hay algo que ofrecer."""
        QTimer.singleShot(2600, lambda: self.meet(key))

    def meet(self, key):
        row = self.hub.native.clients.get(key)
        app = str((row or {}).get('app', '')).removesuffix('.desktop')
        if not row or app not in (motor.FILES, motor.MAIL, motor.WEB, motor.DIARY) or 'privado' in row.get('title', '') or self.quiet() or row.get('asked'):
            return
        if sum(str(m.get('app', '')).removesuffix('.desktop') == app for m in self.hub.native.clients.values()) > 1:
            return                                       # ya tenías otra igual: sabes a lo que vas

        def work():
            return motor.on_open(app, tabs(ask(app, 'Estado')) if app == motor.WEB else ())
        self.hub.submit('ayuda-' + key, work, lambda offer: self.offer(offer, key))

    def beat(self):
        """Cada medio minuto: algo nuevo en un programa cerrado, o alguien que espera en la ciudad."""
        if self.quiet():
            return
        running = {str(m.get('app', '')).removesuffix('.desktop') for m in self.hub.native.clients.values()}
        asks = [] if self.seeing_city() else list(self.hub.state.get('preguntas') or [])
        self.hub.submit('ayuda', lambda: motor.on_closed(running, asks), self.offer)

    def seeing_city(self):
        return any(c.isVisible() for w in self.hub.windows for c in w.compas if getattr(c, 'session', None)) or any(w.here() in ('chat', 'agents') for w in self.hub.windows)

    # ----- dónde -----
    def window_spot(self, key):
        for w in self.hub.windows:
            view = w.pages.get('workspace')
            if view is not None and w.here() == 'workspace' and not w.city_mode and key in (rows := view.frames()):
                hole = rows[key][1]
                at = w.screen().geometry().topLeft() + view.port.mapTo(w, QPoint(hole.center().x(), hole.top()))
                return [at.x() + hole.width() // 5, at.y()]
        return None

    def icon_spot(self, app):
        screens = self.hub.windows
        with_dock = [w for w in screens if w.dock.isVisible()] or screens
        keys = [f'{kind}:{name}' for name in (*ICONS.get(app, (app,)), app.lower()) for kind in ('ancla', 'app')] if app else []
        for w in with_dock:
            spot = next((s for k in (*keys, 'ciudad') if (s := w.dock.spot_of(k))), None)
            if spot:
                at = w.screen().geometry().topLeft() + spot
                return [at.x(), at.y()]
        at = with_dock[0].screen().geometry()
        return [at.center().x(), at.bottom()]

    # ----- decir y hacer -----
    def offer(self, row, key=None):
        if not isinstance(row, dict) or self.quiet():
            return
        spot = self.window_spot(key) if key else self.icon_spot(row['app'])
        if not spot:
            return
        ident = uuid.uuid4().hex[:12]
        self.last = time.monotonic()
        text = json.dumps({'id': ident, 'texto': row['texto'], 'sitio': spot, 'casa': row.get('casa', ''), 'segundos': STAYS})
        self.now = {ident: (row, key, time.monotonic())}

        def said(reply):
            if reply != 'ok':                            # nadie libre, o están concentrados: otra vez será
                self.now.pop(ident, None)
            elif row['tema'] != 'resumen':
                motor.spoken(row)
        self.hub.submit('ayuda-dice', lambda: ask('org.nimbo.Habitantes', 'Ayuda', text), said)

    def answer(self, ident, what):
        """Han tocado al que preguntaba: 'si', 'no' o 'nunca'."""
        row, key, at = self.now.pop(ident, (None, None, 0))
        if not row or self.hub.locked or time.monotonic() - at > STAYS + 30:
            return
        if what == 'nunca':
            return motor.hush(row['tema'])
        if row['tema'] != 'resumen':
            motor.taken(row['tema'])                     # un «ahora no» también es hacer caso
        if what == 'si':
            self.do(row, key)

    def do(self, row, key):
        what, bridge = row['hace'], self.hub.bridge
        if 'ir' in what:
            return bridge.Ir('pagina:taller/' + what['ir'])
        if 'ciudad' in what:
            return bridge.Conversation(what['ciudad'])
        if 'resume' in what:
            return self.sum_up()
        app, data = row['app'], json.dumps(what['dato'])
        key = key if key in self.hub.native.clients else next((k for k, m in self.hub.native.clients.items() if str(m.get('app', '')).removesuffix('.desktop') == app), None)
        screen = self.hub.working_screen()
        if key:
            bridge.Select(key)
        else:
            self.last = time.monotonic() + 25            # la va a abrir él: que no venga otro a ofrecer lo mismo
            screen.open_pin(app)

        def work():
            until = time.monotonic() + WAITS
            while True:
                said = ask(app, what['metodo'], data)
                if said is not None and not said.startswith('!Ya no hay'):
                    return said
                if time.monotonic() > until:
                    return '!No ha llegado a abrirse.'
                time.sleep(.4)

        def done(said):
            if isinstance(said, Exception) or str(said).startswith('!'):
                return screen.toast('Habitantes', str(said).lstrip('!') if not isinstance(said, Exception) else 'No he podido hacerlo.')
            if row.get('luego') == 'resumir':
                QTimer.singleShot(24000, self.offer_summary)
        self.hub.submit('ayuda-hace', work, done)

    # ----- lo único que usa IA, y es la de este PC -----
    def offer_summary(self):
        key, row = self.hub.facing() or (None, {}) if self.hub.windows else (None, {})
        if key and str(row.get('app', '')).removesuffix('.desktop') == motor.MAIL:
            self.last = 0.0
            self.offer({'tema': 'resumen', 'marca': key, 'app': motor.MAIL, 'texto': '¿Te lo resumo en tres líneas? Lo hace la IA de este PC, sin gastar nada.', 'hace': {'resume': 1}}, key)

    def sum_up(self):
        compa = self.hub.bridge.helper('local')
        if compa and hasattr(compa, 'beside'):
            compa.beside(True)
            compa.view.input.setPlainText('Resume este correo en tres líneas y dime si me piden algo.')
            compa.view.send()
