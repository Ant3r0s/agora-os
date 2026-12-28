"""El Bluetooth, hablando con BlueZ. Emparejar lo confirma el asistente de KDE, que enseña el código si lo hay."""
import re
import subprocess

from gi.repository import Gio, GLib

BLUEZ, DEVICE, ADAPTER = 'org.bluez', 'org.bluez.Device1', 'org.bluez.Adapter1'
KINDS = {'audio-headset': 'Auriculares', 'audio-headphones': 'Auriculares', 'audio-card': 'Altavoz', 'input-mouse': 'Ratón', 'input-keyboard': 'Teclado', 'phone': 'Móvil',
         'input-gaming': 'Mando', 'computer': 'Ordenador', 'input-tablet': 'Tableta', 'video-display': 'Pantalla', 'camera-photo': 'Cámara'}
WHY = (('connection-refused', 'Ha dicho que no. Ponlo en modo de emparejar y prueba otra vez.'), ('page-timeout', 'No contesta. Enciéndelo y acércalo.'), ('Timeout', 'No contesta. Enciéndelo y acércalo.'),
       ('AuthenticationFailed', 'No ha aceptado el emparejamiento. Olvídalo y empieza de nuevo.'), ('AuthenticationCanceled', 'Se ha cancelado.'), ('AuthenticationRejected', 'El aparato lo ha rechazado.'),
       ('NotReady', 'El Bluetooth está apagado.'), ('profile-unavailable', 'Está emparejado, pero no ofrece nada que este PC sepa usar.'), ('InProgress', 'Ya se está intentando. Espera un momento.'),
       ('AlreadyExists', 'Ya estaba emparejado.'), ('ServiceUnknown', 'El servicio de Bluetooth no está en marcha.'))


class Problema(Exception):
    """Con la frase que se le enseña a quien lo usa."""


def why(error):
    text = str(error)
    return next((said for key, said in WHY if key in text), 'No ha podido ser. Apaga y enciende el aparato, y prueba otra vez.')


def call(path, interface, method, args=None, wait=5):
    try:
        out = Gio.bus_get_sync(Gio.BusType.SYSTEM).call_sync(BLUEZ, path, interface, method, args, None, Gio.DBusCallFlags.NONE, wait * 1000, None)
        return out.unpack() if out else ()
    except GLib.Error as error:
        raise Problema(why(error)) from error


def put(path, interface, key, value):
    call(path, 'org.freedesktop.DBus.Properties', 'Set', GLib.Variant('(ssv)', (interface, key, value)))


def read(objects):
    """Lo que devuelve BlueZ, ordenado: lo conectado, lo tuyo y lo que hay cerca con nombre."""
    adapter = next(((p, i[ADAPTER]) for p, i in sorted(objects.items()) if ADAPTER in i), None)
    if adapter is None:
        return {'path': '', 'on': False, 'looking': False, 'rows': [], 'unnamed': 0}
    rows, unnamed = [], 0
    for path, faces in objects.items():
        d = faces.get(DEVICE)
        if not d:
            continue
        mine = bool(d.get('Paired'))
        if not mine and not d.get('Name'):
            unnamed += 1
            continue
        rows.append({'path': path, 'name': str(d.get('Alias') or d.get('Name') or d.get('Address')), 'kind': KINDS.get(d.get('Icon'), 'Aparato'), 'mine': mine, 'on': bool(d.get('Connected')),
                     'battery': faces.get('org.bluez.Battery1', {}).get('Percentage'), 'near': d.get('RSSI')})
    rows.sort(key=lambda r: (not r['on'], not r['mine'], -(r['near'] or -200), r['name']))
    return {'path': adapter[0], 'on': bool(adapter[1].get('Powered')), 'looking': bool(adapter[1].get('Discovering')), 'rows': rows, 'unnamed': unnamed}


def died(lines):
    """¿Está colgado algún controlador USB? Manda lo último que dijo el núcleo de cada uno."""
    last = {}
    for line in lines:
        found = re.match(r'xhci_hcd (\S+): .*(HC died|new USB bus registered)', line)
        if found:
            last[found[1]] = found[2]
    return 'HC died' in last.values()


def fallen():
    try:
        return died(subprocess.run(['journalctl', '-k', '-b', '-o', 'cat', '--no-pager', '-g', 'HC died|new USB bus registered'], capture_output=True, text=True, timeout=6).stdout.splitlines())
    except (OSError, subprocess.SubprocessError):
        return False


FALLEN = 'Se ha colgado el controlador USB del portátil, y de él cuelgan la cámara y el Bluetooth. No están rotos: vuelven al reiniciar el PC.'


def state():
    return read(call('/', 'org.freedesktop.DBus.ObjectManager', 'GetManagedObjects')[0])


KDEC = 'org.kde.kdeconnect'


def phones():
    """Los móviles enlazados con KDE Connect. Van por la wifi, no por Bluetooth."""
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION)

        def ask(path, interface, method, args=None):
            return bus.call_sync(KDEC, path, interface, method, args, None, Gio.DBusCallFlags.NO_AUTO_START, 2000, None).unpack()[0]
        rows = []
        for key in ask('/modules/kdeconnect', KDEC + '.daemon', 'devices', GLib.Variant('(bb)', (False, True))):
            path = '/modules/kdeconnect/devices/' + key
            d = ask(path, 'org.freedesktop.DBus.Properties', 'GetAll', GLib.Variant('(s)', (KDEC + '.device',)))
            row = {'path': path, 'name': str(d.get('name') or 'Móvil'), 'on': bool(d.get('isReachable')), 'battery': None}
            if row['on']:
                try:
                    charge = ask(path + '/battery', 'org.freedesktop.DBus.Properties', 'Get', GLib.Variant('(ss)', (KDEC + '.device.battery', 'charge')))
                    row['battery'] = charge if 0 <= charge <= 100 else None
                except GLib.Error:
                    pass
            rows.append(row)
        return rows
    except GLib.Error:
        return []


def _phone(path, method, back=None):
    try:
        got = Gio.bus_get_sync(Gio.BusType.SESSION).call_sync(KDEC, path, KDEC + '.device', method, None, None, Gio.DBusCallFlags.NO_AUTO_START, 4000, None).unpack()
        return got[0] if got else back
    except GLib.Error as error:
        raise Problema('El móvil no contesta. Mira que esté en la misma wifi y con KDE Connect abierto.') from error


def new_phones():
    """Móviles de la misma wifi con KDE Connect abierto y aún sin enlazar. 'pide': es él quien quiere enlazarse. 'codigo': el que tiene que salir igual en los dos."""
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION)

        def ask(path, face, method, args=None):
            return bus.call_sync(KDEC, path, face, method, args, None, Gio.DBusCallFlags.NO_AUTO_START, 2000, None).unpack()[0]
        rows = []
        for key in ask('/modules/kdeconnect', KDEC + '.daemon', 'devices', GLib.Variant('(bb)', (True, False))):
            path = '/modules/kdeconnect/devices/' + key
            d = ask(path, 'org.freedesktop.DBus.Properties', 'GetAll', GLib.Variant('(s)', (KDEC + '.device',)))
            if not d.get('isPaired'):
                waits = bool(d.get('isPairRequested') or d.get('isPairRequestedByPeer'))
                rows.append({'path': path, 'name': str(d.get('name') or 'Móvil'), 'pide': bool(d.get('isPairRequestedByPeer')), 'espera': waits, 'codigo': str(d.get('verificationKey') or '') if waits else ''})
        return rows
    except GLib.Error:
        return []


def phone_join(path, asked=False):
    _phone(path, 'acceptPairing' if asked else 'requestPairing')


def phone_stop(path):
    _phone(path, 'cancelPairing')


def phone_forget(path):
    _phone(path, 'unpair')


def ring(path):
    try:
        Gio.bus_get_sync(Gio.BusType.SESSION).call_sync(KDEC, path + '/findmyphone', KDEC + '.device.findmyphone', 'ring', None, None, Gio.DBusCallFlags.NO_AUTO_START, 4000, None)
    except GLib.Error as error:
        raise Problema('El móvil no contesta. Mira que esté en la misma wifi y con KDE Connect abierto.') from error


def power(adapter, on):
    put(adapter, ADAPTER, 'Powered', GLib.Variant('b', on))


def look(adapter, on):
    call(adapter, ADAPTER, 'StartDiscovery' if on else 'StopDiscovery')


def join(path, mine):
    """Empareja si hace falta, se fía de él para que vuelva solo, y conecta."""
    if not mine:
        call(path, DEVICE, 'Pair', wait=50)
        put(path, DEVICE, 'Trusted', GLib.Variant('b', True))
    call(path, DEVICE, 'Connect', wait=30)


def leave(path):
    call(path, DEVICE, 'Disconnect', wait=10)


def forget(adapter, path):
    call(adapter, ADAPTER, 'RemoveDevice', GLib.Variant('(o)', (path,)))
