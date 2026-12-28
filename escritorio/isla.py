"""La isla: los avisos de todo el sistema en una pastilla de vidrio, arriba en el centro, debajo de la cámara.

· Recibe los avisos de cualquier programa (org.freedesktop.Notifications) y los que dice Ágora (org.nimbo.Isla).
· El chivato: mientras algo usa la cámara o el micrófono hay una luz encendida, y dice qué programa es.
· Con el PC bloqueado no enseña nada; al volver, dice en una línea lo que ha llegado.

· Si no hay nada que decir es solo un puntito de vidrio arriba, con los colores de la hora. Al pulsarlo crece: con música, sus mandos;
  si no, la lupa (isla_panel.py). Sale sola un momento cuando llega algo, cambia la canción o se enciende la cámara o el micrófono.
· Con algo a pantalla completa no queda ni el puntito: solo sale lo urgente, y lo demás al terminar. Y las otras pantallas, a oscuras (cine.py).

Va aparte de Ágora: si Ágora se cierra, los avisos siguen llegando. No escribe nada en disco.
"""
import configparser
import json
import math
import os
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
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, GtkLayerShell, Pango, PangoCairo  # noqa: E402

import cine  # noqa: E402
import cristales  # noqa: E402
from avisos import ALARM, CAMERA, MIC, TONES, Book, Oido, camera_nodes, camera_users, hour, mic_users, plain, recorder, summary, tone_for  # noqa: E402
from isla_formas import leaded, rgb, rounded, spring  # noqa: E402
import isla_musica  # noqa: E402
import isla_niveles  # noqa: E402
import isla_panel  # noqa: E402
import isla_tareas  # noqa: E402

WIDE, TALL, GAP = 380, 470, 8
DOT, DOT_AT = 5.6, 12                                    # el puntito: radio y altura
SKY = {'dia': ('#ffd56b', '#5ab8f0', '#bfe9ff', '#4f9fe6', '#ffb84a'), 'tarde': ('#ff8f6b', '#f5b21d', '#ee4f9b', '#ffb27a', '#c8508f'), 'noche': ('#9b6be0', '#4f7fd6', '#25c0c8', '#6a4fc0', '#ee4f9b')}

SPEC = '''<node><interface name="org.freedesktop.Notifications">
<method name="Notify"><arg type="s" direction="in"/><arg type="u" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/>
<arg type="as" direction="in"/><arg type="a{sv}" direction="in"/><arg type="i" direction="in"/><arg type="u" direction="out"/></method>
<method name="CloseNotification"><arg type="u" direction="in"/></method>
<method name="GetCapabilities"><arg type="as" direction="out"/></method>
<method name="GetServerInformation"><arg type="s" direction="out"/><arg type="s" direction="out"/><arg type="s" direction="out"/><arg type="s" direction="out"/></method>
<method name="Inhibit"><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="a{sv}" direction="in"/><arg type="u" direction="out"/></method>
<method name="UnInhibit"><arg type="u" direction="in"/></method>
<signal name="NotificationClosed"><arg type="u"/><arg type="u"/></signal>
<signal name="ActionInvoked"><arg type="u"/><arg type="s"/></signal>
<signal name="ActivationToken"><arg type="u"/><arg type="s"/></signal>
<property name="Inhibited" type="b" access="read"/></interface></node>'''
OURS = '''<node><interface name="org.nimbo.Isla">
<method name="Decir"><arg type="s" direction="in"/><arg type="s" direction="in"/></method>
<method name="Historial"><arg type="s" direction="out"/></method>
<method name="Silencio"><arg type="u" direction="in"/></method>
<method name="Cerrar"><arg type="u" direction="in"/></method>
<method name="Limpiar"/>
<method name="Foco"><arg type="i" direction="in"/><arg type="i" direction="in"/><arg type="b" direction="in"/></method>
<method name="Romper"><arg type="i" direction="in"/><arg type="i" direction="in"/><arg type="i" direction="in"/><arg type="i" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/></method>
<method name="Buscar"><arg type="s" direction="in"/><arg type="s" direction="out"/></method>
<method name="Llenas"><arg type="s" direction="in"/></method>
<method name="Raton"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
<method name="ModoCine"><arg type="b" direction="out"/></method>
<method name="Donde"><arg type="i" direction="out"/><arg type="i" direction="out"/><arg type="b" direction="out"/></method>
<method name="Actividad"><arg type="s" direction="in"/></method>
<method name="EnMarcha"><arg type="s" direction="out"/></method>
<signal name="Tareas"><arg type="s"/></signal>
<signal name="Pulsa"><arg type="s"/><arg type="s"/></signal>
<signal name="Pantalla"><arg type="i"/><arg type="i"/><arg type="b"/></signal>
<signal name="Llega"><arg type="s"/></signal>
<signal name="Cerrado"><arg type="u"/></signal></interface></node>'''


class Isla:
    def __init__(self):
        self.book, self.hits, self.over, self.beat, self.sources = Book(), [], None, 0, []
        self.camera, self.mic, self.spoke, self.ear, self.lens = [], [], -9, Oido(), Oido()
        self.dark, self.still, self.glazier = True, False, cristales.Vidriero()
        self.place, self.monitor, self.moving, self.full = None, None, 0, False
        self.read_at, self.panel = time.monotonic(), None
        self.out, self.turned, self.peek, self.when = False, -9, 0, 'tarde'      # si ha crecido, desde cuándo, hasta cuándo sin motivo, y la hora del vidrio
        self.jobs = None                                 # lo que está en marcha (isla_tareas.py)
        self.level_now, self.concha = isla_niveles.Nivel(), None      # el volumen y el brillo de las teclas
        self.w = Gtk.Window()
        self.w.set_app_paintable(True)
        self.w.set_title('Avisos de Ágora')
        self.w.set_size_request(WIDE + 20, TALL)
        self.w.set_visual(self.w.get_screen().get_rgba_visual() or self.w.get_visual())
        GtkLayerShell.init_for_window(self.w)
        GtkLayerShell.set_namespace(self.w, 'nimbo-isla')
        GtkLayerShell.set_layer(self.w, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_anchor(self.w, GtkLayerShell.Edge.TOP, True)
        GtkLayerShell.set_exclusive_zone(self.w, -1)
        GtkLayerShell.set_keyboard_mode(self.w, GtkLayerShell.KeyboardMode.NONE)
        self.w.add_events(Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.w.connect('draw', self.paint)
        self.w.connect('button-release-event', self.click)
        self.w.connect('motion-notify-event', lambda _w, e: self.hover(e.x, e.y))
        self.w.connect('enter-notify-event', lambda _w, e: self.hover(e.x, e.y))      # contra el borde ya no hay más movimiento que contar
        self.w.connect('leave-notify-event', lambda _w, e: self.hover(None, None))
        display = Gdk.Display.get_default()
        display.connect('monitor-added', lambda *_: GLib.timeout_add(700, self.settle))
        display.connect('monitor-removed', lambda *_: GLib.timeout_add(700, self.settle))
        self.settle()
        self.lens_of, self.panel, self.music, self.cine = isla_panel.lens, isla_panel.Panel(self), isla_musica.Musica(self), cine.Cine(self)
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        for xml, path, call, prop in ((SPEC, '/org/freedesktop/Notifications', self.standard, lambda *_: GLib.Variant('b', self.book.quiet())), (OURS, '/Isla', self.own, None)):
            self.bus.register_object(path, Gio.DBusNodeInfo.new_for_xml(xml).interfaces[0], call, prop, None)
        for name in ('org.nimbo.Isla', 'org.freedesktop.Notifications'):
            Gio.bus_own_name_on_connection(self.bus, name, Gio.BusNameOwnerFlags.NONE, None, self.lost)
        self.bus.signal_subscribe(None, 'org.freedesktop.ScreenSaver', 'ActiveChanged', '/ScreenSaver', None, 0, lambda *a: self.lock(a[5].unpack()[0]))
        self.bus.signal_subscribe('org.freedesktop.DBus', 'org.freedesktop.DBus', 'NameOwnerChanged', '/org/freedesktop/DBus', None, 0, self.gone)
        try:                                             # enchufar una memoria: discos_motor.py mira si es de quitar y poner, y avisa
            self.wires = Gio.bus_get_sync(Gio.BusType.SYSTEM)
            self.wires.signal_subscribe('org.freedesktop.UDisks2', 'org.freedesktop.DBus.ObjectManager', 'InterfacesAdded', '/org/freedesktop/UDisks2', None, 0, lambda *a: self.plugged(a[5].unpack()))
        except GLib.Error as error:
            print('Isla: sin avisos de memorias;', error.message[:120], flush=True)
        import concha
        if concha.on():                                  # sin el escritorio de KDE detrás: sus tareas, aquí
            self.concha = concha.Concha(self)
        self.jobs = isla_tareas.Tareas(self, bool(self.concha))
        self.music.start(self.bus)
        GLib.timeout_add(2000, self.watch_camera)
        GLib.timeout_add_seconds(60, self.watch_hour)
        self.look = Gio.File.new_for_path(str(Path.home() / '.config/Ágora/Apariencia.conf')).monitor_file(Gio.FileMonitorFlags.WATCH_MOVES, None)
        self.look.connect('changed', lambda *_: self.watch_hour())
        threading.Thread(target=self.watch_mic, daemon=True).start()
        threading.Thread(target=self.watch_focus, daemon=True).start()
        threading.Thread(target=self.draw_icons, daemon=True).start()
        self.wake()

    @staticmethod
    def plugged(said):
        path, faces = said
        name = path.rpartition('/')[2]
        if '/block_devices/' in path and 'org.freedesktop.UDisks2.Filesystem' in faces and name.isalnum():
            subprocess.Popen(['systemd-run', '--user', '--quiet', '--collect', '-p', 'MemoryMax=200M', '-p', 'RuntimeMaxSec=180', '/usr/bin/python', str(Path(__file__).with_name('discos_motor.py')), 'aviso', '/dev/' + name], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    @staticmethod
    def draw_icons():
        import isla_lupa
        try:
            isla_lupa.draw_icons()
        except (OSError, subprocess.SubprocessError) as error:
            print('Isla: sin iconos;', str(error)[:160], flush=True)

    @staticmethod
    def lost(_bus, name):
        print('Isla: otro programa atiende', name, flush=True)

    # ----- dónde -----
    def settle(self):
        """En la pantalla donde trabajas. Mientras no se sepa cuál es, en la del portátil, que se reconoce por su tamaño de verdad."""
        display = Gdk.Display.get_default()
        monitors = [display.get_monitor(k) for k in range(display.get_n_monitors())]
        if not monitors:
            return False
        here = next((m for m in monitors if (m.get_geometry().x, m.get_geometry().y) == self.place), None)
        want = None
        for edid in Path('/sys/class/drm').glob('card*-eDP-*/edid'):
            try:
                data = edid.read_bytes()
                want = (data[21], data[22]) if len(data) > 22 else None
            except OSError:
                pass
        best = here or min(monitors, key=lambda m: abs(m.get_width_mm() / 10 - want[0]) + abs(m.get_height_mm() / 10 - want[1])) if want else monitors[0]
        if best is self.monitor:
            return False
        self.monitor = best
        shown = self.w.get_visible()
        self.w.hide()
        GtkLayerShell.set_monitor(self.w, best)
        if shown:
            self.wake()
        return False

    def focus(self, x, y, full=False):
        """La ventana activa ha cambiado de pantalla. Se espera un momento, por si solo va de paso."""
        changed, self.place, self.full = full != self.full, (x, y), full
        if changed:
            rows = self.book.cinema(full)
            if full:
                self.peek, self.over = 0, None
                self.music.open = False
                for r in list(self.book.live):
                    if r['urgency'] != 2:
                        self.leave(r['id'], 1)
            elif rows:
                row, _show = self.book.add('Ágora', 'Mientras tenías la pantalla completa', summary(rows), [('avisos', 'Ver los avisos')], asked=9000, brief=True)
                row['color'], row['image'] = TONES['ágora'], None
            self.wake()
        if not self.moving:
            self.moving = GLib.timeout_add(250, self.follow)

    def follow(self):
        if self.over is not None:            # con el ratón encima no se escapa
            return True
        self.moving = 0
        self.settle()
        self.bus.emit_signal(None, '/Isla', 'org.nimbo.Isla', 'Pantalla', self.where())       # la mini cámara va detrás
        return False

    def where(self):
        g = self.monitor.get_geometry() if self.monitor else None
        x, y = self.place or ((g.x, g.y) if g else (0, 0))
        return GLib.Variant('(iib)', (x, y, self.full))

    @staticmethod
    def watch_focus():
        """KWin avisa del cambio; aquí no se pregunta nada."""
        tool, script = Path.home() / '.local/share/taller/register-kwin-script', Path(__file__).with_name('isla.js')
        try:
            for args in (['--quitar', 'nimbo-isla'], ['nimbo-isla', str(script)]):
                subprocess.run([sys.executable, str(tool), *args], timeout=25, check=True, capture_output=True)
        except (OSError, subprocess.SubprocessError) as error:
            print('Isla: no puedo seguir a la ventana activa;', str(error)[:160], flush=True)

    # ----- lo que entra -----
    def standard(self, _bus, sender, _path, _iface, method, params, reply):
        a = params.unpack()
        if method == 'Notify':
            reply.return_value(GLib.Variant('(u)', (self.notify(a, params, sender),)))
        elif method == 'CloseNotification':
            self.leave(a[0], 3)
            reply.return_value(None)
        elif method == 'GetCapabilities':
            reply.return_value(GLib.Variant('(as)', (['body', 'actions', 'icon-static', 'persistence', 'inhibitions'],)))
        elif method == 'GetServerInformation':
            reply.return_value(GLib.Variant('(ssss)', ('Isla', 'Ágora', '1.0', '1.2')))
        elif method == 'Inhibit':
            cookie = max(self.book.holds, default=0) + 1
            self.book.holds[cookie] = sender
            reply.return_value(GLib.Variant('(u)', (cookie,)))
        elif method == 'UnInhibit':
            self.book.holds.pop(a[0], None)
            reply.return_value(None)

    def own(self, _bus, sender, _path, _iface, method, params, reply):
        a, out = params.unpack(), None
        if method == 'Decir':
            row, show = self.book.say(a[0], a[1])
            if show:
                row['color'], row['image'] = TONES['ágora'], None
                self.wake()
        elif method == 'Historial':
            out = GLib.Variant('(s)', (json.dumps([self.public(r) for r in self.book.history]),))
        elif method == 'Silencio':
            self.book.quiet_until = time.monotonic() + a[0] if a[0] else 0
        elif method == 'Cerrar':
            self.leave(a[0], 2)
        elif method == 'Actividad':
            self.jobs.mine(sender, a[0])
        elif method == 'EnMarcha':
            out = GLib.Variant('(s)', (self.jobs.said or '{}',))
        elif method == 'Foco':
            self.focus(*a)
        elif method == 'Llenas':
            self.cine.full(a[0])
        elif method == 'Raton':
            self.cine.hand(*a)
        elif method == 'ModoCine':
            out = GLib.Variant('(b)', (self.cine.toggle(),))
        elif method == 'Romper':
            if not self.book.locked and a[4][:1] == '#' and len(a[4]) == 7:
                self.glazier.smash(*a[:6], lambda: self.bus.call('org.nimbo.Centro', '/Centro', 'org.nimbo.Centro', 'Recoger', GLib.Variant('(s)', (a[6],)), None, 0, 4000, None, None), self.still)
        elif method == 'Buscar':
            self.settle()
            self.panel.close() if self.panel.is_open() and not a[0] else self.panel.open(a[0][:300])
            out = GLib.Variant('(s)', ('' if self.book.locked else 'ok',))
        elif method == 'Donde':
            out = self.where()
        elif method == 'Limpiar':
            self.book.history.clear()
        reply.return_value(out)

    def notify(self, a, params, sender):
        app, replaces, icon, title, body, actions, hints, asked = a
        entry = str(hints.get('desktop-entry') or '')
        info = self.app_info(entry)
        name = (info.get_name() if info else '') or app or 'Aviso'
        pairs = [(actions[k], plain(actions[k + 1], 28)) for k in range(0, len(actions) - 1, 2)]
        value = hints.get('value')
        row, show = self.book.add(name, title, body, pairs[:8], min(2, max(0, int(hints.get('urgency', 1)))), asked, replaces,
                                  bool(hints.get('transient', False)), value=min(100, max(0, value)) if isinstance(value, int) else None, sender=sender)
        row['entry'] = info.get_id() if info and info.get_id() else ''
        row['color'] = ALARM if row['urgency'] == 2 else tone_for(name)
        try:
            row['image'] = None if icon == 'nimbo' and not hints.get('image-data') else self.image(hints, icon, info)       # lo nuestro lleva su vidriera, sin más
        except (GLib.Error, ValueError, TypeError, OSError):
            row['image'] = None
        if not row['brief']:
            self.bus.emit_signal(None, '/Isla', 'org.nimbo.Isla', 'Llega', GLib.Variant('(s)', (json.dumps(self.public(row)),)))
        self.panel.shake()
        if show:
            self.wake()
        else:
            self.w.queue_draw()
        return row['id']

    @staticmethod
    def public(row):
        return {k: row[k] for k in ('id', 'app', 'title', 'body', 'at')}

    @staticmethod
    def app_info(entry):
        if not entry or '/' in entry:
            return None
        try:
            return Gio.DesktopAppInfo.new(entry.removesuffix('.desktop') + '.desktop')
        except TypeError:
            return None

    def image(self, hints, icon, info):
        """El dibujo que manda el programa o su icono. Con límites: lo manda cualquiera."""
        size = 26
        raw = hints.get('image-data') or hints.get('image_data') or hints.get('icon_data')
        if raw:
            w, h, stride, alpha, bits, channels, data = raw
            if bits == 8 and channels == (4 if alpha else 3) and 0 < w <= 1024 and 0 < h <= 1024 and stride >= w * channels and len(data) >= stride * (h - 1) + w * channels:
                pix = GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(bytes(data)), GdkPixbuf.Colorspace.RGB, alpha, 8, w, h, stride)
                k = size / max(w, h)
                return pix.scale_simple(max(1, round(w * k)), max(1, round(h * k)), GdkPixbuf.InterpType.BILINEAR)
        sent = str(hints.get('image-path') or hints.get('image_path') or '')
        import isla_lupa
        mine = '' if '/' in sent else isla_lupa.glass((info.get_id() if info else '') or str(icon or ''))
        if mine:                                         # el de siempre de ese programa, en vidrio; una foto que mande él se respeta
            return GdkPixbuf.Pixbuf.new_from_file_at_size(str(isla_lupa.SVGS / (mine + '.svg')), size, size)
        for name in (sent, icon):
            name = str(name or '')
            if name.startswith('file://'):
                name = Gio.File.new_for_uri(name).get_path() or ''
            if name.startswith('/'):
                if Path(name).is_file() and Path(name).stat().st_size < 8_000_000:
                    return GdkPixbuf.Pixbuf.new_from_file_at_scale(name, size, size, True)
            elif name:
                found = Gtk.IconTheme.get_default().lookup_icon(name, size, Gtk.IconLookupFlags.FORCE_SIZE)
                if found:
                    return found.load_icon()
        if info and info.get_icon():
            found = Gtk.IconTheme.get_default().lookup_by_gicon(info.get_icon(), size, Gtk.IconLookupFlags.FORCE_SIZE)
            return found.load_icon() if found else None
        return None

    def gone(self, _bus, _sender, _path, _iface, _name, params):
        """Un programa que pidió silencio y se ha cerrado ya no lo pide."""
        name, _old, new = params.unpack()
        if not new:
            self.book.holds = {k: v for k, v in self.book.holds.items() if v != name}
            if self.jobs:
                self.jobs.gone(name)

    def lock(self, on):
        rows = self.book.lock(on)
        if on:
            self.book.live = [r for r in self.book.live if r['urgency'] == 2]
            self.glazier.clear()
            self.cine.clear()
            self.panel.close()
            self.w.hide()
        elif rows:
            row, show = self.book.add('Ágora', 'Mientras no estabas', summary(rows), [('avisos', 'Ver los avisos')], asked=9000, brief=True)
            row['color'], row['image'] = TONES['ágora'], None
            GLib.timeout_add(900, self.wake)
        else:
            self.wake()

    # ----- el chivato -----
    def watch_camera(self):
        self.lens.hear(camera_users(camera_nodes()))
        self.lights(self.lens.now(), self.ear.now())
        return True

    def watch_mic(self):
        """Escucha a PulseAudio: solo pregunta cuando alguien empieza o deja de grabar."""
        def ask():
            def get(*what):
                out = subprocess.run(['pactl', '-f', 'json', 'list', *what], capture_output=True, text=True, timeout=5, env={**os.environ, 'LC_ALL': 'C.UTF-8'}).stdout
                return json.loads(out or '[]')
            try:
                rows = get('source-outputs')
                if any(r.get('source') not in {s['index'] for s in self.sources} for r in rows):
                    self.sources = get('sources')
                names = mic_users(rows, self.sources)
                if 'pw-record' in names:
                    names = sorted({*names} - {'pw-record'} | ({recorder()} - {''}))
            except (OSError, ValueError, KeyError, subprocess.SubprocessError):
                return
            GLib.idle_add(lambda: (self.ear.hear(names), self.lights(self.camera, self.ear.now()), False)[-1])
        pending = threading.Event()
        while True:
            ask()
            try:
                with subprocess.Popen(['pactl', 'subscribe'], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env={**os.environ, 'LC_ALL': 'C.UTF-8'}) as p:
                    self.pactl = p
                    for line in p.stdout:
                        if 'source-output' in line and not pending.is_set():      # llegan a ráfagas: se pregunta una vez por ráfaga
                            pending.set()
                            timer = threading.Timer(1.2 if "'change'" in line else .2, lambda: (pending.clear(), ask()))
                            timer.daemon = True
                            timer.start()
            except OSError:
                return
            time.sleep(4)

    def lights(self, camera, mic):
        said = self.lens.fresh(camera) + self.ear.fresh(mic)
        if (camera, mic) != (self.camera, self.mic):
            self.camera, self.mic = camera, mic
            if said:
                self.spoke = time.monotonic()
                self.peek = self.spoke + 4.5
            self.wake()

    def telltale(self):
        """(texto, colores) de la luz junto a la cámara."""
        said, colors = '', []
        if self.camera:
            said, colors = f"{' y '.join(self.camera[:2])}: cámara", [CAMERA]
        if self.mic:
            colors.append(MIC)
            said = f"{said}. {' y '.join(self.mic[:2])}: micrófono" if said and self.mic != self.camera else f"{' y '.join(self.mic[:2])}: " + ('cámara y micrófono' if said else 'micrófono')
        return said, colors

    # ----- moverse -----
    def presence(self):
        """Cuánto ha crecido la cápsula: 0 es el puntito, 1 entera."""
        now = time.monotonic()
        want = bool(now < self.peek or not self.full and (self.music.asks() or self.over and self.over[0] in (0, 'm')))
        if want != self.out:
            self.out, self.turned = want, now
            self.pace(16)
        age = now - self.turned
        if self.still:
            return float(want)
        return max(.01, spring(age / .34)) if want else max(0.0, 1 - age / .18)

    def shown(self):
        return self.out or time.monotonic() - self.turned < .3

    def tints(self):
        return [rgb(c) for c in SKY[self.when]]

    def watch_hour(self):
        if hour() != self.when:
            self.wake()
        return True

    def wake(self):
        if self.book.locked:
            return False
        self.when = hour()
        self.dark = self.when != 'dia'
        conf = configparser.ConfigParser(interpolation=None, strict=False)
        try:
            conf.read(Path.home() / '.config/kdeglobals', encoding='utf-8')
            self.still = conf.get('KDE', 'AnimationDurationFactor', fallback='1') in ('0', '0.0')
        except configparser.Error:
            self.still = False
        if not self.w.get_visible():
            self.w.show_all()
            self.w.input_shape_combine_region(cairo.Region())
        self.pace(16)
        self.w.queue_draw()
        return False

    def pace(self, ms):
        if self.beat != ms:
            self.beat = ms
            if ms:
                GLib.timeout_add(ms, self.tick, ms)

    def tick(self, ms):
        """Solo corre deprisa mientras algo se mueve; quieta, mira tres veces por segundo."""
        if ms != self.beat:
            return False
        now = time.monotonic()
        for r in self.book.due(self.over is not None):
            self.leave(r['id'], 1)
        for r in [r for r in self.book.live if r['leaving'] and now - r['leaving'] > (.01 if self.still else .2)]:
            self.book.drop(r['id'])
            for x in self.book.visible():
                x.setdefault('seen', now)
        self.presence()
        level = self.level_now.alive(now)
        moving = level or self.jobs and self.jobs.moving(now) or now - self.turned < .4 or any(now - r.get('seen', now) < .5 or r['leaving'] for r in self.book.visible()) or now - self.spoke < .4 or 4 < now - self.spoke < 4.5
        if not self.book.live and not self.out and not moving and now >= self.peek and not (self.jobs and self.jobs.ticking()):
            self.beat = 0                                # quieta no gasta nada
            self.w.hide() if self.full else self.w.queue_draw()        # con algo a pantalla completa no estorba
            return False
        if moving or ms == 16 or self.over is not None:
            self.w.queue_draw()
        want = 16 if moving else 300
        if want != ms:
            self.w.queue_draw()
            self.pace(want)
            return False
        return True

    def leave(self, ident, why):
        row = next((r for r in self.book.live if r['id'] == ident), None)
        if row and not row['leaving']:
            row['leaving'] = time.monotonic()
            self.bus.emit_signal(None, '/org/freedesktop/Notifications', 'org.freedesktop.Notifications', 'NotificationClosed', GLib.Variant('(uu)', (ident, why)))
            self.bus.emit_signal(None, '/Isla', 'org.nimbo.Isla', 'Cerrado', GLib.Variant('(u)', (ident,)))
            self.pace(16)

    def act(self, row, key):
        if row['app'] == 'Ágora' and key == 'avisos':
            self.open_list()
        elif key in row.get('do', {}):                    # lo que ofrece la propia isla
            row['do'][key]()
        else:
            try:
                token = Gdk.Display.get_default().get_app_launch_context().get_startup_notify_id(None, [])
            except (TypeError, GLib.Error):
                token = None
            if token:
                self.bus.emit_signal(row.get('sender'), '/org/freedesktop/Notifications', 'org.freedesktop.Notifications', 'ActivationToken', GLib.Variant('(us)', (row['id'], token)))
            self.bus.emit_signal(row.get('sender'), '/org/freedesktop/Notifications', 'org.freedesktop.Notifications', 'ActionInvoked', GLib.Variant('(us)', (row['id'], key)))
        self.leave(row['id'], 2)

    def open_list(self):
        self.bus.call('org.nimbo.Centro', '/Centro', 'org.nimbo.Centro', 'Open', GLib.Variant('(s)', ('notifications',)), None, Gio.DBusCallFlags.NO_AUTO_START, 3000, None, None)

    def hover(self, x, y):
        found = next((h for h in self.hits if h[0] <= x <= h[0] + h[2] and h[1] <= y <= h[1] + h[3]), None) if x is not None else None
        spot = found[4:6] if found else None
        if spot != self.over:
            if spot is None and self.over[0] in (0, 'm'):
                self.peek = max(self.peek, time.monotonic() + .9)      # al irse el ratón, un respiro antes de esconderse
            self.over = spot
            self.pace(16)
            cursor = 'pointer' if spot else 'default'
            self.w.get_window().set_cursor(Gdk.Cursor.new_from_name(self.w.get_display(), cursor))
            self.w.queue_draw()

    def click(self, _w, event):
        self.hover(event.x, event.y)
        if event.button == 3:
            return self.menu(event)
        if not self.over:
            return True
        ident, key = self.over
        if ident == 'p':                                 # el puntito crece: con música, sus mandos; si no, la lupa
            if not self.music.on():
                self.panel.open()
                return True
            self.peek = time.monotonic() + 5
            self.music.do('abre')
            self.pace(16)
            return True
        if ident == 't':                                 # lo que está en marcha
            self.jobs.do(key) if key else None
            return True
        if ident == 'm':
            self.music.do(key, event.x)
            return True
        row = next((r for r in self.book.live if r['id'] == ident), None)
        if row is None:                                  # la luz: vuelve a decir quién es
            self.spoke = time.monotonic()
            self.peek = self.spoke + 4.5
            self.pace(16)
            if ident == 0:
                self.panel.open()
        elif key == 'x' or event.button == 2:
            self.leave(ident, 2)
        elif key:
            self.act(row, key[1:])
        elif any(k == 'default' for k, _ in row['actions']):
            self.act(row, 'default')
        else:
            self.leave(ident, 2)
        return True

    def menu(self, event):
        m = Gtk.Menu()
        m.attach_to_widget(self.w)
        def quiet(seconds):
            self.book.quiet_until = time.monotonic() + seconds if seconds else 0
            for r in list(self.book.live):
                self.leave(r['id'], 2)
        rows = [('Buscar o ir a…', self.panel.open), ('Ver todos los avisos', self.open_list), ('Cerrar estos', lambda: [self.leave(r['id'], 2) for r in list(self.book.live)])]
        rows += [('Quitar el silencio', lambda: quiet(0))] if self.book.quiet() else [('Silencio una hora', lambda: quiet(3600))]
        rows.append(('Modo cine: ' + ('no apagar la otra pantalla' if cine.settings()['activo'] else 'apagar la otra pantalla con un vídeo'), self.cine.toggle))
        rows.append(('Subtítulos de lo que suena', lambda: subprocess.Popen(['qdbus6', 'org.nimbo.Centro', '/Centro', 'org.nimbo.Centro.Utensilio', 'subtitulos'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)))
        import subtitulos_motor
        if subtitulos_motor.can_translate():
            rows.append(('Subtítulos: ' + ('dejar el inglés como está' if subtitulos_motor.translating() else 'pasar el inglés al español'), lambda: subtitulos_motor.translating(not subtitulos_motor.translating())))
        for text, fn in rows:
            item = Gtk.MenuItem(label=text)
            item.connect('activate', lambda _i, fn=fn: fn())
            m.append(item)
        m.show_all()
        m.popup_at_pointer(event)
        return True

    # ----- pintar -----
    def text(self, c, words, px, bold, wide, lines=1):
        t = PangoCairo.create_layout(c)
        f = Pango.FontDescription('Adwaita Sans')
        f.set_absolute_size(px * Pango.SCALE)
        f.set_weight(Pango.Weight.BOLD if bold else Pango.Weight.MEDIUM)
        t.set_font_description(f)
        t.set_width(int(wide * Pango.SCALE))
        t.set_height(-lines)
        t.set_wrap(Pango.WrapMode.WORD_CHAR)
        t.set_ellipsize(Pango.EllipsizeMode.END)
        t.set_text(words, -1)
        return t

    def glass(self, c, x, y, w, h, r, color, a=1.0, other=''):
        """Vidrio: casi opaco para que se lea, con el canto teñido del color del programa."""
        for k in range(5):
            rounded(c, x - k, y - k + 3, w + 2 * k, h + 2 * k, r + k)
            c.set_source_rgba(0, .06, .09, .045 * a)
            c.fill()
        rounded(c, x, y, w, h, r)
        c.set_source_rgba(*((.035, .125, .17, .95 * a) if self.dark else (.965, .985, .99, .96 * a)))
        c.fill_preserve()
        wash = cairo.LinearGradient(x, y, x + w * .8, y + h)
        wash.add_color_stop_rgba(0, *rgb(color), .30 * a)
        wash.add_color_stop_rgba(.55, *rgb(color), .05 * a)
        wash.add_color_stop_rgba(1, *rgb(color), 0)
        c.set_source(wash)
        c.fill_preserve() if other else c.fill()
        if other:                                        # dos cosas en el mismo vidrio: el color pasa de una a otra
            wash = cairo.LinearGradient(x + w * .3, y, x + w, y + h)
            wash.add_color_stop_rgba(0, *rgb(other), 0)
            wash.add_color_stop_rgba(1, *rgb(other), .34 * a)
            c.set_source(wash)
            c.fill()
        rounded(c, x + .8, y + .8, w - 1.6, h - 1.6, r - .8)
        rim = cairo.LinearGradient(x, y, x + w, y + h)
        rim.add_color_stop_rgba(0, *rgb(color, .15), .95 * a)
        rim.add_color_stop_rgba(.4, 1, 1, 1, (.45 if self.dark else .9) * a)
        rim.add_color_stop_rgba(1, *rgb(other or color, .4), .7 * a)
        c.set_source(rim)
        c.set_line_width(1.6)
        c.stroke()

    def paint(self, _w, c):
        c.set_operator(cairo.OPERATOR_SOURCE)
        c.set_source_rgba(0, 0, 0, 0)
        c.paint()
        c.set_operator(cairo.OPERATOR_OVER)
        wide = self.w.get_allocated_width()
        now, mid, self.hits = time.monotonic(), wide / 2, []
        line, high = self.level()
        y = line
        rows = self.book.visible()
        level = self.level_now.alive(now)
        if level:
            y = self.level_now.draw(self, c, mid, y, high, now)
        for r in rows:
            y += self.card(c, r, mid, y, now)
        said, colors = self.telltale()
        if not self.panel.w.get_visible() and not level:
            grown = self.presence()
            busy = self.jobs and self.jobs.shown()
            if grown:
                y = self.light(c, said, colors, mid, y, now, self.music.on(), high, grown) + (6 if busy else 0)
            if busy and not self.full and self.music.grow() < .05:
                self.jobs.draw(c, mid, y, high, now, colors, not grown and not rows)
            elif not grown and not self.full and not rows:
                self.dot(c, mid, colors)
        zone = cairo.Region([cairo.RectangleInt(int(h[0]), int(h[1]), math.ceil(h[2]), math.ceil(h[3])) for h in self.hits])
        self.w.input_shape_combine_region(zone)
        return True

    def level(self):
        """Arriba, en la misma línea que las cápsulas de Ágora y de la hora (centro.py, fit y heading); por abajo, más fina."""
        tight = bool(self.monitor) and self.monitor.get_geometry().height < 900
        return (7, 28) if tight else (10, 30)

    def dot(self, c, mid, colors):
        """Lo único que queda sin nada que decir: una piedra de cinco vidrios con los colores de la hora."""
        near = bool(self.over) and self.over[0] == 'p'
        r, y = DOT + (1.8 if near else 0), DOT_AT
        for wide, alpha in ((min(4, y - r - 2.4), .10), (min(2.6, y - r - 2.4), .16), (1.3, .30)):
            c.arc(mid, y, r + wide, 0, 6.2832)
            c.set_source_rgba(*(rgb(SKY[self.when][0]) if near else (0, .05, .09)), alpha * (1.8 if near else 1))
            c.fill()
        edge = [(mid + r * math.cos(k / 5 * math.tau - 1.9), y + r * math.sin(k / 5 * math.tau - 1.9)) for k in range(5)]
        for k, tint in enumerate(self.tints()):
            c.move_to(mid - r * .14, y + r * .1)
            c.line_to(*edge[k])
            c.arc(mid, y, r, k / 5 * math.tau - 1.9, (k + 1) / 5 * math.tau - 1.9)
            c.close_path()
            c.set_source_rgb(*tint)
            c.fill_preserve()
            c.set_source_rgba(1, 1, 1, .8)
            c.set_line_width(.7)
            c.stroke()
        c.arc(mid, y, r, 0, 6.2832)
        c.set_source_rgb(*(rgb(self.music.hue(), .1) if self.music.on() else (1, 1, 1)))      # con música, el canto es del color de la canción
        c.set_line_width(1.5)
        c.stroke()
        marks = colors + [TONES['ágora']] * any(r['last'] > self.read_at for r in self.book.history)
        for k, color in enumerate(marks):                # la cámara, el micrófono y lo que no has visto
            x = mid + DOT + 9 + 8 * k
            for wide, tint in ((3.6, (0, .05, .09)), (2.6, rgb(color, .1))):
                c.arc(x, y, wide, 0, 6.2832)
                c.set_source_rgba(*tint, .45 if wide > 3 else 1)
                c.fill()
        self.hits.append((mid - 24, 0, 48 + 8 * len(marks), 22, 'p', ''))

    def light(self, c, said, colors, mid, y, now, tall, h, born=1.0):
        """La cápsula: habla unos segundos y se queda en la lupa."""
        age = now - self.spoke
        open_ = min(1, age / .3) if age < 4 else max(0, 1 - (age - 4) / .4)
        if self.over and self.over[0] == 0:
            open_ = 1
        if self.still:
            open_ = round(open_)
        new = sum(r['last'] > self.read_at for r in self.book.history)
        t = self.text(c, said or (f'{new} aviso{"s" * (new > 1)} sin ver' if new else 'Buscar y avisos'), 13, True, WIDE - 100)
        dots = 11 * len(colors)
        size, extra, lip = 18, 9 if new else 0, (h - 18) / 2 + 1
        w = lip * 2 + size + dots + extra + (t.get_pixel_size()[0] + 10) * open_
        # una sola cápsula: la lupa y las luces a la izquierda, lo que suena a la derecha; al tocarlo crece ella misma
        grow = self.music.grow() if tall else 0
        side = self.music.width(c) if tall and not grow else 0
        side = side if w + side <= WIDE else 0
        x, hue = mid - (w + side) / 2, colors[0] if colors else TONES['ágora']
        if born < .999 and not grow:                     # nace del puntito y vuelve a él
            wide, high = 2 * DOT + (w + side - 2 * DOT) * born, 2 * DOT + (h - 2 * DOT) * min(1.05, born * 1.25)
            line = DOT_AT + (y + h / 2 - DOT_AT) * min(1, born)
            self.glass(c, mid - wide / 2, line - high / 2, wide, high, high / 2, hue if born > .5 else SKY[self.when][0], 1, self.music.hue() if side else '')
            self.hits.append((mid - wide / 2, 0, wide, line + high / 2, 0, ''))
            if born < .6:
                return y + h
            c.save()
            rounded(c, mid - wide / 2, line - high / 2, wide, high, high / 2)
            c.clip()
            c.push_group()
            inside = True
        else:
            inside = False
        if inside:
            pass
        elif grow:
            first = 2 * DOT + (w - 2 * DOT) * min(1, born)
            big = first + (isla_musica.WIDE - first) * grow, h + isla_musica.HIGH * grow
            self.glass(c, mid - big[0] / 2, y, *big, min(big[1] / 2, 24), hue, 1, self.music.hue())
        else:
            self.glass(c, x, y, w + side, h, h / 2, hue, 1, self.music.hue() if side else '')
            c.save()
            rounded(c, x, y, w + side, h, h / 2)
            c.clip()
        self.lens_of(c, x + lip, y + (h - size) / 2, size)
        for k, color in enumerate(colors):
            at = x + lip + size + 8 + 11 * k, y + h / 2
            c.arc(*at, 5.6, 0, 6.2832)
            c.set_source_rgba(*rgb(color), .28)
            c.fill()
            c.arc(*at, 3.4, 0, 6.2832)
            c.set_source_rgb(*rgb(color, .1))
            c.fill()
        if new:
            c.arc(x + lip + size + dots + 6, y + h / 2, 3, 0, 6.2832)
            c.set_source_rgb(*rgb(TONES['ágora']))
            c.fill()
        if open_ > .6:
            c.move_to(x + lip + 6 + size + dots + extra, y + h / 2 - t.get_pixel_size()[1] / 2)
            c.set_source_rgba(*self.ink(), (open_ - .6) / .4)
            PangoCairo.show_layout(c, t)
        self.hits.append((x, 0, w, y + h, 0, ''))         # hasta el borde: si no, al asomarse se escaparía del ratón
        if grow:
            self.hits.append((mid - big[0] / 2, y, *big, 'm', 'cierra'))
            if grow > .7:
                self.music.card(c, mid, y + h - 4)
        elif side:
            self.music.inside(c, x + w, y, side, h)
        if inside:
            c.pop_group_to_source()
            c.paint_with_alpha(min(1, (born - .6) / .35))
        if not grow or inside:
            c.restore()
        return y + h

    def ink(self):
        return (.95, .98, 1) if self.dark else (.08, .19, .24)

    def card(self, c, r, mid, y, now):
        r.setdefault('seen', now)
        grow = 1 if self.still else spring((now - r['seen']) / .36)
        if r['leaving']:
            grow = 0 if self.still else max(0, 1 - (now - r['leaving']) / .2)
        full, pad, s = WIDE, 12, 38
        room = full - pad * 2 - s - 11 - 18
        title = self.text(c, r['title'] or r['app'], 14, True, room)
        body = self.text(c, r['body'], 13, False, room, 3) if r['body'] else None
        source = self.text(c, r['app'], 11, True, room) if r['app'] and r['app'] != 'Ágora' and r['title'] and r['app'] != r['title'] else None
        high = sum(t.get_pixel_size()[1] + 1 for t in (source, title, body) if t)
        buttons = [b for b in r['actions'] if b[0] != 'default' and b[1]][:3]
        tall = max(s, high) + pad * 2 - 2 + (36 if buttons else 0) + (9 if r.get('value') is not None else 0)
        w, h = 34 + (full - 34) * grow, 14 + (tall - 14) * grow            # nace del punto de la cámara
        x = mid - w / 2
        color, show = r.get('color') or TONES['ágora'], max(0, min(1, (grow - .55) / .4))
        self.glass(c, x, y, w, h, min(h / 2, 20), color, min(1, grow * 3))
        self.hits.append((x, y, w, h, r['id'], ''))
        if show:
            c.save()
            rounded(c, x, y, w, h, min(h / 2, 20))
            c.clip()
            left = mid - full / 2 + pad
            top = y + pad - 1
            leaded(c, left, top, s, color, show)
            pix = r.get('image')
            if pix:
                Gdk.cairo_set_source_pixbuf(c, pix, left + (s - pix.get_width()) / 2, top + (s - pix.get_height()) / 2)
                c.paint_with_alpha(show)
            at = top + max(0, (s - high) / 2)
            for t, alpha in ((source, .72), (title, 1), (body, .86)):
                if t:
                    c.move_to(left + s + 11, at)
                    c.set_source_rgba(*self.ink(), alpha * show)
                    PangoCairo.show_layout(c, t)
                    at += t.get_pixel_size()[1] + 1
            foot = top + max(s, high)
            if r.get('value') is not None:
                rounded(c, left, foot + 5, full - pad * 2, 4, 2)
                c.set_source_rgba(*self.ink(), .16 * show)
                c.fill()
                rounded(c, left, foot + 5, max(4, (full - pad * 2) * r['value'] / 100), 4, 2)
                c.set_source_rgba(*rgb(color), show)
                c.fill()
                foot += 9
            each = (full - pad * 2 - 7 * (len(buttons) - 1)) / max(1, len(buttons))
            for k, (key, words) in enumerate(buttons):
                bx, by = left + k * (each + 7), foot + 9
                on = self.over == (r['id'], 'a' + key)
                rounded(c, bx, by, each, 28, 10)
                c.set_source_rgba(*rgb(color), (.55 if on else .28) * show)
                c.fill()
                t = self.text(c, words, 12.5, True, each - 12)
                c.move_to(bx + (each - t.get_pixel_size()[0]) / 2, by + 14 - t.get_pixel_size()[1] / 2)
                c.set_source_rgba(*self.ink(), show)
                PangoCairo.show_layout(c, t)
                self.hits.insert(0, (bx, by, each, 28, r['id'], 'a' + key))
            if self.over and self.over[0] == r['id']:
                xx, yy = mid + full / 2 - 19, y + 18
                c.set_source_rgba(*self.ink(), 1 if self.over[1] == 'x' else .6)
                c.set_line_width(1.8)
                for d in (1, -1):
                    c.move_to(xx - 4, yy - 4 * d)
                    c.line_to(xx + 4, yy + 4 * d)
                    c.stroke()
            self.hits.insert(0, (mid + full / 2 - 33, y + 4, 29, 29, r['id'], 'x'))
            c.restore()
        return h + GAP * min(1, grow)


def main():
    isla = Isla()
    def stop():
        if getattr(isla, 'pactl', None):
            isla.pactl.terminate()
        Gtk.main_quit()
        return False
    for number in (2, 15):
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, number, stop)      # con PRIORITY_HIGH, Gtk.main_quit() se queda bloqueado
    Gtk.main()
    return 0


if __name__ == '__main__':
    sys.exit(main())
