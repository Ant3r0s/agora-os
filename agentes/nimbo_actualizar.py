"""Actualizar sin sustos: qué cambia y si hay avisos de Arch, un punto de vuelta, y después comprobar que todo arranca.

Ágora no guarda ni apunta tu contraseña: la escribes tú en la consola de la tarjeta (actualizar_obra.py) y va directa a sudo.
"""
import html
import json
import os
import re
import shlex
import shutil
import subprocess
import time
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from pathlib import Path

import nimbo_permisos as files

STATE = Path.home() / '.local/state/nimbo/actualizar'
CACHE = Path('/var/cache/pacman/pkg')
CARE = {'linux': 'el núcleo', 'systemd': 'el arranque y los servicios', 'mesa': 'los gráficos', 'kwin': 'las ventanas', 'plasma': 'el escritorio', 'qt6': 'las ventanas de Ágora', 'python': 'el motor de Ágora', 'pyqt6': 'las ventanas de Ágora',
        'glibc': 'todo el sistema', 'pipewire': 'el sonido', 'networkmanager': 'la red', 'nvidia': 'los gráficos', 'gtk-layer-shell': 'los habitantes'}


def out(*args, timeout=20):
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=timeout, env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C.UTF-8', 'HOME': str(Path.home())}).stdout
    except (OSError, subprocess.SubprocessError):
        return ''


def parse(text):
    rows = []
    for line in text.splitlines():
        m = re.match(r'(\S+) (\S+) -> (\S+)', line)
        if m:
            why = next((v for k, v in CARE.items() if re.match(re.escape(k) + r'(-|$|\d)', m[1])), '')
            jump = re.split(r'[.:-]', m[2])[0] != re.split(r'[.:-]', m[3])[0]
            rows.append({'nombre': m[1], 'de': m[2], 'a': m[3], 'ojo': why, 'salto': jump})
    return sorted(rows, key=lambda r: (not r['ojo'], not r['salto'], r['nombre']))


def pending():
    if not shutil.which('checkupdates'):
        raise RuntimeError('Falta una herramienta: sudo pacman -S pacman-contrib')
    done = subprocess.run(['checkupdates'], capture_output=True, text=True, timeout=120)
    if done.returncode not in (0, 2):
        raise RuntimeError(why())
    return parse(done.stdout)


def why(run=subprocess.run):
    """checkupdates solo dice «no puedo». Se repite su consulta, en su copia aparte, para saber qué pasa."""
    copy = Path(os.environ.get('CHECKUPDATES_DB') or Path(os.environ.get('TMPDIR') or '/tmp') / f'checkup-db-{os.getuid()}')
    try:
        said = run(['fakeroot', '--', 'pacman', '-Sy', '--disable-sandbox-filesystem', '--dbpath', str(copy), '--logfile', '/dev/null'], capture_output=True, text=True, timeout=60,
                   env={**os.environ, 'LC_ALL': 'C.UTF-8'})
        said = said.stdout + said.stderr
    except (OSError, subprocess.SubprocessError):
        said = ''
    if re.search(r'signature from .* is invalid|invalid or corrupted database', said):
        return 'Un servidor está a medio renovarse y su lista aún no cuadra con su firma. No es cosa de tu equipo: suele arreglarse solo en unas horas.'
    if re.search(r'could not resolve|failed to connect|timed out|unreachable', said, re.I):
        return 'No llego a los servidores. Mira si hay red.'
    return 'Los servidores no contestan bien ahora mismo. Prueba dentro de un rato.'


def news(raw=None, days=21, now=None):
    """Avisos oficiales de Arch: a veces piden un paso a mano antes de actualizar."""
    try:
        if raw is None:
            with urllib.request.urlopen(urllib.request.Request('https://archlinux.org/feeds/news/', headers={'User-Agent': 'Ágora'}), timeout=10) as r:
                raw = r.read(1_000_000)
        rows = []
        for item in ET.fromstring(raw).iter('item'):
            at = parsedate_to_datetime(item.findtext('pubDate')).timestamp()
            if (now or time.time()) - at < days * 86400:
                body = ' '.join(re.sub(r'<[^>]+>', ' ', html.unescape(item.findtext('description') or '')).split())
                rows.append({'titulo': item.findtext('title') or '', 'url': item.findtext('link') or '', 'texto': body[:300], 'at': at, 'manual': 'manual intervention' in (body + (item.findtext('title') or '')).casefold()})
        return rows
    except (OSError, ET.ParseError, TypeError, ValueError):
        return None


def failing():
    names = set()
    for scope in ((), ('--user',)):
        names |= {line.split()[0] for line in out('systemctl', *scope, '--failed', '--no-legend', '--plain').splitlines() if line.split()}
    return sorted(names)


def versions():
    return dict(line.split(' ', 1) for line in out('pacman', '-Q').splitlines() if ' ' in line)


def snapshots():
    """¿Hay instantáneas del sistema? Solo si snapper está configurado."""
    return bool(shutil.which('snapper')) and Path('/etc/snapper/configs/root').exists()


RESTART = {'linux-cachyos': 'el núcleo', 'linux-zen': 'el núcleo', 'linux': 'el núcleo', 'linux-lts': 'el núcleo', 'linux-firmware': 'el software de tus componentes', 'amd-ucode': 'el software del procesador', 'systemd': 'el arranque', 'glibc': 'la base del sistema',
           'mesa': 'los gráficos', 'kwin': 'las ventanas', 'plasma-workspace': 'el escritorio', 'qt6-base': 'las ventanas', 'dbus': 'la base del sistema'}


def boot():
    try:
        return Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    except OSError:
        return ''


def hurdle(power=Path('/sys/class/power_supply'), lock=Path('/var/lib/pacman/db.lck')):
    """Por qué no conviene empezar ahora, o ''."""
    def read(p):
        try:
            return p.read_text().strip()
        except OSError:
            return ''
    plugged = [read(p) for p in power.glob('*/online')]
    left = [int(v) for v in map(read, power.glob('BAT*/capacity')) if v.isdigit()]
    if left and '1' not in plugged and min(left) < 40:
        return f'Queda un {min(left)} % de batería. Enchufa el portátil: si se apaga a medias, puede no arrancar.'
    if shutil.disk_usage('/').free < 4e9:
        return 'Queda muy poco sitio en el disco. Libera al menos 4 GB antes.'
    if lock.exists():
        return 'Otro programa está instalando algo ahora mismo. Espera a que acabe.'
    return ''


def prepare():
    """Apunta cómo está todo y deja el guion que ejecuta la mini consola."""
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    for old in ('fin', 'resultado.json'):
        (STATE / old).unlink(missing_ok=True)
    files._atomic(STATE / 'antes.json', {'at': time.time(), 'fallos': failing(), 'versiones': versions(), 'foto': snapshots()})
    script, end = STATE / 'actualizar.sh', shlex.quote(str(STATE / 'fin'))
    lines = ['#!/usr/bin/env bash', "say() { printf '\\e[1;36m$ %s\\e[0m\\n' \"$1\"; }"]
    if snapshots() and 'snap-pac' not in versions():         # con snap-pac, el punto de vuelta se guarda solo
        lines += ["say 'sudo snapper create'", f'sudo snapper -c root create -c number -d "Antes de actualizar con Ágora" || {{ echo "No pude guardar el punto de vuelta. No sigo."; echo 9 > {end}; exit 9; }}']
    lines += ["say 'sudo pacman -Syu'", 'sudo pacman -Syu', f'code=$?; echo $code > {end}; exit $code', '']
    script.write_text('\n'.join(lines))
    script.chmod(0o700)
    return ['/usr/bin/bash', str(script)]


def result(**data):
    """Cómo acabó la última. Se guarda para seguir sabiéndolo si Ágora se reinicia; al arrancar de nuevo, el reinicio ya está hecho."""
    path = STATE / 'resultado.json'
    if data:
        files._atomic(path, data | {'arranque': boot(), 'at': time.time()})
    try:
        now = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    if now.get('arranque') != boot():
        now['reiniciar'] = False
    return now


def finished():
    return (STATE / 'fin').exists() and (STATE / 'antes.json').exists()


def review():
    """Qué cambió y qué se ha roto desde el punto de vuelta."""
    before, code = json.loads((STATE / 'antes.json').read_text()), int((STATE / 'fin').read_text().strip() or 1)
    now, old = versions(), before['versiones']
    changed = {n: (old[n], now[n]) for n in now if n in old and old[n] != now[n]}
    broken = [u for u in failing() if u not in before['fallos']]
    nimbo = []
    for name, test in (('las ventanas de Ágora', 'import PyQt6.QtWidgets'), ('los habitantes', 'import gi;gi.require_version("GtkLayerShell","0.1");from gi.repository import GtkLayerShell')):
        if subprocess.run(['/usr/bin/python', '-c', test], capture_output=True, timeout=20).returncode:
            nimbo.append(name)
    kernel = out('uname', '-r').strip()
    why = [RESTART[n] for n in RESTART if n in changed]
    if kernel and not Path('/usr/lib/modules', kernel).is_dir() and 'el núcleo' not in why:
        why.insert(0, 'el núcleo')
    return {'codigo': code, 'cambios': len(changed), 'rotos': broken, 'nimbo': nimbo, 'reiniciar': bool(why), 'por': list(dict.fromkeys(why)), 'foto': before.get('foto', False), 'volver': back(changed)}


def back(changed, cache=CACHE):
    """Orden para volver a las versiones de antes, si siguen en la caché. '' si falta alguna: medio sistema viejo es peor que uno nuevo."""
    found = []
    for name, (old, _) in changed.items():
        hits = [p for p in cache.glob(f'{name}-{old}-*.pkg.tar.*') if not p.name.endswith('.sig')]
        if not hits:
            return ''
        found.append(str(hits[0]))
    return 'sudo pacman -U ' + ' '.join(map(shlex.quote, found)) if found else ''
