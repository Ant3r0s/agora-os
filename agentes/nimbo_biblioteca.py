"""Mis juegos: los instalados en el PC y los .exe que añadas, que corren con Wine dentro de una burbuja.

Cada .exe tiene su propio Windows de juguete. Ve su carpeta y sus partidas; no ve tus archivos ni internet, salvo que se lo permitas.
"""
import json
import os
import re
import shutil
import subprocess
import uuid
from pathlib import Path

import nimbo_permisos as files

HOME = Path.home()
CONFIG, ROOT = HOME / '.config/nimbo/juegos.json', HOME / '.local/share/nimbo-juegos'
LOG = HOME / '.local/state/nimbo/juego-error.log'
R = Path(os.environ.get('XDG_RUNTIME_DIR', f'/run/user/{os.getuid()}'))


def missing():
    need = [p for p, tool in (('wine', 'wine'), ('bubblewrap', 'bwrap')) if not shutil.which(tool)]
    return 'sudo pacman -S --needed ' + ' '.join(need) if need else ''


def load():
    try:
        data = json.loads(CONFIG.read_text())
    except (OSError, ValueError):
        data = {}
    return {'exes': [r for r in data.get('exes', []) if isinstance(r, dict) and re.fullmatch(r'[0-9a-f]{10}', str(r.get('id'))) and r.get('ruta')], 'fijos': [x for x in data.get('fijos', []) if isinstance(x, str)]}


def save(data):
    files._atomic(CONFIG, data)


def nice(path):
    """«isaac-ng.exe» dentro de «The.Binding.of.Isaac.Rebirth.v1.9.7» → el nombre de la carpeta, legible."""
    path = Path(path)
    name = re.sub(r'(?i)[-_. ]*(x64|x86|win64|win32|64|32|launcher|shipping|game)$', '', path.stem)
    if len(name) < 13:
        near = re.split(r'(?i)[._ -]v?\d+[._]\d', path.parent.name)[0].replace('.', ' ').replace('_', ' ').strip(' -')
        if len(near) > len(name) and near.casefold() not in ('bin', 'binaries', 'build', 'descargas', 'downloads', 'win64'):
            name = near
    return ' '.join(name.replace('_', ' ').split())[:40]


def add(path, name=''):
    path = Path(path).expanduser().resolve()
    if path.suffix.lower() != '.exe' or not path.is_file():
        raise ValueError('Elige un archivo .exe')
    if path.parent in (HOME, HOME.parent, Path('/')) or path.parent.name.casefold() in ('downloads', 'descargas', 'desktop', 'escritorio', 'documents', 'documentos'):
        raise ValueError('Pon antes el juego en su propia carpeta: el programa puede ver todo lo que haya a su lado')
    data = load()
    old = next((r for r in data['exes'] if r['ruta'] == str(path)), None)
    if old:
        return old
    row = {'id': uuid.uuid4().hex[:10], 'nombre': ' '.join(name.split())[:40] or nice(path), 'ruta': str(path), 'red': False}
    data['exes'].append(row)
    data['fijos'].append('exe:' + row['id'])
    save(data)
    return row


def change(ident, **what):
    data = load()
    for r in data['exes']:
        if r['id'] == ident:
            r.update({k: v for k, v in what.items() if k in ('nombre', 'red')})
    save(data)


def remove(ident):
    """Lo quita de la lista. Ni el juego ni sus partidas se borran."""
    data = load()
    data['exes'] = [r for r in data['exes'] if r['id'] != ident]
    data['fijos'] = [f for f in data['fijos'] if f != 'exe:' + ident]
    save(data)


def pin(key, on):
    data = load()
    data['fijos'] = [f for f in data['fijos'] if f != key] + ([key] if on else [])
    save(data)


def installed():
    """Juegos del menú de aplicaciones: [(lanzador, nombre)]. Las tiendas y lanzadores también cuentan."""
    try:
        from gi.repository import Gio
        apps = Gio.AppInfo.get_all()
    except Exception:
        return []
    rows = {}
    for a in apps:
        cats = (a.get_categories() or '') if hasattr(a, 'get_categories') else ''
        if 'Game' in cats.split(';') and a.should_show() and re.fullmatch(r'[A-Za-z0-9._+-]+\.desktop', a.get_id() or ''):
            rows[a.get_id()] = a.get_name()
    return sorted(rows.items(), key=lambda r: r[1].casefold())


def prefix(ident):
    return ROOT / ident


def command(row, env=None, exists=os.path.exists, program=None):
    """La burbuja: sistema de solo lectura, carpeta personal vacía, y solo pantalla, sonido y mandos.

    Sin --unshare-ipc: X11 pasa las imágenes por memoria compartida y, aislada, el juego muere con «BadAccess … X_ShmAttach».
    """
    env, exe, wine = env or os.environ, Path(row['ruta']), prefix(row['id'])
    argv = ['bwrap', '--die-with-parent', '--unshare-pid', '--unshare-uts', *([] if row.get('red') else ['--unshare-net']),
            '--ro-bind', '/', '/', '--dev-bind', '/dev', '/dev', '--proc', '/proc', '--tmpfs', '/tmp', '--ro-bind-try', '/tmp/.X11-unix', '/tmp/.X11-unix', '--tmpfs', '/run/user', '--perms', '0700', '--dir', str(R)]
    for base in ('/home', '/root', '/mnt', '/media', '/run/media', '/srv'):
        if exists(base):
            argv += ['--tmpfs', base]
    sockets = [R / 'pulse', R / 'pipewire-0', R / (env.get('WAYLAND_DISPLAY') or 'wayland-0')]
    if env.get('XAUTHORITY'):
        sockets.append(Path(env['XAUTHORITY']))
    for s in sockets:
        argv += ['--ro-bind-try', str(s), str(s)]
    argv += ['--bind', str(exe.parent), str(exe.parent), '--bind', str(wine), str(wine), '--chdir', str(exe.parent),
             '--setenv', 'HOME', str(wine), '--setenv', 'WINEPREFIX', str(wine / 'windows'), '--setenv', 'WINEDEBUG', '-all', '--setenv', 'WINEDLLOVERRIDES', 'winemenubuilder.exe=d;mscoree=;mshtml=',
             '--unsetenv', 'DBUS_SESSION_BUS_ADDRESS', '--unsetenv', 'SSH_AUTH_SOCK']
    return argv + (program or ['wine', str(exe)])


def prepare(row):
    """La primera vez crea el Windows de juguete: tarda cerca de un minuto."""
    if missing():
        raise RuntimeError('Falta instalar: ' + missing())
    if not Path(row['ruta']).is_file():
        raise RuntimeError('El juego ya no está en ' + row['ruta'])
    place = prefix(row['id'])
    if not (place / 'windows/system.reg').exists():
        place.mkdir(mode=0o700, parents=True, exist_ok=True)
        done = subprocess.run(command(row, program=['sh', '-c', 'wineboot -i && wineserver -w']), capture_output=True, text=True, timeout=240)
        if not (place / 'windows/system.reg').exists():
            LOG.parent.mkdir(parents=True, exist_ok=True)
            LOG.write_text(done.stdout + done.stderr)
            raise RuntimeError('Wine no pudo prepararse. Detalle en ' + str(LOG).replace(str(HOME), '~') + '. ' + done.stderr.strip()[-160:])
    return command(row)
