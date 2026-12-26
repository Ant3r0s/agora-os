"""La música en la isla: qué suena, en pequeño, y sus mandos al tocarla. Vale para Música y para cualquier programa que se deje mandar."""
import json
import math
import time
from pathlib import Path

import cairo
import tono
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, PangoCairo

from isla_formas import leaded, rgb, rounded, spring

FACE, PATH, OURS = 'org.mpris.MediaPlayer2', '/org/mpris/MediaPlayer2', 'org.mpris.MediaPlayer2.agora_musica'
WIDE, HIGH, ART = 360, 128, 62
STAY, FORGET, READ = 5, 600, 4                           # abierta sin el ratón, en pausa, diciendo el título
COLOR = '#c86bd9'


def clock(seconds):
    m, s = divmod(int(max(0, seconds)), 60)
    return f'{m // 60}:{m % 60:02d}:{s:02d}' if m >= 60 else f'{m}:{s:02d}'


def choose(rows, last, now):
    """Quién sale: el que suena (el de antes, si sigue), y si no, el que acabas de parar."""
    live = [k for k, r in rows.items() if r['status'] == 'Playing']
    if live:
        return last if last in live else OURS if OURS in live else live[0]
    idle = [k for k, r in rows.items() if r['status'] == 'Paused' and r['heard'] and now - r['heard'] < FORGET]
    return last if last in idle else max(idle, key=lambda k: rows[k]['heard'], default='')


class Musica:
    def __init__(self, isla):
        self.isla, self.bus, self.rows, self.owners, self.who = isla, None, {}, {}, ''
        self.open, self.born, self.left, self.beat, self.told, self.title = False, 0, 0, 0, -99, ''
        self.pics, self.hushed, self.bar, self.shades, self.wrote, self.pids = {}, set(), None, {}, None, {}

    def start(self, bus):
        self.bus = bus
        self.share()
        bus.signal_subscribe(None, 'org.freedesktop.DBus.Properties', 'PropertiesChanged', PATH, None, 0, lambda _b, who, *_: self.ask(self.owners.get(who, '')))
        bus.signal_subscribe('org.freedesktop.DBus', 'org.freedesktop.DBus', 'NameOwnerChanged', '/org/freedesktop/DBus', FACE, Gio.DBusSignalFlags.MATCH_ARG0_NAMESPACE, lambda *a: self.moved(*a[5].unpack()))
        self.call('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus', 'ListNames', None, lambda got: [self.meet(n) for n in got[0] if n.startswith(FACE + '.')])

    def call(self, name, path, face, method, args=None, then=None):
        def done(bus, result):
            try:
                got = bus.call_finish(result).unpack()
            except GLib.Error:
                return
            if then:
                then(got)
        self.bus.call(name, path, face, method, args, None, Gio.DBusCallFlags.NO_AUTO_START, 3000, None, done)

    # ----- quién hay -----
    def meet(self, name):
        if name.endswith('.playerctld'):
            return
        self.call('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus', 'GetNameOwner', GLib.Variant('(s)', (name,)), lambda got: (self.owners.__setitem__(got[0], name), self.ask(name)))
        self.call('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus', 'GetConnectionUnixProcessID', GLib.Variant('(s)', (name,)), lambda got: self.pids.__setitem__(name, got[0]))

    def moved(self, name, _old, new):
        self.owners = {k: v for k, v in self.owners.items() if v != name}
        if new:
            return self.meet(name)
        self.rows.pop(name, None)
        self.pids.pop(name, None)
        self.hushed.discard(name)
        return self.settle()

    def ask(self, name):
        if name:
            self.call(name, PATH, 'org.freedesktop.DBus.Properties', 'GetAll', GLib.Variant('(s)', (FACE + '.Player',)), lambda got: self.learn(name, got[0]))

    def learn(self, name, got):
        if name not in self.owners.values():             # se fue mientras contestaba
            return
        meta, now, old = got.get('Metadata') or {}, time.monotonic(), self.rows.get(name) or {}
        text = lambda key: ', '.join(map(str, v)) if isinstance(v := meta.get(key) or '', list) else str(v)
        status = str(got.get('PlaybackStatus') or 'Stopped')
        number = lambda v: v if isinstance(v, (int, float)) else 0
        self.rows[name] = {'status': status, 'title': text('xesam:title')[:200], 'artist': text('xesam:artist')[:120], 'art': str(meta.get('mpris:artUrl') or ''), 'track': str(meta.get('mpris:trackid') or ''),
                           'long': number(meta.get('mpris:length')) / 1e6, 'at': number(got.get('Position')) / 1e6, 'when': now, 'seek': bool(got.get('CanSeek')),
                           'next': bool(got.get('CanGoNext')), 'back': bool(got.get('CanGoPrevious')), 'heard': now if status == 'Playing' else old.get('heard', 0)}
        if status == 'Playing':
            self.hushed.discard(name)
        self.settle()
        self.isla.cine.look()

    def players(self):
        """(proceso, estado) de todo lo que se deja mandar: lo usa el modo cine."""
        return [(self.pids[k], r['status']) for k, r in self.rows.items() if k in self.pids]

    def settle(self):
        """Decide quién sale y despierta lo justo."""
        was = self.who, self.title
        self.who = choose({k: r for k, r in self.rows.items() if k not in self.hushed and (r['title'] or r['artist'])}, self.who, time.monotonic())
        self.title = self.now()['title'] if self.who else ''
        if (self.who, self.title) != was and self.who and self.now()['status'] == 'Playing':
            self.told = time.monotonic()
        if not self.who:
            self.open = False
        if self.who or was[0]:
            self.run()
            self.isla.wake()
        self.share()

    def share(self):
        """Deja escrito qué suena en Música y de qué colores es. De otros programas no se cuenta nada."""
        r = self.now() if self.who == OURS else None
        row = {'titulo': r['title'], 'autor': r['artist'], 'suena': r['status'] == 'Playing', 'colores': self.shade(r['art'])} if r else {}
        if row != self.wrote:
            self.wrote = row
            try:
                tono.write(row)
            except OSError as error:
                print('Isla: colores;', str(error)[:120], flush=True)

    def shade(self, url):
        if url not in self.shades:
            pix = self.picture(url, 40) if url else None
            self.shades = dict(list(self.shades.items())[-8:]) | {url: tono.palette(pix.get_pixels(), pix.get_rowstride(), pix.get_n_channels(), pix.get_width(), pix.get_height()) if pix else []}
        return self.shades[url]

    def hue(self):
        rows = self.shade(self.now().get('art', '')) if self.who else []
        return rows[0]['c'] if rows else COLOR

    def now(self):
        return self.rows.get(self.who) or {}

    def on(self):
        return bool(self.who) and not self.isla.full

    def at(self):
        r = self.now()
        if not r:
            return 0
        at = r['at'] + (time.monotonic() - r['when'] if r['status'] == 'Playing' else 0)
        return min(at, r['long']) if r['long'] else at

    # ----- latido -----
    def run(self, ms=16):
        if self.beat != ms:
            self.beat = ms
            GLib.timeout_add(ms, self.tick, ms)

    def tick(self, ms):
        if ms != self.beat:
            return False
        now, r = time.monotonic(), self.now()
        if not r or self.isla.book.locked:
            self.beat = 0
            return False
        if self.over():
            self.left = now
        if self.open and now - self.left > STAY:
            self.fold()
        if self.open and r['status'] == 'Playing' and now - r['when'] > 1:
            r['when'], r['at'] = now, self.at()
            self.ask(self.who)
        if r['status'] != 'Playing' and now - r['heard'] > FORGET:
            self.beat = 0
            self.settle()
            return False
        if self.on() and self.isla.shown():
            self.isla.w.queue_draw()
        busy = not self.isla.still and (now - self.born < .5 or now - self.told < .4 or READ < now - self.told < READ + .5)
        want = 16 if busy else 330 if self.on() and self.isla.shown() and r['status'] == 'Playing' or self.open else 2000
        if want != ms:
            self.run(want)
            return False
        return True

    def over(self):
        return bool(self.isla.over) and self.isla.over[0] == 'm'

    def fold(self, on=False):
        self.open, self.born, self.left = on, time.monotonic(), time.monotonic()
        if on:
            self.ask(self.who)
        self.run()

    # ----- mandos -----
    def do(self, key, x=0):
        name, r = self.who, self.now()
        if not name:
            return
        player = lambda method, args=None: self.call(name, PATH, FACE + '.Player', method, args, lambda _got: self.ask(name))
        self.left = time.monotonic()
        if key == 'abre':
            self.fold(True)
        elif key == 'cierra':
            self.fold()
        elif key in ('Previous', 'PlayPause', 'Next'):
            player(key)
        elif key == 'para':
            self.hushed.add(name)
            player('Stop' if name == OURS else 'Pause')
            self.settle()
        elif key == 'salta' and self.bar and r['long'] and r['track'].startswith('/'):
            at = max(0, min(1, (x - self.bar[0]) / self.bar[1])) * r['long']
            r['at'], r['when'] = at, time.monotonic()
            player('SetPosition', GLib.Variant('(ox)', (r['track'], int(at * 1e6))))
        elif key == 'programa':
            self.go(name, r)
            self.fold()

    def go(self, name, r):
        """A la ventana de quien suena; si Música está sin ventana, la abre."""
        centro = lambda method, args, then=None: self.call('org.nimbo.Centro', '/Centro', 'org.nimbo.Centro', method, args, then)
        raise_ = lambda: self.call(name, PATH, FACE, 'Raise')

        def found(got):
            rows = json.loads(got[0] or '[]')
            hit = next((w for w in rows if w['app'].lower().removesuffix('.desktop') == 'org.nimbo.musica'), None) if name == OURS else next((w for w in rows if r['title'] and r['title'][:40] in w['titulo']), None)
            if hit:
                centro('Select', GLib.Variant('(s)', (hit['clave'],)))
            raise_()
        if self.bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus', 'NameHasOwner', GLib.Variant('(s)', ('org.nimbo.Centro',)), None, 0, 1000, None).unpack()[0]:
            centro('Ventanas', None, found)
        else:
            raise_()

    # ----- pintar -----
    def picture(self, url, size):
        """La carátula, si está en este equipo. De fuera no se baja nada."""
        if (url, size) not in self.pics:
            pix = None
            try:
                path = Gio.File.new_for_uri(url).get_path() if url.startswith('file://') else ''
                if path and Path(path).is_file() and Path(path).stat().st_size < 8_000_000:
                    pix = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, size * 2, size * 2, True)
                    side = min(pix.get_width(), pix.get_height())
                    pix = pix.new_subpixbuf((pix.get_width() - side) // 2, (pix.get_height() - side) // 2, side, side).scale_simple(size, size, GdkPixbuf.InterpType.BILINEAR)
            except (GLib.Error, OSError, ValueError):
                pix = None
            self.pics = dict(list(self.pics.items())[-5:]) | {(url, size): pix}
        return self.pics[url, size]

    def cover(self, c, x, y, s, r):
        pix = self.picture(r['art'], int(s))
        if not pix:
            leaded(c, x, y, s, COLOR)
            c.set_source_rgb(1, 1, 1)
            c.arc(x + s * .4, y + s * .68, s * .11, 0, 6.2832)
            c.fill()
            c.set_line_width(max(1.2, s * .06))
            c.move_to(x + s * .49, y + s * .68)
            c.line_to(x + s * .49, y + s * .3)
            c.line_to(x + s * .68, y + s * .38)
            c.stroke()
            return
        c.save()
        rounded(c, x, y, s, s, s * .24)
        c.clip()
        Gdk.cairo_set_source_pixbuf(c, pix, x, y)
        c.paint()
        c.restore()

    def bars(self, c, x, y, h, playing):
        """Tres vidrios que suben y bajan mientras suena."""
        now = time.monotonic()
        for k, color in enumerate(('#ff8f6b', '#f5b21d', '#25c0c8')):
            tall = h * (.35 + .6 * abs(math.sin(now * (2.1 + k * .7) + k * 1.9))) if playing and not self.isla.still else h * (.5, .85, .6)[k] if playing else 3
            rounded(c, x + k * 5, y + (h - tall) / 2, 3.4, tall, 1.7)
            c.set_source_rgb(*rgb(color))
            c.fill()

    def said(self):
        """Cuánto título se enseña en pequeño: al cambiar de canción y con el ratón encima."""
        age = time.monotonic() - self.told
        out = min(1, age / .3) if age < READ else max(0, 1 - (age - READ) / .4)
        return 1 if self.over() else round(out) if self.isla.still else out

    def label(self, c):
        r = self.now()
        return self.isla.text(c, r['title'] or r['artist'], 13, True, 150)

    def asks(self):
        """Motivos para que la cápsula salga: está abierta, o acaba de empezar otra canción."""
        return self.on() and (self.open or time.monotonic() - self.told < READ + .4)

    def grow(self):
        """Cuánto ha crecido la cápsula: 0 recogida, 1 del todo."""
        age = time.monotonic() - self.born
        if self.isla.still:
            return int(self.open)
        return max(.01, spring(age / .36)) if self.open else max(0, 1 - age / .16)

    def width(self, c):
        return 63 + (self.label(c).get_pixel_size()[0] + 9) * self.said()

    def inside(self, c, x, y, w, h):
        """Su mitad de la cápsula, tras una junta de plomo."""
        r, size = self.now(), 20
        seam = cairo.LinearGradient(0, y + 5, 0, y + h - 5)
        for at, alpha in ((0, 0), (.5, .3), (1, 0)):
            seam.add_color_stop_rgba(at, *self.isla.ink(), alpha)
        c.set_source(seam)
        c.rectangle(x - .5, y + 5, 1, h - 10)
        c.fill()
        self.cover(c, x + 9, y + (h - size) / 2, size, r)
        self.bars(c, x + 38, y + h / 2 - 7, 14, r['status'] == 'Playing')
        if self.said() > .6:
            t = self.label(c)
            c.move_to(x + 59, y + h / 2 - t.get_pixel_size()[1] / 2)
            c.set_source_rgba(*self.isla.ink(), (self.said() - .6) / .4)
            PangoCairo.show_layout(c, t)
        self.isla.hits.append((x, 0, w, y + h, 'm', 'abre'))

    def card(self, c, mid, y):
        """Los mandos, dentro de la cápsula ya crecida."""
        isla, r, hits = self.isla, self.now(), self.isla.hits
        left, right, ink = mid - WIDE / 2 + 14, mid + WIDE / 2 - 14, isla.ink()
        over = isla.over[1] if self.over() else ''

        def words(text, px, bold, wide, ax, ay, alpha=1.0, side=0):
            t = isla.text(c, text, px, bold, wide)
            c.move_to(ax - t.get_pixel_size()[0] * side, ay)
            c.set_source_rgba(*ink, alpha)
            PangoCairo.show_layout(c, t)
        self.cover(c, left, y + 13, ART, r)
        text = left + ART + 12
        words(r['title'] or 'Sin título', 14, True, right - text - 26, text, y + 13)
        words(r['artist'], 12.5, False, right - text - 26, text, y + 33, .8)
        name = 'Música' if self.who == OURS else self.who.removeprefix(FACE + '.').split('.')[0].capitalize()
        hits.insert(0, (left, y + 13, right - left - 26, 40, 'm', 'programa'))
        hits.insert(0, (left, y + 13, ART, ART, 'm', 'programa'))
        # por dónde va
        top = y + 62
        self.bar = None
        if r['long']:
            at, self.bar = self.at(), (text, right - text)
            for wide, color, alpha in ((right - text, ink, .18), (max(5, (right - text) * at / r['long']), rgb(self.hue(), .1), 1)):
                rounded(c, text, top, wide, 5, 2.5)
                c.set_source_rgba(*color, alpha)
                c.fill()
            words(f"{clock(at)} de {clock(r['long'])}", 11, False, 120, text, top + 8, .75)
            if r['seek'] and r['track'].startswith('/'):
                hits.insert(0, (text, top - 7, right - text, 17, 'm', 'salta'))
        else:
            words('En directo' if r['status'] == 'Playing' else 'En pausa', 11, True, 120, text, top - 1, .75)
        # mandos
        line, playing = y + HIGH - 26, r['status'] == 'Playing'
        for k, (key, can) in enumerate((('Previous', r['back']), ('PlayPause', True), ('Next', r['next']))):
            cx, big = left + 17 + k * 42, key == 'PlayPause'
            c.arc(cx, line, 17 if big else 15, 0, 6.2832)
            c.set_source_rgba(*rgb(self.hue()), .95 if big else .5 if over == key else .22)
            c.fill()
            c.set_source_rgba(*((1, 1, 1) if big else ink), 1 if can else .35)
            if big and playing:
                for d in (-5.5, 1.5):
                    rounded(c, cx + d, line - 6, 4, 12, 1.4)
                    c.fill()
            elif big:
                c.move_to(cx - 4, line - 7)
                c.line_to(cx + 7, line)
                c.line_to(cx - 4, line + 7)
                c.fill()
            else:
                d = 1 if key == 'Next' else -1
                c.move_to(cx - 4 * d, line - 5.5)
                c.line_to(cx + 4 * d, line)
                c.line_to(cx - 4 * d, line + 5.5)
                c.fill()
                c.rectangle(cx + 4 * d - 1, line - 5.5, 2, 11)
                c.fill()
            if can:
                hits.insert(0, (cx - 19, line - 18, 38, 36, 'm', key))
        t = isla.text(c, 'Abrir ' + name, 12.5, True, 150)
        wide = t.get_pixel_size()[0] + 26
        rounded(c, right - wide, line - 15, wide, 30, 11)
        c.set_source_rgba(*rgb(self.hue()), .5 if over == 'programa' else .24)
        c.fill()
        c.move_to(right - wide + 13, line - t.get_pixel_size()[1] / 2)
        c.set_source_rgba(*ink)
        PangoCairo.show_layout(c, t)
        hits.insert(0, (right - wide, line - 15, wide, 30, 'm', 'programa'))
        # parar del todo
        cx, cy = right - 7, y + 21
        c.set_source_rgba(*ink, 1 if over == 'para' else .6)
        c.set_line_width(1.8)
        for d in (1, -1):
            c.move_to(cx - 4.5, cy - 4.5 * d)
            c.line_to(cx + 4.5, cy + 4.5 * d)
            c.stroke()
        hits.insert(0, (cx - 14, cy - 14, 28, 28, 'm', 'para'))
