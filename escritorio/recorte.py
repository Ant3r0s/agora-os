#!/usr/bin/python
"""Elegir un trozo de pantalla, en vidrio. Congela lo que se ve y deja la imagen en un archivo.

    recorte.py salida.png        0 si has elegido, 1 si lo has dejado
    recorte.py --sitio           no guarda nada: escribe dónde cae, «x y ancho alto», para grabarlo

Arrastrar: esa zona. Un toque: la ventana de debajo. Intro: la pantalla entera. Esc o botón derecho: nada.
La foto la hace el motor del sistema, sin ventana: solo él tiene permiso para mirar la pantalla.
"""
import os
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path.home() / '.local/share/taller')]
from lienzo import GLASS, App as Lienzo, LEAD, NIGHT, Board, Gdk, GdkPixbuf, GLib, Gtk, GtkLayerShell, Sheet, rounded, words  # noqa: E402

LEAST = 6                                                # menos que esto no es arrastrar: es un toque
HELP = 'Arrastra una zona   ·   Toca una ventana   ·   Intro, la pantalla entera   ·   Esc, nada'


def tidy(a, b, w, h):
    """El rectángulo entre dos puntos, dentro de la pantalla."""
    x0, x1 = sorted(max(0, min(w, p[0])) for p in (a, b))
    y0, y1 = sorted(max(0, min(h, p[1])) for p in (a, b))
    return x0, y0, x1 - x0, y1 - y0


def under(rows, x, y):
    """La ventana que se ve en ese punto. rows: de la de más abajo a la de más arriba."""
    return next((r for r in reversed(rows) if r[0] <= x < r[0] + r[2] and r[1] <= y < r[1] + r[3]), None)


def windows():
    from bridge import run
    return run('''return workspace.stackingOrder.filter(w=>(w.normalWindow||w.dialog)&&!w.minimized&&!(w.skipTaskbar&&w.skipPager&&w.skipSwitcher)&&!["nimbo-centro"].includes(String(w.desktopFileName))).map(w=>{const g=w.frameGeometry;return [g.x,g.y,g.width,g.height];});''')


class Hoja(Sheet):
    LAYER = GtkLayerShell.Layer.OVERLAY

    def __init__(self, app, monitor, image, origin, k, keys):
        super().__init__(app, monitor, keys)
        g = monitor.get_geometry()
        self.g, self.k = g, k
        x, y = round((g.x - origin[0]) * k), round((g.y - origin[1]) * k)
        self.shot = image.new_subpixbuf(x, y, min(round(g.width * k), image.get_width() - x), min(round(g.height * k), image.get_height() - y))
        self.at, self.start, self.box = None, None, None
        self.w.set_title('Recorte de Ágora')
        self.w.connect('realize', lambda w: w.get_window().set_cursor(Gdk.Cursor.new_from_name(w.get_display(), 'crosshair')))
        self.w.show_all()

    def press(self, _w, event):
        if event.button != 1:
            return self.app.end(None)
        self.start = self.at = event.x, event.y
        self.w.queue_draw()
        return True

    def motion(self, _w, event):
        self.at = event.x, event.y
        self.app.here(self)
        self.w.queue_draw()
        return True

    def leave(self, *_):
        if not self.start:
            self.at = None
            self.w.queue_draw()
        return True

    def drawn(self):
        """Lo que se está arrastrando, o None si aún es un toque."""
        if not self.start or not self.at:
            return None
        box = tidy(self.start, self.at, *self.size())
        return box if box[2] >= LEAST and box[3] >= LEAST else None

    def touched(self):
        """La ventana bajo el ratón, en esta pantalla."""
        if not self.at:
            return None
        found = under(self.app.rows, self.at[0] + self.g.x, self.at[1] + self.g.y)
        if not found:
            return None
        x, y = found[0] - self.g.x, found[1] - self.g.y
        return tidy((x, y), (x + found[2], y + found[3]), *self.size())

    def release(self, _w, event):
        if event.button == 1 and self.start:
            self.at = event.x, event.y
            self.app.end(self, self.drawn() or self.touched() or (0, 0, *self.size()))
        return True

    def key(self, _w, event):
        if event.keyval == Gdk.KEY_Escape:
            self.app.end(None)
        elif event.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            one = self.app.last or self
            self.app.end(one, (0, 0, *one.size()))
        return True

    def crop(self, box):
        x, y, w, h = (round(v * self.k) for v in box)
        x, y = min(x, self.shot.get_width() - 1), min(y, self.shot.get_height() - 1)
        return self.shot.new_subpixbuf(x, y, max(1, min(w, self.shot.get_width() - x)), max(1, min(h, self.shot.get_height() - y)))

    # ----- pintar -----
    def frozen(self, c):
        c.save()
        c.scale(1 / self.k, 1 / self.k)
        Gdk.cairo_set_source_pixbuf(c, self.shot, 0, 0)
        c.paint()
        c.restore()

    def paint(self, c):
        W, H = self.size()
        self.frozen(c)
        box = self.drawn() or (None if self.start else self.touched())
        c.set_source_rgba(*LEAD, .42)
        c.rectangle(0, 0, W, H)
        if box:                                          # lo elegido se queda como es
            c.set_fill_rule(1)
            c.rectangle(*box)
        c.fill()
        c.set_fill_rule(0)
        if box:
            x, y, w, h = box
            Board.frame(c, x - 2, y - 2, w + 4, h + 4)
            self.pill(c, f'{round(w * self.k)} × {round(h * self.k)}', x + w / 2, y + h + 22 if y + h + 40 < H else y + h - 24, 128)
        if self.at:
            self.glass(c, W, H)
        if not self.start and (self.app.last in (None, self)):
            self.pill(c, HELP if self.app.out else 'Grabar   ·   ' + HELP, W / 2, 34 if not self.at or self.at[1] > 90 else H - 34, 620 if self.app.out else 700)

    @staticmethod
    def pill(c, text, x, y, wide):
        rounded(c, x - wide / 2, y - 14, wide, 28, 14)
        c.set_source_rgba(*NIGHT)
        c.fill_preserve()
        c.set_source_rgba(*GLASS[4], 1)
        c.set_line_width(1.4)
        c.stroke()
        words(c, text, x, y, 10)

    def glass(self, c, W, H):
        """Un cristal redondo que agranda lo que hay bajo el ratón, para acertar con el borde."""
        x, y, r, big = *self.at, 46, 6
        cx = x + r + 24 if x + 2 * r + 34 < W else x - r - 24
        cy = y + r + 24 if y + 2 * r + 34 < H else y - r - 24
        c.save()
        c.arc(cx, cy, r, 0, 6.2832)
        c.clip()
        c.set_source_rgb(*LEAD)
        c.paint()
        c.translate(cx - x * big, cy - y * big)
        c.scale(big / self.k, big / self.k)
        Gdk.cairo_set_source_pixbuf(c, self.shot, 0, 0)
        c.get_source().set_filter(3)                     # sin suavizar: se ven los puntos de verdad
        c.paint()
        c.restore()
        for wide, color in ((6, LEAD), (3, GLASS[4])):
            c.arc(cx, cy, r, 0, 6.2832)
            c.set_source_rgb(*color)
            c.set_line_width(wide)
            c.stroke()
        c.set_source_rgb(*GLASS[0])
        c.set_line_width(1)
        for a, b in (((cx - 9, cy), (cx + 9, cy)), ((cx, cy - 9), (cx, cy + 9))):
            c.move_to(*a)
            c.line_to(*b)
        c.stroke()


class Recorte:
    def __init__(self, out):
        self.out, self.rows, self.last, self.sheets, self.code = Path(out) if out else None, [], None, [], 1

    def start(self):
        fd, name = tempfile.mkstemp(suffix='.png', prefix='nimbo-recorte-', dir=os.environ.get('XDG_RUNTIME_DIR'))
        os.close(fd)
        try:
            subprocess.run(['spectacle', '--new-instance', '-f', '-b', '-n', '-o', name], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20, check=False)
            image = GdkPixbuf.Pixbuf.new_from_file(name)
        except (GLib.Error, OSError, subprocess.SubprocessError):
            return False
        finally:
            os.unlink(name)
        display = Gdk.Display.get_default()
        monitors = [display.get_monitor(n) for n in range(display.get_n_monitors())]
        rooms = [m.get_geometry() for m in monitors]
        left, top = min(r.x for r in rooms), min(r.y for r in rooms)
        k = image.get_width() / (max(r.x + r.width for r in rooms) - left)
        main = Lienzo.monitor_here().get_geometry()
        for m, r in zip(monitors, rooms):
            self.sheets.append(Hoja(self, m, image, (left, top), k, (r.x, r.y) == (main.x, main.y)))
        threading.Thread(target=self.look, daemon=True).start()
        return True

    def look(self):
        try:
            rows = windows() or []
        except Exception as error:                       # sin la lista, un toque da la pantalla entera
            print('recorte:', str(error)[:160], file=sys.stderr)
            return
        GLib.idle_add(self.know, rows)

    def know(self, rows):
        self.rows = rows
        for s in self.sheets:
            s.w.queue_draw()
        return False

    def here(self, sheet):
        if self.last is not sheet:
            old, self.last = self.last, sheet
            if old:
                old.w.queue_draw()

    def end(self, sheet, box=None):
        if sheet and box and self.out is None:
            print(*(round(v) for v in (box[0] + sheet.g.x, box[1] + sheet.g.y, *box[2:])), flush=True)
            self.code = 0
        elif sheet and box:
            sheet.crop(box).savev(str(self.out), 'png', [], [])
            self.code = 0
        for s in self.sheets:
            s.close()
        Gtk.main_quit()
        return True


if __name__ == '__main__':
    one = Recorte('' if sys.argv[1] == '--sitio' else sys.argv[1])
    if not one.start():
        sys.exit(2)
    Gtk.main()
    sys.exit(one.code)
