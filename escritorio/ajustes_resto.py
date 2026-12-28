"""Los ajustes que hasta ahora se abrían en ventanas de KDE: permisos dados a los programas, carpetas, hora, lápices y datos técnicos.

Cada función hace lo que dice o lanza ValueError con una frase que se puede enseñar. Lo que pide administrador lo pregunta el sistema, no Ágora."""
import re
from pathlib import Path

from ajustes_motor import HOME, config, have, out
from equipo_motor import KWIN, MICE, MOUSE, _prop, put

STORE = ('org.freedesktop.impl.portal.PermissionStore', '/org/freedesktop/impl/portal/PermissionStore', 'org.freedesktop.impl.portal.PermissionStore')
# tabla del sistema: lo que deja hacer
GRANTS = {'screencast': 'Ver tu pantalla sin preguntar', 'remote-desktop': 'Manejar tu ratón y tu teclado', 'screenshot': 'Hacer capturas de tu pantalla', 'location': 'Saber dónde estás', 'devices': 'Usar la cámara o el micrófono',
          'background': 'Seguir en marcha sin ventana', 'notifications': 'Mandarte avisos', 'kde-authorized': 'Pantalla o teclado, con permiso fijo'}


# ---------- permisos ----------
def _store(method, kind, *args):
    from gi.repository import Gio, GLib
    try:
        return Gio.bus_get_sync(Gio.BusType.SESSION).call_sync(*STORE, method, GLib.Variant(kind, args), None, 0, 4000, None).unpack()
    except GLib.Error as error:
        if method == 'Lookup' or method == 'List':
            return None
        raise ValueError('No se ha podido quitar ese permiso.') from error


def app_name(app):
    from gi.repository import Gio
    try:
        return Gio.DesktopAppInfo.new(app + '.desktop').get_name()
    except (TypeError, AttributeError):
        return app or 'Un programa que no dijo su nombre'


def permits():
    """Lo que dejaste hacer a cada programa. [{'tabla', 'id', 'app', 'nombre', 'que'}]"""
    rows = []
    for table, what in GRANTS.items():
        for key in (_store('List', '(s)', table) or ([],))[0]:
            for app, given in ((_store('Lookup', '(ss)', table, key) or ({},))[0]).items():
                if not (set(given) & {'no', 'NO'}):
                    rows.append({'tabla': table, 'id': key, 'app': app, 'nombre': app_name(app), 'que': what})
    return sorted(rows, key=lambda r: (r['nombre'].casefold(), r['que']))


def permit_drop(r):
    _store('DeletePermission', '(sss)', r['tabla'], r['id'], r['app'])


# ---------- carpetas ----------
PLACES = (('DESKTOP', 'Escritorio'), ('DOWNLOAD', 'Descargas'), ('DOCUMENTS', 'Documentos'), ('PICTURES', 'Imágenes'), ('VIDEOS', 'Vídeos'), ('MUSIC', 'Música'))


def folders():
    return [{'clave': key, 'nombre': name, 'ruta': out('xdg-user-dir', key).strip()} for key, name in PLACES]


def folder_set(key, path):
    path = Path(path)
    if key not in dict(PLACES) or not path.is_absolute() or not path.is_dir():
        raise ValueError('Esa carpeta no existe.')
    if path == HOME:
        raise ValueError('Tu carpeta personal no puede ser también esa. Elige una de dentro.')
    out('xdg-user-dirs-update', '--set', key, path, check=True)


SCORE = ('kactivitymanagerd-pluginsrc', 'Plugin-org.kde.ActivityManager.Resources.Scoring', 'what-to-remember')


def recents():
    return config(*SCORE, '0') != '2'


def recents_set(on):
    put(*SCORE, '0' if on else '2')
    put('kdeglobals', 'RecentDocuments', 'UseRecent', bool(on))


# ---------- la hora ----------
def clock():
    rows = dict(x.split('=', 1) for x in out('timedatectl', 'show').splitlines() if '=' in x)
    return {'zona': rows.get('Timezone', ''), 'sola': rows.get('NTP') == 'yes', 'zonas': out('timedatectl', 'list-timezones').split()}


def zone_name(zone):
    return zone.replace('_', ' ').replace('/', ', ')


def zone_set(zone):
    if zone not in out('timedatectl', 'list-timezones').split():
        raise ValueError('Esa zona no está en la lista.')
    out('timedatectl', 'set-timezone', zone, timeout=90, check=True)


def ntp_set(on):
    out('timedatectl', 'set-ntp', 'true' if on else 'false', timeout=90, check=True)


# ---------- al entrar ----------
ENTRIES = (('emptySession', 'Con el escritorio vacío'), ('restorePreviousLogout', 'Con los programas que tenía abiertos'))


def entry():
    return config('ksmserverrc', 'General', 'loginMode', 'restorePreviousLogout')


def entry_set(value):
    if value in dict(ENTRIES):
        put('ksmserverrc', 'General', 'loginMode', value)


def remote():
    """Si se puede entrar en este equipo desde otro con el escritorio remoto del sistema."""
    return out('systemctl', '--user', 'is-active', 'app-org.kde.krdpserver.service').strip() == 'active'


def remote_off():
    out('systemctl', '--user', 'disable', '--now', 'app-org.kde.krdpserver.service', check=True)


# ---------- lápices, pantallas que se tocan y Thunderbolt ----------
def pens():
    rows = []
    for path in sorted(set(re.findall(MICE + r'/event\d+', out('busctl', '--user', 'tree', KWIN)))):
        kind = 'Pantalla táctil' if _prop(path, 'touch') is True else 'Tableta de dibujo' if _prop(path, 'tabletTool') is True else ''
        if kind and 'virtual' not in str(_prop(path, 'name')).lower():
            rows.append({'id': path, 'nombre': _prop(path, 'name'), 'clase': kind, 'pantalla': _prop(path, 'outputName') or '', 'zurdo': _prop(path, 'leftHanded') is True, 'on': _prop(path, 'enabled') is not False})
    return rows


def pen_set(path, what, value):
    name, kind = {'pantalla': ('outputName', 's'), 'zurdo': ('leftHanded', 'b'), 'on': ('enabled', 'b')}[what]
    if not re.fullmatch(MICE + r'/event\d+', path):
        raise ValueError('Ese aparato ya no está.')
    out('busctl', '--user', 'set-property', KWIN, path, MOUSE, name, kind, '--', value if kind == 's' else str(bool(value)).lower(), check=True)


def bolts():
    """Aparatos Thunderbolt conectados. [{'id', 'nombre', 'on'}]"""
    here = Path('/sys/bus/thunderbolt/devices')
    if not have('boltctl') or not here.is_dir() or not any(here.iterdir()):
        return []
    rows = []
    for x in out('boltctl', 'list').split('\n ● ')[1:]:
        ident = re.search(r'uuid:\s+(\S+)', x)
        if ident:
            rows.append({'id': ident[1], 'nombre': x.splitlines()[0].strip(), 'on': bool(re.search(r'status:\s+authorized', x))})
    return rows


def bolt_allow(ident):
    out('boltctl', 'enroll', ident, timeout=90, check=True)


# ---------- información técnica ----------
FACTS = (('Procesador', ('lscpu',)), ('Memoria', ('free', '-h')), ('Discos y particiones', ('lsblk', '-o', 'NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS,MODEL')), ('Aparatos USB', ('lsusb',)), ('Piezas de dentro (PCI)', ('lspci',)),
         ('Temperaturas y ventiladores', ('sensors',)), ('Red', ('ip', '-brief', 'address')), ('Sonido', ('pactl', 'list', 'short')), ('Pantallas', ('kscreen-doctor', '-o')), ('Gráfica: Vulkan', ('vulkaninfo', '--summary')),
         ('Gráfica: OpenGL', ('eglinfo', '-B')), ('Gráfica: vídeo acelerado', ('vainfo',)), ('Gráfica: OpenCL', ('clinfo', '-l')), ('Ventanas (Wayland)', ('wayland-info',)), ('Ventanas (KWin)', ('qdbus6', KWIN, '/KWin', 'supportInformation')),
         ('Interrupciones', ('cat', '/proc/interrupts')), ('Protección del firmware', ('fwupdmgr', 'security', '--no-unreported-check')))


def facts():
    return [name for name, order in FACTS if have(order[0])]


def fact(name):
    text = out(*dict(FACTS)[name], timeout=20)
    return re.sub(r'\x1b\[[0-9;]*m', '', text).strip()[:60000] or 'No ha contestado nada.'
