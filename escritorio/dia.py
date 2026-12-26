#!/usr/bin/python
"""La ciudad como salvapantallas: pasea por los edificios que han trabajado hoy.

    dia.py vigila     espera a que no haya nadie (lo lleva nimbo-dia.service)
    dia.py ahora      lo enseña ya
Cualquier tecla o mover el ratón lo quita. El bloqueo de sesión sigue a su hora y va por encima. Con batería no sale.
"""
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

CONF = Path.home() / '.config/nimbo/dia.json'
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(Path.home() / '.local/share/taller')]
TONE = {'hecho': (.12, .75, .51), 'marcha': (.35, .72, .94), 'espera': (.96, .70, .11), 'falla': (1, .56, .42)}
SAYS = {'hecho': 'Hecho', 'marcha': 'En marcha', 'espera': 'Pendiente', 'falla': 'No salió'}


def settings(**changes):
    try:
        now = json.loads(CONF.read_text())
    except (OSError, ValueError):
        now = {}
    now = {'activo': now.get('activo') is not False, 'minutos': now.get('minutos') if now.get('minutos') in (2, 3, 4, 10) else 3} | changes
    if changes:
        from nimbo_permisos import _atomic
        CONF.parent.mkdir(parents=True, exist_ok=True)
        _atomic(CONF, now)
    return now


def on_battery(root=Path('/sys/class/power_supply')):
    rows = [(p / 'type', p) for p in root.glob('*')]
    kinds = {p: t.read_text().strip() for t, p in rows if t.is_file()}
    mains = [p for p, k in kinds.items() if k in ('Mains', 'USB') and (p / 'online').is_file()]
    return any(k == 'Battery' for k in kinds.values()) and bool(mains) and not any((p / 'online').read_text().strip() == '1' for p in mains)


def ease(t):
    t = max(0, min(1, t))
    return t * t * (3 - 2 * t)


def picture(hour, scene):
    """La ciudad ya dibujada. Si falta, la dibuja otro proceso y queda guardada."""
    import vitral_ciudad as c
    path = c.CACHE / f'{scene}-{hour}-{c.VERSION}.png'
    if not path.is_file():
        subprocess.run([sys.executable, '-c', f'import sys;sys.path.insert(0,{str(HERE)!r});from PyQt6.QtGui import QGuiApplication;a=QGuiApplication([]);import vitral_ciudad as c;c.city({hour!r},{scene!r})'], env={**os.environ, 'QT_QPA_PLATFORM': 'offscreen'}, timeout=60)
    return path


def show(rows=None):
    import cairo
    import lienzo
    from gi.repository import Gdk, GLib, Gtk, GtkLayerShell

    import dia_motor
    import vitral_ciudad as ciudad
    from avisos import hour
    now_hour, scene = hour(), 'ciudad'
    big = cairo.ImageSurface.create_from_png(str(picture(now_hour, scene)))
    places = {a['id']: (a['lugar'], a['n']) for a in ciudad.AG}
    if rows is None:
        import pedidos
        rows = pedidos.collect(200)
    stops = dia_motor.story(rows, places)
    if len(stops) == 1:                                  # un día en blanco también tiene paseo
        stops += [{'donde': a['id'], 'titulo': a['lugar'], 'lineas': [('', a['hace'])]} for a in ciudad.AG[:4]]
    W, H = big.get_width(), big.get_height()
    MOVE, HOLD = 3.6, 6.5

    class Cine(lienzo.Sheet):
        LAYER = GtkLayerShell.Layer.OVERLAY

        def __init__(self, monitor, main):
            super().__init__(None, monitor, main)
            self.main, self.born, self.first, self.at, self.last = main, time.monotonic(), None, 0, 0
            self.w.connect('realize', lambda w: w.get_window().set_cursor(Gdk.Cursor.new_for_display(w.get_display(), Gdk.CursorType.BLANK_CURSOR)))
            self.w.show_all()

        def view(self, stop):
            """(centro, ancho) de lo que se mira en cada parada."""
            if not stop['donde'] or stop['donde'] == 'pedidos':
                return (W / 2, H / 2, W * (.86 if not stop['donde'] else .36))
            s = ciudad.site(scene, stop['donde'])
            return (s['x'], s['y'] - s['h'] * .4, W * .3)

        def paint(self, c):
            w, h = self.size()
            t = time.monotonic() - self.born
            k = int(t // (MOVE + HOLD)) if self.main else 0
            inside = t - k * (MOVE + HOLD)
            stop, was = stops[k % len(stops)], stops[(k - 1) % len(stops)] if k else stops[0]
            a, b, e = self.view(was), self.view(stop), ease(inside / MOVE)
            x, y, wide = (p + (q - p) * e for p, q in zip(a, b))
            wide *= 1 + .22 * math.sin(math.pi * e) * (k > 0)      # se eleva un poco al ir de un sitio a otro
            wide = min(wide, W, H * w / h)
            z = w / wide
            left, top = min(max(0, x - wide * (.5 if not stop['donde'] else .42 if e > .5 else .5 - .08 * e * 2)), W - wide), min(max(0, y - h / z / 2), H - h / z)
            c.save()
            c.scale(z, z)
            c.translate(-left, -top)
            c.set_source_surface(big, 0, 0)
            c.get_source().set_filter(cairo.FILTER_BILINEAR if inside < MOVE else cairo.FILTER_GOOD)
            c.paint()
            if self.main and stop['donde'] and stop['donde'] != 'pedidos':
                s, col = ciudad.site(scene, stop['donde']), ciudad.rgb(ciudad.BY_ID[stop['donde']]['col'])
                glow = cairo.RadialGradient(s['x'], s['y'] - s['h'] * .5, 4, s['x'], s['y'] - s['h'] * .5, 170)
                glow.add_color_stop_rgba(0, *(min(1, v * 1.2 + .15) for v in col), .55 * e)
                glow.add_color_stop_rgba(1, *col, 0)
                c.set_operator(cairo.OPERATOR_SCREEN)
                c.set_source(glow)
                c.arc(s['x'], s['y'] - s['h'] * .5, 170, 0, math.tau)
                c.fill()
                c.set_operator(cairo.OPERATOR_OVER)
            c.restore()
            veil = cairo.LinearGradient(0, h * .45, 0, h)
            veil.add_color_stop_rgba(0, .02, .07, .11, 0)
            veil.add_color_stop_rgba(1, .02, .07, .11, .82)
            c.set_source(veil)
            c.paint()
            lienzo.words(c, time.strftime('%H:%M'), w - 110, 60, 30)
            if not self.main:
                return
            show = ease((inside - MOVE * .7) / 1.1) * (1 - ease((inside - MOVE - HOLD + .7) / .7))
            if show <= 0:
                return
            c.push_group()
            base = h - 70 - 38 * len(stop['lineas'])
            lienzo.words(c, stop['titulo'], 64, base - 30, 34, middle=False)
            for n, (how, text) in enumerate(stop['lineas']):
                at = base + 30 + 38 * n
                if how:
                    c.set_source_rgb(*TONE[how])
                    c.save()
                    c.translate(74, at)
                    c.rotate(math.pi / 4)
                    c.rectangle(-6, -6, 12, 12)
                    c.fill()
                    c.restore()
                    text = f'{SAYS[how]}: {text}'
                lienzo.words(c, text, 96 if how else 64, at, 16, (.9, .95, .95), False, False)
            c.pop_group_to_source()
            c.paint_with_alpha(show)

        def beat(self):
            t = time.monotonic() - self.born
            moving = self.main and (t % (MOVE + HOLD) < MOVE + 1.2 or t % (MOVE + HOLD) > MOVE + HOLD - .8)
            minute = int(time.time() // 60)
            if moving or minute != self.last:
                self.last = minute
                self.w.queue_draw()
            return True

        def end(self, *_):
            os._exit(0)                                  # no hay nada que guardar, y tapa toda la pantalla: fuera ya, sin despedidas
        press = key = wheel = release = end

        def motion(self, _w, event):
            if self.first is None or time.monotonic() - self.born < .8:
                self.first = (event.x, event.y)
            elif math.dist(self.first, (event.x, event.y)) > 8:
                self.end()
            return True

        def leave(self, *_):
            return True
    display = Gdk.Display.get_default()
    mine = lienzo.App.monitor_here()
    films = [Cine(m, m is mine) for m in (display.get_monitor(k) for k in range(display.get_n_monitors()))]
    if not any(f.main for f in films):
        films[0].main = True
    for f in films:
        GLib.timeout_add(42 if f.main else 5000, f.beat)
    GLib.timeout_add_seconds(1200, lambda: os._exit(0))        # si nadie apaga la pantalla, tampoco se queda toda la noche
    # SIGTERM no se atiende a propósito: así lo cierra el sistema, aunque el programa esté atascado.
    # Con unix_signal_add(PRIORITY_HIGH) y Gtk.main_quit() se quedaba bloqueado, tapando la pantalla, y había que apagar el PC.
    Gtk.main()


def watch():
    now = settings()
    if not now['activo']:
        return
    me = f'/usr/bin/python {HERE / "dia.py"}'
    # al volver: se le pide que se quite y, si en medio segundo sigue ahí, se le obliga
    back = 'p=$(cat "$XDG_RUNTIME_DIR/nimbo-dia.pid" 2>/dev/null) || exit 0; rm -f "$XDG_RUNTIME_DIR/nimbo-dia.pid"; grep -qa dia.py "/proc/$p/cmdline" 2>/dev/null || exit 0; kill "$p"; sleep .5; kill -9 "$p" 2>/dev/null; true'
    os.execvp('swayidle', ['swayidle', '-w', 'timeout', str(now['minutos'] * 60), f'{me} solo & echo $! > "$XDG_RUNTIME_DIR/nimbo-dia.pid"', 'resume', back])


def busy():
    """Con la sesión bloqueada, en el sofá o con batería no pinta nada."""
    done = subprocess.run(['qdbus6', 'org.freedesktop.ScreenSaver', '/ScreenSaver', 'org.freedesktop.ScreenSaver.GetActive'], capture_output=True, text=True, timeout=5)
    return done.stdout.strip() == 'true' or on_battery()


if __name__ == '__main__':
    os.environ['GDK_BACKEND'] = 'wayland'
    what = sys.argv[1] if len(sys.argv) > 1 else 'ahora'
    if what == 'vigila':
        watch()
    elif what == 'ahora' or not busy():
        show()
