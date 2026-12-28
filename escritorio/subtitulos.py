#!/usr/bin/python
"""Subtítulos en directo de lo que suena en el PC: un vidrio abajo, por encima de todo, que no recoge clics. Meta+Mayús+U los pone y los quita.

Los escribe este equipo. No oye el micrófono, no guarda nada y no sale nada fuera.
"""
import os
import queue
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

import subtitulos_motor as motor  # noqa: E402
from avisos import hour  # noqa: E402
from isla import SKY, rgb, rounded  # noqa: E402

NAME, WIDE, HIGH = 'org.nimbo.Subtitulos', 980, 150
SPEC = '<node><interface name="org.nimbo.Subtitulos"><method name="Cerrar"/><method name="Estado"><arg type="s" direction="out"/></method></interface></node>'
REST, TIRED = 6.5, 1800                                  # segundos que se queda una frase; sin oír nada, se van solos


class Subtitulos:
    def __init__(self, bus):
        self.bus, self.rows, self.on, self.heard, self.moved, self.note = bus, [], True, time.monotonic(), 0.0, 'Escuchando lo que suena…'
        self.since, self.shown, self.lag = time.monotonic(), 0.0, 0.0
        self.w = Gtk.Window()
        self.w.set_app_paintable(True)
        self.w.set_title('Subtítulos')
        self.w.set_visual(self.w.get_screen().get_rgba_visual() or self.w.get_visual())
        GtkLayerShell.init_for_window(self.w)
        GtkLayerShell.set_namespace(self.w, 'nimbo-subtitulos')
        GtkLayerShell.set_layer(self.w, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_anchor(self.w, GtkLayerShell.Edge.BOTTOM, True)
        GtkLayerShell.set_exclusive_zone(self.w, -1)
        GtkLayerShell.set_margin(self.w, GtkLayerShell.Edge.BOTTOM, 84)
        GtkLayerShell.set_keyboard_mode(self.w, GtkLayerShell.KeyboardMode.NONE)
        self.follow()
        self.w.connect('draw', self.paint)
        self.w.show_all()
        self.w.input_shape_combine_region(cairo.Region())
        bus.register_object('/Subtitulos', Gio.DBusNodeInfo.new_for_xml(SPEC).interfaces[0], self.called, None, None)
        bus.signal_subscribe(None, 'org.freedesktop.ScreenSaver', 'ActiveChanged', '/ScreenSaver', None, 0, lambda *a: a[5].unpack()[0] and self.close())
        self.jobs = queue.Queue()
        threading.Thread(target=self.hear, daemon=True).start()
        threading.Thread(target=self.write, daemon=True).start()
        GLib.timeout_add(60, self.beat)
        GLib.timeout_add_seconds(3, self.follow)

    def called(self, _conn, _who, _path, _iface, method, _args, reply):
        if method == 'Cerrar':
            reply.return_value(None)
            return self.close()
        reply.return_value(GLib.Variant('(s)', (' / '.join(t for t, _at in self.rows) or self.note,)))

    def close(self):
        self.on = False
        GLib.timeout_add(150, Gtk.main_quit)

    def follow(self):
        """En la pantalla donde trabajas o ves el vídeo."""
        spot = None
        try:
            spot = self.bus.call_sync('org.nimbo.Isla', '/Isla', 'org.nimbo.Isla', 'Donde', None, None, 0, 400, None).unpack()[:2]
        except (GLib.Error, IndexError):
            pass
        display = Gdk.Display.get_default()
        screens = [display.get_monitor(k) for k in range(display.get_n_monitors())]
        m = next((m for m in screens if (m.get_geometry().x, m.get_geometry().y) == spot), None) or (None if spot is None and self.moved else screens[0] if screens else None)
        if m and m is not getattr(self, 'screen', None):
            self.screen, self.moved = m, 1
            self.wide = min(WIDE, m.get_geometry().width - 40)
            GtkLayerShell.set_monitor(self.w, m)
            self.w.set_size_request(self.wide, HIGH)
            self.w.input_shape_combine_region(cairo.Region())
        return True

    # ----- oír y escribir -----
    def hear(self):
        try:
            for sound in motor.listen(lambda: self.on):
                self.jobs.put((time.monotonic(), sound))
        except (OSError, subprocess.SubprocessError) as error:
            GLib.idle_add(self.fail, f'No puedo oír lo que suena ({type(error).__name__}).')

    def write(self):
        ear, pasa = motor.Oreja(), motor.Pasa()
        while self.on:
            at, sound = self.jobs.get()
            while self.jobs.qsize() > 1:                 # va con retraso: se salta lo viejo en vez de contarlo tarde
                at, sound = self.jobs.get()
            try:
                text = ear.write(sound)
                text = text and pasa(text, ear.lang)
            except (OSError, subprocess.SubprocessError) as error:
                print('Subtítulos:', type(error).__name__, flush=True)
                continue
            if text:
                GLib.idle_add(self.add, text, time.monotonic() - at)
        if pasa.engine:
            pasa.engine.stop()

    def fail(self, text):
        self.note, self.since = text, time.monotonic()
        GLib.timeout_add_seconds(5, self.close)

    def add(self, text, lag):
        self.heard, self.note, self.lag = time.monotonic(), '', lag
        self.rows = [*self.rows, (text, time.monotonic())][-2:]
        self.w.queue_draw()

    # ----- pintar -----
    def beat(self):
        now = time.monotonic()
        self.rows = [r for r in self.rows if now - r[1] < REST + (3 if r is self.rows[-1] else 0)]
        if self.note and now - self.since > 6:
            self.note = ''
        want = 1.0 if self.rows or self.note else 0.0
        if self.shown != want:
            self.shown = min(1, self.shown + .16) if want else max(0, self.shown - .1)
            self.w.queue_draw()
        elif self.rows and now - self.rows[-1][1] < .5:
            self.w.queue_draw()
        if now - self.heard > TIRED:
            self.close()
        return self.on

    def paint(self, _w, c):
        c.set_operator(cairo.OPERATOR_SOURCE)
        c.set_source_rgba(0, 0, 0, 0)
        c.paint()
        c.set_operator(cairo.OPERATOR_OVER)
        rows = [t for t, _ in self.rows] or ([self.note] if self.note else getattr(self, 'old', []))
        self.old = rows
        if self.shown < .02 or not rows:
            return True
        layouts = []
        for k, text in enumerate(rows):
            box = self.w.create_pango_layout(text)
            box.set_font_description(Pango.FontDescription('Inter, Noto Sans Medium 17'))
            box.set_width((self.wide - 70) * Pango.SCALE)
            box.set_wrap(Pango.WrapMode.WORD_CHAR)
            box.set_alignment(Pango.Alignment.CENTER)
            box.set_height(-2 if len(rows) == 1 or k else -1)
            box.set_ellipsize(Pango.EllipsizeMode.START if k == 0 and len(rows) > 1 else Pango.EllipsizeMode.END)
            layouts.append(box)
        high = min(HIGH - 12, sum(b.get_pixel_size()[1] for b in layouts) + 6 * (len(rows) - 1) + 24)
        wide = min(self.wide - 8, max(b.get_pixel_extents()[1].width for b in layouts) + 52)
        x, y = (self.wide - wide) / 2, HIGH - high - 6
        colors = [rgb(v) for v in SKY[hour()]]
        c.push_group()
        rounded(c, x, y, wide, high, 20)
        c.set_source_rgba(.02, .085, .12, .93)
        c.fill_preserve()
        wash = cairo.LinearGradient(x, y, x + wide, y + high)
        for k, tint in enumerate(colors):
            wash.add_color_stop_rgba(k / (len(colors) - 1), *tint, .13)
        c.set_source(wash)
        c.fill()
        rounded(c, x + .8, y + .8, wide - 1.6, high - 1.6, 19)
        rim = cairo.LinearGradient(x, y, x + wide, y)
        for k, tint in enumerate(colors):
            rim.add_color_stop_rgba(k / (len(colors) - 1), *tint, .9)
        c.set_source(rim)
        c.set_line_width(1.6)
        c.stroke()
        top = y + 12
        for k, box in enumerate(layouts):
            fresh = k == len(layouts) - 1 and self.rows
            a = min(1, .35 + (time.monotonic() - self.rows[-1][1]) / .3) if fresh else .62 if len(layouts) > 1 else 1
            c.set_source_rgba(.96, .985, 1, a)
            c.move_to((self.wide - box.get_width() / Pango.SCALE) / 2, top)
            PangoCairo.show_layout(c, box)
            top += box.get_pixel_size()[1] + 6
        c.pop_group_to_source()
        c.paint_with_alpha(self.shown)
        return True


def main():
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    try:                                                 # si ya estaban, esta orden los quita
        bus.call_sync(NAME, '/Subtitulos', NAME, 'Cerrar', None, None, Gio.DBusCallFlags.NO_AUTO_START, 1500, None)
        return
    except GLib.Error:
        pass
    if not motor.ready():
        subprocess.run(['notify-send', '-a', 'Ágora', '--', 'Subtítulos', 'Falta el programa que transcribe la voz en este PC.'], check=False)
        return
    subtitles = Subtitulos(bus)
    Gio.bus_own_name_on_connection(bus, NAME, Gio.BusNameOwnerFlags.NONE, None, None)
    signal.signal(signal.SIGTERM, lambda *_: subtitles.close())
    Gtk.main()


if __name__ == '__main__':
    os.umask(0o077)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    main()
