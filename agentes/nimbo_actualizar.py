"""Actualizar sin sustos: qué cambia y si hay avisos de Arch, un punto de vuelta, y después comprobar que todo arranca.

Nimbo no pide ni ve tu contraseña: la actualización corre en Konsole y la confirmas tú.
"""
import html
import json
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
CARE = {'linux': 'el núcleo', 'systemd': 'el arranque y los servicios', 'mesa': 'los gráficos', 'kwin': 'las ventanas', 'plasma': 'el escritorio', 'qt6': 'las ventanas de Nimbo', 'python': 'el motor de Nimbo', 'pyqt6': 'las ventanas de Nimbo',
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
        raise RuntimeError('No pude consultar las novedades. ¿Hay red?')
    return parse(done.stdout)


def news(raw=None, days=21, now=None):
    """Avisos oficiales de Arch: a veces piden un paso a mano antes de actualizar."""
    try:
        if raw is None:
            with urllib.request.urlopen(urllib.request.Request('https://archlinux.org/feeds/news/', headers={'User-Agent': 'Nimbo'}), timeout=10) as r:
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


def prepare():
    """Apunta cómo está todo y deja el guion que se abre en Konsole."""
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    (STATE / 'fin').unlink(missing_ok=True)
    files._atomic(STATE / 'antes.json', {'at': time.time(), 'fallos': failing(), 'versiones': versions(), 'foto': snapshots()})
    script = STATE / 'actualizar.sh'
    lines = ['#!/usr/bin/env bash', 'echo "Nimbo · actualización con punto de vuelta"', 'echo']
    if snapshots():
        lines += ['echo "Guardando una instantánea del sistema…"', 'sudo snapper -c root create -c number -d "Antes de actualizar con Nimbo" || { echo "No pude guardarla. No sigo."; echo 9 > ' + shlex.quote(str(STATE / 'fin')) + '; read -rp "Intro para cerrar"; exit 9; }']
    lines += ['sudo pacman -Syu', f'echo $? > {shlex.quote(str(STATE / "fin"))}', 'echo', 'read -rp "Listo. Vuelve a Nimbo para ver la revisión. Intro para cerrar"', '']
    script.write_text('\n'.join(lines))
    script.chmod(0o700)
    return ['konsole', '-e', 'bash', str(script)]


def finished():
    return (STATE / 'fin').exists() and (STATE / 'antes.json').exists()


def review():
    """Qué cambió y qué se ha roto desde el punto de vuelta."""
    before, code = json.loads((STATE / 'antes.json').read_text()), int((STATE / 'fin').read_text().strip() or 1)
    now, old = versions(), before['versiones']
    changed = {n: (old[n], now[n]) for n in now if n in old and old[n] != now[n]}
    broken = [u for u in failing() if u not in before['fallos']]
    nimbo = []
    for name, test in (('las ventanas de Nimbo', 'import PyQt6.QtWidgets'), ('los habitantes', 'import gi;gi.require_version("GtkLayerShell","0.1");from gi.repository import GtkLayerShell')):
        if subprocess.run(['/usr/bin/python', '-c', test], capture_output=True, timeout=20).returncode:
            nimbo.append(name)
    kernel = out('uname', '-r').strip()
    return {'codigo': code, 'cambios': len(changed), 'rotos': broken, 'nimbo': nimbo, 'reiniciar': bool(kernel) and not Path('/usr/lib/modules', kernel).is_dir(), 'foto': before.get('foto', False), 'volver': back(changed)}


def back(changed, cache=CACHE):
    """Orden para volver a las versiones de antes, si siguen en la caché. '' si falta alguna: medio sistema viejo es peor que uno nuevo."""
    found = []
    for name, (old, _) in changed.items():
        hits = [p for p in cache.glob(f'{name}-{old}-*.pkg.tar.*') if not p.name.endswith('.sig')]
        if not hits:
            return ''
        found.append(str(hits[0]))
    return 'sudo pacman -U ' + ' '.join(map(shlex.quote, found)) if found else ''
