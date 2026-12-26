"""Una ventana que se cierra se rompe en cristales. Un pedazo se queda abajo un rato: si lo tocas, la ventana vuelve.

Lo pinta la isla, que ya está en marcha. Dura poco más de un segundo, nunca más de dos a la vez, y con las animaciones apagadas solo sale el pedazo.
"""
import math
import random
import time

import cairo
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell, Pango, PangoCairo

GLASS = ('#ee4f9b', '#ff8f6b', '#f5b21d', '#1fbf83', '#5ab8f0', '#9b6be0')
LAST, STAY, WIDE, TALL = 1.15, 12, 300, 52


def rgb(c):
    return tuple(int(c[k:k + 2], 16) / 255 for k in (1, 3, 5))


def shards(w, h, rng=random):
    """La luna rota desde un punto: [(puntos alrededor de su centro, centro)]. Cubren todo el rectángulo."""
    cx, cy = w * rng.uniform(.35, .65), h * rng.uniform(.3, .6)
    turns = sorted((k + rng.uniform(-.28, .28)) / 9 * math.tau for k in range(9))
    rings = (0, .24, .58, 1.0)

    def edge(a):
        """Hasta dónde llega el cristal en esa dirección."""
        x, y = math.cos(a), math.sin(a)
        return min(((w - cx) / x if x > 0 else -cx / x) if abs(x) > 1e-6 else 1e9, ((h - cy) / y if y > 0 else -cy / y) if abs(y) > 1e-6 else 1e9)

    def at(a, part):
        r = edge(a) * part
        return cx + math.cos(a) * r, cy + math.sin(a) * r
    corners = [math.atan2(y - cy, x - cx) % math.tau for x, y in ((0, 0), (w, 0), (w, h), (0, h))]
    out = []
    for k, a in enumerate(turns):
        b = turns[(k + 1) % 9] + (math.tau if k == 8 else 0)
        for n in range(3):
            pts = [at(a, rings[n]), at(a, rings[n + 1])]
            if n == 2:                                   # las esquinas de la ventana también son cristal
                pts += [at(c, 1) for c in sorted(c + t for c in corners for t in (0, math.tau) if a < c + t < b)]
            pts += [at(b, rings[n + 1])] + ([at(b, rings[n])] if n else [])
            x, y = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
            out.append(([(px - x, py - y) for px, py in pts], (x, y)))
    return out, (cx, cy)


class Capa:
    def __init__(self, monitor, box, layer):
        """box: dónde, en coordenadas de esa pantalla."""
        self.box = box
        w = self.w = Gtk.Window()
        w.set_app_paintable(True)
        w.set_title('Cristales de Ágora')
        w.set_visual(w.get_screen().get_rgba_visual() or w.get_visual())
        w.set_size_request(int(box[2]), int(box[3]))
        GtkLayerShell.init_for_window(w)
        GtkLayerShell.set_namespace(w, 'nimbo-cristales')
        GtkLayerShell.set_layer(w, layer)
        GtkLayerShell.set_monitor(w, monitor)
        for side, gap in ((GtkLayerShell.Edge.LEFT, box[0]), (GtkLayerShell.Edge.TOP, box[1])):
            GtkLayerShell.set_anchor(w, side, True)
            GtkLayerShell.set_margin(w, side, int(gap))
        GtkLayerShell.set_exclusive_zone(w, -1)
        GtkLayerShell.set_keyboard_mode(w, GtkLayerShell.KeyboardMode.NONE)
        w.connect('draw', self.draw)

    def draw(self, _w, c):
        c.set_operator(cairo.OPERATOR_SOURCE)
        c.set_source_rgba(0, 0, 0, 0)
        c.paint()
        c.set_operator(cairo.OPERATOR_OVER)
        self.paint(c)
        return True


class Caida(Capa):
    def __init__(self, monitor, rect, tint, done):
        g = monitor.get_geometry()
        x, y, w, h = rect
        # Solo la columna por la que caen: de la ventana hasta abajo, con algo de aire a los lados.
        left, right = max(0, x - 40), min(g.width, x + w + 40)
        super().__init__(monitor, (left, y, right - left, g.height - y), GtkLayerShell.Layer.TOP)
        rows, (cx, cy) = shards(w, h)
        self.off, self.tint, self.done, self.born = x - left, rgb(tint), done, time.monotonic()
        self.rows = [dict(p=p, x=c[0], y=c[1], vx=(c[0] - cx) * random.uniform(.5, 1.1), vy=(c[1] - cy) * .35 - random.uniform(40, 190), turn=random.uniform(-3.4, 3.4), col=rgb(random.choice(GLASS)), wait=math.dist(c, (cx, cy)) / max(w, h) * .16) for p, c in rows]
        self.w.show_all()
        self.w.input_shape_combine_region(cairo.Region())
        GLib.timeout_add(22, self.beat)

    def beat(self):
        if time.monotonic() - self.born > LAST:
            self.w.destroy()
            self.done()
            return False
        self.w.queue_draw()
        return True

    def paint(self, c):
        now = time.monotonic() - self.born
        for s in self.rows:
            t = max(0, now - .07 - s['wait'])
            c.save()
            c.translate(self.off + s['x'] + s['vx'] * t, s['y'] + s['vy'] * t + 1250 * t * t)
            c.rotate(s['turn'] * t)
            c.move_to(*s['p'][0])
            for p in s['p'][1:]:
                c.line_to(*p)
            c.close_path()
            fade = max(0, min(1, (LAST - now) / .3))
            mix = [a * .55 + b * .45 for a, b in zip(s['col'], self.tint)]
            c.set_source_rgba(*mix, .42 * fade)
            c.fill_preserve()
            c.set_source_rgba(1, 1, 1, .8 * fade)
            c.set_line_width(1.4)
            c.stroke()
            c.restore()


class Pedazo(Capa):
    """El que queda abajo a la izquierda."""

    def __init__(self, monitor, row, tint, title, pick, done):
        g = monitor.get_geometry()
        super().__init__(monitor, (22, g.height - 84 - row * (TALL + 8), WIDE, TALL), GtkLayerShell.Layer.OVERLAY)
        self.tint, self.title, self.pick, self.done, self.over, self.row, self.gone = rgb(tint), title, pick, done, False, row, False
        self.w.add_events(Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.w.connect('button-release-event', lambda _w, e: self.leave(e.button == 1 and e.x < WIDE - 40))
        for name, on in (('enter-notify-event', True), ('leave-notify-event', False)):
            self.w.connect(name, lambda *_a, on=on: (setattr(self, 'over', on), self.w.queue_draw()))
        self.w.show_all()
        GLib.timeout_add_seconds(STAY, self.late)

    def late(self):
        if self.over and not self.gone:                  # con el ratón encima no se va
            return True
        self.leave(False)
        return False

    def leave(self, take):
        if not self.gone:
            self.gone = True
            self.w.destroy()
            self.done(self)
            if take:
                self.pick()

    def paint(self, c):
        for k, a in enumerate((-90, 0, 90, 180)):
            c.arc(*((WIDE - 18, 18), (WIDE - 18, TALL - 18), (18, TALL - 18), (18, 18))[k], 16, math.radians(a), math.radians(a + 90))
        c.close_path()
        c.set_source_rgba(.05, .16, .21, .95)
        c.fill_preserve()
        c.set_source_rgba(1, 1, 1, .75 if self.over else .35)
        c.set_line_width(1.5)
        c.stroke()
        for pts, col in ((((14, 34), (24, 11), (33, 24)), self.tint), (((14, 34), (33, 24), (40, 40)), rgb(GLASS[1])), (((24, 11), (41, 15), (33, 24)), rgb(GLASS[4]))):
            c.move_to(*pts[0])
            c.line_to(*pts[1])
            c.line_to(*pts[2])
            c.close_path()
            c.set_source_rgba(*col, .95)
            c.fill_preserve()
            c.set_source_rgba(1, 1, 1, .8)
            c.set_line_width(1)
            c.stroke()
        for text, y, size, bold, alpha in (('Se ha cerrado. Toca para recuperarla', 9, 8, '', .8), (self.title, 25, 10.5, 'Bold ', 1)):
            layout = PangoCairo.create_layout(c)
            layout.set_font_description(Pango.FontDescription(f'Inter, Noto Sans {bold}{size}'))
            layout.set_width((WIDE - 100) * Pango.SCALE)
            layout.set_ellipsize(Pango.EllipsizeMode.END)
            layout.set_text(text, -1)
            c.set_source_rgba(.96, .98, .97, alpha)
            c.move_to(52, y)
            PangoCairo.show_layout(c, layout)
        c.set_source_rgba(1, 1, 1, .8)
        c.set_line_width(1.6)
        x, y = WIDE - 24, TALL / 2
        for a, b in (((-4, -4), (4, 4)), ((4, -4), (-4, 4))):
            c.move_to(x + a[0], y + a[1])
            c.line_to(x + b[0], y + b[1])
        c.stroke()


class Vidriero:
    """Reparte: pocas caídas a la vez y hasta tres pedazos esperando."""

    def __init__(self):
        self.falling, self.left = 0, []

    def smash(self, x, y, w, h, tint, title, pick, still=False):
        display = Gdk.Display.get_default()
        rooms = [display.get_monitor(k) for k in range(display.get_n_monitors())]
        monitor = next((m for m in rooms if (g := m.get_geometry()).x <= x + w / 2 < g.x + g.width and g.y <= y + h / 2 < g.y + g.height), None)
        if monitor is None:
            return
        g = monitor.get_geometry()
        if w > 80 and h > 80 and not still and self.falling < 2:
            self.falling += 1
            Caida(monitor, (x - g.x, y - g.y, w, h), tint, self.landed)
        while len(self.left) >= 3:
            self.left[0].leave(False)
        row = next(k for k in range(3) if k not in [p.row for p in self.left])
        self.left.append(Pedazo(monitor, row, tint, title, pick, self.left.remove))

    def landed(self):
        self.falling -= 1

    def clear(self):
        for p in list(self.left):
            p.leave(False)
