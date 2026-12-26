"""La isla desplegada: lo que tiene que contarte y, siempre, la lupa. Escribes y te lleva, o te propone.

Lo que se busca lo piensa isla_lupa.py en otro proceso: si algo tarda o se rompe, los avisos siguen llegando.
"""
import json
import math
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.parse import unquote, urlsplit

import cairo
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, GtkLayerShell, PangoCairo

import isla_formas as forms
import isla_lupa
from avisos import hour

HERE = Path(__file__).resolve().parent
WIDE, TALL, HEAD, PAD, LIST = 600, 640, 60, 10, 470
CORAL = '#ff8f6b'


def lens(c, x, y, s, alpha=1.0, turn=0.0):
    """La lupa de vidriera: cinco vidrios emplomados y su mango."""
    r = s * .36
    c.save()
    c.translate(x + s * .42, y + s * .42)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.move_to(r * .78, r * .78)
    c.line_to(s * .5, s * .5)
    c.set_source_rgba(1, 1, 1, .95 * alpha)
    c.set_line_width(s * .17)
    c.stroke_preserve()
    c.set_source_rgba(.42, .27, .72, alpha)
    c.set_line_width(s * .115)
    c.stroke()
    c.arc(0, 0, r, 0, 6.2832)
    c.clip()
    c.rotate(turn)
    for k, color in enumerate(('#ff8f6b', '#f5b21d', '#25c0c8', '#4f7fd6', '#ee4f9b')):
        a = -1.9 + k * 1.2566
        c.move_to(-r * .12, r * .1)
        c.line_to(1.6 * r * math.cos(a), 1.6 * r * math.sin(a))
        c.line_to(1.6 * r * math.cos(a + 1.2566), 1.6 * r * math.sin(a + 1.2566))
        c.close_path()
        c.set_source_rgba(*(int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)), .92 * alpha)
        c.fill_preserve()
        c.set_source_rgba(1, 1, 1, .9 * alpha)
        c.set_line_width(max(.6, s * .035))
        c.stroke()
    c.restore()
    c.arc(x + s * .42, y + s * .42, r, 0, 6.2832)
    c.set_source_rgba(1, 1, 1, .97 * alpha)
    c.set_line_width(max(1, s * .075))
    c.stroke()


class Panel:
    def __init__(self, isla):
        self.isla, self.motor, self.n, self.rows, self.at, self.over, self.scroll, self.high = isla, None, 0, [], -1, None, 0.0, 0
        self.hits, self.wide_open, self.pix, self.since, self.closing, self.busy, self.bye, self.focused, self.shown_h, self.reached = [], set(), {}, 0, 0, False, 0, False, 0.0, -1
        self.moved, self.fresh = False, []
        self.w = Gtk.Window()
        self.w.set_app_paintable(True)
        self.w.set_title('Lupa de Ágora')
        self.w.set_visual(self.w.get_screen().get_rgba_visual() or self.w.get_visual())
        self.w.set_size_request(WIDE + 24, TALL)
        GtkLayerShell.init_for_window(self.w)
        GtkLayerShell.set_namespace(self.w, 'nimbo-isla')
        GtkLayerShell.set_layer(self.w, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_anchor(self.w, GtkLayerShell.Edge.TOP, True)
        GtkLayerShell.set_exclusive_zone(self.w, -1)
        fixed = Gtk.Fixed()
        self.entry = Gtk.Entry()
        self.entry.set_has_frame(False)
        self.entry.set_max_length(300)
        self.entry.get_accessible().set_name('Buscar en todo Ágora')
        self.entry.set_size_request(WIDE - 122, 40)
        self.css = Gtk.CssProvider()
        self.entry.get_style_context().add_provider(self.css, Gtk.STYLE_PROVIDER_PRIORITY_USER)
        fixed.put(self.entry, 12 + 58, 6 + 10)
        self.w.add(fixed)
        self.w.add_events(Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK | Gdk.EventMask.SCROLL_MASK | Gdk.EventMask.SMOOTH_SCROLL_MASK)
        self.w.connect('draw', self.paint)
        self.w.connect('button-release-event', self.click)
        self.w.connect('motion-notify-event', lambda _w, e: self.hover(e.x, e.y))
        self.w.connect('leave-notify-event', lambda _w, e: self.hover(None, None) if e.detail != Gdk.NotifyType.INFERIOR else None)
        self.w.connect('scroll-event', self.wheel)
        self.w.connect('key-press-event', self.key)
        self.w.connect('focus-in-event', self.got_focus)
        self.w.connect('focus-out-event', self.lost_focus)
        self.w.connect('delete-event', lambda *_: self.close() or True)
        self.entry.connect('changed', lambda *_: self.ask())

    # ----- abrir y cerrar -----
    def is_open(self):
        return self.w.get_visible() and not self.closing

    def open(self, text=''):
        if self.isla.book.locked:
            return
        if self.is_open():
            if text:
                self.entry.set_text(text)
            return
        self.bye = 0
        self.closing, self.since, self.scroll, self.at, self.over, self.wide_open, self.focused = 0, time.monotonic(), 0.0, -1, None, set(), False
        self.isla.dark = hour() != 'dia'
        color = '#f2fbff' if self.isla.dark else '#0c2d37'
        self.css.load_from_data(f'entry{{background:none;border:none;box-shadow:none;outline:none;color:{color};caret-color:{CORAL};font:600 17px "Adwaita Sans";padding:0;min-height:40px}}entry selection{{background:{CORAL};color:#fff}}'.encode())
        self.start_motor()
        self.fresh = [r['id'] for r in self.isla.book.history if r['last'] > self.isla.read_at]
        self.isla.read_at = time.monotonic()
        for r in list(self.isla.book.live):                      # ya están dentro del panel
            if r['urgency'] != 2 and not r['actions']:
                r['until'] = time.monotonic()
        GtkLayerShell.set_monitor(self.w, self.isla.monitor)
        GtkLayerShell.set_keyboard_mode(self.w, GtkLayerShell.KeyboardMode.EXCLUSIVE)
        self.rows, self.shown_h, self.reached = [], 0.0, -1
        self.entry.set_text(text)
        self.w.show_all()
        self.ask()
        self.entry.grab_focus()
        self.entry.set_position(-1)
        self.isla.w.queue_draw()
        GLib.timeout_add(16, self.move)

    def got_focus(self, *_):
        if not self.focused and self.is_open():                  # ya se puede escribir: a partir de aquí, un clic fuera lo cierra
            self.focused = True
            GLib.timeout_add(250, lambda: GtkLayerShell.set_keyboard_mode(self.w, GtkLayerShell.KeyboardMode.ON_DEMAND) if self.is_open() else None)
        return False

    def lost_focus(self, *_):
        GLib.timeout_add(120, lambda: self.close() if self.is_open() and self.focused and time.monotonic() - self.since > .6 and not self.w.is_active() else None)
        return False

    def close(self):
        if not self.is_open():
            return
        self.closing = time.monotonic()
        self.n += 1
        GtkLayerShell.set_keyboard_mode(self.w, GtkLayerShell.KeyboardMode.NONE)
        GLib.timeout_add(16, self.move)
        self.bye += 1
        GLib.timeout_add_seconds(90, self.rest, self.bye)

    def rest(self, turn):
        """Si no se vuelve a usar, el que busca se va y devuelve su memoria."""
        if turn == self.bye and not self.is_open():
            self.stop_motor()
        return False

    def grown(self):
        now = time.monotonic()
        if self.isla.still:
            return 0 if self.closing else 1
        if self.closing:
            return max(0, 1 - (now - self.closing) / .16)
        k = min(1, (now - self.since) / .26)
        return 1 - (1 - k) ** 3

    def move(self):
        """Solo corre mientras se abre, se cierra o cambia de alto."""
        if self.closing and self.grown() <= 0:
            self.w.hide()
            self.closing = 0
            self.isla.w.queue_draw()
            return False
        want = self.height()
        self.reach(want)
        self.shown_h = want if self.isla.still or abs(want - self.shown_h) < 1 else self.shown_h + (want - self.shown_h) * .3
        self.w.queue_draw()
        moving = self.closing or self.grown() < 1 or self.shown_h != want
        self.busy = bool(moving)
        return bool(moving)

    def reach(self, high):
        """Dónde recibe el ratón: el panel ya abierto. Se pone antes de pintar, que es cuando el escritorio se entera."""
        if high != self.reached and self.w.get_window():
            self.reached = high
            self.w.input_shape_combine_region(cairo.Region(cairo.RectangleInt(12, 6, WIDE, math.ceil(high))))

    def shake(self):
        if self.w.get_visible() and not self.busy:
            self.busy = True
            GLib.timeout_add(16, self.move)
        self.w.queue_draw()

    # ----- quien busca -----
    def start_motor(self):
        if self.motor and self.motor.poll() is None:
            return
        self.motor = subprocess.Popen([sys.executable, str(HERE / 'isla_lupa.py')], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        threading.Thread(target=self.listen, args=(self.motor,), daemon=True).start()

    def stop_motor(self):
        if self.motor:
            self.motor.stdin.close()
            self.motor.terminate()
            self.motor.wait(3)
            self.motor = None

    def listen(self, motor):
        for line in motor.stdout:
            try:
                GLib.idle_add(self.heard, json.loads(line))
            except ValueError:
                pass

    def send(self, **what):
        for _ in range(2):
            try:
                self.motor.stdin.write(json.dumps(what, ensure_ascii=False) + '\n')
                self.motor.stdin.flush()
                return
            except (OSError, AttributeError, ValueError):       # se ha caído: otro, y se repite
                self.motor = None
                self.start_motor()

    def ask(self):
        if not self.is_open():
            return
        self.n += 1
        self.at, self.scroll, self.moved = -1, 0.0, False
        self.send(n=self.n, texto=self.entry.get_text())
        self.shake()

    def heard(self, what):
        if 'filas' in what:
            if what['n'] == self.n:
                had = self.chosen() if self.moved else None       # lo que hayas elegido tú no se mueve
                self.rows = what['filas']
                items = self.items()
                same = next((k for k, i in enumerate(items) if had and i.get('fila') == had), -1)
                self.at = same if same >= 0 else next((k for k, i in enumerate(items) if i['t'] == 'fila'), -1) if self.entry.get_text().strip() else -1
                self.shake()
        elif what.get('hecho') or what.get('fallo'):
            row, show = self.isla.book.say('Ágora', what.get('hecho') or what['fallo'])
            if show:
                row['color'], row['image'] = CORAL, None
                self.isla.wake()
        return False

    # ----- lo que hay -----
    def items(self):
        out = []
        if not self.entry.get_text().strip():
            said, colors = self.isla.telltale()
            if colors:
                out.append({'t': 'luz', 'texto': said, 'color': colors[0]})
            rows = list(self.isla.book.history)[:30]
            out.append({'t': 'grupo', 'texto': 'Avisos' if rows else 'Sin avisos. Lo que llegue se queda aquí.', 'mandos': bool(rows)})
            out += [{'t': 'aviso', 'aviso': r} for r in (rows if 'todos' in self.wide_open else rows[:4])]
            if len(rows) > 4 and 'todos' not in self.wide_open:
                out.append({'t': 'mas', 'texto': f'Ver {len(rows) - 4} más'})
        last = None
        for r in self.rows:
            if r.get('grupo') != last:
                last = r.get('grupo')
                out.append({'t': 'grupo', 'texto': last or ''})
            out.append({'t': 'fila', 'fila': r})
        return out

    def chosen(self):
        items = self.items()
        return items[self.at].get('fila') if 0 <= self.at < len(items) else None

    def tall(self, item):
        if item['t'] == 'grupo':
            return 30
        if item['t'] in ('luz', 'mas'):
            return 34
        if item['t'] == 'aviso' and item['aviso']['id'] in self.wide_open:
            r = item['aviso']
            c = cairo.Context(cairo.ImageSurface(cairo.FORMAT_A8, 4, 4))
            return 40 + self.isla.text(c, r['body'], 13, False, WIDE - 104, 12).get_pixel_size()[1] * bool(r['body']) + (40 if self.buttons(r) else 8)
        return 50

    def buttons(self, r):
        live = any(x['id'] == r['id'] and not x['leaving'] for x in self.isla.book.live)
        out = [('a' + k, w) for k, w in r['actions'] if k != 'default' and w][:2] if live else []
        return out + ([('abre', 'Abrir ' + r['app'])] if r.get('entry') else [])

    def content(self):
        return sum(self.tall(i) for i in self.items())

    def height(self):
        return HEAD + min(LIST, self.content()) + PAD

    # ----- ratón y teclado -----
    def hover(self, x, y):
        found = next((h for h in self.hits if h[0] <= x <= h[0] + h[2] and h[1] <= y <= h[1] + h[3]), None) if x is not None else None
        spot = found[4] if found else None
        if spot != self.over:
            self.over = spot
            self.w.get_window().set_cursor(Gdk.Cursor.new_from_name(self.w.get_display(), 'pointer' if spot else 'default'))
            self.w.queue_draw()

    def wheel(self, _w, event):
        ok, _dx, dy = event.get_scroll_deltas()
        step = dy * 50 if ok else {Gdk.ScrollDirection.UP: -60, Gdk.ScrollDirection.DOWN: 60}.get(event.direction, 0)
        self.scroll = max(0.0, min(self.scroll + step, max(0, self.content() - LIST)))
        self.w.queue_draw()
        return True

    def key(self, _w, event):
        name = Gdk.keyval_name(event.keyval) or ''
        if name == 'Escape':
            self.entry.set_text('') if self.entry.get_text() else self.close()
        elif name in ('Down', 'Up', 'Tab', 'ISO_Left_Tab'):
            items, self.moved = self.items(), True
            spots = [k for k, i in enumerate(items) if i['t'] in ('fila', 'aviso', 'mas')]
            if spots:
                step = 1 if name in ('Down', 'Tab') else -1
                self.at = spots[(spots.index(self.at) + step) % len(spots)] if self.at in spots else spots[0 if step > 0 else -1]
                top = sum(self.tall(i) for i in items[:self.at])
                self.scroll = min(max(self.scroll, top + self.tall(items[self.at]) - LIST), top)
                self.w.queue_draw()
        elif name in ('Return', 'KP_Enter'):
            if self.at < 0 and self.entry.get_text().strip() and self.rows:
                self.run(self.rows[0])
            elif self.at >= 0:
                self.press(('i', self.at, ''))
        else:
            return False
        return True

    def click(self, _w, event):
        self.hover(event.x, event.y)
        if self.over:
            self.press(self.over)
        return True

    def press(self, spot):
        kind, k, what = spot
        book = self.isla.book
        if kind == 'fuera':
            self.close()
        elif kind == 'mando':
            if what == 'limpia':
                for r in list(book.live):
                    self.isla.leave(r['id'], 2)
                book.history.clear()
            else:
                book.quiet_until = 0 if time.monotonic() < book.quiet_until else time.monotonic() + 3600
            self.shake()
        else:
            items = self.items()
            if k >= len(items):
                return
            item = items[k]
            if item['t'] == 'mas':
                self.wide_open.add('todos')
                self.shake()
            elif item['t'] == 'fila':
                self.run(item['fila'])
            elif item['t'] == 'aviso':
                self.notice(item['aviso'], what)

    def notice(self, r, what):
        """Un aviso: se despliega, se quita, o se hace lo que ofrece."""
        live = next((x for x in self.isla.book.live if x['id'] == r['id']), None)
        if what == 'x':
            if live:
                self.isla.leave(r['id'], 2)
            self.isla.book.history = type(self.isla.book.history)((x for x in self.isla.book.history if x['id'] != r['id']), maxlen=self.isla.book.history.maxlen)
        elif what == 'abre':
            self.run({'haz': {'app': r['entry']}})
            return
        elif what[:1] == 'a' and live:
            self.isla.act(live, what[1:])
            self.close()
            return
        else:
            self.wide_open ^= {r['id']}
        self.shake()

    def run(self, row):
        self.send(haz=row['haz'])
        self.close()

    # ----- pintar -----
    def picture(self, row, size):
        key = row.get('imagen') or row.get('icono')
        if (key, size) not in self.pix:
            pix = None
            try:
                if row.get('imagen'):
                    path = unquote(urlsplit(key).path) if key.startswith('file://') else key
                    if path.startswith('/'):
                        pix = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, size, size, True)
                    else:
                        found = Gtk.IconTheme.get_default().lookup_icon(path, size, Gtk.IconLookupFlags.FORCE_SIZE)
                        pix = found.load_icon() if found else None
                else:
                    pix = GdkPixbuf.Pixbuf.new_from_file_at_size(str(isla_lupa.SVGS / (key + '.svg')), size, size)
            except GLib.Error:
                pass
            self.pix[key, size] = pix
        return self.pix[key, size]

    def words(self, c, text, x, y, px, bold, wide, alpha=1.0, lines=1):
        t = self.isla.text(c, text, px, bold, wide, lines)
        c.move_to(x, y)
        c.set_source_rgba(*self.isla.ink(), alpha)
        PangoCairo.show_layout(c, t)
        return t.get_pixel_size()

    def pill(self, c, text, x, y, spot, color, strong=False):
        """Un botón pequeño con el borde derecho en x si es negativo, o el izquierdo."""
        t = self.isla.text(c, text, 12, True, 220)
        w = t.get_pixel_size()[0] + 20
        x = -x - w if x < 0 else x
        forms.rounded(c, x, y, w, 24, 9)
        c.set_source_rgba(*forms.rgb(color), .6 if self.over == spot else .34 if strong else .18)
        c.fill()
        c.move_to(x + 10, y + 12 - t.get_pixel_size()[1] / 2)
        c.set_source_rgba(*self.isla.ink(), .95)
        PangoCairo.show_layout(c, t)
        self.hits.insert(0, (x, y, w, 24, spot))
        return w

    def paint(self, _w, c):
        c.set_operator(cairo.OPERATOR_SOURCE)
        c.set_source_rgba(0, 0, 0, 0)
        c.paint()
        c.set_operator(cairo.OPERATOR_OVER)
        grow, self.hits = self.grown(), []
        w, h = 40 + (WIDE - 40) * grow, 16 + (max(HEAD, self.shown_h) - 16) * grow
        x, y = 12 + (WIDE - w) / 2, 6
        show = max(0.0, min(1.0, (grow - .5) / .4))
        self.isla.glass(c, x, y, w, h, min(h / 2, 24), CORAL, min(1, grow * 4))
        self.entry.set_opacity(show)
        if show:
            c.save()
            forms.rounded(c, x, y, w, h, min(h / 2, 24))
            c.clip()
            c.push_group()
            lens(c, 12 + 17, y + 13, 34)
            self.hits.append((12 + WIDE - 46, y + 14, 32, 32, ('fuera', 0, '')))
            if not self.entry.get_text():
                self.words(c, 'Busca, pide o ve a cualquier sitio', 12 + 62, y + 20, 16, True, 400, .5)
            c.set_source_rgba(*self.isla.ink(), 1 if self.over == ('fuera', 0, '') else .6)
            c.set_line_width(2)
            for d in (1, -1):
                c.move_to(12 + WIDE - 35, y + 30 - 5 * d)
                c.line_to(12 + WIDE - 25, y + 30 + 5 * d)
                c.stroke()
            c.rectangle(24, y + HEAD - 1, WIDE - 24, 1)
            c.set_source_rgba(*self.isla.ink(), .13)
            c.fill()
            c.save()
            c.rectangle(12, y + HEAD, WIDE, h - HEAD - 4)
            c.clip()
            at, top, low = y + HEAD - self.scroll, y + HEAD, y + h
            for k, item in enumerate(self.items()):
                tall = self.tall(item)
                if at + tall > top and at < low:
                    first = len(self.hits)
                    self.item(c, k, item, at, tall)
                    self.hits = [(a, max(b, top), e, min(b + f, low) - max(b, top), s) for a, b, e, f, s in self.hits[:len(self.hits) - first]] + self.hits[len(self.hits) - first:]
                at += tall
            c.restore()
            total = self.content()
            if total > LIST:
                size = LIST * LIST / total
                forms.rounded(c, 12 + WIDE - 8, y + HEAD + (LIST - size) * self.scroll / (total - LIST), 4, size, 2)
                c.set_source_rgba(*self.isla.ink(), .28)
                c.fill()
            c.pop_group_to_source()
            c.paint_with_alpha(show)
            c.restore()
        return False                                             # y encima, la caja de escribir

    def item(self, c, k, item, y, tall):
        x, kind = 12, item['t']
        spot = 'i', k, ''
        if kind == 'grupo':
            self.words(c, item['texto'], x + 20, y + 9, 12, True, 360, .62)
            if item.get('mandos'):
                w = self.pill(c, 'Limpiar', -(x + WIDE - 18), y + 4, ('mando', 0, 'limpia'), CORAL)
                self.pill(c, 'Quitar el silencio' if self.isla.book.quiet() else 'Silencio una hora', -(x + WIDE - 24 - w), y + 4, ('mando', 0, 'calla'), CORAL)
            return
        on = self.over is not None and self.over[:2] == ('i', k) or self.at == k
        if kind == 'luz':
            c.arc(x + 32, y + 17, 5, 0, 6.2832)
            c.set_source_rgb(*forms.rgb(item['color']))
            c.fill()
            self.words(c, item['texto'], x + 50, y + 9, 13, True, WIDE - 80)
            return
        color = item['fila']['color'] if kind == 'fila' else item['aviso'].get('color') or CORAL if kind == 'aviso' else CORAL
        if on:
            forms.rounded(c, x + 8, y + 1, WIDE - 16, tall - 2, 13)
            c.set_source_rgba(*forms.rgb(color), .24)
            c.fill()
        self.hits.insert(0, (x + 8, y, WIDE - 16, tall, spot))
        if kind == 'mas':
            self.words(c, item['texto'], x + 62, y + 8, 13, True, 300, .8)
        elif kind == 'fila':
            r = item['fila']
            pix = self.picture(r, 30)
            if pix:
                Gdk.cairo_set_source_pixbuf(c, pix, x + 20 + (30 - pix.get_width()) / 2, y + 10 + (30 - pix.get_height()) / 2)
                c.paint()
            else:
                forms.leaded(c, x + 20, y + 10, 30, r['color'])
            self.words(c, r['titulo'], x + 62, y + (6 if r['detalle'] else 15), 14, True, WIDE - 140)
            if r['detalle']:
                self.words(c, r['detalle'], x + 62, y + 26, 12, False, WIDE - 140, .74)
            if self.at == k:
                self.words(c, 'Intro', x + WIDE - 60, y + 17, 11.5, True, 44, .6)
        else:
            r = item['aviso']
            wide = r['id'] in self.wide_open
            forms.leaded(c, x + 20, y + 10, 30, color)
            if r.get('image'):
                Gdk.cairo_set_source_pixbuf(c, r['image'], x + 35 - r['image'].get_width() / 2, y + 25 - r['image'].get_height() / 2)
                c.paint()
            if r['id'] in self.fresh:
                c.arc(x + 51, y + 11, 4, 0, 6.2832)
                c.set_source_rgb(*forms.rgb(CORAL))
                c.fill()
            self.words(c, r['title'] or r['app'], x + 62, y + 6, 14, True, WIDE - 190)
            self.words(c, f"{r['app']}  {r['at']}" if not on else '', x + WIDE - 118, y + 8, 11.5, False, 98, .62)
            if r['body']:
                high = self.words(c, r['body'] if wide else r['body'].replace('\n', ' '), x + 62, y + 26, 12.5 if not wide else 13, False, WIDE - 104, .84, 12 if wide else 1)[1]
            else:
                high = 0
            if wide:
                left = x + 62
                for key, words in self.buttons(r):
                    left += self.pill(c, words, left, y + 32 + high, ('i', k, key), color, True) + 7
            if on:
                self.pill(c, 'Quitar', -(x + WIDE - 18), y + 5, ('i', k, 'x'), color)

