"""Ratón y teclado desde el móvil, por el portal de control remoto de KDE. KDE pregunta la primera vez y avisa mientras está activo.

No escribe en terminales, gestores de claves ni ventanas de permisos.
"""
import json
import threading
import time
from pathlib import Path

import nimbo_permisos as policy

TOKEN = Path.home() / '.config/nimbo/raton.json'
BUS, PATH, REMOTE = 'org.freedesktop.portal.Desktop', '/org/freedesktop/portal/desktop', 'org.freedesktop.portal.RemoteDesktop'
SPECIAL = {'intro': 0xff0d, 'borrar': 0xff08, 'escape': 0xff1b, 'tab': 0xff09, 'izquierda': 0xff51, 'arriba': 0xff52, 'derecha': 0xff53, 'abajo': 0xff54, 'espacio': 0x20}
BUTTON = {'izquierdo': 0x110, 'derecho': 0x111, 'central': 0x112}
IDLE = 600


def keysym(char):
    code = ord(char)
    return 0xff0d if char == '\n' else 0xff09 if char == '\t' else code if 0x20 <= code <= 0x7e or 0xa0 <= code <= 0xff else 0x1000000 | code


def steps(data):
    """Valida una tanda de gestos del móvil y la convierte en llamadas al portal."""
    out = []
    for move in list(data)[:40]:
        kind = move.get('t')
        if kind == 'mueve':
            out.append(('NotifyPointerMotion', '(oa{sv}dd)', (max(-600., min(600., float(move['x']))), max(-600., min(600., float(move['y']))))))
        elif kind == 'rueda':
            out.append(('NotifyPointerAxis', '(oa{sv}dd)', (0., max(-300., min(300., float(move['y']))))))
        elif kind == 'clic':
            code = BUTTON[move.get('b', 'izquierdo')]
            for _ in range(2 if move.get('doble') else 1):
                out += [('NotifyPointerButton', '(oa{sv}iu)', (code, 1)), ('NotifyPointerButton', '(oa{sv}iu)', (code, 0))]
        elif kind == 'arrastra':
            out.append(('NotifyPointerButton', '(oa{sv}iu)', (BUTTON['izquierdo'], 1 if move['on'] else 0)))
        elif kind == 'tecla':
            out += [('NotifyKeyboardKeysym', '(oa{sv}iu)', (SPECIAL[move['k']], 1)), ('NotifyKeyboardKeysym', '(oa{sv}iu)', (SPECIAL[move['k']], 0))]
        elif kind == 'texto':
            for char in str(move['v'])[:300]:
                out += [('NotifyKeyboardKeysym', '(oa{sv}iu)', (keysym(char), 1)), ('NotifyKeyboardKeysym', '(oa{sv}iu)', (keysym(char), 0))]
        else:
            raise ValueError('Gesto no disponible')
    return out


class Mouse:
    def __init__(self):
        self.lock, self.session, self.bus, self.used, self.checked = threading.Lock(), None, None, 0.0, (0.0, False)

    def call(self, method, kind, args, timeout=3000):
        from gi.repository import GLib
        return self.bus.call_sync(BUS, PATH, REMOTE, method, GLib.Variant(kind, args), None, 0, timeout)

    def request(self, method, kind, args, options, wait):
        """Los portales contestan con una señal, no con el resultado de la llamada."""
        import uuid

        from gi.repository import Gio, GLib
        token = 'nimbo' + uuid.uuid4().hex
        me = self.bus.get_unique_name()[1:].replace('.', '_')
        path, context, box = f'/org/freedesktop/portal/desktop/request/{me}/{token}', GLib.MainContext.new(), []
        context.push_thread_default()
        try:
            loop = GLib.MainLoop.new(context, False)
            mark = self.bus.signal_subscribe(BUS, 'org.freedesktop.portal.Request', 'Response', path, None, Gio.DBusSignalFlags.NONE, lambda *a: (box.append(a[5].unpack()), loop.quit()))
            self.call(method, kind, (*args, {**options, 'handle_token': GLib.Variant('s', token)}))
            timer = GLib.timeout_source_new(wait * 1000)
            timer.set_callback(lambda *_: loop.quit())
            timer.attach(context)
            loop.run()
            timer.destroy()
            self.bus.signal_unsubscribe(mark)
        finally:
            context.pop_thread_default()
        if not box or box[0][0]:
            raise RuntimeError('Acepta el control remoto en la ventana que ha abierto KDE en el PC')
        return box[0][1]

    def start(self):
        from gi.repository import Gio, GLib
        policy.require('pantalla', 'Ratón desde el móvil')
        self.bus = Gio.DBusConnection.new_for_address_sync(Gio.dbus_address_get_for_bus_sync(Gio.BusType.SESSION), Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION, None, None)
        session = self.request('CreateSession', '(a{sv})', (), {'session_handle_token': GLib.Variant('s', 'nimbo' + str(time.time_ns()))}, 10)['session_handle']
        options = {'types': GLib.Variant('u', 3), 'persist_mode': GLib.Variant('u', 2)}
        try:
            options['restore_token'] = GLib.Variant('s', json.loads(TOKEN.read_text())['token'])
        except (OSError, ValueError, KeyError, TypeError):
            pass
        self.request('SelectDevices', '(oa{sv})', (session,), options, 10)
        got = self.request('Start', '(osa{sv})', (session, ''), {}, 60)
        if got.get('restore_token'):
            policy._atomic(TOKEN, {'token': got['restore_token']})
        self.session = session

    def do(self, moves):
        todo = steps(moves)
        with self.lock:
            if self.session is None or time.monotonic() - self.used > IDLE:
                self.stop()
                self.start()
            if any(m.startswith('NotifyKeyboard') for m, _, _ in todo):
                self.writable()
            self.used = time.monotonic()
            try:
                for method, kind, args in todo:
                    self.call(method, kind, (self.session, {}, *args))
            except Exception:
                self.stop()
                raise RuntimeError('KDE ha cortado el control. Vuelve a intentarlo.') from None
        return True

    def paste(self):
        """Ctrl+V en la ventana activa, para poner en su sitio un texto que la persona ha pedido cambiar."""
        ctrl, v = 0xffe3, 0x76
        with self.lock:
            if self.session is None or time.monotonic() - self.used > IDLE:
                self.stop()
                self.start()
            self.checked = 0.0, False
            self.writable()
            self.used = time.monotonic()
            try:
                self.call('NotifyKeyboardKeysym', '(oa{sv}iu)', (self.session, {}, ctrl, 1))
                try:
                    for down in (1, 0):
                        self.call('NotifyKeyboardKeysym', '(oa{sv}iu)', (self.session, {}, v, down))
                finally:                                 # que Ctrl no se quede pulsada
                    self.call('NotifyKeyboardKeysym', '(oa{sv}iu)', (self.session, {}, ctrl, 0))
            except Exception:
                self.stop()
                raise RuntimeError('KDE ha cortado el control') from None

    def writable(self):
        now = time.monotonic()
        if now - self.checked[0] > 2:
            from piloto import focus_id
            try:
                focus_id()
                self.checked = now, True
            except RuntimeError:
                self.checked = now, False
        if not self.checked[1]:
            raise RuntimeError('No escribo en esa ventana: es una terminal, pide claves o está a pantalla completa')

    def stop(self):
        bus, self.bus, self.session = self.bus, None, None
        if bus is not None:
            try:
                bus.close_sync()                  # al cerrar la conexión KDE termina la sesión
            except Exception:
                pass
