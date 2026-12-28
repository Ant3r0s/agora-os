"""Máquina del tiempo: cómo estaba un archivo antes. Junta las instantáneas del sistema, Git, la memoria de carpetas y las copias que hace Ágora.

Nunca pisa el archivo de ahora: lo de antes se guarda al lado, con la fecha en el nombre.
"""
import difflib
import hashlib
import json
import os
import re
import subprocess
import time
import xml.etree.ElementTree as ET
from pathlib import Path

HOME = Path.home()
SHOTS = (('/home', Path('/home/.snapshots')), (str(HOME), HOME / '.snapshots'), ('/', Path('/.snapshots')))
BIG = 60_000_000
SETUP = ('sudo snapper -c home create-config /home && sudo snapper -c home set-config ALLOW_USERS="$USER" SYNC_ACL=yes TIMELINE_CREATE=yes TIMELINE_LIMIT_HOURLY=12 TIMELINE_LIMIT_DAILY=7 TIMELINE_LIMIT_WEEKLY=2 TIMELINE_LIMIT_MONTHLY=0 TIMELINE_LIMIT_YEARLY=0 '
         '&& sudo systemctl enable --now snapper-timeline.timer snapper-cleanup.timer')


def readable():
    """¿Hay instantáneas de tu carpeta que se puedan leer?"""
    return any(os.access(folder, os.R_OK | os.X_OK) and root != '/' for root, folder in SHOTS)


def snapshots(path):
    rows = []
    for root, folder in SHOTS:
        if not path.is_relative_to(root) or not os.access(folder, os.R_OK | os.X_OK):
            continue
        for shot in folder.iterdir():
            old = shot / 'snapshot' / path.relative_to(root)
            try:
                if not shot.name.isdigit() or not old.is_file():
                    continue
                when = ET.parse(shot / 'info.xml').getroot().findtext('date') if (shot / 'info.xml').exists() else None
                at = time.mktime(time.strptime(when, '%Y-%m-%d %H:%M:%S')) - time.timezone if when else shot.stat().st_mtime
                rows.append({'at': at, 'de': 'Instantánea', 'archivo': str(old)})
            except (OSError, ValueError, ET.ParseError):
                pass
    return rows


def _git(path, *args, text=True):
    # Sin ganchos ni filtros del repositorio: solo leer.
    return subprocess.run(['git', '-c', 'core.fsmonitor=false', '-c', 'core.hooksPath=/dev/null', '-C', str(path.parent), *args], capture_output=True, text=text, timeout=15, env={**os.environ, 'GIT_OPTIONAL_LOCKS': '0', 'LC_ALL': 'C.UTF-8'})


def commits(path, most=40):
    try:
        top = _git(path, 'rev-parse', '--show-toplevel')
        if top.returncode:
            return []
        inside = str(path.resolve().relative_to(Path(top.stdout.strip()).resolve()))
        done = _git(path, 'log', f'-{most}', '--format=%H%x09%ct%x09%s', '--', path.name)
    except (OSError, ValueError, subprocess.SubprocessError):
        return []
    return [{'at': int(at), 'de': 'Git · ' + title[:60], 'git': [sha, inside]} for sha, at, title in (line.split('\t', 2) for line in done.stdout.splitlines() if line.count('\t') >= 2)]


def copies(path):
    """Lo que había antes de que Codex o Claude lo cambiaran."""
    from nimbo_copias import ROOT
    rows = []
    for index in ROOT.glob('*/*/indice.json'):
        try:
            row = json.loads(index.read_text()).get(str(path))
            if row and isinstance(row.get('antes'), str):
                file = index.parent / row['antes']
                if file.is_file():
                    rows.append({'at': index.parent.stat().st_ctime, 'de': 'Antes de un cambio de la IA', 'archivo': str(file)})
        except (OSError, ValueError, AttributeError):
            pass
    return rows


def tide(path):
    """Lo que ha guardado la memoria de carpetas, que mira cada diez minutos."""
    try:
        import nimbo_marea
        return nimbo_marea.versions(path)
    except Exception:                                    # sin ella, quedan las demás fuentes
        return []


def content(path, row):
    if 'git' in row:
        done = _git(path, 'cat-file', 'blob', row['git'][0] + ':' + row['git'][1], text=False)
        if done.returncode:
            raise RuntimeError('En esa versión el archivo no existía con ese nombre')
        return done.stdout
    file = Path(row['archivo'])
    if file.stat().st_size > BIG:
        raise RuntimeError('Es demasiado grande para verlo aquí')
    return file.read_bytes()


def versions(path):
    """Versiones distintas entre sí, de la más nueva a la más antigua. Lo igual se junta."""
    path = Path(path)
    now = hashlib.sha256(path.read_bytes()).digest() if path.is_file() and path.stat().st_size <= BIG else b''
    out, last = [], now
    for row in sorted(snapshots(path) + commits(path) + copies(path) + tide(path), key=lambda r: -r['at']):
        try:
            data = content(path, row)
        except (OSError, RuntimeError, subprocess.SubprocessError):
            continue
        mark = hashlib.sha256(data).digest()
        if mark != last:
            out.append({**row, 'bytes': len(data)})
            last = mark
    return out


def compare(path, row):
    """Qué cambió desde entonces, en texto; o '' si no es texto."""
    path = Path(path)
    old = content(path, row)
    try:
        before, after = old.decode(), path.read_text() if path.is_file() else ''
    except (UnicodeDecodeError, OSError):
        return ''
    lines = list(difflib.unified_diff(before.splitlines(), after.splitlines(), 'entonces', 'ahora', lineterm='', n=2))
    return '\n'.join(lines[:600]) or 'Es igual que ahora.'


def bring(path, row):
    """Deja la versión de entonces al lado. Nunca pisa nada."""
    path = Path(path)
    stamp = time.strftime('%d-%m-%Y %H.%M', time.localtime(row['at']))
    data = content(path, row)
    for n in range(1, 50):
        target = path.with_name(f"{path.stem} (como estaba el {stamp}{'' if n == 1 else ' ' + str(n)}){path.suffix}")
        try:
            with open(target, 'xb') as f:
                f.write(data)
            return target
        except FileExistsError:
            continue
    raise RuntimeError('Ya hay demasiadas copias de esa versión')


def clean(text):
    return re.sub(r'[\x00-\x08\x0b-\x1f\x7f]', '', text)
