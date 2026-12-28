#!/usr/bin/python
"""La gota: eliges un texto en cualquier programa y cae una gota de vidrio al lado. La tocas y te dice qué puede hacer con él.

El texto no sale de este PC hasta que pulsas una de las órdenes que piensan, y debajo pone quién lo va a leer.
No sale sola en terminales, gestores de claves ni a pantalla completa. Meta+Mayús+G la llama siempre.
"""
import base64
import json
import math
import os
import signal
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
from gi.repository import Gdk, Gio, GLib, Gtk, GtkLayerShell, Pango, PangoCairo  # noqa: E402

import gota_motor as motor  # noqa: E402
from avisos import hour  # noqa: E402
from isla import rgb, rounded, spring  # noqa: E402

HERE = Path(__file__).resolve().parent
WIDE, DROP, EDGE = 356, 40, 12
COLORS = {'traducir': '#2f7de0', 'resumir': '#1fbf83', 'corregir': '#f5b21d', 'explicar': '#8a6af0', 'mejorar': '#ee4f9b', 'ciudad': '#ff8f6b'}
SPEC = '''<node><interface name="org.nimbo.Gota"><method name="Mostrar"/><method name="Ajustes"><arg type="s" direction="in"/><arg type="s" direction="out"/></method><method name="Estado"><arg type="s" direction="out"/></method></interface></node>'''
LOOK = """const p=workspace.cursorPos,w=workspace.activeWindow;
return {x:Math.round(p.x),y:Math.round(p.y),key:w?String(w.internalId):'',app:w?String(w.desktopFileName):'',clase:w?String(w.resourceClass):'',title:w?String(w.caption):'',full:!!(w&&w.fullScreen)};"""


class Gota:
    def __init__(self):
        self.text, self.window, self.state, self.hits, self.over, self.hot = '', {}, '', [], None, False
        self.answer, self.what, self.error, self.proc, self.voice, self.scroll, self.deep = '', '', '', None, None, 0, 0
        self.born, self.until, self.beat, self.wait, self.locked, self.high, self.said = 0, 0, 0, 0, False, 0, ''
        self.w = Gtk.Window()
        self.w.set_app_paintable(True)
        self.w.set_title('La gota')
        self.w.set_visual(self.w.get_screen().get_rgba_visual() or self.w.get_visual())
        GtkLayerShell.init_for_window(self.w)
        GtkLayerShell.set_namespace(self.w, 'nimbo-gota')
        GtkLayerShell.set_layer(self.w, GtkLayerShell.Layer.OVERLAY)
        for edge in (GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.LEFT):
            GtkLayerShell.set_anchor(self.w, edge, True)
        GtkLayerShell.set_exclusive_zone(self.w, -1)
        GtkLayerShell.set_keyboard_mode(self.w, GtkLayerShell.KeyboardMode.NONE)       # el programa conserva el foco y lo elegido
        E = Gdk.EventMask
        self.w.add_events(E.BUTTON_RELEASE_MASK | E.BUTTON_PRESS_MASK | E.POINTER_MOTION_MASK | E.LEAVE_NOTIFY_MASK | E.ENTER_NOTIFY_MASK | E.SCROLL_MASK | E.SMOOTH_SCROLL_MASK)
        self.w.connect('draw', self.paint)
        self.w.connect('button-release-event', self.click)
        self.w.connect('motion-notify-event', lambda _w, e: self.hover(e.x, e.y))
        self.w.connect('enter-notify-event', lambda _w, e: self.hover(e.x, e.y))
        self.w.connect('leave-notify-event', self.left)
        self.w.connect('scroll-event', self.roll)
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        self.bus.register_object('/Gota', Gio.DBusNodeInfo.new_for_xml(SPEC).interfaces[0], self.called, None, None)
        Gio.bus_own_name_on_connection(self.bus, 'org.nimbo.Gota', Gio.BusNameOwnerFlags.NONE, None, None)
        self.bus.signal_subscribe(None, 'org.freedesktop.ScreenSaver', 'ActiveChanged', '/ScreenSaver', None, 0, lambda *a: self.lock(a[5].unpack()[0]))
        threading.Thread(target=self.listen, daemon=True).start()

    # ----- lo elegido -----
    def listen(self):
        """Cada vez que cambia lo elegido, wl-paste lo pasa por una tubería. Nada se guarda."""
        while True:
            try:
                self.ear = subprocess.Popen(['wl-paste', '--primary', '--type', 'text', '--watch', 'sh', '-c', f'head -c {motor.MOST * 4} | base64 -w0; echo'], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
                for line in self.ear.stdout:
                    GLib.idle_add(self.chosen, base64.b64decode(line).decode('utf-8', 'ignore')[:motor.MOST])
            except (OSError, ValueError) as error:
                print('Gota:', type(error).__name__, flush=True)
            time.sleep(5)

    def chosen(self, text):
        """Mientras se arrastra llegan muchos: solo cuenta el último, cuando la mano para."""
        if text == self.text and self.state:
            return False
        self.text = text
        if self.state == 'gota' or self.state == 'panel' and not self.hot:
            self.shut()
        if self.wait:
            GLib.source_remove(self.wait)
            self.wait = 0
        if len(text.strip()) >= motor.LEAST and motor.settings()['sola'] and not self.locked and not self.state:
            self.wait = GLib.timeout_add(420, self.settle)
        return False

    def settle(self, asked=False):
        self.wait = 0

        def look():
            try:
                from bridge import run
                return run(LOOK)
            except Exception as error:
                print('Gota: KWin', type(error).__name__, flush=True)
                return None

        def show(window):
            if window and not self.locked and motor.welcome(self.text, window, asked):
                self.window = window
                self.open('panel' if asked else 'gota')
            elif asked:
                self.window = window or {}
                self.tell('Elige antes un texto con el ratón.' if not self.text.strip() else 'Aquí no: esa ventana puede tener claves.')
            return False
        threading.Thread(target=lambda: (lambda got: GLib.idle_add(show, got))(look()), daemon=True).start()
        return False

    def tell(self, text):
        self.bus.call('org.nimbo.Isla', '/Isla', 'org.nimbo.Isla', 'Decir', GLib.Variant('(ss)', ('La gota', text)), None, 0, 3000, None, None)

    def called(self, _bus, _sender, _path, _iface, method, params, reply):
        if method == 'Mostrar':
            self.shut()
            self.settle(True)
            reply.return_value(None)
        elif method == 'Ajustes':
            try:
                changes = {k: v for k, v in json.loads(params.unpack()[0] or '{}').items() if k in ('sola', 'quien', 'no')}
            except (ValueError, AttributeError):
                changes = {}
            reply.return_value(GLib.Variant('(s)', (json.dumps(motor.configure(**changes) if changes else motor.settings()),)))
        else:
            reply.return_value(GLib.Variant('(s)', (json.dumps({'estado': self.state, 'letras': len(self.text), 'accion': self.what, 'respuesta': len(self.answer), 'error': self.error, 'botones': [[*map(round, h[:4]), h[4]] for h in self.hits]}),)))

    def lock(self, on):
        self.locked = on
        if on:
            self.text = ''
            self.shut()

    # ----- dónde -----
    def open(self, state):
        self.state, self.answer, self.error, self.what, self.scroll, self.hot, self.over = state, '', '', '', 0, False, None
        self.dark = hour() != 'dia'
        self.smart = motor.clever(self.text)
        self.who = motor.settings()['quien']
        self.born, self.until = time.monotonic(), time.monotonic() + (4.5 if state == 'gota' else 14)
        self.place()
        self.w.show_all()
        self.run()

    def place(self):
        """Al lado del ratón, sin salirse de su pantalla."""
        display = Gdk.Display.get_default()
        x, y = self.window.get('x', 200), self.window.get('y', 200)
        rows = [display.get_monitor(k) for k in range(display.get_n_monitors())]
        best = next((m for m in rows if (lambda g: g.x <= x < g.x + g.width and g.y <= y < g.y + g.height)(m.get_geometry())), rows[0])
        g = best.get_geometry()
        self.room = g.height
        w, h = (DROP + 24, DROP + 24) if self.state == 'gota' else (WIDE + 2 * EDGE, self.tall() + 2 * EDGE)
        left = x - g.x + (6 if self.state == 'gota' else -40)
        top = y - g.y + 10
        if top + h > g.height - 8:                       # abajo no cabe: por encima del texto
            top = max(8, y - g.y - h - 22)
        GtkLayerShell.set_monitor(self.w, best)
        GtkLayerShell.set_margin(self.w, GtkLayerShell.Edge.LEFT, int(min(max(4, left), g.width - w - 4)))
        GtkLayerShell.set_margin(self.w, GtkLayerShell.Edge.TOP, int(top))
        self.w.set_size_request(int(w), int(h))
        self.w.resize(int(w), int(h))

    def tall(self):
        if self.what:
            return min(self.room * .6, 104 + max(44, min(320, self.deep)))
        return 214 + (44 if self.smart else 0)

    def shut(self):
        self.quiet()
        self.state, self.hot = '', False
        self.w.hide()

    def quiet(self):
        for proc in (self.proc, self.voice):
            if proc is not None and proc.poll() is None:
                proc.terminate()
        self.proc = self.voice = None

    # ----- latido: solo mientras hay algo que mover -----
    def run(self):
        if not self.beat:
            self.beat = GLib.timeout_add(33, self.tick)

    def tick(self):
        now = time.monotonic()
        busy = self.proc is not None or self.voice is not None
        if self.voice is not None and self.voice.poll() is not None:
            self.voice = None
        if self.hot or busy:
            self.until = max(self.until, now + (2.2 if self.state == 'gota' else 9))
        if not self.state or now > self.until:
            self.beat = 0
            if self.state:
                self.shut()
            return False
        self.w.queue_draw()
        if now - self.born > .6 and not busy and self.until - now > .4:      # quieta: se mira de vez en cuando
            self.beat = GLib.timeout_add(180, self.wake)
            return False
        return True

    def wake(self):
        self.beat = 0
        self.run()
        return False

    # ----- manos -----
    def hover(self, x, y):
        self.hot = True
        over = next((h[4] for h in reversed(self.hits) if h[0] <= x <= h[0] + h[2] and h[1] <= y <= h[1] + h[3]), None)
        if over != self.over:
            self.over = over
            self.w.get_window().set_cursor(Gdk.Cursor.new_from_name(self.w.get_display(), 'pointer' if over else 'default'))
            self.w.queue_draw()
        return False

    def left(self, _w, event):
        if event.detail != Gdk.NotifyType.INFERIOR:
            self.hot, self.over = False, None
            self.until = time.monotonic() + (2.2 if self.state == 'gota' else 6)
            self.w.queue_draw()
        return False

    def roll(self, _w, event):
        ok, _dx, dy = event.get_scroll_deltas()
        step = dy * 34 if ok else {Gdk.ScrollDirection.UP: -40, Gdk.ScrollDirection.DOWN: 40}.get(event.direction, 0)
        self.scroll = min(max(0, self.scroll + step), max(0, self.deep - (self.tall() - 104)))
        self.w.queue_draw()
        return True

    def click(self, _w, event):
        if event.button == 3:
            return self.menu(event)
        self.hover(event.x, event.y)
        if self.state == 'gota':
            return self.open('panel')
        if self.over:
            self.do(self.over)
        return True

    def menu(self, event):
        m, have, app = Gtk.Menu(), motor.settings(), self.window.get('app', '')
        m.attach_to_widget(self.w)
        rows = [('Que salga sola al elegir texto', have['sola'], lambda: motor.configure(sola=not have['sola']))]
        if app:
            rows.append(('En este programa no', app in have['no'], lambda: motor.configure(no=[a for a in have['no'] if a != app] if app in have['no'] else [*have['no'], app])))
        rows += [(f'Que piense {name[0].lower() + name[1:] if who == "local" else name}', have['quien'] == who, lambda who=who: (motor.configure(quien=who), setattr(self, 'who', who))) for who, name in motor.WHO.items()]
        for text, on, fn in rows:
            item = Gtk.CheckMenuItem(label=text)
            item.set_active(on)
            item.connect('activate', lambda _i, fn=fn: (fn(), self.w.queue_draw()))
            m.append(item)
        self.hot = True
        m.connect('deactivate', lambda *_: setattr(self, 'hot', False))
        m.show_all()
        m.popup_at_pointer(event)
        return True

    # ----- hacer -----
    def do(self, key):
        if key == 'cerrar':
            self.shut()
        elif key == 'volver':
            self.quiet()
            self.what = self.answer = self.error = ''
            self.place()
        elif key == 'quien':
            names = list(motor.WHO)
            self.who = names[(names.index(self.who) + 1) % len(names)]
            motor.configure(quien=self.who)
        elif key in motor.ASKS:
            self.think(key)
        elif key == 'fuera':
            self.think('traducir', '-fuera')
        elif key.startswith('listo'):
            _words, order, value = self.smart[int(key[5:])]
            if order == 'copiar':
                self.copy(value)
            elif order == 'abrir':
                subprocess.Popen(['xdg-open', value], start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                self.shut()
            else:
                subprocess.Popen([sys.executable, str(HERE / 'archivos.py'), value], start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                self.shut()
        elif key == 'copiar':
            self.copy(self.answer.strip() if self.what else self.text)
        elif key == 'cambiar':
            self.replace(self.answer.strip())
        elif key == 'buscar':
            from urllib.parse import quote_plus
            subprocess.Popen(['xdg-open', 'https://www.google.com/search?q=' + quote_plus(' '.join(self.text.split())[:300])], start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.shut()
        elif key == 'nota':
            self.note(self.answer.strip() if self.what else self.text)
        elif key == 'leer':
            if self.voice is not None:
                self.voice.terminate()
                self.voice = None
            else:
                self.voice = self.child('leer', self.answer.strip() if self.what else self.text)
                self.run()
        elif key == 'ciudad':
            who = 'claude' if self.who == 'claude' else 'gpt' if self.who == 'gpt' else ''
            self.bus.call('org.nimbo.Centro', '/Centro', 'org.nimbo.Centro', 'Contar', GLib.Variant('(ss)', (self.text, who)), None, 0, 4000, None, lambda b, r: self.sure(b, r))
            self.shut()
        self.w.queue_draw()

    def sure(self, bus, result):
        try:
            bus.call_finish(result)
        except GLib.Error:
            self.tell('Ágora no está abierta ahora mismo.')

    def child(self, what, text):
        proc = subprocess.Popen([sys.executable, str(HERE / 'gota_motor.py'), what, self.who], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)

        def feed():
            try:
                proc.stdin.write(text.encode())
                proc.stdin.close()
            except OSError:
                pass
        threading.Thread(target=feed, daemon=True).start()
        return proc

    def think(self, what, how=''):
        self.quiet()
        self.here = what == 'traducir' and not how and bool(motor.at_home(self.text))
        self.what, self.answer, self.error, self.scroll, self.deep, self.began = what, '', '', 0, 0, time.monotonic()
        proc = self.proc = self.child(what + how, self.text)

        def read():
            import codecs
            decoder = codecs.getincrementaldecoder('utf-8')('ignore')
            while piece := os.read(proc.stdout.fileno(), 4096):
                GLib.idle_add(self.piece, proc, decoder.decode(piece))
            error = proc.stderr.read().decode('utf-8', 'ignore').strip()
            GLib.idle_add(self.done, proc, proc.wait(), error)
        threading.Thread(target=read, daemon=True).start()
        self.place()
        self.run()

    def piece(self, proc, text):
        if proc is self.proc:
            self.answer += text
            self.gauge()
            self.w.queue_draw()
        return False

    def done(self, proc, code, error):
        if proc is self.proc:
            self.proc = None
            if code and not self.answer:
                self.error = error.splitlines()[-1][:220] if error else 'No ha contestado. Prueba otra vez.'
            self.until = time.monotonic() + 25
            self.gauge()
            self.place()
            self.w.queue_draw()
            self.run()
        return False

    def gauge(self):
        """Cuánto ocupa la respuesta: el cristal crece con ella."""
        t = self.words(cairo.Context(cairo.ImageSurface(cairo.FORMAT_A8, 1, 1)), self.error or self.answer.strip(), 13.5, False, WIDE - 40, 0)
        deep = t.get_pixel_size()[1] + 6
        if deep != self.deep:
            self.deep = deep
            self.place()

    def flash(self, words):
        """Un «hecho» breve en el pie."""
        self.said = words
        GLib.timeout_add(1600, lambda: (setattr(self, 'said', ''), self.w.queue_draw(), False)[2])
        self.w.queue_draw()

    def copy(self, text):
        subprocess.run(['wl-copy', '--type', 'text/plain;charset=utf-8'], input=text.encode(), timeout=5, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.flash('Copiado')

    def note(self, text):
        import ia_local
        path = ia_local.write(Path.home() / 'Documentos/Notas', ' '.join(text.split())[:44], text)
        self.flash('Guardado en Documentos, Notas')
        return path

    def replace(self, text):
        """Pega el resultado encima de lo elegido y deja el portapapeles como estaba."""
        window = self.window.get('key')
        self.flash('Cambiando…')

        def work():
            try:
                from bridge import run
                if run('const w=workspace.activeWindow;return w?String(w.internalId):"";') != window:
                    raise RuntimeError('Has cambiado de ventana. Lo tienes copiado: pégalo donde quieras.')
                from nimbo_raton import Mouse
                before = subprocess.run(['wl-paste', '--no-newline', '--type', 'text'], capture_output=True, timeout=4)
                mouse = Mouse()
                put = lambda data: subprocess.run(['wl-copy', '--type', 'text/plain;charset=utf-8'], input=data, timeout=5, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)      # noqa: E731
                put(text.encode())
                try:
                    mouse.paste()
                    time.sleep(.6)
                finally:
                    mouse.stop()
                if before.returncode == 0 and before.stdout:
                    put(before.stdout)
                GLib.idle_add(lambda: (self.shut(), False)[1])
            except Exception as error:
                subprocess.run(['wl-copy'], input=text.encode(), timeout=5, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                words = str(error)
                GLib.idle_add(lambda: (self.flash(''), self.tell(words if 'copiado' in words else words + '. Lo tienes copiado.'), False)[2])
        threading.Thread(target=work, daemon=True).start()

    # ----- pintar -----
    def ink(self, soft=False):
        base = (.95, .98, 1) if self.dark else (.07, .17, .22)
        return (*base, .68 if soft else 1)

    def words(self, c, text, px, bold=False, wide=300, lines=1):
        t = PangoCairo.create_layout(c)
        f = Pango.FontDescription('Adwaita Sans')
        f.set_absolute_size(px * Pango.SCALE)
        f.set_weight(Pango.Weight.SEMIBOLD if bold else Pango.Weight.MEDIUM)
        t.set_font_description(f)
        t.set_width(int(wide * Pango.SCALE))
        t.set_wrap(Pango.WrapMode.WORD_CHAR)
        if lines:
            t.set_height(-lines)
            t.set_ellipsize(Pango.EllipsizeMode.END)
        t.set_text(text, -1)
        return t

    def put(self, c, layout, x, y, soft=False):
        c.set_source_rgba(*self.ink(soft))
        c.move_to(x, y)
        PangoCairo.show_layout(c, layout)
        return layout.get_pixel_size()

    def paint(self, _w, c):
        c.set_operator(cairo.OPERATOR_SOURCE)
        c.set_source_rgba(0, 0, 0, 0)
        c.paint()
        c.set_operator(cairo.OPERATOR_OVER)
        self.hits = []
        if self.state == 'gota':
            self.drop(c)
        elif self.state == 'panel':
            self.panel(c)

    def drop(self, c):
        """Una gota de verdad: la punta arriba, cinco vidrios y su brillo."""
        now = time.monotonic()
        grow = spring((now - self.born) / .4) * min(1, max(0, (self.until - now) / .3))
        s, cx, cy = DROP * (.5 + .04 * self.hot), 12 + DROP / 2, 14 + DROP / 2
        c.save()
        c.translate(cx, cy)
        c.scale(max(.01, grow), max(.01, grow))

        def shape(r):
            c.move_to(0, -r * 1.16)
            c.curve_to(r * .25, -r * .6, r * .86, -r * .24, r * .86, r * .22)
            c.curve_to(r * .86, r * .76, r * .46, r, 0, r)
            c.curve_to(-r * .46, r, -r * .86, r * .76, -r * .86, r * .22)
            c.curve_to(-r * .86, -r * .24, -r * .25, -r * .6, 0, -r * 1.16)
            c.close_path()
        for k in range(4):
            shape(s * .9 + k)
            c.set_source_rgba(0, .06, .09, .07)
            c.fill()
        shape(s * .9)
        c.save()
        c.clip()
        mid, ring = (s * .06, s * .2), [(0, -s * 1.1), (s, -s * .3), (s, s * .5), (s * .2, s), (-s, s * .9), (-s, -s * .1)]
        for k, color in enumerate(('#25c0c8', '#2f7de0', '#8a6af0', '#ee4f9b', '#ff8f6b', '#1fbf83')):
            c.move_to(*mid)
            c.line_to(*ring[k])
            c.line_to(*ring[(k + 1) % 6])
            c.close_path()
            c.set_source_rgba(*rgb(color, .16), .97)
            c.fill_preserve()
            c.set_source_rgba(.03, .12, .16, .85)
            c.set_line_width(1.2)
            c.stroke()
        c.restore()
        shape(s * .9)
        c.set_source_rgba(1, 1, 1, .92)
        c.set_line_width(1.6)
        c.stroke()
        c.arc(-s * .3, s * .3, s * .3, math.pi * .75, math.pi * 1.2)
        c.set_source_rgba(1, 1, 1, .85)
        c.set_line_width(2)
        c.stroke()
        c.restore()
        self.hits.append((0, 0, DROP + 24, DROP + 24, 'gota'))

    def key(self, c, x, y, w, h, key, text, color, strong=False, px=13):
        """Un botón de vidrio."""
        over = self.over == key
        rounded(c, x, y, w, h, 9)
        c.set_source_rgba(*rgb(color, .1), (.62 if over else .38) if strong else (.30 if over else .13))
        c.fill_preserve()
        if strong:
            c.save()
            c.clip()
            for a, b, d, light in ((0, .34, .22, .25), (.62, 1, .8, .45)):
                c.move_to(x + w * a, y)
                c.line_to(x + w * b, y)
                c.line_to(x + w * d, y + h)
                c.close_path()
                c.set_source_rgba(1, 1, 1, .10 + light * .12)
                c.fill()
            c.restore()
        rounded(c, x + .5, y + .5, w - 1, h - 1, 8.5)
        c.set_source_rgba(*rgb(color, .35 if self.dark else -.1), .95 if over else .6)
        c.set_line_width(1.3)
        c.stroke()
        t = self.words(c, text, px, True, w - 10)
        tw, th = t.get_pixel_size()
        self.put(c, t, x + (w - tw) / 2, y + (h - th) / 2)
        self.hits.append((x, y, w, h, key))

    def link(self, c, right, y, key, text):
        t = self.words(c, text, 12, self.over == key, 200)
        tw, th = t.get_pixel_size()
        self.put(c, t, right - tw, y, self.over != key)
        self.hits.append((right - tw - 6, y - 5, tw + 12, th + 10, key))
        return right - tw - 16

    def panel(self, c):
        now = time.monotonic()
        grow = spring((now - self.born) / .3)
        fade = min(1, max(0, (self.until - now) / .3)) if not self.hot else 1
        x, y, w, h = EDGE, EDGE, WIDE, self.tall()
        c.push_group()
        c.translate(x + 40, y)
        c.scale(.86 + .14 * grow, .86 + .14 * grow)
        c.translate(-x - 40, -y)
        for k in range(5):
            rounded(c, x - k, y - k + 3, w + 2 * k, h + 2 * k, 18 + k)
            c.set_source_rgba(0, .06, .09, .045)
            c.fill()
        rounded(c, x, y, w, h, 18)
        c.set_source_rgba(*((.05, .16, .21, .985) if self.dark else (.965, .985, .985, .99)))
        c.fill_preserve()
        tone = COLORS.get(self.what, '#25c0c8')
        c.save()
        c.clip()
        for cut, color, a in ((((0, 0), (.42, 0), (.16, .5)), tone, .16), (((0, 0), (.16, .5), (0, .8)), '#1fbf83', .10), (((1, 0), (1, .5), (.7, 0)), '#8a6af0', .12)):
            for k, (px, py) in enumerate(cut):
                (c.line_to if k else c.move_to)(x + w * px, y + min(h, 230) * py)
            c.close_path()
            c.set_source_rgba(*rgb(color), a)
            c.fill()
        c.restore()
        rounded(c, x + .8, y + .8, w - 1.6, h - 1.6, 17)
        c.set_source_rgba(*rgb(tone, .3), .85)
        c.set_line_width(1.5)
        c.stroke()
        left, wide = x + 16, w - 32
        if self.what:
            self.result(c, left, y + 13, wide, h - 26)
        else:
            self.choices(c, left, y + 13, wide)
        c.pop_group_to_source()
        c.paint_with_alpha(fade)

    def choices(self, c, x, y, w):
        said = ' '.join(self.text.split())
        self.put(c, self.words(c, said, 13.5, True, w - 26), x, y)
        self.put(c, self.words(c, 'Toca para copiar' if self.smart and self.smart[0][1] == 'copiar' else motor.measure(self.text), 12, False, w), x, y + 20, True)
        self.link(c, x + w, y, 'cerrar', '✕')
        y += 46
        if self.smart:
            each = (w - 8 * (len(self.smart) - 1)) / len(self.smart)
            tint = motor.color_of(self.text.strip())
            for k, (text, _o, _v) in enumerate(self.smart):
                self.key(c, x + k * (each + 8), y, each, 34, f'listo{k}', text, '#%02x%02x%02x' % tint if tint else '#25c0c8', True, 13 if len(self.smart) == 1 else 11)
            y += 44
        half = (w - 16) / 3
        for k, name in enumerate(('traducir', 'resumir', 'corregir', 'explicar', 'mejorar', 'ciudad')):
            self.key(c, x + (k % 3) * (half + 8), y + (k // 3) * 42, half, 34, name, motor.ASKS[name][0] if name in motor.ASKS else 'A la ciudad', COLORS[name], True, 12.5)
        y += 90
        c.set_source_rgba(*self.ink()[:3], .14)
        c.rectangle(x, y, w, 1)
        c.fill()
        at = x + w
        for key, text in (('leer', 'Callar' if self.voice else 'Leer en voz alta'), ('nota', 'Guardar nota'), ('buscar', 'Buscar'), ('copiar', 'Copiar')):
            at = self.link(c, at, y + 11, key, text)
        self.foot(c, x, y + 36, w)

    def foot(self, c, x, y, w):
        text = self.said or ('Piensa la IA de este PC. No sale nada.' if self.who == 'local' else f'Al pulsar una de color, lo lee {motor.WHO[self.who]}.')
        t = self.words(c, text, 11.5, False, w - 60)
        self.put(c, t, x, y, True)
        if not self.said:
            self.link(c, x + w, y, 'quien', 'Cambiar')

    def result(self, c, x, y, w, h):
        self.put(c, self.words(c, motor.ASKS[self.what][0], 13.5, True, w - 90), x, y)
        left = self.link(c, self.link(c, x + w, y, 'cerrar', '✕') - 2, y, 'volver', 'Volver')
        if self.answer and self.proc is None and self.here and self.who != 'local':      # lo ha traducido este PC: si no convence, otra versión
            self.link(c, left - 2, y, 'fuera', 'Con ' + motor.WHO[self.who])
        top, room = y + 28, h - 28 - 50
        if not self.answer and not self.error:           # pensando: cinco vidrios que se encienden por turno
            t = time.monotonic() - self.began
            for k in range(5):
                a = .25 + .7 * max(0, math.cos(t * 4 - k * .9))
                c.move_to(x + k * 22 + 4, top + 6)
                c.line_to(x + k * 22 + 20, top + 3 + (k % 2) * 4)
                c.line_to(x + k * 22 + 18, top + 22)
                c.line_to(x + k * 22, top + 24 - (k % 2) * 3)
                c.close_path()
                c.set_source_rgba(*rgb(list(COLORS.values())[k], .15), a)
                c.fill()
            self.put(c, self.words(c, ('Pensando aquí mismo…' if self.who == 'local' or self.here else motor.WHO[self.who] + ' está en ello…'), 12.5, False, w - 130), x + 122, top + 6, True)
        else:
            t = self.words(c, self.error or self.answer.strip(), 13.5, False, w - 8, 0)
            deep = self.deep
            if self.proc is not None:                    # mientras escribe, se ve lo último
                self.scroll = max(0, deep - room)
            c.save()
            c.rectangle(x - 2, top, w + 4, room)
            c.clip()
            self.put(c, t, x, top - self.scroll)
            c.restore()
            if deep > room + 4:
                c.set_source_rgba(*self.ink()[:3], .3)
                rounded(c, x + w - 2, top + (room - 24) * self.scroll / max(1, deep - room), 3, 24, 1.5)
                c.fill()
        y = y + h - 38
        if self.error:
            return self.key(c, x, y, 130, 32, self.what, 'Probar otra vez', COLORS[self.what], True)
        if self.proc is None and self.answer:
            can = bool(self.window.get('key')) and not motor.TERMINALS.search(self.window.get('app', '') + self.window.get('clase', '')) and self.what in ('traducir', 'corregir', 'mejorar', 'resumir')
            at = x
            if can:
                self.key(c, at, y, 128, 32, 'cambiar', 'Ponerlo en su sitio', COLORS[self.what], True, 11.5)
                at += 136
            self.key(c, at, y, 74, 32, 'copiar', 'Copiar', '#25c0c8', not can, 12.5)
            if self.said:
                self.put(c, self.words(c, self.said, 12, False, x + w - at - 86), at + 84, y + 8, True)
            else:
                self.link(c, self.link(c, x + w, y + 8, 'nota', 'Nota') + 2, y + 8, 'leer', 'Callar' if self.voice else 'Leer')
        else:
            self.key(c, x, y, 74, 32, 'volver', 'Parar', '#ff8f6b', False, 12.5)
        return None


def main():
    gota = Gota()

    def stop():
        gota.quiet()
        if getattr(gota, 'ear', None):
            gota.ear.terminate()
        Gtk.main_quit()
        return False
    for number in (signal.SIGINT, signal.SIGTERM):
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, number, stop)      # con PRIORITY_HIGH, Gtk.main_quit() se queda bloqueado
    Gtk.main()
    return 0


if __name__ == '__main__':
    sys.exit(main())
