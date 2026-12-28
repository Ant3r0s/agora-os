"""Leer y cambiar los ajustes del equipo, sin ventanas. Todo con las órdenes de siempre del sistema y nada con permisos de administrador.

Cada función o hace lo que dice o lanza ValueError con una frase que se puede enseñar."""
import configparser
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

HOME = Path.home()
CONF = HOME / '.config'
NM = 'org.freedesktop.NetworkManager'


def out(*args, timeout=12, check=False):
    """Lo que contesta una orden. Vacío si falla, salvo que se pida saberlo."""
    try:
        done = subprocess.run([str(a) for a in args], capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL, env={**os.environ, 'LC_ALL': 'C.UTF-8'})
    except (OSError, subprocess.SubprocessError) as error:
        if check:
            raise ValueError(f'No ha contestado {args[0]}.') from error
        return ''
    if check and done.returncode:
        raise ValueError(' '.join((done.stderr or done.stdout or 'No se ha podido cambiar.').split())[:200])
    return done.stdout


def have(name):
    return bool(shutil.which(name))


def config(file, group, key, fallback=''):
    conf = configparser.ConfigParser(interpolation=None, strict=False, delimiters=('=',))
    conf.optionxform = str
    try:
        conf.read(CONF / file, encoding='utf-8')
    except (configparser.Error, OSError):
        return fallback
    return conf.get(group.replace('/', ']['), key, fallback=fallback)


def write(file, group, key, value):
    parts = [x for g in group.split('/') for x in ('--group', g)]
    kind = ['--type', 'bool'] if isinstance(value, bool) else []
    out('kwriteconfig6', '--file', file, *parts, '--key', key, *kind, str(value).lower() if isinstance(value, bool) else value, check=True)


def kwin():
    out('busctl', '--user', 'call', 'org.kde.KWin', '/KWin', 'org.kde.KWin', 'reconfigure')


def unit(name):
    return out('systemctl', '--user', 'is-active', name + '.service').strip() == 'active'


def unit_set(name, on):
    out('systemctl', '--user', 'start' if on else 'stop', name + '.service', check=True)


def unit_again(name, on):
    out('systemctl', '--user', 'restart' if on else 'stop', name + '.service', check=True)


# ---------- wifi ----------
def split(line):
    """nmcli separa con «:» y escapa las que van dentro."""
    return [re.sub(r'\\(.)', r'\1', x) for x in re.split(r'(?<!\\):', line)]


def wifi(scan=False):
    """{'on', 'redes': [{'nombre', 'fuerza', 'clave', 'ahora', 'guardada'}]} de más cerca a más lejos, cada una una vez."""
    if not have('nmcli'):
        return {'on': False, 'redes': [], 'falta': True}
    on = out('nmcli', 'radio', 'wifi').strip() == 'enabled'
    known = {r[0] for r in map(split, out('nmcli', '-t', '-f', 'NAME,TYPE', 'connection', 'show').splitlines()) if len(r) > 1 and 'wireless' in r[1]}
    rows = {}
    for line in out('nmcli', '-t', '-f', 'IN-USE,SSID,SIGNAL,SECURITY', 'device', 'wifi', 'list', '--rescan', 'yes' if scan else 'auto', timeout=25).splitlines() if on else ():
        r = split(line)
        if len(r) < 4 or not r[1]:
            continue
        new = {'nombre': r[1], 'fuerza': int(r[2] or 0), 'clave': r[3] not in ('', '--'), 'empresa': '802.1X' in r[3], 'ahora': r[0] == '*', 'guardada': r[1] in known}
        old = rows.get(r[1])
        rows[r[1]] = new if old is None else {**(new if new['fuerza'] > old['fuerza'] else old), 'ahora': new['ahora'] or old['ahora']}
    return {'on': on, 'redes': sorted(rows.values(), key=lambda r: (not r['ahora'], -r['fuerza']))}


def wifi_turn(on):
    out('nmcli', 'radio', 'wifi', 'on' if on else 'off', check=True)


def wifi_join(name, password=''):
    """Se conecta. La contraseña va por D-Bus: en una orden la vería cualquiera que mirase los procesos."""
    if not password:
        out('nmcli', '--wait', '25', 'device', 'wifi', 'connect', name, timeout=30, check=True)
        return
    from gi.repository import GLib
    _wifi_new(name, {'802-11-wireless-security': {'key-mgmt': GLib.Variant('s', 'wpa-psk'), 'psk': GLib.Variant('s', password)}})


def wifi_company(name, user, password, server='', way='peap'):
    """La wifi de una empresa o un centro (802.1X): entra cada persona con lo suyo. server: a quién se le puede dar la contraseña."""
    from gi.repository import GLib
    s = lambda v: GLib.Variant('s', v)      # noqa: E731
    who = {'eap': GLib.Variant('as', ['ttls' if way == 'ttls' else 'peap']), 'identity': s(user), 'password': s(password), 'phase2-auth': s('pap' if way == 'ttls' else 'mschapv2')}
    if server:                                           # solo si el certificado es bueno y es de ese sitio
        who.update({'system-ca-certs': GLib.Variant('b', True), 'domain-suffix-match': s(server)})
    _wifi_new(name, {'802-11-wireless-security': {'key-mgmt': s('wpa-eap')}, '802-1x': who})


def _wifi_new(name, lock):
    from gi.repository import Gio, GLib
    bus = Gio.bus_get_sync(Gio.BusType.SYSTEM)

    def call(path, face, method, args=None):
        try:
            return bus.call_sync(NM, path, face, method, args, None, 0, 15000, None).unpack()
        except GLib.Error as error:
            raise ValueError('La red no ha aceptado la conexión.') from error
    device = next((p for p in call('/org/freedesktop/NetworkManager', NM, 'GetDevices')[0]
                   if call(p, 'org.freedesktop.DBus.Properties', 'Get', GLib.Variant('(ss)', (NM + '.Device', 'DeviceType')))[0] == 2), None)
    if not device:
        raise ValueError('Este equipo no tiene wifi.')
    s, y = (lambda v: GLib.Variant('s', v)), GLib.Variant('ay', name.encode())
    made = {'connection': {'id': s(name), 'type': s('802-11-wireless')}, '802-11-wireless': {'ssid': y}, **lock}
    new, active = call('/org/freedesktop/NetworkManager', NM, 'AddAndActivateConnection', GLib.Variant('(a{sa{sv}}oo)', (made, device, '/')))
    for _ in range(50):
        try:
            state = call(active, 'org.freedesktop.DBus.Properties', 'Get', GLib.Variant('(ss)', (NM + '.Connection.Active', 'State')))[0]
        except ValueError:
            state = 4
        if state == 2:
            return
        if state >= 3:
            break
        time.sleep(.5)
    call(new, NM + '.Settings.Connection', 'Delete')        # con la contraseña mal no se queda guardada
    raise ValueError('No ha entrado. Revisa la contraseña.')


def wifi_key(name):
    got = out('nmcli', '-s', '-g', '802-11-wireless-security.psk', 'connection', 'show', 'id', name).rstrip('\n')
    return re.sub(r'\\(.)', r'\1', got)


def wifi_forget(name):
    out('nmcli', 'connection', 'delete', 'id', name, check=True)


# ---------- sonido ----------
def _volume(row):
    found = [int(v['value_percent'].strip(' %')) for v in (row.get('volume') or {}).values()]
    return max(found, default=0)


def sound():
    try:
        get = lambda what: json.loads(out('pactl', '-f', 'json', 'list', what) or '[]')
        main = json.loads(out('pactl', '-f', 'json', 'info') or '{}')
        rows = {'salidas': get('sinks'), 'entradas': [s for s in get('sources') if not s['name'].endswith('.monitor')], 'programas': get('sink-inputs')}
    except ValueError:
        return {'salidas': [], 'entradas': [], 'programas': []}
    first = {'salidas': main.get('default_sink_name'), 'entradas': main.get('default_source_name')}
    done = {k: [{'id': r['name'], 'nombre': r.get('description') or r['name'], 'volumen': _volume(r), 'mudo': r.get('mute', False), 'ahora': r['name'] == first[k]} for r in rows[k]]
            for k in ('salidas', 'entradas')}
    import limpio
    clean = limpio.state()
    done['entradas'] = [r for r in done['entradas'] if r['id'] != limpio.NODE]
    if clean['on']:                                       # el limpio no sale como uno más: manda el de verdad
        for r in done['entradas']:
            r['ahora'] = r['id'] == clean['micro']
    done['limpio'] = clean
    done['programas'] = [{'id': str(r['index']), 'nombre': (r.get('properties') or {}).get('application.name') or 'Un programa', 'volumen': _volume(r), 'mudo': r.get('mute', False)} for r in rows['programas']]
    return done


KIND = {'salidas': 'sink', 'entradas': 'source', 'programas': 'sink-input'}


def volume(kind, ident, value):
    out('pactl', f'set-{KIND[kind]}-volume', ident, f'{max(0, min(100, int(value)))}%', check=True)


def mute(kind, ident, on):
    out('pactl', f'set-{KIND[kind]}-mute', ident, '1' if on else '0', check=True)


def clean_turn(on):
    import limpio
    return limpio.turn(on)


def use(kind, ident):
    if kind == 'entradas':
        import limpio
        if limpio.state()['on']:                          # con el limpio puesto, elegir micrófono es decirle cuál tiene que limpiar
            return limpio.turn(True, ident)
    out('pactl', f'set-default-{KIND[kind]}', ident, check=True)


# ---------- pantallas ----------
TURNS = {1: 'Normal', 2: 'De lado, a la izquierda', 4: 'Boca abajo', 8: 'De lado, a la derecha'}
TURN_WORD = {1: 'none', 2: 'left', 4: 'inverted', 8: 'right'}


def screens():
    try:
        rows = json.loads(out('kscreen-doctor', '-j') or '{}').get('outputs', [])
    except ValueError:
        return []
    done = []
    for o in rows:
        if not o.get('connected') or not o.get('enabled'):
            continue
        sizes = {}
        for m in o.get('modes', []):                      # de cada tamaño, el que más refresca
            key = m['size']['width'], m['size']['height']
            if key not in sizes or m['refreshRate'] > sizes[key]['refreshRate']:
                sizes[key] = m
        now = next((m for m in o['modes'] if m['id'] == o.get('currentModeId')), None)
        done.append({'id': o['name'], 'nombre': 'La del portátil' if o['name'].startswith(('eDP', 'LVDS')) else 'La de fuera, ' + o['name'].split('-')[0],
                     'modo': o.get('currentModeId'), 'ahora': f"{now['size']['width']} × {now['size']['height']}" if now else '',
                     'modos': [(m['id'], f'{w} × {h}', round(m['refreshRate'])) for (w, h), m in sorted(sizes.items(), key=lambda r: -r[0][0] * r[0][1]) if w >= 800],
                     'escala': o.get('scale', 1), 'giro': o.get('rotation', 1), 'principal': o.get('priority') == 1})
    return done


def screen_set(ident, **what):
    """modo, escala o giro. Devuelve cómo se deshace."""
    was = next((s for s in screens() if s['id'] == ident), None)
    if was is None:
        raise ValueError('Esa pantalla ya no está.')
    words = {'modo': lambda v: f'mode.{v}', 'escala': lambda v: f'scale.{v}', 'giro': lambda v: f'rotation.{TURN_WORD[v]}'}
    out('kscreen-doctor', *(f'output.{ident}.{words[k](v)}' for k, v in what.items()), check=True)
    return {k: was[k] for k in what}


def night():
    return config('kwinrc', 'NightColor', 'Active') == 'true'


def night_set(on):
    write('kwinrc', 'NightColor', 'Active', bool(on))
    kwin()


# ---------- energía ----------
def power():
    root, rows = Path('/sys/class/power_supply'), {}
    for p in root.glob('BAT*'):
        try:
            rows = {'carga': int((p / 'capacity').read_text()), 'estado': (p / 'status').read_text().strip()}
            full, new = ((int((p / f'{k}_{x}').read_text())) for k in [next(k for k in ('energy', 'charge') if (p / f'{k}_full').is_file())] for x in ('full', 'full_design'))
            rows['salud'] = min(100, round(full / new * 100)) if new else None
        except (OSError, ValueError, StopIteration):
            pass
    names = re.findall(r'^[* ] (\S+):$', out('powerprofilesctl', 'list'), re.M) if have('powerprofilesctl') else []
    return {**rows, 'perfiles': names, 'perfil': out('powerprofilesctl', 'get').strip() if names else '',
            'pantalla': {k: _minutes(k) for k in ('AC', 'Battery')}}


def _minutes(where):
    if config('powerdevilrc', f'{where}/Display', 'TurnOffDisplayWhenIdle') == 'false':
        return 0
    value = config('powerdevilrc', f'{where}/Display', 'TurnOffDisplayIdleTimeoutSec')
    return round(int(value) / 60) if value.isdigit() else {'AC': 10, 'Battery': 5}[where]


def power_profile(name):
    out('powerprofilesctl', 'set', name, check=True)


def screen_off(where, minutes):
    write('powerdevilrc', f'{where}/Display', 'TurnOffDisplayWhenIdle', bool(minutes))
    if minutes:
        write('powerdevilrc', f'{where}/Display', 'TurnOffDisplayIdleTimeoutSec', int(minutes) * 60)
    for method in ('reparseConfiguration', 'refreshStatus'):
        out('busctl', '--user', 'call', 'org.kde.Solid.PowerManagement', '/org/kde/Solid/PowerManagement', 'org.kde.Solid.PowerManagement', method)


# ---------- bloqueo y seguridad ----------
def lock():
    """Minutos sin tocar nada hasta que se bloquea. 0: nunca."""
    if config('kscreenlockerrc', 'Daemon', 'Autolock', 'true') == 'false':
        return 0
    value = config('kscreenlockerrc', 'Daemon', 'Timeout')
    return int(value) if value.isdigit() else 5


def lock_set(minutes):
    write('kscreenlockerrc', 'Daemon', 'Autolock', bool(minutes))
    if minutes:
        write('kscreenlockerrc', 'Daemon', 'Timeout', int(minutes))
        write('kscreenlockerrc', 'Daemon', 'LockGrace', 20)      # veinte segundos para volver sin escribirla
    out('busctl', '--user', 'call', 'org.freedesktop.ScreenSaver', '/ScreenSaver', 'org.kde.screensaver', 'configure')


def safety():
    """[(qué, si está bien, frase)]"""
    kinds = out('lsblk', '-rno', 'TYPE,FSTYPE')
    wall = out('systemctl', 'is-active', 'ufw').strip() == 'active' or out('systemctl', 'is-active', 'firewalld').strip() == 'active'
    minutes = lock()
    return [('Bloqueo', bool(minutes), f'Se bloquea solo a los {minutes} minutos' if minutes else 'No se bloquea solo: cualquiera que pase puede entrar'),
            ('Cortafuegos', wall, 'Encendido: de fuera no entra nadie que no llames' if wall else 'Apagado'),
            ('Disco cifrado', 'crypt' in kinds, 'Si te lo roban, no pueden leerlo' if 'crypt' in kinds else 'Si te lo roban, pueden leer lo que hay. Se cifra al instalar el sistema')]


# ---------- con qué se abre ----------
OPENERS = (('Páginas web', 'x-scheme-handler/https', ('x-scheme-handler/http', 'x-scheme-handler/https', 'text/html', 'application/xhtml+xml')), ('Correo', 'x-scheme-handler/mailto', ('x-scheme-handler/mailto',)),
           ('Carpetas', 'inode/directory', ('inode/directory',)), ('Fotos', 'image/jpeg', ('image/jpeg', 'image/png', 'image/webp', 'image/gif')), ('Vídeo', 'video/mp4', ('video/mp4', 'video/x-matroska', 'video/webm')),
           ('Música', 'audio/mpeg', ('audio/mpeg', 'audio/flac', 'audio/ogg')), ('PDF', 'application/pdf', ('application/pdf',)), ('Texto', 'text/plain', ('text/plain',)))


def openers():
    from gi.repository import Gio
    rows = []
    for name, main, mimes in OPENERS:
        now, seen = Gio.AppInfo.get_default_for_type(main, False), {}
        for app in Gio.AppInfo.get_recommended_for_type(main) + Gio.AppInfo.get_all_for_type(main):
            if app.should_show() or now and app.get_id() == now.get_id():
                seen.setdefault(app.get_id(), app.get_display_name())
        if now:
            seen.setdefault(now.get_id(), now.get_display_name())
        rows.append({'nombre': name, 'tipos': mimes, 'ahora': now.get_id() if now else '', 'puede': sorted(seen.items(), key=lambda r: r[1].lower())})
    return rows


def opener_set(mimes, app):
    out('xdg-mime', 'default', app, *mimes, check=True)


def startup():
    """Lo que arranca contigo. [{'id', 'nombre', 'on'}]"""
    rows = []
    for path in sorted((CONF / 'autostart').glob('*.desktop')):
        conf = configparser.ConfigParser(interpolation=None, strict=False, delimiters=('=',))
        conf.optionxform = str
        try:
            conf.read(path, encoding='utf-8')
            entry = conf['Desktop Entry']
        except (configparser.Error, OSError, KeyError):
            continue
        rows.append({'id': str(path), 'nombre': entry.get('Name[es]') or entry.get('Name') or path.stem, 'on': entry.get('Hidden', 'false').lower() != 'true'})
    return rows


def startup_set(path, on):
    path = Path(path)
    if path.parent != CONF / 'autostart' or path.suffix != '.desktop' or not path.is_file():
        raise ValueError('Ese programa ya no está en la lista.')
    lines = [x for x in path.read_text(encoding='utf-8').splitlines() if not re.match(r'Hidden\s*=', x)]
    at = next(k for k, x in enumerate(lines) if x.strip() == '[Desktop Entry]')
    lines[at + 1:at + 1] = [] if on else ['Hidden=true']
    new = path.with_suffix('.nimbo')
    new.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    new.replace(path)


# ---------- ver y manejar mejor ----------
KEYBOARD = '/usr/share/applications/org.kde.plasma.keyboard.desktop'


def ease():
    return {'quieto': config('kdeglobals', 'KDE', 'AnimationDurationFactor', '1') in ('0', '0.0'), 'cursor': int(config('kcminputrc', 'Mouse', 'cursorSize', '24') or 24),
            'lupa': config('kwinrc', 'Plugins', 'zoomEnabled', 'true') != 'false', 'teclado': bool(config('kwinrc', 'Wayland', 'InputMethod')), 'hay_teclado': Path(KEYBOARD).is_file(),
            'lector': have('orca')}


def still(on):
    if on:
        now = config('kdeglobals', 'KDE', 'AnimationDurationFactor', '1')
        if now not in ('0', '0.0'):
            write('nimbo-ajustes.conf', 'Antes', 'movimiento', now)
    write('kdeglobals', 'KDE', 'AnimationDurationFactor', '0' if on else config('nimbo-ajustes.conf', 'Antes', 'movimiento', '1'))
    kwin()


def cursor(size):
    write('kcminputrc', 'Mouse', 'cursorSize', int(size))
    out('plasma-apply-cursortheme', '--size', int(size), config('kcminputrc', 'Mouse', 'cursorTheme', 'breeze_cursors'))


def magnifier(on):
    write('kwinrc', 'Plugins', 'zoomEnabled', bool(on))
    kwin()


def screen_keys(on):
    write('kwinrc', 'Wayland', 'InputMethod', KEYBOARD if on else '')
    kwin()


# ---------- imprimir y escanear ----------
PRINT = 'sudo pacman -S --needed cups cups-filters sane sane-airscan simple-scan && sudo systemctl enable --now cups.socket'
READER = 'sudo pacman -S --needed orca speech-dispatcher'


def printers():
    if not have('cupsd') and not Path('/usr/lib/systemd/system/cups.service').exists():
        return {'puesto': False, 'filas': []}
    main = out('lpstat', '-d').rpartition(':')[2].strip()
    rows = [(m[1], m[2]) for m in re.finditer(r'^printer (\S+) (.*)$', out('lpstat', '-p'), re.M)]
    return {'puesto': True, 'escaner': have('simple-scan'), 'filas': [{'id': n, 'nombre': n.replace('_', ' '), 'ahora': n == main, 'estado': 'Lista' if 'idle' in s else 'Imprimiendo' if 'printing' in s else 'Parada'} for n, s in rows]}


def printer_use(name):
    out('lpoptions', '-d', name, check=True)


# ---------- este equipo ----------
def about():
    plasma = re.search(r'\d[\d.]+', out('plasmashell', '--version'))
    below = f"Linux {os.uname().release.split('-')[0]}" + (f' y Plasma {plasma[0]}' if plasma else '')
    chip = next((x.split(':', 1)[1].strip() for x in Path('/proc/cpuinfo').read_text().splitlines() if x.startswith('model name')), '')
    ram = int(Path('/proc/meminfo').read_text().split()[1]) / 1048576
    disk, up = shutil.disk_usage(HOME), float(Path('/proc/uptime').read_text().split()[0])
    day = out('git', '-C', Path(__file__).resolve().parent, 'log', '-1', '--format=%cd', '--date=format:%d/%m/%Y').strip()
    return [('Ágora', f'Versión del {day}' if day else 'La de este equipo'), ('Por debajo', below), ('Procesador', re.sub(r'\s+(with|w/) .*', '', chip)),
            ('Memoria', f'{ram:.1f} GB'.replace('.', ',')), ('Disco', f'{disk.free / 1e9:.0f} GB libres de {disk.total / 1e9:.0f}'), ('Encendido', f'desde hace {int(up // 3600)} h {int(up % 3600 // 60)} min')]
