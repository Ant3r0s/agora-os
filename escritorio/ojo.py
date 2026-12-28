"""La mini cámara de los gestos: un cristal en la franja de abajo, al lado de la barra, en la pantalla donde trabajas.

Arranca el ojo (taller/nimbo_ojo.py), enseña lo que ve hecho vidriera, cumple los gestos y se lo cuenta a los habitantes.
La cámara se apaga al cerrarla, al bloquear, al dormir y al salir. Nunca se enciende sola.
"""
import colorsys
import json
import math
import os
import random
import struct
import subprocess
import sys
import threading
import time
from pathlib import Path

import cairo
import gi

gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
gi.require_version('GtkLayerShell', '0.1')
gi.require_version('PangoCairo', '1.0')
from gi.repository import Gdk, Gio, GLib, Gtk, GtkLayerShell, PangoCairo, Pango  # noqa: E402

from isla import rgb, rounded, spring  # noqa: E402

TALLER = Path.home() / '.local/share/taller'
PYTHON = Path.home() / '.local/share/nimbo-gestos/bin/python'
CITY = Path(os.environ.get('XDG_RUNTIME_DIR', '/tmp')) / 'nimbo-ciudad.json'
HANDS = CITY.with_name('nimbo-manos.json')                 # los gestos propios de la ventana que tienes delante
KWIN = ('qdbus6', 'org.kde.kglobalaccel', '/component/kwin', 'org.kde.kglobalaccel.Component.invokeShortcut')
SINK = '@DEFAULT_AUDIO_SINK@'
COLORS = ('#2f7de0', '#25c0c8', '#1fbf83', '#f5b21d', '#ff8f3b', '#ee4f9b', '#8a6af0')
BONES = ((0, 1, 2, 3, 4), (0, 5, 6, 7, 8), (5, 9, 13, 17), (9, 10, 11, 12), (13, 14, 15, 16), (0, 17, 18, 19, 20))
# gesto: (dibujo, lo que dice, color, orden)
DO = {'palma': ('✋', 'Pausa o sigue', '#25c0c8', ('playerctl', 'play-pause')), 'puno': ('✊', 'Silencio', '#8a6af0', ('wpctl', 'set-mute', SINK, 'toggle')),
      'arriba': ('👍', 'Más volumen', '#1fbf83', ('wpctl', 'set-volume', '-l', '1', SINK, '5%+')), 'abajo': ('👎', 'Menos volumen', '#ff8f3b', ('wpctl', 'set-volume', SINK, '5%-')),
      'izquierda': ('👈', 'Escritorio anterior', '#2f7de0', (*KWIN, 'Switch One Desktop to the Left')), 'derecha': ('👉', 'Escritorio siguiente', '#2f7de0', (*KWIN, 'Switch One Desktop to the Right')),
      'siguiente': ('⏭', 'Siguiente canción', '#ee4f9b', ('playerctl', 'next')), 'anterior': ('⏮', 'Canción anterior', '#ee4f9b', ('playerctl', 'previous')),
      'uve': ('✌', 'Ágora', '#f5b21d', ('qdbus6', 'org.nimbo.Centro', '/Centro', 'org.nimbo.Centro.Open', 'control')),
      'pellizco': ('🤏', 'Pellizca y lleva', '#25c0c8', None), 'cuernos': ('🤘', '¡Fiesta!', '#ee4f9b', None), 'corazon': ('🫶', '¡Os queremos!', '#ee4f9b', None), 'circulo': ('👌', 'Retrato de vidrio', '#f5b21d', None)}
LESSON = (('mano', '👋', 'Saluda a la cámara'), ('arriba', '👍', 'Pulgar arriba: sube el volumen'), ('abajo', '👎', 'Pulgar abajo: bájalo'), ('palma', '✋', 'Palma quieta: para la música'),
          ('cuernos', '🤘', 'Cuernos: monta la fiesta'), ('corazon', '🫶', 'Un corazón con las dos manos'), ('pellizco', '🤏', 'Ratón en una ventana, pellizca y llévala'), ('circulo', '👌', 'Junta pulgar e índice: tu retrato'))
SPEC = '''<node><interface name="org.nimbo.Ojo"><method name="Orden"><arg type="s" direction="in"/></method><method name="Estado"><arg type="s" direction="out"/></method></interface></node>'''


SIZES = (('Pequeña', 0), ('Mediana', 170), ('Grande', 270), ('Enorme', 420))      # alto en píxeles; 0 es la que cabe en la franja
MEMORY = Path.home() / '.config/nimbo/ojo.json'


def limits(area):
    """El alto más pequeño y el más grande que caben en esa pantalla."""
    return 84 if area[3] < 900 else 98, round(min(560, area[3] * .62, (area[2] - 40) * 9 / 16))


def spot_of(area, x, y, wide, high):
    """El sitio, en proporción a la pantalla: vale para las dos y para cualquier tamaño."""
    return tuple(round(min(1, max(0, (v - 8) / max(1, room - 16))), 4) for v, room in ((x, area[2] - wide), (y, area[3] - high)))


def place(area, bars, high=0, spot=None):
    """Dónde va el cristal en esa pantalla: (x, y, ancho, alto), relativo a ella. A la derecha de la barra, dejando sitio a los habitantes."""
    x, y, w, h = area
    low, top = limits(area)
    high = min(max(low, round(high)), top)
    wide = round(high * 16 / 9)
    if spot:
        return round(8 + spot[0] * (w - wide - 16)), round(8 + spot[1] * (h - high - 16)), wide, high
    bar = next((b for b in bars if x <= b[0] < x + w and b[1] > y + h * .75), None)
    left = w - wide - 14
    if bar and high <= low + 8:
        left = min(left, bar[0] + bar[2] - x + 90)
    return left, h - high - 8, wide, high


GLASS = CITY.with_name('nimbo-ojo-vidrio.png')             # el vidrio que hay debajo, para pintar el borde con él
QUARTER = .5523


def inlet(c, side, cam, hole, first, last, pad=8, bend=16, soft=20):
    """La entrada que hace el marco de la ventana para abrazar la cámara: por fuera curva hacia el borde, por dentro redonda."""
    x, y, w, h = cam
    a, b, wide, high = hole
    if side in ('izquierda', 'derecha'):                    # u: cuánto se aleja del borde · v: a lo largo de él
        edge, way = (a, 1) if side == 'izquierda' else (a + wide, -1)
        spot = lambda u, v: (edge + way * u, v)
        deep, lo, hi, start, end = (x + w - a if way > 0 else a + wide - x) + pad, y - pad, y + h + pad, b, b + high
    else:
        edge, way = (b, 1) if side == 'arriba' else (b + high, -1)
        spot = lambda u, v: (v, edge + way * u)
        deep, lo, hi, start, end = (y + h - b if way > 0 else b + high - y) + pad, x - pad, x + w + pad, a, a + wide
    go, line = (lambda u, v: c.move_to(*spot(u, v))), (lambda u, v: c.line_to(*spot(u, v)))

    def turn(u0, v0, u1, v1, flat):
        """Un cuarto de vuelta de un punto a otro; flat: si sale a lo largo del borde (v) o hacia dentro (u)."""
        du, dv = (u1 - u0) * QUARTER, (v1 - v0) * QUARTER
        c.curve_to(*(spot(u0, v0 + dv) if flat else spot(u0 + du, v0)), *(spot(u1 - du, v1) if flat else spot(u1, v1 - dv)), *spot(u1, v1))
    c.new_path()
    if first:
        go(-2, start - 2)
        line(deep + bend, start - 2)
        line(deep + bend, start)
        turn(deep + bend, start, deep, start + bend, False)
    else:
        go(-2, lo - bend)
        line(0, lo - bend)
        turn(0, lo - bend, bend, lo, True)
        line(deep - soft, lo)
        turn(deep - soft, lo, deep, lo + soft, False)
    if last:
        line(deep, end - bend)
        turn(deep, end - bend, deep + bend, end, True)
        line(deep + bend, end + 2)
        line(-2, end + 2)
    else:
        line(deep, hi - soft)
        turn(deep, hi - soft, deep - soft, hi, True)
        line(bend, hi)
        turn(bend, hi, 0, hi + bend, False)
        line(-2, hi + bend)
    c.close_path()


class Shard:
    """Un trozo de vidrio que sale volando."""

    def __init__(self, x, y, color, rng=random, push=1.0):
        a = rng.uniform(-math.pi * .95, -math.pi * .05)
        v = rng.uniform(110, 420) * push
        self.x, self.y, self.vx, self.vy = x, y, math.cos(a) * v, math.sin(a) * v
        self.turn, self.spin, self.size, self.life = rng.uniform(0, 6), rng.uniform(-9, 9), rng.uniform(4, 13), rng.uniform(.8, 1.5)
        self.color, self.whole = color, self.life
        self.shape = [(math.cos(k * 2.1 + rng.uniform(-.4, .4)), math.sin(k * 2.1 + rng.uniform(-.4, .4))) for k in range(3)]

    def step(self, dt):
        self.life -= dt
        self.vy += 520 * dt
        self.vx *= 1 - .7 * dt
        self.x, self.y, self.turn = self.x + self.vx * dt, self.y + self.vy * dt, self.turn + self.spin * dt
        return self.life > 0

    def draw(self, c):
        a = min(1, self.life / self.whole * 1.6)
        c.save()
        c.translate(self.x, self.y)
        c.rotate(self.turn)
        c.scale(1, .35 + .65 * abs(math.cos(self.turn * 1.7)))             # gira en el aire y coge la luz
        for k, (x, y) in enumerate(self.shape):
            (c.line_to if k else c.move_to)(x * self.size, y * self.size)
        c.close_path()
        c.set_source_rgba(*rgb(self.color, .25), .85 * a)
        c.fill_preserve()
        c.set_source_rgba(1, 1, 1, .9 * a)
        c.set_line_width(1.2)
        c.stroke()
        c.restore()


UNDER = """const p=workspace.cursorPos;const w=workspace.stackingOrder.slice().reverse().find(w=>{const g=w.frameGeometry;
 return w.normalWindow&&!w.minimized&&!(w.skipTaskbar&&w.skipPager&&w.skipSwitcher&&String(w.desktopFileName)!=='nimbo-centro')&&String(w.resourceClass)!=='plasmashell'&&p.x>=g.x&&p.x<g.x+g.width&&p.y>=g.y&&p.y<g.y+g.height;});
return {x:Math.round(p.x),y:Math.round(p.y),key:w&&String(w.desktopFileName)!=='nimbo-centro'?String(w.internalId):'',agora:!!w&&String(w.desktopFileName)==='nimbo-centro',title:w?String(w.caption):'',app:w?String(w.desktopFileName):''};"""
LAND = """const at=AT;const w=workspace.windowList().find(w=>String(w.internalId)===at.key);if(!w)return false;
const s=workspace.screens.find(s=>at.x>=s.geometry.x&&at.x<s.geometry.x+s.geometry.width&&at.y>=s.geometry.y&&at.y<s.geometry.y+s.geometry.height);
if(s&&w.output!==s)workspace.sendClientToScreen(w,s);
if(s&&!w.fullScreen&&!w.maximizeMode){const a=workspace.clientArea(KWin.PlacementArea,s,workspace.currentDesktop),g=w.frameGeometry,W=Math.min(g.width,a.width),H=Math.min(g.height,a.height);
 w.frameGeometry={x:Math.max(a.x,Math.min(a.x+a.width-W,at.x-W/2)),y:Math.max(a.y,Math.min(a.y+a.height-H,at.y-H/2)),width:W,height:H};}
workspace.activeWindow=w;return true;"""


def inside(rows, x, y):
    """El punto más cercano que cae en alguna pantalla, y cuál es. rows: [(x, y, ancho, alto)]."""
    best = min(range(len(rows)), key=lambda k: math.hypot(*(max(low - v, v - low - long + 1, 0) for v, low, long in ((x, rows[k][0], rows[k][2]), (y, rows[k][1], rows[k][3])))))
    a, b, w, h = rows[best]
    return round(min(max(x, a), a + w - 1)), round(min(max(y, b), b + h - 1)), best


class Ghost:
    """La ventana que llevas pellizcada, en cristal: cruza de una pantalla a otra con tu mano."""
    W, H = 268, 150

    def __init__(self, owner):
        self.owner, self.monitor, self.title, self.icon, self.at, self.born = owner, None, '', None, (0, 0), 0.0
        w = self.w = Gtk.Window()
        w.set_app_paintable(True)
        w.set_title('Ventana en la mano')
        w.set_visual(w.get_screen().get_rgba_visual() or w.get_visual())
        GtkLayerShell.init_for_window(w)
        GtkLayerShell.set_namespace(w, 'nimbo-ojo-mano')
        GtkLayerShell.set_layer(w, GtkLayerShell.Layer.OVERLAY)
        for edge in (GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.LEFT):
            GtkLayerShell.set_anchor(w, edge, True)
        GtkLayerShell.set_exclusive_zone(w, -1)
        GtkLayerShell.set_keyboard_mode(w, GtkLayerShell.KeyboardMode.NONE)
        w.set_size_request(self.W, self.H)
        w.connect('draw', self.paint)

    def show(self, title, app):
        self.title, self.born, self.icon = title, time.monotonic(), None
        info = None
        for name in (app, app + '.desktop'):
            try:
                info = info or Gio.DesktopAppInfo.new(name)
            except TypeError:                                   # PyGObject lo dice así cuando no existe
                pass
        if info and info.get_icon():
            found = Gtk.IconTheme.get_default().lookup_by_gicon(info.get_icon(), 44, 0)
            try:
                self.icon = found.load_icon() if found else None
            except GLib.Error:
                pass

    def move(self, monitor, x, y):
        g = monitor.get_geometry()
        if monitor is not self.monitor:
            self.w.hide()
            GtkLayerShell.set_monitor(self.w, monitor)
            self.monitor = monitor
        GtkLayerShell.set_margin(self.w, GtkLayerShell.Edge.LEFT, int(min(max(0, x - g.x - self.W / 2), g.width - self.W)))
        GtkLayerShell.set_margin(self.w, GtkLayerShell.Edge.TOP, int(min(max(0, y - g.y - self.H / 2), g.height - self.H)))
        if not self.w.get_visible():
            self.w.show_all()
            self.w.input_shape_combine_region(cairo.Region())
        self.w.queue_draw()

    def hide(self):
        self.w.hide()

    def paint(self, _w, c):
        c.set_operator(cairo.OPERATOR_SOURCE)
        c.set_source_rgba(0, 0, 0, 0)
        c.paint()
        c.set_operator(cairo.OPERATOR_OVER)
        now, W, H = time.monotonic(), self.W, self.H
        rounded(c, 8, 8, W - 16, H - 16, 18)
        c.clip()
        c.set_source_rgba(.035, .125, .17, .82)
        c.paint()
        for k in range(18):                                     # el marco de vidrios, dando la vuelta
            a, b = k * math.pi / 9 + now * .8, (k + 1) * math.pi / 9 + now * .8
            c.move_to(W / 2, H / 2)
            c.line_to(W / 2 + math.cos(a) * W, H / 2 + math.sin(a) * W)
            c.line_to(W / 2 + math.cos(b) * W, H / 2 + math.sin(b) * W)
            c.close_path()
            c.set_source_rgba(*rgb(COLORS[k % 7], .15), .95)
            c.fill()
        rounded(c, 14, 14, W - 28, H - 28, 13)
        c.set_source_rgba(.035, .125, .17, .94)
        c.fill()
        if self.icon:
            Gdk.cairo_set_source_pixbuf(c, self.icon, (W - self.icon.get_width()) / 2, 34)
            c.paint()
        t = self.owner.text(c, self.title if len(self.title) < 41 else self.title[:39] + '…', 13, W - 52)
        t.set_alignment(Pango.Alignment.CENTER)
        t.set_height(34 * Pango.SCALE)
        t.set_ellipsize(Pango.EllipsizeMode.END)
        c.move_to((W - t.get_pixel_size()[0]) / 2 - t.get_pixel_extents()[1].x, 88 if self.icon else 60)
        c.set_source_rgb(1, 1, 1)
        PangoCairo.show_layout(c, t)
        return True


class Ojo:
    def __init__(self):
        self.grip, self.gripped, self.ghost = None, 0, None
        self.over, self.info, self.image, self.keep = '', {}, None, None
        self.high, self.spot = self.remembered()
        self.drag, self.held, self.before, self.sharp, self.bars, self.sheet, self.under, self.told = False, None, None, None, [], (0, 0, 1, 1), False, 0.0
        self.usual = self.high or 270                       # a la que vuelve al tocarla
        self.full_screen, self.at, self.monitor, self.box = False, None, None, (0, 0, 149, 84)
        self.dock, self.foot, self.asked_at = None, 0, 0.0           # el sitio en el borde de una ventana, en coordenadas de todo el escritorio
        self.nest, self.glass, self.joined = None, None, 0.0           # ese borde, el vidrio que lo pinta y desde cuándo
        self.shards, self.burst, self.seen, self.born, self.last, self.trouble = [], None, 0.0, time.monotonic(), time.monotonic(), ''
        self.child, self.locked, self.hand, self.ready, self.lesson, self.count, self.closing, self.wait = None, False, False, None, None, None, False, 0.0
        self.beat = False
        self.w = Gtk.Window()
        self.w.set_app_paintable(True)
        self.w.set_title('Gestos de Ágora')
        self.w.set_visual(self.w.get_screen().get_rgba_visual() or self.w.get_visual())
        GtkLayerShell.init_for_window(self.w)
        GtkLayerShell.set_namespace(self.w, 'nimbo-ojo')
        GtkLayerShell.set_layer(self.w, GtkLayerShell.Layer.OVERLAY)
        for edge in (GtkLayerShell.Edge.BOTTOM, GtkLayerShell.Edge.LEFT):
            GtkLayerShell.set_anchor(self.w, edge, True)
        GtkLayerShell.set_exclusive_zone(self.w, -1)
        GtkLayerShell.set_keyboard_mode(self.w, GtkLayerShell.KeyboardMode.NONE)
        self.w.add_events(Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK
                          | Gdk.EventMask.SCROLL_MASK | Gdk.EventMask.SMOOTH_SCROLL_MASK)
        self.w.connect('button-press-event', self.press)
        self.w.connect('scroll-event', self.wheel)
        self.w.connect('draw', self.paint)
        self.w.connect('button-release-event', self.click)
        self.w.connect('motion-notify-event', self.motion)
        self.w.connect('leave-notify-event', lambda *_: None if self.held else self.hover(None, None))
        self.display = Gdk.Display.get_default()
        for name in ('monitor-added', 'monitor-removed'):
            self.display.connect(name, lambda *_: GLib.timeout_add(900, self.settle, True))
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        self.bus.register_object('/Ojo', Gio.DBusNodeInfo.new_for_xml(SPEC).interfaces[0], self.asked, None, None)
        Gio.bus_own_name_on_connection(self.bus, 'org.nimbo.Ojo', Gio.BusNameOwnerFlags.NONE, None, None)
        self.bus.signal_subscribe('org.nimbo.Isla', 'org.nimbo.Isla', 'Pantalla', '/Isla', None, 0, lambda *a: self.follow(*a[5].unpack()))
        self.bus.signal_subscribe(None, 'org.freedesktop.ScreenSaver', 'ActiveChanged', '/ScreenSaver', None, 0, lambda *a: self.curtain(a[5].unpack()[0], 2))
        try:                                                # al dormir se suelta la cámara, y al volver se espera: despertar con ella abierta colgaba el USB
            self.system = Gio.bus_get_sync(Gio.BusType.SYSTEM)
            self.system.signal_subscribe('org.freedesktop.login1', 'org.freedesktop.login1.Manager', 'PrepareForSleep', '/org/freedesktop/login1', None, 0, lambda *a: self.curtain(a[5].unpack()[0], 10))
        except GLib.Error:
            pass
        try:
            self.follow(*self.bus.call_sync('org.nimbo.Isla', '/Isla', 'org.nimbo.Isla', 'Donde', None, None, 0, 1500, None).unpack())
        except GLib.Error:
            self.settle()
        self.union('hola', self.moor)
        self.open()
        GLib.timeout_add(5000, self.pulse)

    # ----- tamaño -----
    @property
    def big(self):
        return self.box[3] > 150

    @staticmethod
    def remembered():
        try:
            row = json.loads(MEMORY.read_text())
            high, spot = row.get('alto'), row.get('sitio')
            return (high if type(high) is int and 0 <= high <= 560 else 0,
                    tuple(spot) if isinstance(spot, list) and len(spot) == 2 and all(type(v) in (int, float) and 0 <= v <= 1 for v in spot) else None)
        except (OSError, ValueError, AttributeError):
            return 0, None

    def scale(self, high, keep=True):
        """Cambia el alto. El ancho va detrás, y la cámara crece hacia arriba desde la franja."""
        g = self.monitor.get_geometry()
        low, top = limits((g.x, g.y, g.width, g.height))
        x, y, w, h = self.box
        self.high = 0 if high <= low + 8 else round(min(high, top))
        if self.spot:                                       # suelta por ahí, la esquina de abajo a la derecha no se mueve
            new = max(low, self.high)
            self.spot = spot_of((g.x, g.y, g.width, g.height), x + w - round(new * 16 / 9), y + h - new, round(new * 16 / 9), new)
        self.settle()
        if self.dock and (not self.drag or time.monotonic() - self.asked_at > .08):
            self.union('talla', self.moor)
        if keep and not self.drag:
            self.keep_it()

    # ----- unida a una ventana -----
    def union(self, phase, then=None, **more):
        """Le dice a Ágora dónde está o dónde la dejas; si una ventana le hace sitio, contesta con él."""
        self.asked_at = time.monotonic()
        g, (x, y, w, h) = self.monitor.get_geometry(), self.box
        row = {'fase': phase, 'caja': [g.x + x, g.y + y, w, h], 'quiere': place((g.x, g.y, g.width, g.height), [], self.high)[2:], **more}

        def told(bus, result):
            try:
                box = json.loads(bus.call_finish(result).unpack()[0])
            except (GLib.Error, ValueError, TypeError, IndexError):      # sin Ágora delante, suelta como siempre
                box = None
            if then and not self.closing:
                then(box)
        self.bus.call('org.nimbo.Centro', '/Centro', 'org.nimbo.Centro', 'Camara', GLib.Variant('(s)', (json.dumps(row),)), None, Gio.DBusCallFlags.NO_AUTO_START, 1500, None, told)

    def moor(self, box):
        good = lambda r: isinstance(r, list) and len(r) == 4 and all(type(n) is int and abs(n) < 20000 for n in r) and min(r[2:]) > 40
        ok = isinstance(box, dict) and good(box.get('caja')) and good(box.get('hueco')) and box.get('lado') in ('izquierda', 'derecha', 'arriba', 'abajo')
        if ok and not self.dock:                            # se funde con el marco en un momento
            self.joined = time.monotonic()
            GLib.timeout_add(16, self.melt)
        self.dock, self.nest = (tuple(box['caja']), box) if ok else (None, None)
        if self.dock:
            self.spot = None
        if not (self.drag and self.held and self.held[0] == 'cam'):
            self.settle()

    def melt(self):
        self.w.queue_draw()
        return self.dock is not None and time.monotonic() - self.joined < .5

    def look_glass(self, box):
        """Llega el vidrio de debajo: dónde estaba y su dibujo."""
        try:
            image = cairo.ImageSurface.create_from_png(str(GLASS))
            self.glass = (*(int(n) for n in box[:2]), image, box[2] / image.get_width(), box[3] / image.get_height()) if len(box) == 4 else None
        except (OSError, cairo.Error, TypeError, ValueError, ZeroDivisionError):
            self.glass = None
        self.w.queue_draw()

    def fused(self, c):
        """El marco de la ventana entra y rodea la cámara, con su mismo vidrio."""
        g, n = self.monitor.get_geometry(), self.nest
        dx, dy = self.sheet[0] + g.x, self.sheet[1] + g.y
        k = min(1, max(0, (time.monotonic() - self.joined) / .4))
        k = 1 - (1 - k) ** 3
        x, y, w, h = self.cam
        c.save()
        inlet(c, n['lado'], (x, y, w, h), (n['hueco'][0] - dx, n['hueco'][1] - dy, *n['hueco'][2:]), n.get('primera'), n.get('ultima'), 8 * k, 2 + 14 * k, 14 + 6 * k)
        if self.glass:
            gx, gy, image, sx, sy = self.glass
            paint = cairo.SurfacePattern(image)
            paint.set_extend(cairo.EXTEND_PAD)
            paint.set_matrix(cairo.Matrix(1 / sx, 0, 0, 1 / sy, (dx - gx) / sx, (dy - gy) / sy))
            c.set_source(paint)
        else:
            c.set_source_rgb(.55, .6, .58)
        c.fill_preserve()
        line = c.copy_path()
        c.new_path()
        c.rectangle(n['hueco'][0] - dx, n['hueco'][1] - dy, *n['hueco'][2:])      # en el propio marco no hay raya: ahí se juntan
        c.clip()
        c.append_path(line)
        c.set_source_rgba(0, 0, 0, .55)                     # la misma línea fina que separa la aplicación de su marco
        c.set_line_width(1)
        c.stroke()
        c.restore()

    def landed(self, box):
        self.moor(box)
        self.keep_it()

    def press(self, _w, event):
        self.hover(event.x, event.y)                        # recién soltada, sin mover el ratón, aún no sabe qué tiene debajo
        if event.button == 1 and self.over in ('esquina', 'cam'):
            x, y = self.sheet[0] + event.x, self.sheet[1] + event.y
            self.held = self.over, x, y, x - self.box[0], y - self.box[1]
            self.foot = self.box[1] + self.box[3]
        return True

    def motion(self, _w, event):
        """Del centro se mueve, de la esquina se estira. Un temblor de unos píxeles sigue siendo un toque."""
        if not self.held:
            self.hover(event.x, event.y)
            return True
        what, x0, y0, dx, dy = self.held
        if not self.drag:
            x, y = self.sheet[0] + event.x, self.sheet[1] + event.y
            if abs(x - x0) + abs(y - y0) > 9:
                self.drag = True
                if what == 'cam' and self.dock:             # se despega: vuelve a su tamaño sin soltarse de la mano
                    g, (bx, by, bw, bh) = self.monitor.get_geometry(), self.box
                    area = g.x, g.y, g.width, g.height
                    wide, high = place(area, [], self.high)[2:]
                    self.held = what, x0, y0, dx * wide / bw, dy * high / bh
                    self.dock, self.nest, self.spot = None, None, spot_of(area, x - self.held[3], y - self.held[4], wide, high)
                self.settle(True)
            return True
        g = self.monitor.get_geometry()
        if self.w.get_allocated_width() != g.width or self.w.get_allocated_height() != g.height:
            return True                                     # el lienzo aún no ha crecido: esas coordenadas no valen
        if what == 'esquina':
            self.scale(self.foot - event.y)
        else:
            self.spot = spot_of((g.x, g.y, g.width, g.height), event.x - dx, event.y - dy, self.box[2], self.box[3])
            self.settle()
        return True

    def drop(self):
        """La suelta. Cerca de su sitio de siempre, vuelve a él."""
        g = self.monitor.get_geometry()
        home = place((g.x, g.y, g.width, g.height), self.bars, self.high)
        if self.spot and self.held[0] == 'cam' and math.hypot(self.box[0] - home[0], self.box[1] - home[1]) < 45:
            self.spot = None
        what, self.held, self.drag = self.held[0], None, False
        self.settle(True)
        if what == 'cam':
            self.union('suelta', self.landed) if self.spot else self.union('fuera')
        elif self.dock:
            self.union('talla', self.moor)
        self.keep_it()

    def keep_it(self):
        if self.high:
            self.usual = self.high
        try:
            import nimbo_permisos
            nimbo_permisos._atomic(MEMORY, {'alto': self.high, 'sitio': list(self.spot) if self.spot else None})
        except OSError:
            pass

    def wheel(self, _w, event):
        turn = event.delta_y if event.direction == Gdk.ScrollDirection.SMOOTH else {Gdk.ScrollDirection.UP: -1, Gdk.ScrollDirection.DOWN: 1}.get(event.direction, 0)
        if turn:
            self.scale(self.box[3] * 1.12 ** -max(-3, min(3, turn)))
        return True

    # ----- dónde -----
    def follow(self, x, y, full):
        self.at, self.full_screen = (x, y), full
        if not self.drag:
            self.settle()

    def settle(self, again=False):
        screens = [self.display.get_monitor(k) for k in range(self.display.get_n_monitors())]
        if not screens:
            return False
        best = next((m for m in screens if (m.get_geometry().x, m.get_geometry().y) == self.at), screens[0])
        g = best.get_geometry()
        docked = None
        if self.dock and not (self.drag and self.held and self.held[0] == 'cam'):      # va con su ventana, no con el ratón
            x, y = self.dock[0] + self.dock[2] // 2, self.dock[1] + self.dock[3] // 2
            docked = next((m for m in screens if (r := m.get_geometry()).x <= x < r.x + r.width and r.y <= y < r.y + r.height), None)
            best, g = (docked, docked.get_geometry()) if docked else (best, g)
        try:
            self.bars = json.loads(CITY.read_text()).get('repisas', [])
        except (OSError, ValueError, AttributeError):
            self.bars = []
        box = place((g.x, g.y, g.width, g.height), self.bars, self.high, self.spot)
        if docked:
            box = self.dock[0] - g.x, self.dock[1] - g.y, *self.dock[2:]
        if (box, best) == (self.box, self.monitor) and not again:
            return False
        old, self.box = self.box, box
        x, y, w, h = box
        self.under = y < 250 and g.height - y - h > 190      # arriba del todo, el rosetón se abre por debajo
        if self.drag:                                       # mientras la llevas, el lienzo es la pantalla entera: así no tiembla
            left, top, wide, high = 0, 0, g.width, g.height
        else:
            wide = min(g.width, w + (180 if h > 150 else 230))
            left = max(0, min(g.width - wide, x + w // 2 - wide // 2))
            top = max(0, y - (90 if self.under else 262))
            high = min(g.height, y + h + (200 if self.under else 24)) - top
        self.cam, self.sheet = (x - left, y - top, w, h), (left, top, wide, high)      # el cristal dentro de la superficie, y ella en la pantalla
        moved = best is not self.monitor
        if moved:
            self.w.hide()
            GtkLayerShell.set_monitor(self.w, best)
            self.monitor, self.born = best, time.monotonic()
        self.w.set_size_request(wide, high)
        self.w.resize(wide, high)
        GtkLayerShell.set_margin(self.w, GtkLayerShell.Edge.LEFT, left)
        GtkLayerShell.set_margin(self.w, GtkLayerShell.Edge.BOTTOM, g.height - top - high)
        if moved:
            self.shards = []
        if not self.locked:
            self.w.show_all()
        if old[2:] != box[2:]:
            self.resize()
        if not self.drag or time.monotonic() - self.told > .07:         # los de encima viajan con ella
            self.told = time.monotonic()
            self.town()
        self.shape()
        self.w.queue_draw()
        return False

    def shape(self):
        x, y, w, h = self.cam
        self.w.input_shape_combine_region(cairo.Region(cairo.RectangleInt(int(x - 6), int(y - 6), int(w + 12), int(h + 12))) if self.visible() else cairo.Region())

    def visible(self):
        """En una película solo sale si enseñas la mano."""
        return not self.full_screen or time.monotonic() - self.seen < 3 or self.burst or self.lesson is not None or self.count

    # ----- el ojo -----
    def open(self):
        if self.child or self.locked or self.closing:
            return False
        import nimbo_permisos
        if not nimbo_permisos.policy()['pantalla']:
            self.trouble = 'La visión está apagada en los permisos'
            return False
        try:
            self.child = subprocess.Popen([str(PYTHON), str(TALLER / 'nimbo_ojo.py')], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                          env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1', 'GLOG_minloglevel': '2', 'OPENCV_LOG_LEVEL': 'SILENT'})
        except OSError:
            self.trouble = 'Falta el lector de manos. Míralo en Extras'
            return False
        threading.Thread(target=self.read, args=(self.child,), daemon=True).start()
        self.sharp, self.gripped = None, 0
        self.resize()
        return False

    def resize(self):
        want = [480, 270, 15] if self.big else [240, 136, 9]
        if want != self.sharp:
            self.sharp = want
            self.tell({'talla': want})

    def tell(self, what):
        try:
            self.child.stdin.write(json.dumps(what).encode() + b'\n')
            self.child.stdin.flush()
        except (AttributeError, OSError, ValueError):
            pass

    def read(self, child):
        """Hilo: recoge fotogramas. Si el dibujo va atrasado, se salta los viejos, pero ninguna orden."""
        pipe = child.stdout
        while True:
            head = pipe.read(16)
            if len(head) < 16 or head[:4] != b'OJO1':
                break
            size, w, h = struct.unpack('<III', head[4:])
            info = json.loads(pipe.read(size))
            data = pipe.read(w * h * 4) if w else None
            if self.ready is None or info.get('orden') or info.get('foto') or not self.beat:
                self.beat = True
                GLib.idle_add(self.fresh, child, info, data, w, h)
        GLib.idle_add(self.gone, child)

    def gone(self, child):
        child.wait()
        if child is self.child:
            self.child = None
            if not self.locked and not self.closing:            # se ha caído: otro intento con calma
                self.trouble = self.trouble or 'Volviendo a mirar…'
                GLib.timeout_add(6000, self.open)
        return False

    def shut(self):
        child, self.child, self.image = self.child, None, None
        if child:
            try:
                child.stdin.close()                             # se despide solo y suelta la cámara
                child.wait(4)
            except (OSError, subprocess.TimeoutExpired):
                child.kill()
                child.wait()

    def curtain(self, on, pause):
        self.locked = bool(on)
        if on:
            self.let_go(False)
            self.shut()
            self.w.hide()
            self.town(False)
        else:
            self.w.show_all()
            self.shape()
            self.trouble, self.born = '', time.monotonic()
            GLib.timeout_add(pause * 1000, self.open)
            self.town()

    def fresh(self, child, info, data, w, h):
        self.beat = False
        if child is not self.child:
            return False
        now = time.monotonic()
        self.trouble = info.get('mal', '')
        if data:
            self.keep = bytearray(data)
            self.image = cairo.ImageSurface.create_for_data(self.keep, cairo.FORMAT_RGB24, w, h, w * 4)
            self.info = info
        hand = bool(info.get('manos'))
        if hand:
            self.seen = now
            if self.lesson == 0:
                self.learned('mano')
        if hand != self.hand and (hand or now - self.seen > 1.5):
            self.hand = hand
            self.town(gesto='mano' if hand else 'nadie')
        if info.get('orden'):
            self.act(info['orden'])
        if info.get('pinza') and not self.closing:
            self.pinched(info['pinza'])
        if 'foto' in info:
            self.developed(info['foto'])
        dt, self.last = min(.1, now - self.last), now
        self.shards = [s for s in self.shards if s.step(dt)]
        if self.burst and now - self.burst['at'] > 1.7:
            self.burst = None
        if self.count and now > self.count:
            self.count = None
            self.snap()
        self.shape()
        self.w.queue_draw()
        return False

    # ----- pellizcar y llevar -----
    def screens(self):
        rows = [self.display.get_monitor(k) for k in range(self.display.get_n_monitors())]
        return rows, [(g.x, g.y, g.width, g.height) for g in (m.get_geometry() for m in rows)]

    def pinched(self, p):
        """Al pellizcar se mira qué hay bajo el ratón; al mover la mano, va con ella; al abrir, se queda."""
        if p['on'] and p['n'] != self.gripped and not self.count:
            self.gripped = p['n']
            self.let_go(False)
            self.grip = {'n': p['n'], 'under': None, 'key': '', 'agora': None, 'at': None, 'told': 0.0, 'out': False}
            threading.Thread(target=self.look_under, args=(self.grip,), daemon=True).start()
        g = self.grip
        if g is None or g['out']:
            return
        if not p['on'] or p['n'] != g['n']:
            return self.let_go(True)
        if not p['va'] or g['under'] is None:
            return
        under = g['under']
        if not (under.get('key') or under.get('agora')):
            return self.nothing()
        monitors, rows = self.screens()
        if not rows:
            return
        if g['at'] is None:
            self.learned('pellizco')
            self.town(gesto='pellizco')
            self.ghost = self.ghost or Ghost(self)
            self.ghost.show(under['title'] if under.get('key') else '', under['app'])
            self.pinch_agora(g, 'coge', under['x'], under['y'])
        wide = rows[inside(rows, under['x'], under['y'])[2]][2]
        x, y, k = inside(rows, under['x'] + p['x'] * wide * 1.7, under['y'] + p['y'] * wide * 1.2)
        g['at'] = x, y
        self.ghost.move(monitors[k], x, y)
        if g['agora'] and time.monotonic() - g['told'] > .12:
            g['told'] = time.monotonic()
            self.pinch_agora(g, 'mueve', x, y)

    def look_under(self, g):
        try:
            from bridge import run
            g['under'] = run(UNDER)
        except Exception:
            g['under'] = {}

    def nothing(self):
        self.let_go(False)
        self.burst = {'at': time.monotonic(), 'sign': '🖱', 'words': 'Pon el ratón sobre una ventana', 'color': '#25c0c8', 'value': None}

    def pinch_agora(self, g, phase, x, y):
        """Las ventanas de Ágora las coloca Ágora, y las demás se van probando el hueco."""
        def told(bus, result):
            if phase != 'coge':
                return
            try:
                row = json.loads(bus.call_finish(result).unpack()[0])
            except (GLib.Error, ValueError):
                row = {}
            g['agora'], g['key'] = bool(row), row.get('key') or g['under'].get('key', '')
            if self.grip is not g:
                return
            if not g['key']:
                self.nothing()
            elif row and self.ghost:
                self.ghost.show(row['title'], row['app'])
            if g['out']:
                self.let_go(True)
        self.bus.call('org.nimbo.Centro', '/Centro', 'org.nimbo.Centro', 'Pinza', GLib.Variant('(ssii)', (g['key'] or g['under'].get('key', ''), phase, x, y)),
                      GLib.VariantType('(s)'), Gio.DBusCallFlags.NO_AUTO_START, 2500, None, told)

    def let_go(self, land):
        g = self.grip
        if g is None:
            return
        if land and g['at'] and g['agora'] is None:            # aún no se sabe de quién es: se suelta en cuanto conteste
            g['out'] = True
            return
        self.grip = None
        if self.ghost:
            self.ghost.hide()
        if g['at'] is None:
            return
        x, y = g['at'] if land else (g['under']['x'], g['under']['y'])
        if g['agora']:
            self.pinch_agora(g, 'suelta', x, y)
        elif land and g['key']:
            def work():
                try:
                    from bridge import run
                    run(LAND.replace('AT', json.dumps({'key': g['key'], 'x': x, 'y': y}), 1))
                except Exception:
                    pass
            threading.Thread(target=work, daemon=True).start()
        if land:
            rows = self.screens()[1]
            far = rows and inside(rows, x, y)[2] != inside(rows, g['under']['x'], g['under']['y'])[2]
            self.burst = {'at': time.monotonic(), 'sign': '🤏', 'words': 'A la otra pantalla' if far else 'Colocada', 'color': '#25c0c8', 'value': None}

    # ----- los gestos -----
    def act(self, name):
        if name not in DO:
            return
        sign, words, color, command = DO[name]
        self.burst = {'at': time.monotonic(), 'sign': sign, 'words': words, 'color': color, 'value': None}
        x, y, w, _ = self.cam
        many = 46 if name in ('cuernos', 'corazon') else 9 if name in ('arriba', 'abajo') else 22
        self.shards = (self.shards + [Shard(x + w * random.random(), y + 6, random.choice(COLORS) if name != 'corazon' else random.choice(('#ee4f9b', '#ff6b81', '#ffb3c8'))) for _ in range(many)])[-90:]
        rest, mine = name not in ('pellizco', 'circulo', 'uve'), self.mine(name)
        if command or mine and rest:
            burst = self.burst

            def work():
                try:
                    if mine and rest and (said := self.ask_program(mine, name)):      # la ventana que tienes delante lo entiende a su manera
                        burst['words'] = said
                        return
                    if not command:
                        return
                    if command[0] == 'playerctl':
                        player = self.player(name)
                        if not player:
                            burst['words'] = 'No hay nada sonando'
                            return
                        done = subprocess.run(['playerctl', '-p', player, *command[1:]], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=4).returncode
                    else:
                        done = subprocess.run(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=4).returncode
                    if command[0] == 'wpctl':
                        said = subprocess.run(['wpctl', 'get-volume', SINK], capture_output=True, text=True, timeout=3, env={**os.environ, 'LC_ALL': 'C'}).stdout.split()
                        burst['value'] = float(said[1])
                        burst['words'] = 'Silencio' if 'MUTED' in ' '.join(said) else f'Volumen {round(burst["value"] * 100)} %'
                    elif command[0] == 'playerctl' and done:
                        burst['words'] = 'No hay nada sonando'
                except (OSError, ValueError, IndexError, subprocess.SubprocessError):
                    pass
            threading.Thread(target=work, daemon=True).start()
        if name == 'circulo' and not self.count:
            self.count = time.monotonic() + 3.4
        self.town(gesto=name)
        self.learned(name)

    @staticmethod
    def mine(name):
        """El programa de Ágora que tienes delante, si hace algo suyo con ese gesto."""
        try:
            row = json.loads(HANDS.read_text())
            return row if name in row['gestos'] and row['app'].startswith('org.nimbo.') and row['app'][10:].isalpha() else None
        except (OSError, ValueError, KeyError, TypeError):
            return None

    @staticmethod
    def ask_program(row, name):
        """Se lo dice y devuelve lo que ha hecho. Vacío: ya no está delante, o no contesta."""
        got = subprocess.run(['qdbus6', row['app'], '/' + row['name'], row['app'] + '.Gesto', name], capture_output=True, text=True, timeout=4)
        return got.stdout.strip()[:60] if got.returncode == 0 else ''

    last_player = ''

    def player(self, name):
        """Quién atiende: el que suena; si no suena ninguno, el último que paraste; si no, el primero en pausa."""
        got = subprocess.run(['playerctl', '-a', 'status', '-f', '{{playerInstance}}\t{{status}}'], capture_output=True, text=True, timeout=4).stdout.splitlines()
        rows = dict(r.split('\t', 1) for r in got if '\t' in r)
        live, idle = ([k for k, v in rows.items() if v == want] for want in ('Playing', 'Paused'))
        who = self.last_player if self.last_player in live or not live and self.last_player in idle else (live or idle or list(rows) or [''])[0]
        self.last_player = who
        return who

    def learned(self, name):
        """El modo enseñar: una lección por gesto, con premio."""
        if self.lesson is not None and self.lesson < len(LESSON) and LESSON[self.lesson][0] == name:
            self.lesson += 1
            if self.lesson == len(LESSON):
                GLib.timeout_add(9000, self.finish)

    def finish(self):
        self.lesson = None
        self.scale(self.before or 0, False)
        return False

    def snap(self):
        import pedidos
        folder = pedidos.bases()['imagen'] / 'Fotos de la cámara'
        folder.mkdir(parents=True, exist_ok=True)
        self.tell({'foto': str(folder / time.strftime('Retrato de vidrio %Y-%m-%d %H.%M.%S.png'))})

    def developed(self, path):
        self.burst = {'at': time.monotonic(), 'sign': '🖼' if path else '😕', 'words': 'Retrato guardado' if path else 'No he podido guardarlo', 'color': '#f5b21d', 'value': None}
        if path:
            def work():
                try:
                    said = subprocess.run(['notify-send', '-a', 'Ágora', '-i', path, '-A', 'ver=Ver el retrato', 'Tu retrato de vidrio', 'Solo se guarda la vidriera, no la foto.'], capture_output=True, text=True, timeout=90).stdout.strip()
                    if said == 'ver':
                        subprocess.Popen(['xdg-open', path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                except (OSError, subprocess.SubprocessError):
                    pass
            threading.Thread(target=work, daemon=True).start()

    # ----- los habitantes -----
    def town(self, on=True, gesto=''):
        if self.monitor is None:
            return
        g = self.monitor.get_geometry()
        x, y, w, h = self.box
        row = {'on': bool(on and not self.full_screen), 'pantalla': [g.x, g.y], 'caja': [g.x + x, g.y + y - 6, w, h + 14], 'gesto': gesto}
        self.bus.call('org.nimbo.Habitantes', '/Habitantes', 'org.nimbo.Habitantes', 'Ojo', GLib.Variant('(s)', (json.dumps(row),)), None, Gio.DBusCallFlags.NO_AUTO_START, 1500, None, None)

    def pulse(self):
        if not self.locked:
            self.settle()
            self.town()
            if self.child is None or self.trouble:
                self.w.queue_draw()
        return True

    # ----- mandos -----
    def asked(self, _bus, _sender, _path, _iface, method, params, reply):
        if method == 'Estado':
            return reply.return_value(GLib.Variant('(s)', (json.dumps({'mirando': bool(self.child), 'manos': len(self.info.get('manos', [])), 'postura': self.info.get('postura', ''), 'camaras': self.info.get('camaras', 0),
                                                                       'lentas': self.info.get('lentas', []), 'ms': self.info.get('ms'), 'problema': self.trouble, 'grande': self.big, 'pantalla': self.at}),)))
        self.do(params.unpack()[0])
        return reply.return_value(None)

    def do(self, what):
        if what in ('grande', 'mini'):
            self.scale(self.usual if what == 'grande' else 0)
        elif what.startswith('talla:') and what[6:].isdigit():
            self.scale(int(what[6:]))
        elif what.startswith('sitio:'):                     # la ventana a la que va unida ha cambiado
            try:
                self.moor(json.loads(what[6:]))
            except ValueError:
                pass
        elif what.startswith('vidrio:'):
            try:
                self.look_glass(json.loads(what[7:]))
            except ValueError:
                pass
        elif what.startswith('une:'):
            self.union('une', self.landed, lado=what[4:])
        elif what == 'casa':
            self.dock = self.nest = self.spot = None
            self.union('fuera')
            self.settle()
            self.keep_it()
        elif what == 'ensenar':
            self.before, self.lesson = self.high, 0
            self.scale(max(270, self.high), False)
        elif what == 'foto':
            self.act('circulo')
        elif what == 'cerrar':
            self.close()
        elif what.startswith('gesto:'):
            self.act(what[6:])

    def close(self):
        if self.closing:
            return
        self.closing = True
        self.union('adios')
        self.town(False)
        self.w.hide()

        def work():
            self.shut()
            import nimbo_extras
            nimbo_extras.put('gestos', False)
        threading.Thread(target=work, daemon=True).start()

    def hover(self, x, y):
        cx, cy, w, h = self.cam
        over = '' if x is None or not (cx - 6 <= x <= cx + w + 6 and cy - 6 <= y <= cy + h + 6) else 'x' if x > cx + w - 26 and y < cy + 26 else 'esquina' if x < cx + 24 and y < cy + 24 else 'cam'
        if over != self.over:
            self.over = over
            self.w.get_window().set_cursor(Gdk.Cursor.new_from_name(self.display, 'nw-resize' if over == 'esquina' else 'grab' if over == 'cam' else 'pointer' if over else 'default'))
            self.w.queue_draw()

    def click(self, _w, event):
        if self.drag:
            self.drop()
            return True
        self.held = None
        self.hover(event.x, event.y)
        if event.button == 3:
            menu = Gtk.Menu()
            menu.attach_to_widget(self.w)
            rows = [*((name, f'talla:{high}') for name, high in SIZES), *((f'Unir a la ventana, {t}', f'une:{s}') for s, t in (('derecha', 'a la derecha'), ('izquierda', 'a la izquierda')) if not self.dock), *([('Volver a su sitio', 'casa')] if self.spot or self.dock else []), ('Enseñar los gestos uno a uno', 'ensenar'), ('Retrato de vidrio', 'foto'), ('Apagar la cámara', 'cerrar')]
            for text, order in rows:
                item = Gtk.MenuItem(label=text)
                item.connect('activate', lambda _i, o=order: self.do(o))
                menu.append(item)
            menu.show_all()
            menu.popup_at_pointer(event)
        elif self.over == 'x':
            self.close()
        elif self.over == 'cam':
            self.lesson = None if self.big else self.lesson
            self.do('mini' if self.big else 'grande')
        return True

    # ----- pintar -----
    def text(self, c, words, px, wide=600):
        t = PangoCairo.create_layout(c)
        f = Pango.FontDescription('Adwaita Sans')
        f.set_absolute_size(px * Pango.SCALE)
        f.set_weight(Pango.Weight.BOLD)
        t.set_font_description(f)
        t.set_width(int(wide * Pango.SCALE))
        t.set_wrap(Pango.WrapMode.WORD_CHAR)
        t.set_ellipsize(Pango.EllipsizeMode.END)
        t.set_text(words, -1)
        return t

    def pill(self, c, mid, y, words, px, color, a=1.0):
        t = self.text(c, words, px)
        w, h = t.get_pixel_size()
        rounded(c, mid - w / 2 - 13, y, w + 26, h + 10, (h + 10) / 2)
        c.set_source_rgba(.035, .125, .17, .93 * a)
        c.fill_preserve()
        c.set_source_rgba(*rgb(color, .2), a)
        c.set_line_width(1.6)
        c.stroke()
        c.move_to(mid - w / 2, y + 5)
        c.set_source_rgba(1, 1, 1, a)
        PangoCairo.show_layout(c, t)
        return h + 10

    def paint(self, _w, c):
        c.set_operator(cairo.OPERATOR_SOURCE)
        c.set_source_rgba(0, 0, 0, 0)
        c.paint()
        c.set_operator(cairo.OPERATOR_OVER)
        if self.visible():
            now = time.monotonic()
            self.pane(c, now)
            for s in self.shards:
                s.draw(c)
            self.show_burst(c, now)
            self.show_lesson(c, now)
            c.set_operator(cairo.OPERATOR_CLEAR)            # KWin pinta de negro la última fila de un lienzo si no está vacía
            c.rectangle(0, self.w.get_allocated_height() - 1, self.w.get_allocated_width(), 1)
            c.fill()
        return True

    def near(self, up):
        """A qué altura va un rótulo: encima del cristal o, si no cabe, debajo."""
        return self.cam[1] + self.cam[3] + up - 90 if self.under else max(8, self.cam[1] - up)

    def pane(self, c, now):
        """El cristal: la imagen, su marco de vidrios de colores y la mano dibujada en luz."""
        x, y, w, h = self.cam
        grow = max(.04, spring((now - self.born) / .5))
        c.save()
        c.translate(x + w / 2, y + h)
        c.scale(grow, grow)
        c.translate(-x - w / 2, -y - h)
        rim, r = (8, 18) if self.big else (5, 13)
        if self.nest:
            self.fused(c)
        for k in range(0 if self.nest else 4):
            rounded(c, x - rim - k, y - rim - k + 2, w + 2 * (rim + k), h + 2 * (rim + k), r + rim + k)
            c.set_source_rgba(0, .05, .08, .07)
            c.fill()
        if self.nest:
            rim = 0                                             # unida no lleva marco propio: el suyo es el de la ventana
        c.save()                                                # el marco: treinta y dos vidrios que se encienden en ola
        rounded(c, x - rim, y - rim, w + 2 * rim, h + 2 * rim, r + rim)
        c.clip()
        lively = 1 if now - self.seen < 1 or self.burst else .35
        mid, reach = (x + w / 2, y + h / 2), w
        for k in range(32 if rim else 0):
            a, b = k * math.pi / 16, (k + 1) * math.pi / 16
            wave = .5 + .5 * math.sin(now * 5 * lively - k * .59)
            c.move_to(*mid)
            c.line_to(mid[0] + math.cos(a) * reach, mid[1] + math.sin(a) * reach)
            c.line_to(mid[0] + math.cos(b) * reach, mid[1] + math.sin(b) * reach)
            c.close_path()
            c.set_source_rgb(*rgb(COLORS[k % 7], wave * .32 * lively))
            c.fill_preserve()
            c.set_source_rgba(.05, .1, .13, .9)
            c.set_line_width(1.2)
            c.stroke()
        c.restore()
        c.save()
        rounded(c, x, y, w, h, r)
        c.clip()
        c.set_source_rgb(.04, .13, .18)
        c.paint()
        if self.image and not self.trouble:
            c.save()
            c.translate(x, y)
            c.scale(w / self.image.get_width(), h / self.image.get_height())
            c.set_source_surface(self.image, 0, 0)
            c.get_source().set_filter(cairo.FILTER_BILINEAR)
            c.paint()
            c.restore()
            for k, hand in enumerate(self.info.get('manos', [])):
                self.bones(c, [(x + px * w, y + py * h) for px, py in hand], now, k)
        else:
            t = self.text(c, self.trouble or 'Abriendo el ojo…', 13 if self.big else 11, w - 16)
            t.set_alignment(Pango.Alignment.CENTER)
            c.move_to(x + 8, y + (h - t.get_pixel_size()[1]) / 2)
            c.set_source_rgba(1, 1, 1, .9)
            PangoCairo.show_layout(c, t)
        shine = cairo.LinearGradient(x, y, x + w * .5, y + h)
        shine.add_color_stop_rgba(0, 1, 1, 1, .22)
        shine.add_color_stop_rgba(.4, 1, 1, 1, .02)
        shine.add_color_stop_rgba(1, 1, 1, 1, 0)
        c.set_source(shine)
        c.paint()
        if self.count:
            left = max(1, math.ceil(self.count - now))
            t = self.text(c, str(left), h * .62)
            tw, th = t.get_pixel_size()
            c.move_to(x + (w - tw) / 2, y + (h - th) / 2)
            c.set_source_rgba(1, 1, 1, .95)
            PangoCairo.show_layout(c, t)
        if self.info.get('camaras', 0) > 1:                     # las dos cámaras: dos luces, llenas si ven lo mismo
            for k in range(2):
                c.arc(x + 11 + k * 9, y + h - 11, 3, 0, 6.2832)
                c.set_source_rgba(*rgb('#1fbf83' if self.info.get('seguras') else '#f5b21d', .2), .95)
                c.fill()
        c.restore()
        if self.over or self.drag:                              # el tirador para cambiar el tamaño
            for k in (0, 5, 10):
                c.move_to(x + 5, y + 12 + k)
                c.line_to(x + 12 + k, y + 5)
            c.set_source_rgba(1, 1, 1, 1 if self.over == 'esquina' else .75)
            c.set_line_width(2)
            c.stroke()
            cx, cy = x + w - 13, y + 13
            c.arc(cx, cy, 10, 0, 6.2832)
            c.set_source_rgba(*(rgb('#ee4438') if self.over == 'x' else (.03, .1, .14)), .92)
            c.fill()
            c.set_source_rgb(1, 1, 1)
            c.set_line_width(2)
            for d in (1, -1):
                c.move_to(cx - 3.6, cy - 3.6 * d)
                c.line_to(cx + 3.6, cy + 3.6 * d)
                c.stroke()
        c.restore()
        if now - self.born < 7 and self.image and not self.burst and self.lesson is None and now - self.seen > 1:
            self.pill(c, x + w / 2, self.near(112), 'Enséñame la mano', 13, '#25c0c8', min(1, 7 - (now - self.born)))

    def bones(self, c, p, now, hand=0):
        """La mano, en líneas de luz. El aro se llena mientras sostienes el gesto."""
        thick = 3.2 if self.big else 1.7
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.set_line_join(cairo.LINE_JOIN_ROUND)
        for width, alpha in ((thick * 3.4, .22), (thick, 1)):
            for k, line in enumerate(BONES):
                for n, joint in enumerate(line):
                    (c.line_to if n else c.move_to)(*p[joint])
                c.set_source_rgba(*(rgb(COLORS[k], .45) if alpha == 1 else (1, .9, .5)), alpha)
                c.set_line_width(width)
                c.stroke()
        for tip in (4, 8, 12, 16, 20):
            c.arc(*p[tip], thick * (1.25 + .3 * math.sin(now * 8 + tip)), 0, 6.2832)
            c.set_source_rgb(1, 1, 1)
            c.fill()
        pinch = self.info.get('pinza') or {}
        if pinch.get('on') and hand == 0:                       # la yema con la que tienes cogida la ventana
            at = (p[4][0] + p[8][0]) / 2, (p[4][1] + p[8][1]) / 2
            for size, alpha in ((4.2, .3), (2.6, .95)):
                c.arc(*at, thick * size * (1.15 + .2 * math.sin(now * 9)), 0, 6.2832)
                c.set_source_rgba(1, .85, .3, alpha)
                c.fill()
        full = self.info.get('lleno', 0)
        if full:
            c.arc(*p[9], thick * 7, -math.pi / 2, -math.pi / 2 + 6.2832 * full)
            c.set_source_rgb(1, .85, .3)
            c.set_line_width(thick * 1.5)
            c.stroke()

    def show_burst(self, c, now):
        """El rosetón que se abre con cada gesto. Con el volumen, sus vidrios son el volumen."""
        if not self.burst:
            return
        b, x, y, w = self.burst, *self.cam[:3]
        age = now - b['at']
        a = min(1, age / .12) * min(1, max(0, (1.7 - age) / .35))
        big = 62 * max(.05, spring(age / .4))
        mid = x + w / 2, y + self.cam[3] + 80 if self.under else max(70, y - 176)      # por encima de los que están subidos
        panes, value = 20, b['value']
        for k in range(panes):
            t0 = k * 2 * math.pi / panes - math.pi / 2 + (0 if value is not None else age * .9)
            lit = value is None or k < round(value * panes)
            c.arc(*mid, big, t0 + .03, t0 + 2 * math.pi / panes - .03)
            c.arc_negative(*mid, big * .66, t0 + 2 * math.pi / panes - .03, t0 + .03)
            c.close_path()
            color = colorsys.hsv_to_rgb((.45 - .4 * k / panes) % 1, .75, .98) if value is not None else rgb(COLORS[k % 7], .15)
            c.set_source_rgba(*(color if lit else (.1, .2, .25)), a * (.95 if lit else .6))
            c.fill_preserve()
            c.set_source_rgba(1, 1, 1, .75 * a)
            c.set_line_width(1.1)
            c.stroke()
        c.arc(*mid, big * .62, 0, 6.2832)
        c.set_source_rgba(.035, .125, .17, .93 * a)
        c.fill()
        t = self.text(c, b['sign'], max(1, big * .62))
        tw, th = t.get_pixel_size()
        c.push_group()
        c.move_to(mid[0] - tw / 2, mid[1] - th / 2)
        c.set_source_rgba(1, 1, 1, 1)
        PangoCairo.show_layout(c, t)
        c.pop_group_to_source()
        c.paint_with_alpha(a)
        self.pill(c, mid[0], mid[1] + 68, b['words'], 14, b['color'], a)

    def show_lesson(self, c, now):
        if self.lesson is None or self.burst:
            return
        x, y, w, _ = self.cam
        if self.lesson >= len(LESSON):
            self.pill(c, x + w / 2, self.near(122), '¡Ya sabes hablarle con las manos!', 16, '#f5b21d')
            return
        _, sign, words = LESSON[self.lesson]
        self.pill(c, x + w / 2, self.near(122) + math.sin(now * 4) * 3, f'{sign}  {words}', 17, COLORS[self.lesson])
        for k in range(len(LESSON)):
            c.arc(x + w / 2 + (k - (len(LESSON) - 1) / 2) * 15, self.near(142), 4.2, 0, 6.2832)
            c.set_source_rgba(*(rgb(COLORS[k % 7], .2) if k < self.lesson else (.1, .2, .25)), .95)
            c.fill()


def main():
    sys.path.insert(0, str(TALLER))
    ojo = Ojo()

    def stop():
        ojo.closing = True
        ojo.town(False)
        ojo.bus.flush_sync(None)
        ojo.shut()
        Gtk.main_quit()
        return False
    for number in (2, 15):
        GLib.unix_signal_add(GLib.PRIORITY_HIGH, number, stop)
    Gtk.main()
    return 0


if __name__ == '__main__':
    sys.exit(main())
