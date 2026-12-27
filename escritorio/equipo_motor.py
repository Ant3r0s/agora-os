"""Lo que faltaba en Ajustes para no salir a KDE: ratón y teclado, dónde está cada pantalla, horarios, suspender, VPN, proxy, letra, idioma y tu cuenta.

Como ajustes_motor: cada función hace lo que dice o lanza ValueError con una frase que se puede enseñar. Nada pide permisos de administrador."""
import re
from pathlib import Path

from ajustes_motor import CONF, HOME, config, have, kwin, out, write

KWIN, MICE, MOUSE = 'org.kde.KWin', '/org/kde/KWin/InputDevice', 'org.kde.KWin.InputDevice'


def put(file, group, key, value):
    """Como write, pero avisando a los programas que lo están mirando."""
    kind = ['--type', 'bool'] if isinstance(value, bool) else []
    out('kwriteconfig6', '--notify', '--file', file, *(x for g in group.split('/') for x in ('--group', g)), '--key', key, *kind, str(value).lower() if isinstance(value, bool) else value, check=True)


# ---------- ratón y panel táctil ----------
def _prop(path, name):
    kind, _, value = out('busctl', '--user', 'get-property', KWIN, path, MOUSE, name).strip().partition(' ')
    return value == 'true' if kind == 'b' else float(value) if kind == 'd' and value else value.strip('"')


def pointers():
    """Ratones y paneles táctiles de verdad. [{'id','nombre','panel','velocidad','natural','toque','escribiendo','zurdo','rueda'}]"""
    rows = []
    for path in sorted(set(re.findall(MICE + r'/event\d+', out('busctl', '--user', 'tree', KWIN)))):
        if not _prop(path, 'pointer') or not _prop(path, 'supportsPointerAcceleration') or 'virtual' in _prop(path, 'name'):
            continue
        pad = _prop(path, 'touchpad')
        rows.append({'id': path, 'nombre': _prop(path, 'name'), 'panel': pad, 'velocidad': round((_prop(path, 'pointerAcceleration') + 1) * 50), 'natural': _prop(path, 'naturalScroll'), 'toque': _prop(path, 'tapToClick'),
                     'escribiendo': _prop(path, 'disableWhileTyping'), 'zurdo': _prop(path, 'leftHanded'), 'rueda': _prop(path, 'scrollFactor'), 'on': _prop(path, 'enabled')})
    twin = {r['nombre'].removesuffix('Touchpad').strip() for r in rows if r['panel']}
    return sorted((r for r in rows if r['panel'] or r['nombre'].removesuffix('Mouse').strip() not in twin), key=lambda r: r['panel'])   # un panel táctil se anuncia también como ratón


POINTER = {'velocidad': ('pointerAcceleration', 'd', lambda v: max(-1, min(1, int(v) / 50 - 1))), 'natural': ('naturalScroll', 'b', bool), 'toque': ('tapToClick', 'b', bool), 'escribiendo': ('disableWhileTyping', 'b', bool),
           'zurdo': ('leftHanded', 'b', bool), 'rueda': ('scrollFactor', 'd', lambda v: max(.1, min(10, float(v))))}


def pointer_set(path, what, value):
    if not re.fullmatch(MICE + r'/event\d+', path) or what not in POINTER:
        raise ValueError('Ese aparato ya no está.')
    name, kind, turn = POINTER[what]
    value = turn(value)
    out('busctl', '--user', 'set-property', KWIN, path, MOUSE, name, kind, '--', str(value).lower() if kind == 'b' else f'{value:.2f}', check=True)


# ---------- teclado ----------
LAYOUTS = (('es', 'Español'), ('latam', 'Español de Latinoamérica'), ('us', 'Inglés de Estados Unidos'), ('gb', 'Inglés británico'), ('fr', 'Francés'), ('de', 'Alemán'), ('it', 'Italiano'), ('pt', 'Portugués'), ('br', 'Portugués de Brasil'))


def keyboard():
    listed = [x for x in config('kxkbrc', 'Layout', 'LayoutList').split(',') if x] if config('kxkbrc', 'Layout', 'Use') == 'true' else []
    if not listed:
        found = re.search(r'X11 Layout: (\S+)', out('localectl', 'status'))
        listed = found[1].split(',') if found else []
    number = lambda key, base: float(config('kcminputrc', 'Keyboard', key, str(base)) or base)
    return {'idioma': listed[0] if listed else '', 'espera': round(number('RepeatDelay', 600)), 'ritmo': round(number('RepeatRate', 25)), 'numeros': int(number('NumLock', 2)),
            'fijas': config('kaccessrc', 'Keyboard', 'StickyKeys') == 'true', 'lentas': config('kaccessrc', 'Keyboard', 'SlowKeys') == 'true', 'rebote': config('kaccessrc', 'Keyboard', 'BounceKeys') == 'true'}


def layout_set(key):
    if key not in dict(LAYOUTS):
        raise ValueError('Ese teclado no está en la lista.')
    was = [x for x in config('kxkbrc', 'Layout', 'LayoutList').split(',') if x and x != key]
    put('kxkbrc', 'Layout', 'LayoutList', ','.join([key, *was][:4]))
    put('kxkbrc', 'Layout', 'Use', True)
    out('busctl', '--user', 'emit', '/Layouts', 'org.kde.keyboard', 'reloadConfig')


KEYS = {'espera': ('kcminputrc', 'RepeatDelay', int), 'ritmo': ('kcminputrc', 'RepeatRate', int), 'numeros': ('kcminputrc', 'NumLock', int),
        'fijas': ('kaccessrc', 'StickyKeys', bool), 'lentas': ('kaccessrc', 'SlowKeys', bool), 'rebote': ('kaccessrc', 'BounceKeys', bool)}


def key_set(what, value):
    file, key, kind = KEYS[what]
    put(file, 'Keyboard', key, kind(value))
    kwin()


def pads():
    """Los mandos de juego que hay enchufados."""
    names, name = [], ''
    try:
        lines = Path('/proc/bus/input/devices').read_text().splitlines()
    except OSError:
        return []
    for x in lines:
        if x.startswith('N: Name='):
            name = x[8:].strip('"')
        elif x.startswith('H: Handlers=') and re.search(r'\bjs\d', x):
            names.append(name)
    return names


# ---------- pantallas ----------
def places():
    """Dónde está cada pantalla. [{'id','x','y','w','h','principal','on'}]"""
    import json
    try:
        rows = json.loads(out('kscreen-doctor', '-j') or '{}').get('outputs', [])
    except ValueError:
        return []
    done = []
    for o in rows:
        if not o.get('connected') or not o.get('enabled'):
            continue
        size, scale = o.get('size') or {}, o.get('scale') or 1
        done.append({'id': o['name'], 'x': (o.get('pos') or {}).get('x', 0), 'y': (o.get('pos') or {}).get('y', 0), 'w': round(size.get('width', 0) / scale), 'h': round(size.get('height', 0) / scale), 'principal': o.get('priority') == 1})
    return done


def snap(rows, moved, reach=90):
    """Deja la pantalla que se ha movido pegada a otra, sin hueco ni encima, y todo empezando en 0. rows: [{'id','x','y','w','h'}]"""
    rows = [dict(r) for r in rows]
    a = next(r for r in rows if r['id'] == moved)
    rest = [r for r in rows if r is not a]
    if rest:
        options = []
        for b in rest:
            along = lambda p, q, size, other: next((v for v in (q, q + other - size, q + (other - size) // 2) if abs(p - v) <= reach), max(q - size + 60, min(p, q + other - 60)))
            for x in (b['x'] - a['w'], b['x'] + b['w']):
                options.append((x, along(a['y'], b['y'], a['h'], b['h'])))
            for y in (b['y'] - a['h'], b['y'] + b['h']):
                options.append((along(a['x'], b['x'], a['w'], b['w']), y))
        clear = [(x, y) for x, y in options if not any(x < b['x'] + b['w'] and b['x'] < x + a['w'] and y < b['y'] + b['h'] and b['y'] < y + a['h'] for b in rest)]
        a['x'], a['y'] = min(clear or options, key=lambda q: (q[0] - a['x']) ** 2 + (q[1] - a['y']) ** 2)
    left, top = min(r['x'] for r in rows), min(r['y'] for r in rows)
    for r in rows:
        r['x'], r['y'] = round(r['x'] - left), round(r['y'] - top)
    return rows


def places_set(rows, main=''):
    """Coloca las pantallas y devuelve cómo estaban."""
    was = places()
    if {r['id'] for r in rows} != {r['id'] for r in was}:
        raise ValueError('Las pantallas han cambiado mientras tanto.')
    order = sorted(rows, key=lambda r: r['id'] != main) if main else []
    out('kscreen-doctor', *(f"output.{r['id']}.position.{int(r['x'])},{int(r['y'])}" for r in rows), *(f"output.{r['id']}.priority.{k + 1}" for k, r in enumerate(order)), check=True)
    return was


def night():
    """La luz nocturna: si está, cuándo y cuánto."""
    clock = lambda key, base: (config('knighttimerc', 'Times', key, base) or base)[:5]
    return {'on': config('kwinrc', 'NightColor', 'Active') == 'true', 'calor': int(config('kwinrc', 'NightColor', 'NightTemperature', '4500') or 4500),
            'cuando': 'siempre' if config('kwinrc', 'NightColor', 'Mode') == 'Constant' else 'horas' if config('knighttimerc', 'General', 'Source') == 'Times' else 'sol', 'desde': clock('SunsetStart', '18:00'), 'hasta': clock('SunriseStart', '06:00')}


def night_set(**what):
    if 'on' in what:
        put('kwinrc', 'NightColor', 'Active', bool(what['on']))
    if 'calor' in what:
        put('kwinrc', 'NightColor', 'NightTemperature', max(1500, min(6500, int(what['calor']))))
    if 'cuando' in what:
        put('kwinrc', 'NightColor', 'Mode', 'Constant' if what['cuando'] == 'siempre' else 'DarkLight')
        put('knighttimerc', 'General', 'Source', 'Times' if what['cuando'] == 'horas' else 'Location')
    for key, name in (('desde', 'SunsetStart'), ('hasta', 'SunriseStart')):
        if key in what:
            if not re.fullmatch(r'([01]\d|2[0-3]):[0-5]\d', what[key]):
                raise ValueError('Escribe la hora así: 21:30.')
            put('knighttimerc', 'Times', name, what[key] + ':00')
    kwin()


# ---------- energía ----------
LID = ((1, 'Suspender'), (32, 'Bloquear'), (64, 'Apagar la pantalla'), (0, 'Nada'))


def sleep_now():
    rows = {}
    for where in ('AC', 'Battery'):
        get = lambda key, base, w=where: int(config('powerdevilrc', f'{w}/SuspendAndShutdown', key, str(base)) or base)
        rows[where] = {'tapa': get('LidAction', 1), 'minutos': 0 if get('AutoSuspendAction', 1) == 0 else round(get('AutoSuspendIdleTimeoutSec', 900 if where == 'AC' else 600) / 60)}
    return rows


def _power_again():
    for method in ('reparseConfiguration', 'refreshStatus'):
        out('busctl', '--user', 'call', 'org.kde.Solid.PowerManagement', '/org/kde/Solid/PowerManagement', 'org.kde.Solid.PowerManagement', method)


def lid_set(where, action):
    if action not in dict(LID):
        raise ValueError('Eso no se puede hacer al cerrar la tapa.')
    write('powerdevilrc', f'{where}/SuspendAndShutdown', 'LidAction', int(action))
    _power_again()


def sleep_set(where, minutes):
    write('powerdevilrc', f'{where}/SuspendAndShutdown', 'AutoSuspendAction', 1 if minutes else 0)
    if minutes:
        write('powerdevilrc', f'{where}/SuspendAndShutdown', 'AutoSuspendIdleTimeoutSec', int(minutes) * 60)
    _power_again()


def charge_story(hours=24):
    """La batería de las últimas horas: [(segundos, por ciento)], de antes a después."""
    path = next((x for x in out('upower', '-e').split() if '/battery_' in x), '')
    if not path:
        return []
    got = out('busctl', '--json=short', 'call', 'org.freedesktop.UPower', path, 'org.freedesktop.UPower.Device', 'GetHistory', 'suu', 'charge', hours * 3600, 120)
    import json
    try:
        return sorted((r[0], r[1]) for r in json.loads(got)['data'][0] if r[1] > 0)
    except (ValueError, KeyError, IndexError, TypeError):
        return []


# ---------- red ----------
def tunnels():
    """Las VPN guardadas. [{'id','nombre','tipo','on'}]"""
    rows = []
    for x in out('nmcli', '-t', '-e', 'yes', '-f', 'UUID,TYPE,ACTIVE,NAME', 'connection').splitlines():
        ident, kind, on, name = (x.split(':', 3) + [''] * 4)[:4]
        if kind in ('vpn', 'wireguard'):
            rows.append({'id': ident, 'nombre': name.replace('\\:', ':'), 'tipo': 'WireGuard' if kind == 'wireguard' else 'VPN', 'on': on == 'yes'})
    return rows


def tunnel_turn(ident, on):
    out('nmcli', '--wait', '25', 'connection', 'up' if on else 'down', 'uuid', ident, timeout=30, check=True)


def tunnel_add(path):
    """Un archivo de los que da tu VPN: .conf de WireGuard o .ovpn."""
    path = Path(path)
    kind = 'openvpn' if path.suffix == '.ovpn' else 'wireguard' if '[Interface]' in path.read_text(errors='replace')[:4000] else ''
    if not kind:
        raise ValueError('Ese archivo no es de WireGuard ni de OpenVPN.')
    out('nmcli', 'connection', 'import', 'type', kind, 'file', path, timeout=20, check=True)


def tunnel_forget(ident):
    out('nmcli', 'connection', 'delete', 'uuid', ident, check=True)


def proxy():
    kind = config('kioslaverc', 'Proxy Settings', 'ProxyType', '0')
    host, _, port = config('kioslaverc', 'Proxy Settings', 'httpProxy').removeprefix('http://').replace(' ', ':').partition(':')
    return {'on': kind == '1', 'servidor': host, 'puerto': port.strip('/')}


def proxy_set(on, host='', port=''):
    if on:
        if not re.fullmatch(r'[A-Za-z0-9.-]{1,200}', host) or not str(port).isdigit() or not 0 < int(port) < 65536:
            raise ValueError('Escribe el servidor y un puerto entre 1 y 65535.')
        for key in ('httpProxy', 'httpsProxy'):
            put('kioslaverc', 'Proxy Settings', key, f'http://{host} {port}')
    put('kioslaverc', 'Proxy Settings', 'ProxyType', 1 if on else 0)
    out('busctl', '--user', 'emit', '/KIO/Scheduler', 'org.kde.KIO.Scheduler', 'reparseSlaveConfiguration', 's', '')


SHARE = 'Internet de Ágora'


def sharing():
    """Compartir internet: hace falta que la wifi esté libre, así que internet tiene que venir por cable."""
    wired = any(x.split(':')[0] == 'ethernet' and x.split(':')[1] == 'connected' for x in out('nmcli', '-t', '-f', 'TYPE,STATE', 'device').splitlines() if ':' in x)
    return {'on': SHARE in out('nmcli', '-t', '-f', 'NAME', 'connection', 'show', '--active').splitlines(), 'cable': wired}


def share(on):
    """Enciende la wifi de compartir y devuelve su nombre y su contraseña, que inventa el propio sistema."""
    if not on:
        out('nmcli', 'connection', 'down', 'id', SHARE, check=True)
        return None
    if not sharing()['cable']:
        raise ValueError('Conecta antes el equipo por cable: la wifi no puede recibir y repartir a la vez.')
    out('nmcli', '--wait', '20', 'device', 'wifi', 'hotspot', 'con-name', SHARE, 'ssid', 'Agora', timeout=25, check=True)
    return share_key()


def share_key():
    word = re.search(r'^\s*(?:Password|Contraseña):\s*(\S+)', out('nmcli', 'device', 'wifi', 'show-password'), re.M)
    return {'nombre': 'Agora', 'clave': word[1] if word else ''}


# ---------- sonidos de aviso ----------
def bells():
    names = []
    for index in sorted(Path('/usr/share/sounds').glob('*/index.theme')):
        name = re.search(r'^Name\[es\]=(.+)$', text := index.read_text(errors='replace'), re.M) or re.search(r'^Name=(.+)$', text, re.M)
        if (index.parent / 'stereo').is_dir():
            names.append((index.parent.name, name[1].strip() if name else index.parent.name.capitalize()))
    return {'on': config('kdeglobals', 'Sounds', 'Enable', 'true') != 'false', 'ahora': config('kdeglobals', 'Sounds', 'Theme', 'ocean') or 'ocean', 'temas': names}


def bells_set(on=None, theme=''):
    if on is not None:
        put('kdeglobals', 'Sounds', 'Enable', bool(on))
    if theme:
        if theme not in dict(bells()['temas']):
            raise ValueError('Esos sonidos ya no están.')
        put('kdeglobals', 'Sounds', 'Theme', theme)
        ring(theme)


def ring(theme):
    folder = Path('/usr/share/sounds') / theme / 'stereo'
    one = next((folder / f'{n}.{e}' for n in ('message-new-instant', 'dialog-information', 'message', 'bell', 'complete') for e in ('oga', 'ogg', 'wav') if (folder / f'{n}.{e}').is_file()), None)
    if one:
        out('pw-play', one, timeout=6)


# ---------- letra y movimiento ----------
FONTS = (('font', 1), ('menuFont', 1), ('toolBarFont', 1), ('smallestReadableFont', .8))


def letter():
    got = (config('kdeglobals', 'General', 'font') or 'Noto Sans,10').split(',')
    size = float(got[1]) if len(got) > 1 and re.fullmatch(r'[\d.]+', got[1]) else 10
    return {'familia': got[0], 'cuerpo': round(size)}


def letter_set(family='', size=0):
    now = letter()
    family, size = family or now['familia'], max(7, min(20, int(size or now['cuerpo'])))
    if ',' in family:
        raise ValueError('Esa letra no se puede usar.')
    for key, part in FONTS:
        put('kdeglobals', 'General', key, f'{family},{max(7, round(size * part))},-1,5,400,0,0,0,0,0')
    out('busctl', '--user', 'emit', '/KDEPlatformTheme', 'org.kde.KDEPlatformTheme', 'refreshFonts')


PACES = ((0, 'Sin movimiento'), (.5, 'Rápido'), (1, 'Normal'), (2, 'Tranquilo'))


def pace():
    try:
        now = float(config('kdeglobals', 'KDE', 'AnimationDurationFactor', '1') or 1)
    except ValueError:
        now = 1
    return min((v for v, _n in PACES), key=lambda v: abs(v - now))


def pace_set(value):
    put('kdeglobals', 'KDE', 'AnimationDurationFactor', float(value))
    kwin()


# ---------- idioma ----------
TONGUES = {'es': 'Español', 'en': 'Inglés', 'fr': 'Francés', 'de': 'Alemán', 'it': 'Italiano', 'pt': 'Portugués', 'ca': 'Catalán', 'gl': 'Gallego', 'eu': 'Euskera'}
LANDS = {'ES': 'España', 'MX': 'México', 'AR': 'Argentina', 'CO': 'Colombia', 'CL': 'Chile', 'PE': 'Perú', 'US': 'Estados Unidos', 'GB': 'Reino Unido', 'FR': 'Francia', 'DE': 'Alemania', 'IT': 'Italia', 'PT': 'Portugal', 'BR': 'Brasil'}


def tongues():
    rows = {}
    for x in out('locale', '-a').split():
        found = re.fullmatch(r'([a-z]{2})_([A-Z]{2})\.utf-?8', x, re.I)
        if found:
            rows[f'{found[1]}_{found[2]}.UTF-8'] = f'{TONGUES.get(found[1], found[1])}, {LANDS.get(found[2], found[2])}'
    now = config('plasma-localerc', 'Formats', 'LANG') or __import__('os').environ.get('LANG', '')
    return {'filas': sorted(rows.items(), key=lambda r: r[1]), 'ahora': now, 'textos': config('plasma-localerc', 'Translations', 'LANGUAGE').split(':')[0] or now.split('.')[0]}


def tongue_set(value):
    if value not in dict(tongues()['filas']):
        raise ValueError('Ese idioma no está instalado.')
    put('plasma-localerc', 'Formats', 'LANG', value)
    put('plasma-localerc', 'Translations', 'LANGUAGE', value.split('_')[0])


# ---------- tu cuenta ----------
FACE = ('org.freedesktop.Accounts', f'/org/freedesktop/Accounts/User{__import__("os").getuid()}', 'org.freedesktop.Accounts.User')


def me():
    get = lambda key: out('busctl', 'get-property', *FACE, key).strip().partition(' ')[2].strip('"')
    picture = get('IconFile')
    return {'nombre': get('RealName'), 'foto': picture if picture and Path(picture).is_file() else ''}


def name_set(name):
    name = ' '.join(name.split())
    if not 1 <= len(name) <= 80 or re.search(r'[:,\x00-\x1f]', name):
        raise ValueError('Escribe tu nombre sin comas ni dos puntos.')
    out('busctl', 'call', *FACE, 'SetRealName', 's', name, check=True)


def face_set(path):
    """La foto, cuadrada y pequeña: es lo que pide la pantalla de entrada."""
    from PyQt6.QtCore import QRect, Qt
    from PyQt6.QtGui import QImageReader
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)
    picture = reader.read()
    if picture.isNull():
        raise ValueError('Esa foto no se puede leer.')
    side = min(picture.width(), picture.height())
    square = picture.copy(QRect((picture.width() - side) // 2, (picture.height() - side) // 2, side, side)).scaled(256, 256, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    new = HOME / '.face.icon'
    if new.is_symlink():
        new.unlink()
    if not square.save(str(new), 'PNG'):
        raise ValueError('No se ha podido guardar la foto.')
    out('busctl', 'call', *FACE, 'SetIconFile', 's', new, check=True)


# ---------- impresoras ----------
def printers_near():
    """Las que se ven por la red o el cable. [{'id': dirección, 'nombre'}]"""
    rows = {}
    for x in out('lpinfo', '-l', '-v', timeout=25).split('Device: ')[1:]:
        get = lambda key: (re.search(rf'^\s*{key} = (.*)$', x, re.M) or ['', ''])[1].strip()
        uri = re.search(r'uri = (\S+)', x)
        if uri and '://' in uri[1] and (get('class') or 'network') in ('network', 'direct'):
            name = get('info') or get('make-and-model')
            if name and name != 'Unknown':
                rows.setdefault(name, uri[1])
    return [{'id': uri, 'nombre': name} for name, uri in sorted(rows.items())]


def printer_add(uri, name):
    word = re.sub(r'[^A-Za-z0-9]+', '_', name).strip('_')[:60] or 'Impresora'
    if not re.match(r'(ipps?|dnssd|usb|socket|lpd|implicitclass)://', uri):
        raise ValueError('Esa impresora no se puede añadir desde aquí.')
    out('lpadmin', '-p', word, '-D', name[:80], '-E', '-v', uri, '-m', 'everywhere', timeout=40, check=True)
    if ':' not in out('lpstat', '-d'):
        out('lpoptions', '-d', word)


def printer_forget(name):
    out('lpadmin', '-x', name, check=True)


# ---------- otros tipos de archivo ----------
def kind_of(text):
    """De «.epub» o «epub» a su tipo y con qué se abre."""
    from gi.repository import Gio
    word = text.strip().lower().lstrip('*').lstrip('.')
    if not re.fullmatch(r'[a-z0-9.+_-]{1,20}', word):
        raise ValueError('Escribe la terminación del archivo, por ejemplo epub.')
    kind, unsure = Gio.content_type_guess('x.' + word, None)
    if unsure and kind == 'application/octet-stream':
        raise ValueError(f'No conozco los archivos .{word}.')
    now, seen = Gio.AppInfo.get_default_for_type(kind, False), {}
    for app in Gio.AppInfo.get_recommended_for_type(kind) + Gio.AppInfo.get_all_for_type(kind):
        if app.should_show():
            seen.setdefault(app.get_id(), app.get_display_name())
    if now:
        seen.setdefault(now.get_id(), now.get_display_name())
    return {'tipo': kind, 'nombre': Gio.content_type_get_description(kind), 'ahora': now.get_id() if now else '', 'puede': sorted(seen.items(), key=lambda r: r[1].casefold()), 'fin': word}


def firewall():
    """'encendido', 'apagado' o '' si no hay ninguno puesto."""
    if out('systemctl', 'is-active', 'ufw').strip() == 'active' or out('systemctl', 'is-active', 'firewalld').strip() == 'active':
        return 'encendido'
    return 'apagado' if have('ufw') or have('firewall-cmd') else ''
