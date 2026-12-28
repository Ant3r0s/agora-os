#!/usr/bin/python
"""El lienzo: clavar un trozo de pantalla encima de todo, y dibujar sobre lo que haya.

    lienzo.py clavar [imagen]     marcas un trozo y se queda flotando
    lienzo.py dibujar             lápiz, flecha, marco y foco; Esc para salir
    lienzo.py lupa                rodeas algo y se convierte en lo que es

Un solo proceso para todo, y se apaga solo cuando no queda nada. Lo clavado vive en memoria: al cerrarlo desaparece.
"""
import math
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import gi

gi.require_version('Gdk', '3.0')
gi.require_version('Gtk', '3.0')
gi.require_version('GtkLayerShell', '0.1')
gi.require_version('PangoCairo', '1.0')
import cairo  # noqa: E402
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, GtkLayerShell, Pango, PangoCairo  # noqa: E402

sys.path.insert(0, str(Path.home() / '.local/share/taller'))
R = Path(os.environ.get('XDG_RUNTIME_DIR', f'/run/user/{os.getuid()}'))
GLASS = ((.93, .31, .61), (1, .56, .42), (.96, .70, .11), (.12, .75, .51), (.35, .72, .94), (.61, .42, .88))
LEAD, NIGHT, INK = (.05, .11, .15), (.03, .12, .17, .93), (.96, .96, .93)
MOST, LIVES = 8, 3.2


def rounded(c, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    c.new_sub_path()
    for cx, cy, a in ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0), (x + r, y + h - r, 90), (x + r, y + r, 180)):
        c.arc(cx, cy, r, math.radians(a), math.radians(a + 90))
    c.close_path()


def words(c, text, x, y, size=11, color=INK, bold=True, middle=True):
    layout = PangoCairo.create_layout(c)
    layout.set_font_description(Pango.FontDescription(f'Inter, Noto Sans {"Bold " if bold else ""}{size}'))
    layout.set_text(text, -1)
    w, h = layout.get_pixel_size()
    c.set_source_rgba(*color)
    c.move_to(x - w / 2 if middle else x, y - h / 2)
    PangoCairo.show_layout(c, layout)
    return w


def fit(w, h, room_w, room_h, share=.62):
    """Tamaño con el que nace lo clavado: el suyo, o lo que quepa con holgura."""
    k = min(1.0, room_w * share / w, room_h * share / h)
    return max(60, w * k), max(40, h * k)


def zoomed(box, x, y, k, least=70, most=2600):
    """Agranda o encoge dejando quieto el punto bajo el ratón, sin perder la proporción."""
    bx, by, w, h = box
    k = max(least / min(w, h), k) if k < 1 else min(most / max(w, h), k)
    k = max(k, .2)
    return x - (x - bx) * k, y - (y - by) * k, w * k, h * k


class Sheet:
    """Una superficie transparente del tamaño de una pantalla."""
    LAYER = GtkLayerShell.Layer.TOP

    def __init__(self, app, monitor=None, keys=False):
        self.app, self.monitor = app, monitor
        self.w = Gtk.Window()
        self.w.set_app_paintable(True)
        self.w.set_title('Lienzo de Ágora')
        self.w.set_visual(self.w.get_screen().get_rgba_visual() or self.w.get_visual())
        GtkLayerShell.init_for_window(self.w)
        GtkLayerShell.set_namespace(self.w, 'nimbo-lienzo')
        GtkLayerShell.set_layer(self.w, self.LAYER)
        for edge in (GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT, GtkLayerShell.Edge.BOTTOM):
            GtkLayerShell.set_anchor(self.w, edge, True)
        GtkLayerShell.set_exclusive_zone(self.w, -1)
        GtkLayerShell.set_keyboard_mode(self.w, GtkLayerShell.KeyboardMode.EXCLUSIVE if keys else GtkLayerShell.KeyboardMode.NONE)
        if monitor:
            GtkLayerShell.set_monitor(self.w, monitor)
        m = Gdk.EventMask
        self.w.add_events(m.BUTTON_PRESS_MASK | m.BUTTON_RELEASE_MASK | m.POINTER_MOTION_MASK | m.LEAVE_NOTIFY_MASK | m.SCROLL_MASK | m.SMOOTH_SCROLL_MASK | m.KEY_PRESS_MASK)
        for name, fn in (('draw', self.draw), ('button-press-event', self.press), ('button-release-event', self.release), ('motion-notify-event', self.motion),
                         ('scroll-event', self.wheel), ('leave-notify-event', self.leave), ('key-press-event', self.key)):
            self.w.connect(name, fn)

    def size(self):
        return self.w.get_allocated_width(), self.w.get_allocated_height()

    def draw(self, _w, c):
        c.set_operator(cairo.OPERATOR_SOURCE)
        c.set_source_rgba(0, 0, 0, 0)
        c.paint()
        c.set_operator(cairo.OPERATOR_OVER)
        self.paint(c)
        return True

    def press(self, *_):
        return True

    release = motion = wheel = leave = press

    def key(self, *_):
        return False

    def close(self):
        self.w.destroy()


# ---------- lo clavado ----------
class Pin:
    def __init__(self, pixbuf, box):
        self.pixbuf, self.box, self.born, self.cache = pixbuf, list(box), time.monotonic(), None

    def has(self, x, y, more=0):
        bx, by, w, h = self.box
        return bx - more <= x <= bx + w + more and by - more <= y <= by + h + more

    def buttons(self):
        """Dentro, arriba a la derecha; en algo muy pequeño, solo cerrar."""
        x, y, w, _h = self.box
        rows = (('cerrar', '✕'), ('copiar', 'Copiar'), ('guardar', 'Guardar'))
        at, out = x + w - 8, []
        for key, text in rows:
            wide = 26 if key == 'cerrar' else 62
            if at - wide < x + 6:
                break
            out.append((key, text, at - wide, y + 8, wide, 26))
            at -= wide + 5
        return out


class Board(Sheet):
    """Todo lo clavado en una pantalla. Fuera de ello, el ratón pasa a lo de debajo."""

    def __init__(self, app, monitor):
        super().__init__(app, monitor)
        self.pins, self.over, self.held = [], None, None
        self.w.connect('size-allocate', lambda *_: self.shape())
        self.w.show_all()
        self.shape()

    def shape(self):
        if self.held:
            return self.w.input_shape_combine_region(None)
        self.w.input_shape_combine_region(cairo.Region([cairo.RectangleInt(*(round(v) for v in p.box)) for p in self.pins]) if self.pins else cairo.Region())
        return None

    def add(self, pin):
        self.pins.append(pin)
        self.shape()
        self.w.queue_draw()

    def at(self, x, y):
        return next((p for p in reversed(self.pins) if p.has(x, y)), None)

    def paint(self, c):
        for pin in self.pins:
            x, y, w, h = pin.box
            for grow, dark in ((7, .10), (4, .16)):
                rounded(c, x - grow, y - grow + 3, w + 2 * grow, h + 2 * grow, 12 + grow)
                c.set_source_rgba(0, 0, 0, dark)
                c.fill()
            size = max(1, round(w * self.w.get_scale_factor())), max(1, round(h * self.w.get_scale_factor()))
            if pin.cache is None or pin.cache[0] != size:
                smooth = GdkPixbuf.InterpType.NEAREST if self.held else GdkPixbuf.InterpType.BILINEAR
                pin.cache = size, Gdk.cairo_surface_create_from_pixbuf(pin.pixbuf.scale_simple(*size, smooth), 1, None)
            c.save()
            rounded(c, x, y, w, h, 10)
            c.clip()
            c.translate(x, y)
            c.scale(w / size[0], h / size[1])
            c.set_source_surface(pin.cache[1], 0, 0)
            c.paint()
            c.restore()
            self.frame(c, x, y, w, h)
            if pin is self.over:
                for key, text, bx, by, bw, bh in pin.buttons():
                    rounded(c, bx, by, bw, bh, 13)
                    c.set_source_rgba(*NIGHT)
                    c.fill_preserve()
                    c.set_source_rgba(*GLASS[0 if key == 'cerrar' else 4], 1)
                    c.set_line_width(1.4)
                    c.stroke()
                    words(c, text, bx + bw / 2, by + bh / 2, 9)

    @staticmethod
    def frame(c, x, y, w, h):
        """El marco: plomo y, encima, los seis vidrios repartidos por el borde."""
        rounded(c, x, y, w, h, 10)
        c.set_source_rgb(*LEAD)
        c.set_line_width(6)
        c.stroke()
        turn = cairo.LinearGradient(x, y, x + w, y + h)
        for k, color in enumerate(GLASS):
            turn.add_color_stop_rgb(k / 6 + .004, *color)
            turn.add_color_stop_rgb((k + 1) / 6 - .004, *color)
        rounded(c, x, y, w, h, 10)
        c.set_source(turn)
        c.set_line_width(3)
        c.stroke()

    def press(self, _w, event):
        pin = self.at(event.x, event.y)
        if pin is None:
            return True
        if event.button == 3 or event.type == Gdk.EventType.DOUBLE_BUTTON_PRESS:
            self.held = None
            self.drop(pin)
        elif event.button == 1 and event.type == Gdk.EventType.BUTTON_PRESS:
            hit = next((k for k, _t, x, y, w, h in pin.buttons() if x <= event.x <= x + w and y <= event.y <= y + h), None)
            if hit:
                {'cerrar': self.drop, 'copiar': self.copy, 'guardar': self.save}[hit](pin)
                return True
            self.pins.remove(pin)
            self.pins.append(pin)
            self.held = pin, event.x - pin.box[0], event.y - pin.box[1]
            self.shape()
        return True

    def motion(self, _w, event):
        if self.held:
            pin, dx, dy = self.held
            pin.box[:2] = event.x - dx, event.y - dy
            self.w.queue_draw()
        else:
            over = self.at(event.x, event.y)
            if over is not self.over:
                self.over = over
                self.w.queue_draw()
        return True

    def release(self, _w, event):
        if self.held:
            pin, self.held = self.held[0], None
            pin.cache = None
            self.app.land(self, pin)
            self.shape()
            self.w.queue_draw()
        return True

    def wheel(self, _w, event):
        pin = self.at(event.x, event.y)
        if pin and not self.held:
            ok, _dx, dy = event.get_scroll_deltas()
            step = dy if ok else {Gdk.ScrollDirection.UP: -1, Gdk.ScrollDirection.DOWN: 1}.get(event.direction, 0)
            if step:
                pin.box = list(zoomed(pin.box, event.x, event.y, 1.1 ** -step))
                self.shape()
                self.w.queue_draw()
        return True

    def leave(self, *_):
        if not self.held and self.over:
            self.over = None
            self.w.queue_draw()
        return True

    def drop(self, pin):
        if pin in self.pins:
            self.pins.remove(pin)
        self.over = None
        self.shape()
        self.w.queue_draw()
        self.app.rest()

    def copy(self, pin):
        ok, data = pin.pixbuf.save_to_bufferv('png', [], [])
        if ok:
            child = subprocess.Popen(['wl-copy', '-t', 'image/png'], stdin=subprocess.PIPE)
            child.stdin.write(data)
            child.stdin.close()
            self.app.tell('Copiado', 'Ya puedes pegarlo donde quieras.')

    def save(self, pin):
        folder = Path(GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES) or Path.home())
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / time.strftime('clavado-%Y%m%d-%H%M%S.png')
        pin.pixbuf.savev(str(path), 'png', [], [])
        self.app.tell('Guardado', f'{path.parent.name}/{path.name}')


# ---------- la pizarra ----------
class Stroke:
    def __init__(self, tool, color, x, y, fades):
        self.tool, self.color, self.points, self.fades, self.done = tool, color, [(x, y)], fades, None

    def to(self, x, y):
        if self.tool == 'lapiz':
            if math.hypot(x - self.points[-1][0], y - self.points[-1][1]) > 2:
                self.points.append((x, y))
        else:
            self.points[1:] = [(x, y)]

    def alpha(self, now):
        return 1.0 if not self.fades or self.done is None else max(0.0, min(1.0, LIVES - (now - self.done)))

    def trace(self, c):
        (x0, y0), (x1, y1) = self.points[0], self.points[-1]
        if self.tool == 'marco':
            rounded(c, min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0), 12)
        elif self.tool == 'flecha':
            turn, head = math.atan2(y1 - y0, x1 - x0), 24
            c.move_to(x0, y0)
            c.line_to(x1, y1)
            for side in (2.62, -2.62):
                c.move_to(x1 + math.cos(turn + side) * head, y1 + math.sin(turn + side) * head)
                c.line_to(x1, y1)
        else:
            c.move_to(x0, y0)
            for (ax, ay), (bx, by) in zip(self.points[1:], self.points[2:]):
                mx, my = (ax + bx) / 2, (ay + by) / 2
                px, py = c.get_current_point()
                c.curve_to(px + (ax - px) * 2 / 3, py + (ay - py) * 2 / 3, mx + (ax - mx) * 2 / 3, my + (ay - my) * 2 / 3, mx, my)
            c.line_to(x1 + .1, y1)

    def paint(self, c, now):
        a = self.alpha(now)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.set_line_join(cairo.LINE_JOIN_ROUND)
        for wide, color, alpha in ((9, LEAD, .85), (5.6, self.color, 1), (1.4, (1, 1, 1), .55)):       # plomo, vidrio y brillo
            self.trace(c)
            c.set_source_rgba(*color, a * alpha)
            c.set_line_width(wide)
            c.stroke()


class Pizarra(Sheet):
    LAYER = GtkLayerShell.Layer.OVERLAY
    TOOLS = (('lapiz', 'Lápiz'), ('flecha', 'Flecha'), ('marco', 'Marco'), ('foco', 'Foco'))
    ACTS = (('solo', 'Se borra solo'), ('atras', 'Deshacer'), ('limpiar', 'Limpiar'), ('salir', 'Salir'))
    WIDE = {'lapiz': 62, 'flecha': 66, 'marco': 66, 'foco': 58, 'solo': 108, 'atras': 82, 'limpiar': 72, 'salir': 58}

    def __init__(self, app):
        super().__init__(app, keys=True)
        self.strokes, self.live, self.tool, self.color, self.fades, self.mouse, self.beat = [], None, 'lapiz', 0, False, None, 0
        self.w.show_all()
        self.w.get_window().set_cursor(Gdk.Cursor.new_from_name(self.w.get_display(), 'crosshair'))

    def bar(self):
        """Los botones: [(clave, x, y, ancho, alto)]. En una pantalla estrecha también caben."""
        W, H = self.size()
        total = 6 * 32 + sum(self.WIDE.values()) + 8 * 5 + 26
        x, y, out = (W - total) / 2 + 12, H - 118, []
        for k in range(6):
            out.append((k, x, y, 28, 34))
            x += 32
        x += 4
        for key, _text in (*self.TOOLS, *self.ACTS):
            out.append((key, x, y, self.WIDE[key], 34))
            x += self.WIDE[key] + 5
        return out

    def paint(self, c):
        W, H, now = *self.size(), time.monotonic()
        c.set_source_rgba(0, 0, 0, .004)                    # casi nada, pero recoge el ratón
        c.paint()
        if self.tool == 'foco' and self.mouse:
            c.push_group()
            c.set_source_rgba(.01, .05, .09, .72)
            c.paint()
            x, y = self.mouse
            c.set_operator(cairo.OPERATOR_DEST_OUT)
            hole = cairo.RadialGradient(x, y, 110, x, y, 165)
            hole.add_color_stop_rgba(0, 0, 0, 0, 1)
            hole.add_color_stop_rgba(1, 0, 0, 0, 0)
            c.set_source(hole)
            c.arc(x, y, 165, 0, 7)
            c.fill()
            c.pop_group_to_source()
            c.paint()
            c.set_line_width(3)
            c.set_source_rgba(*GLASS[self.color], .9)
            c.arc(x, y, 150, 0, 7)
            c.stroke()
        for s in (*self.strokes, *((self.live,) if self.live else ())):
            s.paint(c, now)
        rows = self.bar()
        x, y = rows[0][1] - 12, rows[0][2] - 9
        rounded(c, x, y, rows[-1][1] + rows[-1][3] + 12 - x, 52, 26)
        c.set_source_rgba(*NIGHT)
        c.fill_preserve()
        c.set_source_rgba(1, 1, 1, .28)
        c.set_line_width(1.2)
        c.stroke()
        names = dict((*self.TOOLS, *self.ACTS))
        for key, bx, by, bw, bh in rows:
            if isinstance(key, int):                         # un vidrio de seis lados
                cx, cy, r = bx + bw / 2, by + bh / 2, 13 if key == self.color else 10
                for k in range(6):
                    c.line_to(cx + math.cos(k * math.pi / 3 + .52) * r, cy + math.sin(k * math.pi / 3 + .52) * r)
                c.close_path()
                c.set_source_rgb(*GLASS[key])
                c.fill_preserve()
                c.set_source_rgba(1, 1, 1, 1 if key == self.color else .3)
                c.set_line_width(2)
                c.stroke()
                continue
            on = key == self.tool or key == 'solo' and self.fades
            rounded(c, bx, by, bw, bh, 17)
            c.set_source_rgba(*((*GLASS[self.color], .95) if on else (1, 1, 1, .09)))
            c.fill()
            words(c, names[key], bx + bw / 2, by + bh / 2, 9, (*LEAD, 1) if on else INK)
        if not self.strokes and not self.live:
            words(c, 'Pinta sobre lo que haya. Esc para salir, Ctrl+Z deshace, del 1 al 6 cambias de vidrio.', W / 2, y - 18, 10, (*INK, .95)) if self.hint(c, W / 2, y - 18) else None

    @staticmethod
    def hint(c, x, y):
        rounded(c, x - 300, y - 13, 600, 26, 13)
        c.set_source_rgba(*NIGHT)
        c.fill()
        return True

    def do(self, key):
        if isinstance(key, int):
            self.color = key
        elif key == 'solo':
            self.fades = not self.fades
        elif key == 'atras':
            self.strokes = self.strokes[:-1]
        elif key == 'limpiar':
            self.strokes = []
        elif key == 'salir':
            return self.app.wipe()
        else:
            self.tool = key
        return self.w.queue_draw()

    def press(self, _w, event):
        hit = next((k for k, x, y, w, h in self.bar() if x <= event.x <= x + w and y <= event.y <= y + h), None)
        if event.type != Gdk.EventType.BUTTON_PRESS:
            return True
        if hit is not None:
            self.do(hit)
        elif event.button == 3:
            self.do('atras')
        elif event.button == 1 and self.tool != 'foco':
            self.live = Stroke(self.tool, GLASS[self.color], event.x, event.y, self.fades)
        return True

    def motion(self, _w, event):
        self.mouse = event.x, event.y
        if self.live:
            self.live.to(event.x, event.y)
        if self.live or self.tool == 'foco':
            self.w.queue_draw()
        return True

    def release(self, *_):
        if self.live:
            self.live.done = time.monotonic()
            self.strokes.append(self.live)
            fades, self.live = self.live.fades, None
            if fades and not self.beat:
                self.beat = GLib.timeout_add(50, self.fade)
            self.w.queue_draw()
        return True

    def fade(self):
        now = time.monotonic()
        self.strokes = [s for s in self.strokes if s.alpha(now) > 0]
        self.w.queue_draw()
        self.beat = self.beat if any(s.fades for s in self.strokes) else 0
        return bool(self.beat)

    def key(self, _w, event):
        name = Gdk.keyval_name(event.keyval) or ''
        if name == 'Escape':
            self.do('salir')
        elif name in ('z', 'Z') and event.state & Gdk.ModifierType.CONTROL_MASK or name == 'BackSpace':
            self.do('atras')
        elif name in '123456' and name:
            self.do(int(name) - 1)
        return True


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id='org.nimbo.Lienzo', flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.boards, self.pizarra, self.choosing = {}, None, False

    def do_command_line(self, line):
        args = line.get_arguments()[1:]
        what = args[0] if args else 'clavar'
        if what == 'dibujar':
            self.wipe() if self.pizarra else self.chalk()
        elif what == 'lupa' and not self.pizarra:
            self.look()
        elif what == 'clavar' and len(args) > 1:
            self.pin(args[1])
        elif what == 'clavar':
            self.choose()
        self.rest()
        return 0

    def chalk(self):
        self.hold()
        self.pizarra = Pizarra(self)

    def look(self):
        """La lupa: congela la pantalla y deja rodear lo que sea."""
        import lupa
        lupa.open_on(self)

    def wipe(self):
        if self.pizarra:
            self.pizarra.close()
            self.pizarra = None
            self.release()

    def choose(self):
        """Marcas un trozo con el selector de vidrio (recorte.py). Cancelar no deja nada."""
        import nimbo_permisos
        if self.choosing:
            return
        if sum(len(b.pins) for b in self.boards.values()) >= MOST:
            return self.tell('Ya hay muchos', f'Caben {MOST} clavados. Quita alguno con doble clic.')
        try:
            nimbo_permisos.require('pantalla', 'Clavar un trozo de pantalla')
        except (nimbo_permisos.Denied, OSError) as error:
            return self.tell('No puedo mirar la pantalla', str(error))
        self.choosing = True
        self.hold()
        folder = tempfile.mkdtemp(prefix='nimbo-clavar-', dir=R)
        shot = Path(folder) / 'trozo.png'

        def done(child, result):
            self.choosing = False
            try:
                child.wait_check_finish(result)
            except GLib.Error:
                pass
            if shot.exists() and shot.stat().st_size:
                self.pin(str(shot))
            shot.unlink(missing_ok=True)
            Path(folder).rmdir()
            self.release()
        child = Gio.Subprocess.new(['/usr/bin/python', str(Path(__file__).resolve().with_name('recorte.py')), str(shot)], Gio.SubprocessFlags.STDOUT_SILENCE | Gio.SubprocessFlags.STDERR_SILENCE)
        child.wait_check_async(None, done)

    def pin(self, path):
        try:
            image = GdkPixbuf.Pixbuf.new_from_file(path)
        except GLib.Error as error:
            return self.tell('No es una imagen', error.message[:160])
        monitor = self.monitor_here()
        g, shift = monitor.get_geometry(), 26 * sum(len(b.pins) for b in self.boards.values())
        w, h = fit(image.get_width(), image.get_height(), g.width, g.height)
        self.board(monitor).add(Pin(image, ((g.width - w) / 2 + shift, (g.height - h) / 2 + shift, w, h)))
        return None

    @staticmethod
    def monitor_here():
        """La pantalla en la que se está trabajando."""
        display = Gdk.Display.get_default()
        try:
            _screen, x, y = display.get_default_seat().get_pointer().get_position()
            monitor = display.get_monitor_at_point(x, y)
        except (AttributeError, TypeError):
            monitor = None
        monitor = monitor or display.get_monitor(0)
        try:                                                 # la isla sabe en qué pantalla se está trabajando
            bus = Gio.bus_get_sync(Gio.BusType.SESSION)
            at = bus.call_sync('org.nimbo.Isla', '/Isla', 'org.nimbo.Isla', 'Donde', None, None, 0, 600, None).unpack()
            monitor = next((m for k in range(display.get_n_monitors()) if (m := display.get_monitor(k)) and (m.get_geometry().x, m.get_geometry().y) == tuple(at[:2])), monitor)
        except GLib.Error:
            pass
        return monitor

    def board(self, monitor):
        if monitor not in self.boards:
            self.hold()
            self.boards[monitor] = Board(self, monitor)
        return self.boards[monitor]

    def land(self, board, pin):
        """Al soltarlo fuera de su pantalla pasa a la que haya debajo; si no hay ninguna, vuelve al borde."""
        g, display = board.monitor.get_geometry(), Gdk.Display.get_default()
        x, y, w, h = pin.box
        cx, cy = g.x + x + w / 2, g.y + y + h / 2
        for k in range(display.get_n_monitors()):
            m = display.get_monitor(k)
            r = m.get_geometry()
            if m is not board.monitor and r.x <= cx < r.x + r.width and r.y <= cy < r.y + r.height:
                board.pins.remove(pin)
                pin.box[:2] = g.x + x - r.x, g.y + y - r.y
                self.board(m).add(pin)
                return self.rest()
        pin.box[:2] = max(40 - w, min(g.width - 40, x)), max(0, min(g.height - 40, y))
        return None

    def rest(self):
        """Una pantalla sin nada clavado no gasta."""
        for monitor, board in list(self.boards.items()):
            if not board.pins:
                board.close()
                del self.boards[monitor]
                self.release()

    @staticmethod
    def tell(title, text):
        subprocess.Popen(['notify-send', '-a', 'Ágora', title, text])


if __name__ == '__main__':
    os.environ['GDK_BACKEND'] = 'wayland'
    raise SystemExit(App().run(sys.argv))
