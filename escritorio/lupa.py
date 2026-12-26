"""La lupa viva: rodeas algo con el ratón y Ágora te dice qué es y qué puede hacer con ello. No sale nada de este PC sin tu clic."""
import math
import statistics
import subprocess
import tempfile
import threading
from pathlib import Path

import cairo
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, GtkLayerShell, Pango, PangoCairo

import lupa_motor as motor
from lienzo import GLASS, INK, LEAD, NIGHT, R, Sheet, rounded, words

NAMES = {'tabla': 'Es una tabla', 'cita': 'Es una cita', 'error': 'Es un error', 'ticket': 'Es un ticket', 'codigo': 'Es un código', 'web': 'Hay un enlace', 'texto': 'Es texto'}


def open_on(app):
    """Hace la foto y abre la lupa donde estés trabajando."""
    import nimbo_permisos
    if getattr(app, 'lupa', None) or app.choosing:
        return
    try:
        nimbo_permisos.require('pantalla', 'Mirar lo que rodees con la lupa')
    except (nimbo_permisos.Denied, OSError) as error:
        app.tell('No puedo mirar la pantalla', str(error))
        return
    app.choosing = True
    app.hold()
    monitor, folder = app.monitor_here(), tempfile.TemporaryDirectory(prefix='nimbo-lupa-', dir=R)
    shot = Path(folder.name) / 'todo.png'

    def done(child, result):
        app.choosing = False
        try:
            child.wait_check_finish(result)
            image = GdkPixbuf.Pixbuf.new_from_file(str(shot))
        except GLib.Error:
            folder.cleanup()
            app.tell('La lupa', 'No he podido mirar la pantalla.')
            app.release()
            return
        shot.unlink(missing_ok=True)
        app.lupa = Lupa(app, monitor, image, folder)
    child = Gio.Subprocess.new(['spectacle', '--new-instance', '-f', '-b', '-n', '-o', str(shot)], Gio.SubprocessFlags.STDOUT_SILENCE | Gio.SubprocessFlags.STDERR_SILENCE)
    child.wait_check_async(None, done)


class Lupa(Sheet):
    LAYER = GtkLayerShell.Layer.OVERLAY

    def __init__(self, app, monitor, image, folder):
        super().__init__(app, monitor, True)
        g, display = monitor.get_geometry(), Gdk.Display.get_default()
        rooms = [display.get_monitor(k).get_geometry() for k in range(display.get_n_monitors())]
        left, top = min(r.x for r in rooms), min(r.y for r in rooms)
        self.k = image.get_width() / (max(r.x + r.width for r in rooms) - left)
        x, y, w, h = (int(v * self.k) for v in (g.x - left, g.y - top, g.width, g.height))
        self.shot = image.new_subpixbuf(x, y, min(w, image.get_width() - x), min(h, image.get_height() - y))
        self.folder, self.path, self.box, self.found, self.busy, self.over, self.buttons, self.said, self.turn = folder, [], None, None, False, '', [], '', 0
        self.rows, self.over_it, self.worker = [], None, None
        self.w.connect('realize', lambda w: w.get_window().set_cursor(Gdk.Cursor.new_from_name(display, 'crosshair')))
        self.w.show_all()

    # ----- rodear -----
    def press(self, _w, event):
        if event.button != 1:
            self.away()
            return True
        hit = next((b for b in self.buttons if b[1] <= event.x <= b[1] + b[3] and b[2] <= event.y <= b[2] + b[4]), None)
        if hit:
            self.do(hit[0])
        elif not self.inside(event.x, event.y):
            self.path, self.box, self.found, self.said, self.busy, self.turn = [(event.x, event.y)], None, None, '', False, self.turn + 1
            self.hush()
            self.w.queue_draw()
        return True

    def inside(self, x, y):
        c = getattr(self, 'card', None)
        return bool(self.box and c and c[0] <= x <= c[0] + c[2] and c[1] <= y <= c[1] + c[3])

    def motion(self, _w, event):
        if self.path and not self.box:
            if math.dist(self.path[-1], (event.x, event.y)) > 2:
                self.path.append((event.x, event.y))
                self.w.queue_draw()
        else:
            over = next((b[0] for b in self.buttons if b[1] <= event.x <= b[1] + b[3] and b[2] <= event.y <= b[2] + b[4]), '')
            if over != self.over:
                self.over = over
                self.w.queue_draw()
        return True

    def release(self, *_):
        if not self.path or self.box:
            return True
        xs, ys = [p[0] for p in self.path], [p[1] for p in self.path]
        x, y, w, h = min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)
        if w < 16 or h < 10:
            self.path = []
        else:
            self.box, self.busy = (x, y, w, h), True
            self.read()
        self.w.queue_draw()
        return True

    def key(self, _w, event):
        if event.keyval == Gdk.KEY_Escape:
            self.away()
        return True

    def away(self):
        self.turn += 1
        self.hush()
        self.app.lupa = None
        self.close()
        self.folder.cleanup()
        self.app.release()

    # ----- leer -----
    def crop(self):
        x, y, w, h = (int(v * self.k) for v in self.box)
        x, y = max(0, x), max(0, y)
        return self.shot.new_subpixbuf(x, y, max(1, min(w, self.shot.get_width() - x)), max(1, min(h, self.shot.get_height() - y)))

    def read(self):
        turn, piece = self.turn, self.crop()
        big = max(1, min(3, 2600 / piece.get_width()))      # las letras de pantalla son pequeñas para el lector
        path = Path(self.folder.name) / f'{turn}.png'
        piece.scale_simple(int(piece.get_width() * big), int(piece.get_height() * big), GdkPixbuf.InterpType.BILINEAR).savev(str(path), 'png', [], [])

        def work():
            rows = []
            try:
                rows = motor.words(path)
                found = motor.kinds(rows, motor.codes(path))
            except (OSError, RuntimeError, subprocess.SubprocessError, ValueError) as error:
                found = [('nada', str(error))]
            path.unlink(missing_ok=True)
            GLib.idle_add(got, found, rows)

        def got(found, rows):
            if turn == self.turn:
                self.rows, self.big = rows, big * self.k
                self.found, self.busy = found or [('nada', 'Ahí no encuentro texto ni códigos.')], False
                self.w.queue_draw()
            return False
        threading.Thread(target=work, daemon=True).start()

    # ----- traducir encima -----
    def hush(self):
        """Deja de traducir y quita lo puesto."""
        if self.worker and self.worker.poll() is None:
            self.worker.terminate()
        self.worker = self.over_it = None

    def tint(self, x, y, w, h):
        """(fondo, tinta) de ese trozo, mirando el borde: ahí casi nunca hay letra."""
        bits, step, many = self.shot.get_pixels(), self.shot.get_rowstride(), self.shot.get_n_channels()
        W, H = self.shot.get_width(), self.shot.get_height()
        x, y, w, h = (int(v * self.k) for v in (x, y, w, h))
        spots = [(x + w * k // 12, j) for k in range(13) for j in (y, y + h)] + [(i, y + h * k // 6) for k in range(7) for i in (x, x + w)]
        found = [bits[j * step + i * many:j * step + i * many + 3] for i, j in spots if 0 <= i < W and 0 <= j < H and j * step + i * many + 3 <= len(bits)]
        back = tuple(statistics.median(c[n] for c in found) / 255 for n in range(3)) if found else (1, 1, 1)
        return back, (.06, .1, .13) if back[0] * .3 + back[1] * .59 + back[2] * .11 > .5 else (.96, .97, .97)

    def translate(self, who):
        bx, by = max(0, self.box[0]), max(0, self.box[1])
        rows = []
        for t, x, y, w, h, high, lines in motor.blocks(self.rows):
            r = (bx + x / self.big - 4, by + y / self.big - 3, w / self.big + 8, h / self.big + 6)
            rows.append({'text': t, 'box': r, 'high': high / self.big, 'lines': lines, 'ink': self.tint(*r), 'new': ''})
        if not rows:
            self.said = 'No veo frases que traducir.'
            return self.w.queue_draw()
        self.hush()
        lang, turn = 'en' if motor.spanish(' '.join(r['text'] for r in rows)) else 'es', self.turn
        layer = self.over_it = {'rows': rows, 'show': True, 'done': False, 'lang': lang}
        self.said = ''
        said = '\n'.join(f"{k + 1}| {r['text']}" for k, r in enumerate(rows))
        try:
            job = self.worker = subprocess.Popen(['/usr/bin/python', str(Path(__file__).with_name('gota_motor.py')), 'encima-' + lang, who], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        except OSError:
            self.over_it, self.said = None, 'No he podido empezar a traducir.'
            return self.w.queue_draw()

        def put(got, end=False, fail=''):
            if self.over_it is layer and turn == self.turn:
                for n, t in motor.numbered(got).items():
                    if 0 < n <= len(rows):
                        rows[n - 1]['new'] = t
                layer['done'] = layer['done'] or end
                if end and not any(r['new'] for r in rows):
                    self.over_it, self.said = None, (fail or 'No ha salido la traducción.')[:110]
                self.w.queue_draw()
            return False

        def work():
            got = ''
            try:
                job.stdin.write(said)
                job.stdin.close()
                for line in job.stdout:
                    got += line
                    GLib.idle_add(put, got)
                fail = job.stderr.read()[:200] if job.wait(20) else ''
            except (OSError, ValueError, subprocess.SubprocessError):
                job.kill()
                fail = 'Se ha cortado.'
            GLib.idle_add(put, got, True, fail)
        threading.Thread(target=work, daemon=True).start()
        return self.w.queue_draw()

    def cover(self, c):
        """La traducción, cada trozo en su sitio y con el color de su fondo."""
        for k, r in enumerate(self.over_it['rows']):
            x, y, w, h = r['box']
            if not r['new']:                             # todavía por traducir: solo su contorno
                rounded(c, x, y, w, h, 5)
                c.set_source_rgba(*GLASS[k % len(GLASS)], .8)
                c.set_line_width(1.5)
                c.stroke()
                continue
            layout, size = PangoCairo.create_layout(c), max(9.0, r['high'] * (.80 if r['lines'] > 1 else .86))
            layout.set_text(r['new'], -1)
            layout.set_wrap(Pango.WrapMode.WORD_CHAR)
            while True:                                  # se encoge hasta caber; un renglón suelto puede alargarse un poco
                font = Pango.FontDescription('Inter, Noto Sans')
                font.set_absolute_size(size * Pango.SCALE)
                layout.set_font_description(font)
                layout.set_width(int((w * (1.25 if r['lines'] == 1 else 1) - 6) * Pango.SCALE))
                tw, th = layout.get_pixel_size()
                if th <= h + 3 or size <= 9:
                    break
                size -= .5
            back, ink = r['ink']
            rounded(c, x, y, max(w, tw + 8), max(h, th + 2), 5)
            c.set_source_rgb(*back)
            c.fill_preserve()
            c.set_source_rgba(*GLASS[k % len(GLASS)], .55)
            c.set_line_width(1)
            c.stroke()
            c.set_source_rgb(*ink)
            c.move_to(x + 4, y + (max(h, th) - th) / 2)
            PangoCairo.show_layout(c, layout)

    # ----- hacer -----
    def offers(self):
        """[(clave, letrero)] según lo que sea."""
        if self.over_it:
            if not any(r['new'] for r in self.over_it['rows']):
                return [('dejar', 'Dejarlo')]
            return [('trcopia', 'Copiar la traducción'), ('trver', 'Ver el original' if self.over_it['show'] else 'Ver la traducción')]
        kind, data = self.found[0]
        out = [('sobre', 'Traducir aquí encima'), ('nube', 'Traducir encima con Claude')] if kind in ('texto', 'error', 'web') and motor.blocks(self.rows) else []
        for k, (what, d) in enumerate(self.found):
            out += {'tabla': [(f'tabla{k}', 'Abrir como hoja de cálculo')], 'cita': [(f'google{k}', 'Ponerla en Google Calendar'), (f'cita{k}', 'Guardarla como archivo de cita')], 'error': [(f'error{k}', 'Que me lo expliquen')],
                    'ticket': [(f'ticket{k}', f"Apuntar {d['importe']:.2f} € en Gastos".replace('.', ',')) if what == 'ticket' else None], 'codigo': [(f'web{k}', 'Abrir el enlace del código') if str(d).startswith(('http://', 'https://')) else (f'copia{k}', 'Copiar el código')],
                    'web': [(f'web{k}', 'Abrir el enlace')], 'texto': [(f'copia{k}', 'Copiar el texto')] + ([(f'error{k}', 'Preguntar por ello')] if kind != 'error' else [])}.get(what, [])
        return out[:6] + [('clavar', 'Clavarlo encima de todo')]

    def about(self):
        if self.over_it:
            return ['Al español' if self.over_it['lang'] == 'es' else 'Al inglés', *([] if self.over_it['done'] else ['Sigue saliendo…'])]
        kind, d = self.found[0]
        if kind == 'tabla':
            return [f'{len(d)} filas y {len(d[0])} columnas', *(', '.join(c for c in row if c) for row in d[:3])]
        if kind == 'cita':
            return [d['titulo'], motor.said_day(d), *([d['sitio']] if d['sitio'] else [])]
        if kind == 'ticket':
            return [d['sitio'] or 'Sin nombre de tienda', d['fecha'] or 'Sin fecha: pondré la de hoy', d['categoria']]
        return [x for x in str(d).splitlines() if x.strip()][:4]

    def do(self, key):
        kind = key.rstrip('0123456789')
        data = self.found[int(key[len(kind):])][1] if key != kind else None
        if kind in ('sobre', 'nube'):
            return self.translate('local' if kind == 'sobre' else 'claude')
        if kind in ('dejar', 'trver'):
            if kind == 'dejar':
                self.hush()
            else:
                self.over_it['show'] = not self.over_it['show']
            return self.w.queue_draw()
        try:
            if kind == 'cerrar':
                return self.away()
            if kind == 'trcopia':
                import nimbo_texto
                nimbo_texto.clip('\n\n'.join(r['new'] or r['text'] for r in self.over_it['rows']))
                self.app.tell('Copiado', 'La traducción, en el portapapeles.')
            elif kind == 'tabla':
                subprocess.Popen(['xdg-open', str(motor.save_table(data))], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            elif kind == 'cita':
                self.app.tell('Cita guardada', str(motor.save_event(data)).replace(str(Path.home()), 'Carpeta personal'))
            elif kind in ('google', 'web'):
                subprocess.Popen(['xdg-open', motor.google(data) if kind == 'google' else data], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            elif kind == 'ticket':
                import time
                import nimbo_tickets
                row = nimbo_tickets.add(data['fecha'] or time.strftime('%Y-%m-%d'), data['sitio'] or 'Sin nombre', data['importe'], data['categoria'], 'Con la lupa')
                self.app.tell('Apuntado en Gastos', f"{row['sitio']}: {row['importe']:.2f} €".replace('.', ','))
            elif kind == 'error':
                Gio.bus_get_sync(Gio.BusType.SESSION).call('org.nimbo.Centro', '/Centro', 'org.nimbo.Centro', 'Contar', GLib.Variant('(ss)', (data, '')), None, 0, 5000, None, None)
            elif kind == 'copia':
                import nimbo_texto
                nimbo_texto.clip(nimbo_texto.tidy(data))
                self.app.tell('Copiado', data[:80])
            elif kind == 'clavar':
                path = Path(self.folder.name) / 'clavar.png'
                self.crop().savev(str(path), 'png', [], [])
                self.app.pin(str(path))
        except (OSError, ValueError, subprocess.SubprocessError, GLib.Error) as error:
            self.said = str(error)[:120] or 'No ha salido.'
            self.w.queue_draw()
            return None
        return self.away()

    # ----- pintar -----
    def paint(self, c):
        W, H = self.size()
        c.save()
        c.scale(1 / self.k, 1 / self.k)
        Gdk.cairo_set_source_pixbuf(c, self.shot, 0, 0)
        c.paint()
        c.restore()
        c.set_source_rgba(*LEAD, .34 if self.box else .2)
        if self.box:                                     # lo rodeado queda iluminado
            c.rectangle(0, 0, W, H)
            self.trace(c, True)
            c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
            c.fill()
            c.set_fill_rule(cairo.FILL_RULE_WINDING)
        else:
            c.paint()
        if len(self.path) > 1:
            xs = [p[0] for p in self.path]
            ink = cairo.LinearGradient(min(xs), 0, max(xs) + 1, 0)
            for k, col in enumerate(GLASS):
                ink.add_color_stop_rgb(k / 5, *col)
            c.set_line_join(cairo.LINE_JOIN_ROUND)
            c.set_line_cap(cairo.LINE_CAP_ROUND)
            for wide, paint in ((9, None), (4.5, ink)):
                self.trace(c, bool(self.box))
                c.set_line_width(wide)
                c.set_source(paint) if paint else c.set_source_rgba(*LEAD, .75)
                c.stroke()
        self.buttons = []
        if self.over_it and self.over_it['show']:
            self.cover(c)
        if not self.box:
            text = 'Rodea lo que quieras: una tabla, un cartel, un error, un ticket. Esc para salir.'
            wide = min(W - 40, 640)
            rounded(c, (W - wide) / 2, 26, wide, 42, 21)
            c.set_source_rgba(*NIGHT)
            c.fill()
            words(c, text, W / 2, 47, 11)
        else:
            self.panel(c, W, H)

    def trace(self, c, close):
        c.move_to(*self.path[0])
        for p in self.path[1:]:
            c.line_to(*p)
        if close:
            c.close_path()

    def panel(self, c, W, H):
        x, y, w, _h = self.box
        lines = [] if self.busy else self.about()
        offers = [] if self.busy else self.offers()
        wide, high = 320, 62 + 21 * len(lines) + 40 * len(offers) + (22 if self.said else 0) + (0 if self.busy else 14)
        px = x + w + 18 if x + w + 18 + wide < W - 12 else x - wide - 18 if x - wide - 18 > 12 else W - wide - 16
        py = max(14, min(H - high - 14, y))
        self.card = (px, py, wide, high)
        rounded(c, px, py, wide, high, 20)
        c.set_source_rgba(*NIGHT)
        c.fill_preserve()
        edge = cairo.LinearGradient(px, py, px + wide, py + high)
        for k, col in enumerate(GLASS):
            edge.add_color_stop_rgba(k / 5, *col, .9)
        c.set_source(edge)
        c.set_line_width(2)
        c.stroke()
        c.save()
        c.rectangle(px + 12, py, wide - 24, high)
        c.clip()
        words(c, 'Leyendo' if self.busy else ('Traducido' if self.over_it['done'] else 'Traduciendo') if self.over_it else NAMES.get(self.found[0][0], 'No veo nada claro'), px + 20, py + 30, 14, middle=False)
        at = py + 58
        for line in lines:
            words(c, line if len(line) < 44 else line[:42] + '…', px + 20, at, 10.5, (.86, .9, .9), False, False)
            at += 21
        c.restore()
        at += 2
        for k, (key, text) in enumerate(offers):
            b = (key, px + 14, at, wide - 28, 33)
            self.buttons.append(b)
            rounded(c, *b[1:], 12)
            strong = k == 0 and self.found[0][0] not in ('texto', 'nada')
            c.set_source_rgba(*((1, .56, .42, 1) if strong else (1, 1, 1, .2 if self.over == key else .1)))
            c.fill()
            words(c, text, px + wide / 2, at + 16.5, 11, (.1, .15, .18) if strong else INK)
            at += 40
        if self.said:
            words(c, self.said, px + 20, at + 8, 10, (1, .7, .6), False, False)
        if not self.busy:
            self.buttons.append(('cerrar', px + wide - 40, py + 12, 28, 28))
            words(c, '✕', px + wide - 26, py + 26, 11)
