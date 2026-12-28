#!/usr/bin/python
"""Grabar la pantalla en vídeo.

    grabar.py zona|pantalla|ventana      y otra vez, o «parar» en la isla, lo acaba

La imagen la da el portal del sistema. La primera vez pregunta qué pantallas puede ver, y esa respuesta se recuerda
hasta que la quites en Ajustes, Programas. El vídeo se queda en Vídeos/Grabaciones, en este equipo.
"""
import json
import os
import shutil
import subprocess
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path.home() / '.local/share/taller')]
from lienzo import App as Lienzo, Board, Gio, GLib, Gtk, GtkLayerShell, Sheet  # noqa: E402

from grabar_ajustes import choices  # noqa: E402

import cairo  # noqa: E402
import gi  # noqa: E402

gi.require_version('Gst', '1.0')
from gi.repository import Gst  # noqa: E402

APP = 'org.nimbo.Grabar'
PORTAL, DESK, CAST = 'org.freedesktop.portal.Desktop', '/org/freedesktop/portal/desktop', 'org.freedesktop.portal.ScreenCast'
WAYS = ('zona', 'pantalla', 'ventana')
RATE, SPARE, LEAST = 30, 700 << 20, 32                   # imágenes por segundo; el sitio que se deja libre en el disco; el lado más corto


def within(box, rooms):
    """La pantalla donde cae casi todo el trozo, y el trozo que cabe en ella, medido desde su esquina. rooms: [(x, y, w, h)]"""
    x, y, w, h = box

    def shared(r):
        return max(0, min(x + w, r[0] + r[2]) - max(x, r[0])) * max(0, min(y + h, r[1] + r[3]) - max(y, r[1]))
    k = max(range(len(rooms)), key=lambda n: shared(rooms[n]), default=None)
    if k is None or not shared(rooms[k]):
        return None
    r = rooms[k]
    x0, y0 = max(x, r[0]), max(y, r[1])
    return k, (x0 - r[0], y0 - r[1], min(x + w, r[0] + r[2]) - x0, min(y + h, r[1] + r[3]) - y0)


def crop(box, room, width, height):
    """Lo que hay que quitar por cada lado, en puntos de la imagen y dejando medidas pares, que es lo que admite el vídeo."""
    k = width / room[2]
    x, y, w, h = (round(v * k) for v in box)
    x, y = min(x, width - 2), min(y, height - 2)
    w, h = max(2, min(w, width - x) // 2 * 2), max(2, min(h, height - y) // 2 * 2)
    return {'left': x, 'top': y, 'right': width - x - w, 'bottom': height - y - h}


def lasted(seconds):
    s = int(seconds)
    return f'{s // 3600}:{s % 3600 // 60:02}:{s % 60:02}' if s >= 3600 else f'{s // 60}:{s % 60:02}'


def home():
    base = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_VIDEOS) or str(Path.home() / 'Vídeos')
    return Path(base) / 'Grabaciones'


class Marco(Sheet):
    """El borde de vidrio de lo que se está grabando. Va por fuera, no sale en el vídeo, y el ratón lo atraviesa."""

    def __init__(self, monitor, box):
        self.box = box
        super().__init__(None, monitor)
        self.w.set_title('Marco de la grabación')
        self.w.connect('realize', lambda w: w.get_window().input_shape_combine_region(cairo.Region(), 0, 0))
        self.w.show_all()

    def paint(self, c):
        x, y, w, h = self.box
        W, H = self.size()
        c.rectangle(0, 0, W, H)
        c.rectangle(x, y, w, h)
        c.set_fill_rule(1)
        c.clip()
        Board.frame(c, x - 4, y - 4, w + 8, h + 8)


class Grabar:
    def __init__(self, way):
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        self.way, self.line, self.frame, self.path, self.began, self.session, self.tried, self.over, self.code = way, None, None, None, 0, '', False, False, 0
        self.want, self.id = choices(), f'{os.getpid()}-1'

    # ----- hablar -----
    def isla(self, **more):
        self.bus.call('org.nimbo.Isla', '/Isla', 'org.nimbo.Isla', 'Actividad', GLib.Variant('(s)', (json.dumps({'id': self.id, **more}, ensure_ascii=False),)), None, Gio.DBusCallFlags.NO_AUTO_START, 2000, None, None)

    def tell(self, title, text):
        self.bus.call('org.freedesktop.Notifications', '/org/freedesktop/Notifications', 'org.freedesktop.Notifications', 'Notify',
                      GLib.Variant('(susssasa{sv}i)', ('Capturas', 0, 'org.nimbo.Capturas', title, text, [], {}, 6000)), None, 0, 3000, None, None)

    def fail(self, text):
        self.tell('No se ha grabado', text)
        self.leave(1)
        return False

    def leave(self, code=0):
        if self.over:
            return
        self.over, self.code = True, code
        if self.line:
            self.line.set_state(Gst.State.NULL)
        if self.session:
            self.bus.call(PORTAL, self.session, 'org.freedesktop.portal.Session', 'Close', None, None, 0, 1000, None, None)
        if self.frame:
            self.frame.close()
        self.bus.flush_sync()
        Gtk.main_quit()

    # ----- qué -----
    def start(self):
        import nimbo_permisos
        try:
            nimbo_permisos.require('pantalla', 'Grabar la pantalla')
        except (nimbo_permisos.Denied, OSError) as error:
            return self.fail(str(error))
        g = Lienzo.monitor_here().get_geometry()
        self.box = (g.x, g.y, g.width, g.height)
        if self.way == 'zona':
            child = Gio.Subprocess.new(['/usr/bin/python', str(Path(__file__).resolve().with_name('recorte.py')), '--sitio'], Gio.SubprocessFlags.STDOUT_PIPE)
            child.communicate_utf8_async(None, None, self.marked)
            return False
        if self.way == 'ventana':
            from bridge import run
            try:                                         # la de delante; si es el propio escritorio, la que está más arriba
                self.box = tuple(run('const ok=w=>w&&(w.normalWindow||w.dialog)&&!w.minimized&&!(w.skipTaskbar&&w.skipPager&&w.skipSwitcher)&&String(w.desktopFileName)!=="nimbo-centro";'
                                     'const w=ok(workspace.activeWindow)?workspace.activeWindow:workspace.stackingOrder.filter(ok).pop();if(!w)return null;const g=w.frameGeometry;return [g.x,g.y,g.width,g.height];') or ())
            except (RuntimeError, GLib.Error, TypeError):
                self.box = ()
            if len(self.box) != 4:
                return self.fail('No hay ninguna ventana delante.')
        self.ask()
        return False

    def marked(self, child, result):
        text = child.communicate_utf8_finish(result)[1] or ''
        try:
            self.box = tuple(float(v) for v in text.split())
            assert len(self.box) == 4
        except (ValueError, AssertionError):
            return self.leave()                          # lo has dejado
        if min(self.box[2:]) < LEAST:
            return self.fail('Esa zona es demasiado pequeña.')
        return self.ask()

    # ----- el permiso: CreateSession, SelectSources, Start -----
    def portal(self, method, args, options, then):
        word = 'agora' + uuid.uuid4().hex
        place = f"/org/freedesktop/portal/desktop/request/{self.bus.get_unique_name()[1:].replace('.', '_')}/{word}"

        def came(_bus, _who, _path, _face, _name, reply):
            self.bus.signal_unsubscribe(ear)
            code, data = reply.unpack()
            if self.over:
                return
            if code == 1:
                self.leave()                             # has dicho que no
            elif code:
                self.fail('El sistema no ha dado permiso para ver la pantalla.')
            else:
                then(data)
        ear = self.bus.signal_subscribe(PORTAL, 'org.freedesktop.portal.Request', 'Response', place, None, 0, came)
        opts = {k: GLib.Variant(*v) for k, v in {**options, 'handle_token': ('s', word)}.items()}
        kind = {'CreateSession': '(a{sv})', 'SelectSources': '(oa{sv})', 'Start': '(osa{sv})'}[method]

        def sent(bus, result):
            try:
                bus.call_finish(result)
            except GLib.Error as error:
                print('grabar:', error.message[:200], file=sys.stderr)
                self.fail('Este equipo no deja grabar la pantalla ahora mismo.')
        self.bus.call(PORTAL, DESK, CAST, method, GLib.Variant(kind, (*args, opts)), None, 0, 20000, None, sent)

    def ask(self):
        self.portal('CreateSession', (), {'session_handle_token': ('s', 'agora' + uuid.uuid4().hex)}, self.choose)

    def choose(self, data):
        self.session = data['session_handle']
        token = self.want['permiso']
        self.portal('SelectSources', (self.session,), {'types': ('u', 1), 'multiple': ('b', True), 'cursor_mode': ('u', 2), 'persist_mode': ('u', 2),
                                                       **({'restore_token': ('s', token)} if token else {})}, lambda _: self.portal('Start', (self.session, ''), {}, self.given))

    def given(self, data):
        self.want = choices(permiso=data.get('restore_token', ''))
        rows = [(node, tuple(p.get('position', (0, 0))) + tuple(p.get('size', (0, 0)))) for node, p in data.get('streams', [])]
        rows = [r for r in rows if r[1][2]]
        found = within(self.box, [r[1] for r in rows])
        if not found:
            if self.tried:
                return self.fail('Esa pantalla no estaba entre las que has permitido.')
            self.tried = True                            # el permiso era de otra pantalla: se vuelve a preguntar, una vez
            self.want = choices(permiso='')
            self.bus.call(PORTAL, self.session, 'org.freedesktop.portal.Session', 'Close', None, None, 0, 1000, None, None)
            self.tell('Falta una pantalla', 'Marca también la pantalla que quieres grabar.')
            return self.ask()
        k, self.part = found
        self.node, self.room = rows[k]
        reply, fds = self.bus.call_with_unix_fd_list_sync(PORTAL, DESK, CAST, 'OpenPipeWireRemote', GLib.Variant('(oa{sv})', (self.session, {})), None, 0, 5000, None, None)
        self.fd = fds.get(reply.unpack()[0])
        return self.record()

    # ----- grabar -----
    def text(self, coder):
        """La cadena entera. El sonido solo si lo hay y lo quieres."""
        ears = [f'pulsesrc device={d} ! queue ! audioconvert ! audioresample ! mezcla.' for d, on in (('@DEFAULT_MONITOR@', self.want['sonido']), ('@DEFAULT_SOURCE@', self.want['micro'])) if on]
        sound = f"audiomixer name=mezcla ! audio/x-raw,rate=48000,channels=2 ! queue ! avenc_aac bitrate=160000 ! aacparse ! queue ! caja. {' '.join(ears)}" if ears else ''
        return (f'pipewiresrc name=vista fd={self.fd} path={self.node} do-timestamp=true keepalive-time=1000 resend-last=true ! queue max-size-buffers=4 ! videorate ! video/x-raw,framerate={RATE}/1 '
                f'! videocrop name=corte ! videoconvert n-threads=2 ! video/x-raw,format=NV12 ! queue max-size-buffers=8 ! {coder} ! h264parse ! queue ! caja. mp4mux name=caja faststart=true ! filesink name=archivo {sound}')

    CODERS = ('vah264enc rate-control=cqp qpi=23 qpp=25', 'x264enc speed-preset=veryfast tune=zerolatency pass=qual quantizer=22 threads=4', 'openh264enc bitrate=8000000')

    def record(self, start=0):
        coders = [c for c in self.CODERS if Gst.ElementFactory.find(c.split()[0])][start:]
        if not coders:
            return self.fail('No he podido preparar el vídeo.')
        home().mkdir(parents=True, exist_ok=True)
        self.path = home() / f'Grabación {datetime.now():%Y-%m-%d %H.%M.%S}.mp4'
        try:
            self.line = Gst.parse_launch(self.text(coders[0]))
        except GLib.Error as error:
            print('grabar:', error.message[:300], file=sys.stderr)
            return self.record(start + 1)
        self.line.get_by_name('archivo').set_property('location', str(self.path))
        cut = self.line.get_by_name('corte')

        def sized(_pad, info):
            event = info.get_event()
            if event.type == Gst.EventType.CAPS:
                s = event.parse_caps().get_structure(0)
                for side, value in crop(self.part, self.room, s.get_int('width')[1], s.get_int('height')[1]).items():
                    cut.set_property(side, value)
            return Gst.PadProbeReturn.OK
        cut.get_static_pad('sink').add_probe(Gst.PadProbeType.EVENT_DOWNSTREAM, sized)
        ears = self.line.get_bus()
        ears.add_signal_watch()
        ears.connect('message::error', self.broke, start)
        ears.connect('message::eos', lambda *_: self.done())
        self.line.set_state(Gst.State.PLAYING)
        if not self.began:
            self.began = time.monotonic()
            self.mark()
            self.isla(app='org.nimbo.Capturas', titulo='Grabando la pantalla', detalle='0:00', para=True, color='#ff5d5d')
            self.bus.signal_subscribe('org.nimbo.Isla', 'org.nimbo.Isla', 'Pulsa', '/Isla', None, 0, lambda *a: a[5].unpack() == (self.id, 'para') and self.stop())
            GLib.timeout_add_seconds(1, self.tick)
        return None

    def broke(self, _bus, message, start):
        error, more = message.parse_error()
        print('grabar:', error.message[:200], (more or '')[:300], file=sys.stderr)
        self.line.set_state(Gst.State.NULL)
        heavy = self.path.stat().st_size if self.path.exists() else 0
        if heavy < 4096:                                 # no ha llegado a empezar: con el siguiente
            self.path.unlink(missing_ok=True)
            if start + 1 < len(self.CODERS) and not getattr(self, 'ending', False):
                return self.record(start + 1)
        self.isla(acaba=True, fallo='La grabación se ha cortado')
        return self.leave(1)

    def mark(self):
        """El marco, si no es la pantalla entera."""
        if self.part[2] >= self.room[2] - 2 and self.part[3] >= self.room[3] - 2:
            return
        display = Gtk.Window().get_display()
        for n in range(display.get_n_monitors()):
            m = display.get_monitor(n)
            g = m.get_geometry()
            if (g.x, g.y) == self.room[:2]:
                self.frame = Marco(m, self.part)

    def tick(self):
        if self.over or getattr(self, 'ending', False):
            return False
        self.isla(detalle=lasted(time.monotonic() - self.began))
        if shutil.disk_usage(self.path.parent).free < SPARE:
            self.tell('Paro la grabación', 'Queda muy poco sitio en el disco. Lo grabado hasta aquí está guardado.')
            self.stop()
        return True

    def stop(self, *_):
        """Acaba bien: el vídeo se cierra entero antes de salir."""
        if self.line is None:
            self.leave()
        elif not getattr(self, 'ending', False):
            self.ending = True
            if self.frame:
                self.frame.close()
                self.frame = None
            self.isla(titulo='Guardando la grabación', detalle='', para=False)
            self.line.send_event(Gst.Event.new_eos())
            GLib.timeout_add_seconds(40, lambda: self.done() and False)      # si algo se atasca, no se queda para siempre
        return True

    def done(self):
        if self.over:
            return
        self.line.set_state(Gst.State.NULL)
        if self.path.exists() and self.path.stat().st_size > 4096:
            self.isla(titulo='Grabación guardada', detalle=self.path.name, sitio=str(self.path))
            self.isla(acaba=True, bien=True)
            print(self.path, flush=True)
            self.leave()
        else:
            self.path.unlink(missing_ok=True)
            self.isla(acaba=True, fallo='No se ha grabado nada')
            self.leave(1)


FACE = Gio.DBusNodeInfo.new_for_xml(f'<node><interface name="{APP}"><method name="Para"/></interface></node>').interfaces[0]


def main(way):
    if way not in WAYS:
        return print(__doc__)
    import signal
    Gst.init(None)
    one = Grabar(way)
    # si ya se está grabando, la misma tecla lo acaba
    if one.bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus', 'RequestName', GLib.Variant('(su)', (APP, 4)), None, 0, 3000, None).unpack()[0] != 1:
        one.bus.call_sync(APP, '/Grabar', APP, 'Para', None, None, 0, 3000, None)
        return 0

    def asked(_bus, _who, _path, _face, _method, _args, back):
        back.return_value(None)
        one.stop()
    one.bus.register_object('/Grabar', FACE, asked, None, None)
    for sign in (signal.SIGTERM, signal.SIGINT):
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, sign, one.stop)
    GLib.idle_add(one.start)
    Gtk.main()
    return one.code


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else 'zona'))
