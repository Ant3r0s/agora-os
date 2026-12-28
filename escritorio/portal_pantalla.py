#!/usr/bin/env python3
"""Compartir pantalla: quién la pide y qué ve lo pregunta Ágora, en vidrio; capturarla la sigue haciendo KDE.

Está siempre encendido y es pequeño: sin ventanas ni Qt. El diálogo es permiso.py, que solo se abre para preguntar.
Hasta que la persona no acepta, a KDE no se le pide nada. Si algo falla por el camino, sale el diálogo de KDE, que pregunta igual.
"""
import json
import struct
import sys
from pathlib import Path

import gi

gi.require_version('Gio', '2.0')
from gi.repository import Gio, GLib  # noqa: E402

NAME, KDE, PLACE = 'org.freedesktop.impl.portal.desktop.nimbopantalla', 'org.freedesktop.impl.portal.desktop.kde', '/org/freedesktop/portal/desktop'
CAST, SESSION, REQUEST = ('org.freedesktop.impl.portal.' + x for x in ('ScreenCast', 'Session', 'Request'))
ASK = Path(__file__).with_name('permiso.py')
FACE = f'''<node><interface name="{CAST}">
<method name="CreateSession"><arg type="o" direction="in"/><arg type="o" direction="in"/><arg type="s" direction="in"/><arg type="a{{sv}}" direction="in"/><arg type="u" direction="out"/><arg type="a{{sv}}" direction="out"/></method>
<method name="SelectSources"><arg type="o" direction="in"/><arg type="o" direction="in"/><arg type="s" direction="in"/><arg type="a{{sv}}" direction="in"/><arg type="u" direction="out"/><arg type="a{{sv}}" direction="out"/></method>
<method name="Start"><arg type="o" direction="in"/><arg type="o" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="a{{sv}}" direction="in"/><arg type="u" direction="out"/><arg type="a{{sv}}" direction="out"/></method>
<property name="AvailableSourceTypes" type="u" access="read"/><property name="AvailableCursorModes" type="u" access="read"/><property name="version" type="u" access="read"/>
</interface><interface name="{SESSION}"><method name="Close"/><signal name="Closed"/><property name="version" type="u" access="read"/></interface>
<interface name="{REQUEST}"><method name="Close"/></interface></node>'''
KNOWN = {'AvailableSourceTypes': 7, 'AvailableCursorModes': 7, 'version': 6}
V, FOREVER = GLib.Variant, 2 ** 31 - 1
SPECIAL = {'Workspace', 'Region', 'Virtual'}


# ---------- lo que KDE guarda para no volver a preguntar: un QVariantMap escrito con QDataStream ----------
def _text(s):
    raw = s.encode('utf-16-be')
    return struct.pack('>I', len(raw)) + raw


WINDOWS = b'\0\1\0\0\0' + struct.pack('>I', 25) + b'QList<WindowRestoreInfo>\0'


def pack(outputs, windows):
    """outputs: ['0x0', '1366x0'] (la esquina de cada pantalla); windows: [(programa, título)]."""
    return (struct.pack('>I', 4) + _text('outputs') + struct.pack('>IBI', 9, 0, len(outputs)) + b''.join(struct.pack('>IB', 10, 0) + _text(o) for o in outputs)
            + _text('region') + struct.pack('>IBiiii', 19, 0, 0, 0, -1, -1) + _text('virtualSize') + struct.pack('>IBii', 21, 0, 1920, 1080)
            + _text('windows') + WINDOWS + struct.pack('>I', len(windows)) + b''.join(_text(a) + _text(t) for a, t in windows))


def unpack(raw):
    """(pantallas, ventanas), o None si no se entiende (otra versión de KDE)."""
    at = 0

    def take(form):
        nonlocal at
        got = struct.unpack_from('>' + form, raw, at)
        at += struct.calcsize('>' + form)
        return got if len(got) > 1 else got[0]

    def text():
        nonlocal at
        n = take('I')
        if n == 0xffffffff:
            return ''
        if at + n > len(raw):
            raise ValueError
        at += n
        return raw[at - n:at].decode('utf-16-be')
    try:
        found = {}
        for _ in range(take('I')):
            key, (kind, _null) = text(), take('IB')
            if key == 'outputs' and kind == 9:
                rows = []
                for _k in range(take('I')):
                    if take('IB')[0] != 10:
                        return None
                    rows.append(text())
                found[key] = rows
            elif key == 'windows' and kind == 65536:
                size = take('I')
                at += size
                found[key] = [(text(), text()) for _k in range(take('I'))]
            elif kind == 19:
                take('iiii')
            elif kind == 21:
                take('ii')
            else:
                return None
        return (found['outputs'], found['windows']) if at == len(raw) and len(found) == 2 else None
    except (struct.error, ValueError, KeyError):
        return None


def options(box):
    """Un a{sv} abierto por arriba, sin perder el tipo de lo de dentro."""
    return {box.get_child_value(k).get_child_value(0).get_string(): box.get_child_value(k).get_child_value(1).get_variant() for k in range(box.n_children())}


class Portal:
    def __init__(self, bus):
        self.bus, self.node, self.sessions, self.warned = bus, Gio.DBusNodeInfo.new_for_xml(FACE), {}, False
        bus.register_object(PLACE, self.node.interfaces[0], self.called, self.prop, None)
        bus.signal_subscribe(None, 'org.freedesktop.DBus', 'NameOwnerChanged', '/org/freedesktop/DBus', KDE, Gio.DBusSignalFlags.NONE, self.kde_gone)

    # ---------- KDE, detrás ----------
    def kde(self, method, args, done, face=CAST, path=PLACE):
        def came(bus, res):
            try:
                done(bus.call_finish(res))
            except GLib.Error as error:
                print('Pantalla:', method, error.message[:200], file=sys.stderr, flush=True)
                done(None)
        self.bus.call(KDE, path, face, method, args, None, Gio.DBusCallFlags.NONE, FOREVER, None, came)

    def prop(self, _bus, _who, _path, _face, name):
        try:
            got = self.bus.call_sync(KDE, PLACE, 'org.freedesktop.DBus.Properties', 'Get', V('(ss)', (CAST, name)), None, Gio.DBusCallFlags.NONE, 4000, None).unpack()[0]
        except GLib.Error:
            got = KNOWN[name]
        return V('u', min(got, KNOWN[name]))

    def kde_gone(self, _bus, _who, _path, _face, _sig, args):
        if not args.unpack()[2]:
            for path in list(self.sessions):
                self.ended(path)

    # ---------- sesiones ----------
    def called(self, _bus, _who, _path, _face, method, args, reply):
        session = args.get_child_value(1).get_string()
        answer = lambda got: reply.return_value(got if got is not None else V('(ua{sv})', (2, {})))  # noqa: E731
        if method == 'CreateSession':
            def made(got):
                if got is not None and got.unpack()[0] == 0:
                    self.open(session)
                answer(got)
            return self.kde(method, args, made)
        mine = self.sessions.get(session)
        if mine is None:                                 # es de un escritorio remoto, que lleva KDE: pasa tal cual
            return self.kde(method, args, answer)
        if method == 'SelectSources':                    # se guarda; a KDE se le dirá cuando la persona haya elegido
            mine['pide'] = options(args.get_child_value(3))
            return reply.return_value(V('(ua{sv})', (0, {})))
        return self.start(mine, session, args, answer)

    def open(self, path):
        row = self.sessions[path] = {'pide': {}, 'hijo': None}
        row['objeto'] = self.bus.register_object(path, self.node.interfaces[1], lambda *a: self.close(path, a[-1]), lambda *_: V('u', 1), None)
        row['oye'] = self.bus.signal_subscribe(KDE, SESSION, 'Closed', path, None, Gio.DBusSignalFlags.NONE, lambda *_: self.ended(path))

    def close(self, path, reply):
        self.drop(path)
        self.kde('Close', None, lambda _got: None, SESSION, path)
        reply.return_value(None)

    def ended(self, path):
        """La ha cortado KDE (por ejemplo, desde su aviso de «compartiendo»)."""
        if path in self.sessions:
            self.bus.emit_signal(None, path, SESSION, 'Closed', None)
            self.drop(path)

    def drop(self, path):
        row = self.sessions.pop(path, None)
        if row:
            self.bus.signal_unsubscribe(row['oye'])
            self.bus.unregister_object(row['objeto'])
            if row['hijo']:
                row['hijo'].force_exit()

    # ---------- preguntar ----------
    def start(self, mine, session, args, answer):
        handle, app, parent = args.get_child_value(0).get_string(), args.get_child_value(2).get_string(), args.get_child_value(3).get_string()
        wants = mine['pide']
        keep = wants['persist_mode'].get_uint32() if 'persist_mode' in wants else 0
        state = {'req': None, 'kde': False}

        def cancel(*a):
            if mine['hijo']:
                mine['hijo'].force_exit()
            if state['kde']:
                self.kde('Close', None, lambda _g: None, REQUEST, handle)
            a[-1].return_value(None)

        def finish(got):
            if state['req']:
                self.bus.unregister_object(state['req'])
                state['req'] = None
            answer(got)

        def go(restore=None, remember=True, chosen=False):
            """A KDE. Con lo elegido ya puesto no vuelve a preguntar."""
            more = dict(wants)
            if restore is not None:
                more['restore_data'], more['persist_mode'] = restore, V('u', 2)
            state['kde'] = True

            def picked(got):
                if got is None or got.unpack()[0] != 0:
                    return finish(got)
                return self.kde('Start', args, started)

            def started(got):
                if chosen and got is not None and got.unpack()[0] == 0:     # lo que se le devuelve al programa: el permiso guardado, solo si dijiste que sí
                    rows = options(got.get_child_value(1))
                    if not (remember and keep):
                        rows.pop('restore_data', None)
                    if 'persist_mode' in rows or keep:
                        rows['persist_mode'] = V('u', keep if remember else 0)
                    got = V('(ua{sv})', (0, rows))
                finish(got)
            self.kde('SelectSources', V('(oosa{sv})', (handle, session, app, more)), picked)

        state['req'] = self.bus.register_object(handle, self.node.interfaces[2], cancel, None, None)
        saved = self.saved(wants) if keep else None
        order = {'app': app, 'ventana': parent, 'tipos': wants['types'].get_uint32() if 'types' in wants else 1, 'varias': wants['multiple'].get_boolean() if 'multiple' in wants else False, 'recordar': bool(keep), 'guardado': saved}

        def told(text):
            mine['hijo'] = None
            if session not in self.sessions:
                return finish(V('(ua{sv})', (2, {})))
            try:
                said = json.loads(text)
                if said['que'] == 'si':
                    rows = [str(o) for o in said['pantallas']], [(str(a), str(t)) for a, t in said['ventanas']]
                    if not rows[0] and not rows[1]:
                        raise ValueError
                    return go(V('(suv)', ('KDE', 1, V('ay', pack(*rows)))), bool(said['recuerda']), True)
                if said['que'] == 'no':
                    return finish(V('(ua{sv})', (1, {})))
                if said['que'] == 'guardado':            # lo que ya permitiste, y sigue ahí
                    return go()
            except (ValueError, KeyError, TypeError):
                pass
            wants.pop('restore_data', None)
            self.front()
            return go()                                  # «otra cosa», o el diálogo no ha podido salir: pregunta KDE
        self.ask(mine, order, told)

    @staticmethod
    def saved(wants):
        box = wants.get('restore_data')
        if box is None:
            return None
        try:
            vendor, version, _ = box.unpack()
            rows = unpack(bytes(box.get_child_value(2).get_variant().unpack())) if (vendor, version) == ('KDE', 1) else None
        except (TypeError, ValueError):
            return None
        return {'pantallas': rows[0], 'ventanas': rows[1]} if rows else None

    @staticmethod
    def front():
        try:
            Gio.Subprocess.new(['/usr/bin/python', str(ASK), '--delante'], Gio.SubprocessFlags.NONE)
        except GLib.Error:
            pass

    def ask(self, mine, order, told):
        def came(child, res):
            try:
                _ok, text, _err = child.communicate_utf8_finish(res)
            except GLib.Error:
                text = ''
            told((text or '').strip().rsplit('\n', 1)[-1])
        try:
            child = mine['hijo'] = Gio.Subprocess.new(['/usr/bin/python', str(ASK)], Gio.SubprocessFlags.STDIN_PIPE | Gio.SubprocessFlags.STDOUT_PIPE)
            child.communicate_utf8_async(json.dumps(order), None, came)
        except GLib.Error as error:
            print('Pantalla:', error.message, file=sys.stderr, flush=True)
            told('')


def main():
    loop = GLib.MainLoop()
    keep = []
    Gio.bus_own_name(Gio.BusType.SESSION, NAME, Gio.BusNameOwnerFlags.NONE, lambda bus, _n: keep.append(Portal(bus)), None, lambda *_: loop.quit())
    loop.run()


if __name__ == '__main__':
    main()
