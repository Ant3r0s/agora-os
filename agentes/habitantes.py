#!/usr/bin/python
"""Los habitantes de la ciudad, sobre tus ventanas de verdad. Cada uno es una superficie pequeña de layer-shell.

Se apagan solos con vídeo a pantalla completa, en el modo Ahorro y con la sesión bloqueada.
"""
import json
import math
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import cairo
import gi

gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
gi.require_version('GtkLayerShell', '0.1')
gi.require_version('PangoCairo', '1.0')
from gi.repository import Gdk, Gio, GLib, Gtk, Pango, PangoCairo  # noqa: E402

import nimbo_agente  # noqa: E402
import nimbo_routing  # noqa: E402
from globo import clear, move_to, surface  # noqa: E402
from habitantes_mundo import FOOT, SIZE, Dweller, cast, ledges  # noqa: E402

HERE = Path(__file__).parent
BUBBLE = 250


def rgb(color, alpha=1.0, light=1.0):
    return [min(1, int(color[i:i + 2], 16) / 255 * light) for i in (1, 3, 5)] + [alpha]


def oval(c, x, y, w, h):
    c.save()
    c.translate(x, y)
    c.scale(max(.01, w), max(.01, h))
    c.arc(0, 0, 1, 0, 2 * math.pi)
    c.restore()


def box(c, x, y, w, h, r):
    c.new_sub_path()
    for a, b, k in ((x + w - r, y + r, -1), (x + w - r, y + h - r, 0), (x + r, y + h - r, 1), (x + r, y + r, 2)):
        c.arc(a, b, r, k * math.pi / 2, (k + 1) * math.pi / 2)
    c.close_path()


def fill(c, color, edge=None, width=1.4):
    c.set_source_rgba(*color)
    if edge:
        c.fill_preserve()
        c.set_source_rgba(*edge)
        c.set_line_width(width)
        c.stroke()
    else:
        c.fill()


def line(c, x, y, a, b, width, color):
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_source_rgba(*color)
    c.set_line_width(width)
    c.move_to(x, y)
    c.line_to(a, b)
    c.stroke()


def draw(c, who, t):
    """Con los pies en (SIZE/2, SIZE-FOOT)."""
    s = who.state
    c.translate(SIZE / 2, SIZE - FOOT)
    walk = s in ('anda', 'lleva')
    if s != 'cae' and s != 'agarrado' and s != 'sube':
        oval(c, 0, 1, 15, 2.6)
        fill(c, (.1, .16, .3, .22))
    if s == 'sube':                                    # globo rojo
        line(c, 0, -34, 0, -47, 1.2, (.3, .35, .4, 1))
        oval(c, 0, -52, 7.5, 8)
        fill(c, rgb('#e8604f'))
        oval(c, -2.6, -55, 2, 2.4)
        fill(c, (1, 1, 1, .6))
    if who.flip:
        c.scale(-1, 1)
    if s in ('sienta', 'duerme'):
        c.translate(0, 5)
    if s == 'agarrado':
        c.rotate(math.sin(t * 9) * .16)
    bob = abs(math.sin(t * 9)) * 1.8 if walk else math.sin(t * 2.2) * .7
    c.translate(0, -bob)
    swing = math.sin(t * 9) * 5 if walk else math.sin(t * 16) * 4 if s in ('cae', 'agarrado') else 0
    (pluma if who.kind == 'pluma' else robot)(c, who, t, swing)
    if s in ('lleva', 'saluda'):                       # el informe
        c.save()
        c.translate(13, -20 + (math.sin(t * 5) * 2 if s == 'saluda' else 0))
        c.rotate(-.12)
        box(c, -9, -7, 18, 13, 2)
        fill(c, rgb('#fff8e2'), rgb('#c9a94e'), 1.3)
        c.move_to(-9, -6)
        c.line_to(0, 1)
        c.line_to(9, -6)
        c.set_source_rgba(*rgb('#c9a94e'))
        c.stroke()
        c.restore()
    if s == 'duerme':
        for i in range(3):
            f = (t * .4 + i / 3) % 1
            c.set_source_rgba(.4, .5, .65, 1 - f)
            c.set_font_size(7 + f * 5)
            c.move_to(12 + f * 7, -30 - f * 17)
            c.save()
            if who.flip:
                c.scale(-1, 1)
                c.move_to(-20 - f * 7, -30 - f * 17)
            c.show_text('z')
            c.restore()


def robot(c, who, t, swing):
    main, dark = rgb(who.color, 1, 1.22), rgb(who.color, 1, .74)
    leg = rgb('#3b5266')
    if who.state in ('sienta', 'duerme'):
        line(c, -4, -9, 7, -6, 4, leg)
        line(c, 3, -8, 13, -5, 4, leg)
    else:
        line(c, -4, -11, -4 + swing, -2, 4, leg)
        line(c, 4, -11, 4 - swing, -2, 4, leg)
    up = -9 if who.state == 'saluda' else 0
    line(c, -9, -19, -14, -12 + swing * .7, 3.6, leg)
    line(c, 9, -19, 14, -12 - swing * .7 + up, 3.6, leg)
    box(c, -10, -25, 20, 17, 6)
    fill(c, main, dark)
    box(c, -13, -44, 26, 20, 8)
    fill(c, (1, 1, 1, 1), dark)
    line(c, 0, -44, 0, -48, 1.8, dark)
    oval(c, 0, -49.5, 2.6, 2.6)
    fill(c, main)
    asleep = who.state == 'duerme' or t % 3.8 < .13
    for x in (-3, 7):
        if asleep:
            line(c, x - 2, -34, x + 2, -34, 1.8, rgb('#243d55'))
        else:
            oval(c, x, -34.5, 2.3, 3.6 if who.state != 'cae' else 4.4)
            fill(c, rgb('#243d55'))


def pluma(c, who, t, swing):
    beak = rgb('#e59a5b')
    if who.state not in ('sienta', 'duerme'):
        for x, k in ((-5, 1), (5, -1)):
            line(c, x, -9, x + swing * k * .7, -1, 2.4, beak)
            line(c, x + swing * k * .7, -1, x + swing * k * .7 + 4, -1, 2.4, beak)
    c.save()                                          # cola de plumín
    c.translate(-12, -17)
    c.rotate(-2.3 + math.sin(t * 4) * .12)
    c.move_to(0, -5)
    c.curve_to(10, -8, 18, -5, 26, 0)
    c.curve_to(18, 5, 10, 8, 0, 5)
    c.close_path()
    fill(c, rgb('#d9ab5c'))
    line(c, 9, 0, 25, 0, 1, rgb('#3a3056'))
    c.restore()
    oval(c, 0, -23, 17, 17.5)
    fill(c, rgb('#7d62ad'))
    oval(c, 4, -17, 11, 10.5)
    fill(c, rgb('#f3eafb'))
    c.save()
    c.translate(-6, -23)
    c.rotate(math.sin(t * 18) * .7 if who.state in ('cae', 'saluda', 'agarrado') else .08)
    box(c, -9, -3, 14, 17, 6.5)
    fill(c, rgb('#66509a'))
    c.restore()
    c.move_to(1, -50)
    c.curve_to(8, -43, 6, -37, 1, -37)
    c.curve_to(-5, -37, -6, -43, 1, -50)
    fill(c, rgb('#3a3056'))
    asleep = who.state == 'duerme' or t % 4.1 < .13
    for x in (3, 11):
        if asleep:
            line(c, x - 2.5, -28, x + 2.5, -28, 1.6, rgb('#3a3056'))
        else:
            oval(c, x, -28, 3.8, 4.3)
            fill(c, (1, 1, 1, 1))
            oval(c, x + 1, -28, 2, 2.4)
            fill(c, rgb('#3a3056'))
    c.move_to(13, -26)
    c.line_to(23, -23)
    c.line_to(13, -21)
    c.close_path()
    fill(c, beak)


class Skin:
    """La superficie de un habitante y su bocadillo."""

    def __init__(self, town, who, monitor):
        self.town, self.who, self.t0 = town, who, time.monotonic()
        self.g = monitor.get_geometry()
        self.w = surface(monitor, 'nimbo-habitante', SIZE, SIZE)
        self.w.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK)
        self.w.connect('draw', self.paint)
        self.w.connect('button-press-event', self.press)
        self.w.connect('motion-notify-event', self.motion)
        self.w.connect('button-release-event', self.release)
        self.b = surface(monitor, 'nimbo-habitante-dice', BUBBLE, 66)
        self.b.connect('draw', self.paint_bubble)
        self.layout = self.b.create_pango_layout('')
        self.layout.set_width((BUBBLE - 24) * Pango.SCALE)
        self.layout.set_height(-2)
        self.layout.set_ellipsize(Pango.EllipsizeMode.END)
        self.layout.set_wrap(Pango.WrapMode.WORD_CHAR)
        self.layout.set_font_description(Pango.FontDescription('Noto Sans 9'))
        self.at, self.shown, self.grab, self.trail = None, '', None, []
        self.place()
        self.w.show_all()
        self.w.input_shape_combine_region(cairo.Region(cairo.RectangleInt(14, 10, SIZE - 28, SIZE - 10)))      # solo el cuerpo recibe clics

    def place(self):
        # Siempre dentro de la pantalla: una superficie fuera de ella deja de recibir fotogramas y se congela.
        at = (round(min(max(0, self.who.x - self.g.x - SIZE / 2), self.g.width - SIZE)), round(min(max(0, self.who.y - self.g.y - SIZE + FOOT), self.g.height - SIZE)))
        if at != self.at:
            self.at = at
            move_to(self.w, *at)
        if self.who.message:
            x = min(max(4, self.who.x - self.g.x - BUBBLE / 2), self.g.width - BUBBLE - 4)
            y = self.who.y - self.g.y - SIZE - 64
            self.under = y < 0
            move_to(self.b, x, y if y >= 0 else self.who.y - self.g.y + 4)
            self.tip = self.who.x - self.g.x - x
        if self.who.message != self.shown:
            self.shown = self.who.message
            if self.shown:
                self.layout.set_text(self.shown, -1)
                self.b.show_all()
                self.b.input_shape_combine_region(cairo.Region())
                self.b.queue_draw()
            else:
                self.b.hide()

    def paint(self, _, c):
        clear(None, c)
        draw(c, self.who, time.monotonic() - self.t0)
        return True

    def paint_bubble(self, _, c):
        clear(None, c)
        high = self.layout.get_pixel_size()[1] + 14
        y = 6 if self.under else 58 - high
        box(c, 3, y, BUBBLE - 6, high, 9)
        fill(c, (1, 1, 1, .97), rgb(self.who.color), 1.5)
        tip = min(max(self.tip, 16), BUBBLE - 16)
        edge, far = (y, y - 6) if self.under else (y + high, y + high + 6)
        c.move_to(tip - 6, edge)
        c.line_to(tip, far)
        c.line_to(tip + 6, edge)
        fill(c, (1, 1, 1, 1))
        c.set_source_rgba(.14, .24, .33, 1)
        c.move_to(12, y + 7)
        PangoCairo.show_layout(c, self.layout)
        return True

    def press(self, _, event):
        if event.button == 3:
            self.town.menu(self, event)
        elif event.button == 1:
            self.grab = event.x, event.y, time.monotonic(), False
            self.trail = []
        return True

    def motion(self, _, event):
        if not self.grab:
            return True
        x, y, since, moved = self.grab
        dx, dy = event.x - x, event.y - y
        if moved or abs(dx) + abs(dy) > 7:
            self.grab = x, y, since, True
            self.who.state = 'agarrado'
            self.who.x += dx
            self.who.y += dy
            self.trail = (self.trail + [(time.monotonic(), self.who.x, self.who.y)])[-6:]
            self.place()
        return True

    def release(self, _, event):
        if not self.grab or event.button != 1:
            return True
        moved, self.grab = self.grab[3], None
        if not moved:
            self.town.poke(self)
        else:
            old = [p for p in self.trail if time.monotonic() - p[0] < .18]
            span = max(.03, time.monotonic() - old[0][0]) if old else 1
            self.who.throw((self.who.x - old[0][1]) / span if old else 0, (self.who.y - old[0][2]) / span if old else 0)
        return True

    def destroy(self):
        self.w.destroy()
        self.b.destroy()


class Town:
    JOKES = ('¿Te echo una mano?', 'Bonita ventana.', 'Desde aquí se ve todo.', 'Yo vigilo, tú sigue.', '¡Bájame, que me mareo!')

    def __init__(self):
        self.display = Gdk.Display.get_default()
        self.boxes, self.skins, self.seen, self.news, self.quiet = [], {}, {}, [], False
        self.last, self.counter, self.rate = time.monotonic(), 0, 0
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        info = Gio.DBusNodeInfo.new_for_xml('<node><interface name="org.nimbo.Habitantes"><method name="Ventanas"><arg type="s" direction="in"/></method></interface></node>')
        self.owner = None
        self.bus.register_object('/Habitantes', info.interfaces[0], self.windows, None, None)
        self.bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus', 'RequestName', GLib.Variant('(su)', ('org.nimbo.Habitantes', 4)), None, 0, 1500)
        Gio.bus_watch_name_on_connection(self.bus, 'org.kde.KWin', Gio.BusNameWatcherFlags.NONE, self.register, None)
        self.display.connect('monitor-removed', lambda *_: self.reset())
        self.display.connect('monitor-added', lambda *_: self.reset())
        self.look()
        GLib.timeout_add(1500, self.look)
        self.pace(66)

    def register(self, _conn, _name, owner):
        self.owner = owner
        subprocess.run(['qdbus6', 'org.kde.KWin', '/Scripting', 'org.kde.kwin.Scripting.unloadScript', 'nimbo-habitantes'], timeout=3, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.Popen([str(HERE / 'register-kwin-script'), 'nimbo-habitantes', str(HERE / 'habitantes.js')])

    def windows(self, _conn, sender, _path, _iface, _method, args, call):
        if sender == self.owner:
            try:
                self.boxes = [b for b in json.loads(args.unpack()[0]) if len(b) == 5][:60]
            except ValueError:
                pass
        call.return_value(None)

    def monitors(self):
        return [self.display.get_monitor(i) for i in range(self.display.get_n_monitors())]

    def reset(self):
        for skin in self.skins.values():
            skin.destroy()
        self.skins = {}

    def pace(self, ms):
        if ms != self.rate:
            self.rate = ms
            GLib.timeout_add(ms, self.tick, ms)

    # ----- quién sale -----
    def look(self):
        try:
            talks = nimbo_agente.live()
            engine = 'claude' if str(nimbo_routing.selected()).startswith('claude') else 'codex'
            jobs = []
            if self.counter % 3 == 0:
                from nimbo_largo import list_jobs
                self.jobs = list_jobs()[:6]
            jobs = getattr(self, 'jobs', [])
            self.counter += 1
            self.quiet = self.should_hide()
            if self.quiet:
                self.reset()
                return True
            self.finished(talks + jobs)
            wanted = cast(talks, jobs, engine)
            for ident, info in wanted.items():
                skin = self.skins.get(ident)
                if skin and skin.who.kind != info['kind']:
                    skin.who.leaving = True
                    self.skins[ident + '-viejo'] = self.skins.pop(ident)
                    skin = None
                if not skin:
                    skin = self.spawn(ident, info)
                if info['text'] and skin.who.name + ': ' + info['text'] != getattr(skin, 'told', '') and not skin.who.goal:
                    skin.told = skin.who.name + ': ' + info['text']
                    skin.who.say(skin.told[:120], 5)
            for ident, skin in self.skins.items():
                if ident not in wanted and not ident.startswith('informe-'):
                    skin.who.leaving = True
        except Exception as error:
            print('habitantes:', type(error).__name__, str(error)[:160], flush=True)
        return True

    def should_hide(self):
        if any(b[4] for b in self.boxes):
            return True
        try:
            if json.loads((Path.home() / '.config/nimbo/rutina.json').read_text()).get('active') in ('ahorro', 'presentacion'):
                return True
        except (OSError, ValueError, AttributeError):
            pass
        return False

    def finished(self, rows):
        """Al acabar un trabajo, alguien trae el informe. Una vez, y solo si llevaba un rato."""
        for row in rows:
            before, self.seen[row['id']] = self.seen.get(row['id']), row.get('status')
            if before in ('ejecutando', 'preparando') and row.get('status') in ('terminado', 'a medias', 'error', 'no conseguido') and time.time() - row.get('at', 0) > 12:
                good = row['status'] == 'terminado'
                info = dict(kind='robot', color='#3c9d8f' if good else '#c2574f', name='', text='')
                skin = self.spawn('informe-' + row['id'], info)
                area = self.area(skin)
                skin.who.goal = area[0] + area[2] * .5 + (len(self.skins) - 2) * 40
                skin.who.message, skin.who.talk = ('Terminado: ' if good else 'Mira esto, no ha ido bien: ') + ' '.join(row.get('goal', '').split())[:90] + '. Tócame para verlo.', 90
                skin.slot, skin.until = row.get('slot') or 'agents', time.monotonic() + 90

    def spawn(self, ident, info):
        monitors = self.monitors()
        monitor = monitors[len(self.skins) % len(monitors)]
        g = monitor.get_geometry()
        skin = self.skins[ident] = Skin(self, Dweller(ident, info['kind'], (g.x, g.y, g.width, g.height), color=info['color'], name=info['name']), monitor)
        return skin

    def area(self, skin):
        return skin.g.x, skin.g.y, skin.g.width, skin.g.height

    # ----- vida -----
    def tick(self, ms):
        now = time.monotonic()
        dt, self.last = min(.12, now - self.last), now
        busy = False
        for ident, skin in list(self.skins.items()):
            area = self.area(skin)
            local = [b for b in self.boxes if b[0] < area[0] + area[2] and b[0] + b[2] > area[0] and b[1] < area[1] + area[3] and b[1] + b[3] > area[1]]
            skin.who.step(dt, ledges(local, area), area)
            if getattr(skin, 'until', None) and now > skin.until:
                skin.who.goal, skin.who.message, skin.who.leaving, skin.until = None, '', True, None
            if skin.who.gone:
                skin.destroy()
                del self.skins[ident]
                continue
            skin.place()
            busy |= skin.who.moving
            if skin.who.moving or self.counter % 2 == 0 or skin.who.state == 'saluda':
                skin.w.queue_draw()
        wanted = 40 if busy else 160
        if wanted != ms:
            self.pace(wanted)
            return False
        return True

    def poke(self, skin):
        who = skin.who
        if who.goal is not None:
            slot = getattr(skin, 'slot', 'agents')
            subprocess.Popen(['qdbus6', 'org.nimbo.Centro', '/Centro', 'org.nimbo.Centro.Conversation', slot if re.fullmatch(r'\w+', slot) else 'agents'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            who.goal, who.message, who.leaving, skin.until = None, '', True, None
        else:
            who.say(who.rng.choice(self.JOKES), 3)
            who.throw(0, -430)

    def menu(self, skin, event):
        menu = Gtk.Menu()
        for title, action in (('Abrir Nimbo', lambda: self.poke_home()), ('Que duerma un rato', lambda: (setattr(skin.who, 'state', 'duerme'), setattr(skin.who, 'left', 600))),
                              ('Todos a casa', self.home)):
            item = Gtk.MenuItem(label=title)
            item.connect('activate', lambda _i, a=action: a())
            menu.append(item)
        menu.show_all()
        self.open_menu = menu
        menu.popup_at_pointer(event)

    def poke_home(self):
        subprocess.Popen(['qdbus6', 'org.nimbo.Centro', '/Centro', 'org.nimbo.Centro.Open', 'agents'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def home(self):
        import nimbo_extras
        self.reset()
        nimbo_extras.files._atomic(nimbo_extras.PATH, {**nimbo_extras.read(), 'habitantes': False})
        subprocess.Popen(['systemctl', '--user', 'disable', '--now', 'nimbo-habitantes'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        GLib.timeout_add(800, Gtk.main_quit)


if __name__ == '__main__':
    os.environ.setdefault('GDK_BACKEND', 'wayland')
    town = Town()
    if '--prueba' in sys.argv:
        GLib.timeout_add_seconds(int(sys.argv[sys.argv.index('--prueba') + 1]), Gtk.main_quit)
    Gtk.main()
