"""Modo cine: con un vídeo a pantalla completa en una pantalla, las demás se apagan como la sala.

· KWin (isla.js) dice qué ventanas están a pantalla completa y a la vista; quién reproduce lo dice cada programa (MPRIS) y, si no, su sonido.
· Un juego, una presentación o un documento a pantalla completa no apagan nada: hace falta un vídeo en marcha.
· En pausa, media luz. Si llevas el ratón a la pantalla apagada, o trabajas en ella, se enciende; al volver a la película se apaga.
· El velo nunca recoge clics. Lo lleva la isla: si la isla se cierra, no queda ninguno.
"""
import json
import math
import random
import subprocess
import time
from pathlib import Path

CONF = Path.home() / '.config/nimbo/cine.json'
DARK, HALF = .955, .6                                    # cuánto tapa el velo en marcha y en pausa
HAND, BACK, SETTLE, ASK = 8, 2.5, 1.2, 3                 # sin mover el ratón; al volver a la película; para no parpadear; cada cuánto se mira el sonido
VIDEO = ('chrome', 'chromium', 'firefox', 'librewolf', 'zen', 'brave', 'vivaldi', 'opera', 'msedge', 'microsoft-edge', 'nimbo.navegador', 'nimbo.visor', 'vlc', 'mpv', 'haruna', 'dragonplayer',
         'celluloid', 'totem', 'showtime', 'smplayer', 'clapper', 'stremio', 'kodi', 'plex', 'jellyfin', 'freetube')


def settings(**changes):
    try:
        now = json.loads(CONF.read_text())
    except (OSError, ValueError):
        now = {}
    now = {'activo': not isinstance(now, dict) or now.get('activo') is not False} | changes
    if changes:
        CONF.parent.mkdir(parents=True, exist_ok=True)
        new = CONF.with_suffix('.nuevo')
        new.write_text(json.dumps(now))
        new.replace(CONF)
    return now


def family(pid, proc=Path('/proc')):
    """Un proceso y los que lo abrieron: el sonido del navegador sale de un hijo suyo."""
    out = []
    while pid > 1 and pid not in out and len(out) < 12:
        out.append(pid)
        try:
            pid = int((proc / str(pid) / 'stat').read_text().rpartition(')')[2].split()[1])
        except (OSError, ValueError, IndexError):
            break
    return out


def knows(app):
    return any(v in str(app).lower() for v in VIDEO)


def showing(rows, players, sounds, was='', kin=family):
    """(ventana, 'marcha' o 'pausa') de lo que se está viendo. rows: a pantalla completa; players: (proceso, estado); sounds: procesos que suenan."""
    for r in rows:
        mine = [state for pid, state in players if r['pid'] in kin(pid)]
        if 'Playing' in mine or knows(r['app']) and any(r['pid'] in kin(p) for p in sounds):
            return r, 'marcha'
    for r in rows:                                       # en pausa solo cuenta lo que ya se estaba viendo
        if r['id'] == was:
            return r, 'pausa'
    return None, ''


class Luces:
    """Qué pantallas se quedan encendidas aunque haya película. Sin dibujo, para poder probarlo."""

    def __init__(self, clock=time.monotonic):
        self.clock, self.keep, self.film = clock, {}, None

    def start(self, film, active):
        if film != self.film:
            self.film, self.keep = film, {}
            if film and active and active != film:
                self.keep[active] = math.inf

    def back(self, wait=BACK):
        """De vuelta en la película: las demás se apagan enseguida."""
        soon = self.clock() + wait
        self.keep = {k: min(v, soon) for k, v in self.keep.items()}

    def hand(self, place):
        if place == self.film:
            self.back()
        else:
            self.keep[place] = max(self.keep.get(place, 0), self.clock() + HAND)

    def work(self, place):
        if place == self.film:
            self.back()
        else:
            self.keep[place] = math.inf

    def lit(self, place):
        return place == self.film or self.keep.get(place, 0) > self.clock()


def shards(w, h, left, rng=random):
    """La pantalla partida en vidrios: [(puntos, cuándo le toca, de 0 a 1)]. Se apagan desde el lado más lejano a la película."""
    nx, ny = max(4, round(w / 230)), max(3, round(h / 230))
    dot = [[(w * i / nx + (rng.uniform(-.32, .32) * w / nx if 0 < i < nx else 0), h * j / ny + (rng.uniform(-.32, .32) * h / ny if 0 < j < ny else 0)) for i in range(nx + 1)] for j in range(ny + 1)]
    out = []
    for j in range(ny):
        for i in range(nx):
            a, b, c, d = dot[j][i], dot[j][i + 1], dot[j + 1][i + 1], dot[j + 1][i]
            for tri in (((a, b, c), (a, c, d)) if rng.random() < .5 else ((a, b, d), (b, c, d))):
                far = sum(p[0] for p in tri) / 3 / w
                out.append((tri, min(1, max(0, (far if left else 1 - far) * .8 + rng.uniform(0, .2)))))
    return out


class Velo:
    LAST = 1.15

    def __init__(self, monitor, left, tints, still):
        import cairo
        from gi.repository import Gtk, GtkLayerShell
        self.monitor, self.tints, self.still = monitor, tints, still
        g = monitor.get_geometry()
        self.rows = [(p, late, random.choice(tints)) for p, late in shards(g.width, g.height, left)]
        self.was = self.now = self.goal = 0.0
        self.born, self.beating = 0.0, False
        w = self.w = Gtk.Window()
        w.set_app_paintable(True)
        w.set_title('Modo cine de Ágora')
        w.set_visual(w.get_screen().get_rgba_visual() or w.get_visual())
        GtkLayerShell.init_for_window(w)
        GtkLayerShell.set_namespace(w, 'nimbo-cine')
        GtkLayerShell.set_layer(w, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_monitor(w, monitor)
        for edge in (GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT, GtkLayerShell.Edge.BOTTOM):
            GtkLayerShell.set_anchor(w, edge, True)
        GtkLayerShell.set_exclusive_zone(w, -1)
        GtkLayerShell.set_keyboard_mode(w, GtkLayerShell.KeyboardMode.NONE)
        w.connect('draw', self.draw)
        w.connect('realize', lambda w: w.input_shape_combine_region(cairo.Region()))      # los clics pasan siempre
        w.show_all()
        w.input_shape_combine_region(cairo.Region())

    def to(self, goal):
        if goal == self.goal:
            return
        from gi.repository import GLib
        self.was, self.goal, self.born = self.now, goal, time.monotonic()
        if not self.beating:
            self.beating = True
            GLib.timeout_add(33, self.beat)

    def lasts(self):
        return .01 if self.still else self.LAST if self.goal > self.was else .45

    def beat(self):
        if not self.w:
            return False
        k = min(1, (time.monotonic() - self.born) / self.lasts())
        self.now = self.was + (self.goal - self.was) * k
        self.w.queue_draw()
        if k < 1:
            return True
        self.beating = False
        if not self.goal:
            self.close()
        return False

    def close(self):
        if self.w:
            self.w.destroy()
            self.w = None

    def draw(self, _w, c):
        import cairo
        c.set_operator(cairo.OPERATOR_SOURCE)
        k = min(1, (time.monotonic() - self.born) / self.lasts())
        if k >= 1 or self.goal < self.was:               # quieto, o encendiéndose: todo a la vez
            c.set_source_rgba(0, 0, .012, self.now if k < 1 else self.goal)
            c.paint()
            return True
        c.set_source_rgba(0, 0, 0, 0)
        c.paint()
        c.set_antialias(cairo.ANTIALIAS_NONE)            # si no, entre vidrio y vidrio se ve una raya
        for points, late, tint in self.rows:
            p = min(1, max(0, k * 1.6 - late * .6))
            e = p * p * (3 - 2 * p)
            glow = .34 * math.sin(math.pi * p) if self.was == 0 else 0      # cada vidrio da un último destello de su color
            for n, (x, y) in enumerate(points):
                (c.line_to if n else c.move_to)(x, y)
            c.close_path()
            c.set_source_rgba(*(v * glow for v in tint), self.was + (self.goal - self.was) * e)
            c.fill()
        return True


class Cine:
    def __init__(self, isla):
        self.isla, self.lights, self.veils = isla, Luces(), {}
        self.rows, self.active, self.sounds, self.asked, self.asking = [], None, [], -99, False
        self.film, self.state, self.next, self.since, self.beating = None, '', ('', ''), 0, False

    # ----- lo que cuenta KWin -----
    def full(self, text):
        try:
            said = json.loads(text)
            self.rows = [{'id': str(r['id']), 'pid': int(r['pid']), 'app': str(r['app']), 'at': (int(r['x']), int(r['y']))} for r in said['llenas'][:12]]
            active = tuple(int(v) for v in said['activa']) if said.get('activa') else None
        except (ValueError, KeyError, TypeError):
            return
        if active != self.active:
            self.active = active
            if self.film and active:
                self.lights.work(active)
        self.look()

    def hand(self, x, y):
        if self.film:
            self.lights.hand((x, y))
            self.show()

    def toggle(self):
        on = not settings()['activo']
        settings(activo=on)
        self.look()
        return on

    # ----- qué se está viendo -----
    def listen(self):
        """Quién suena, sin parar a la isla. Solo si hay un navegador o un reproductor a pantalla completa que no lo ha dicho él."""
        import os
        import threading
        from gi.repository import GLib

        def ask():
            found = []
            try:
                out = subprocess.run(['pactl', '-f', 'json', 'list', 'sink-inputs'], capture_output=True, text=True, timeout=5, env={**os.environ, 'LC_ALL': 'C.UTF-8'}).stdout
                for r in json.loads(out or '[]'):
                    p = r.get('properties') or {}
                    pid = str(p.get('pipewire.sec.pid') or p.get('application.process.id') or '')
                    if not r.get('corked') and pid.isdigit():
                        found += {int(pid), int(v) if (v := str(p.get('application.process.id') or '')).isdigit() else int(pid)}
            except (OSError, ValueError, subprocess.SubprocessError):
                pass

            def came():
                self.asking, self.sounds = False, found
                self.look()
                return False
            GLib.idle_add(came)
        self.asked, self.asking = time.monotonic(), True
        threading.Thread(target=ask, daemon=True).start()

    def look(self):
        now = time.monotonic()
        self.rows = [r for r in self.rows if Path('/proc', str(r['pid'])).exists()]      # si el programa muere, nadie se queda a oscuras
        rows = self.rows if self.rows and not self.isla.book.locked and settings()['activo'] else []
        players = self.isla.music.players() if rows else []
        row, state = showing(rows, players, self.sounds, self.film['id'] if self.film else '')
        said = any(r['pid'] in family(pid) for r in rows for pid, _ in players)
        if rows and not said and any(knows(r['app']) for r in rows) and not self.asking and now - self.asked > ASK:
            self.listen()
        key = (row['id'] if row else '', state)
        if key != self.next:
            self.next, self.since = key, now
        gone = self.film and self.film['id'] not in [r['id'] for r in rows]
        if gone or key != (self.film['id'] if self.film else '', self.state) and now - self.since >= SETTLE:
            self.film, self.state = (None, '') if gone else (row, state)
            if gone:
                self.next, self.since = ('', ''), now
        if self.film:                                    # la película puede cambiar de pantalla
            self.film = next(r for r in rows if r['id'] == self.film['id'])
        self.lights.start(self.film['at'] if self.film else None, self.active)
        self.show()
        if rows and not self.beating:
            from gi.repository import GLib
            self.beating = True
            GLib.timeout_add(500, self.beat)

    def beat(self):
        """Solo corre mientras hay algo a pantalla completa."""
        if not self.rows:
            self.beating = False
            return False
        self.look()
        return True

    # ----- apagar y encender -----
    def show(self):
        from gi.repository import Gdk
        display = Gdk.Display.get_default()
        there = {(m.get_geometry().x, m.get_geometry().y): m for m in (display.get_monitor(k) for k in range(display.get_n_monitors()))}
        for at, v in list(self.veils.items()):
            if not v.w or there.get(at) is not v.monitor:
                v.close()
                del self.veils[at]
        busy = {r['at'] for r in self.rows}
        for at, monitor in there.items():
            goal = 0 if not self.film or at in busy or self.lights.lit(at) else DARK if self.state == 'marcha' else HALF
            if goal and at not in self.veils:
                self.veils[at] = Velo(monitor, at[0] < self.film['at'][0], self.isla.tints(), self.isla.still)
            if at in self.veils:
                self.veils[at].to(goal)

    def clear(self):
        for v in self.veils.values():
            v.close()
        self.veils = {}
        self.film, self.state = None, ''
