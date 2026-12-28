"""Modo juego y copia de partidas. Al jugar se aparta lo que estorba; al cerrar vuelve todo y se guarda la partida."""
import hashlib
import json
import os
import re
import subprocess
import time
import zipfile
from pathlib import Path

import nimbo_biblioteca as juegoteca
import nimbo_permisos as files

STATE = Path.home() / '.local/state/nimbo/modo-juego.json'
COPIES = juegoteca.ROOT / 'copias'
PARK = ('nimbo-habitantes', 'nimbo-recuerdos', 'nimbo-gestos')
LAUNCHERS = ('steam', 'lutris', 'heroic', 'bottles', 'minigalaxy', 'itch')      # se quedan abiertos todo el día: con ellos no
KEEP, BIG, ALL = 15, 40_000_000, 250_000_000


def _run(*args):
    return subprocess.run(list(args), capture_output=True, text=True, timeout=10)


def state():
    try:
        data = json.loads(STATE.read_text())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def begin(key, name, run=_run):
    """Aparta los servicios que estén encendidos y pide rendimiento. Apunta cómo estaba para devolverlo."""
    if any(w in key.casefold() for w in LAUNCHERS):
        return {}
    old = state()
    if old:
        return old
    parked = [u for u in PARK if run('systemctl', '--user', 'is-active', u).stdout.strip() == 'active']
    try:
        profile = run('powerprofilesctl', 'get').stdout.strip()
    except OSError:
        profile = ''
    row = {'juego': key, 'nombre': name, 'desde': time.time(), 'apartados': parked, 'energia': profile, 'visto': False}
    files._atomic(STATE, row)
    if parked:
        run('systemctl', '--user', 'stop', *parked)
    if profile == 'balanced':
        run('powerprofilesctl', 'set', 'performance')
    return row


def finish(run=_run):
    """Lo devuelve todo. Un servicio que hayas apagado mientras tanto se queda apagado."""
    row = state()
    if not row:
        return {}
    import nimbo_extras
    units = {u: k for k, u in nimbo_extras.UNITS.items()}
    back = [u for u in row.get('apartados', []) if u in PARK and nimbo_extras.on(units.get(u, '')) ]
    if back:
        run('systemctl', '--user', 'start', *back)
    if row.get('energia') == 'balanced' and run('powerprofilesctl', 'get').stdout.strip() == 'performance':
        run('powerprofilesctl', 'set', 'balanced')
    STATE.unlink(missing_ok=True)
    row['minutos'] = round((time.time() - row['desde']) / 60)
    if row['juego'].startswith('exe:'):
        try:
            row['copia'] = bool(save(row['juego'][4:], row['desde']))
        except (OSError, ValueError, zipfile.BadZipFile) as error:
            row['problema'] = str(error)[:160]
    if row.get('visto'):
        log(row)
    return row


def log(row):
    path = STATE.with_name('partidas.json')
    try:
        rows = json.loads(path.read_text())
    except (OSError, ValueError):
        rows = []
    files._atomic(path, (rows + [{'juego': row['juego'], 'nombre': row['nombre'], 'at': row['desde'], 'minutos': row['minutos']}])[-500:])


def played():
    """Minutos jugados por juego."""
    try:
        rows = json.loads(STATE.with_name('partidas.json').read_text())
    except (OSError, ValueError):
        return {}
    out = {}
    for r in rows:
        out[r['juego']] = out.get(r['juego'], 0) + r['minutos']
    return out


def running(key, apps=()):
    """¿Sigue abierto? Un .exe se busca por su burbuja; uno instalado, por su ventana."""
    if not key.startswith('exe:'):
        return key[4:].removesuffix('.desktop').casefold() in {str(a).removesuffix('.desktop').casefold() for a in apps}
    import psutil
    place = str(juegoteca.prefix(key[4:]))
    for p in psutil.process_iter(['name', 'cmdline']):
        if p.info['name'] == 'bwrap' and place in (p.info['cmdline'] or []) and 'wineboot' not in ' '.join(p.info['cmdline']):
            return True
    return False


def turn(apps=(), now=None):
    """Una vuelta de vigilancia: devuelve la partida cuando se acaba."""
    row, now = state(), now or time.time()
    if not row:
        return {}
    if running(row['juego'], apps):
        if not row['visto']:
            files._atomic(STATE, {**row, 'visto': True})
        return {}
    if not row['visto'] and now - row['desde'] < 150:   # todavía arrancando
        return {}
    return finish()


# ----- partidas -----
def saves(ident, since=0):
    """[(nombre dentro de la copia, archivo)]: lo tuyo del Windows de juguete y lo que el juego cambió en su carpeta."""
    place = juegoteca.prefix(ident)
    row = next((r for r in juegoteca.load()['exes'] if r['id'] == ident), None)
    found, total = [], 0
    skip = re.compile(r'(?i)/(temp|cache|caches|shadercache|crashdumps|logs?|inetcache)(/|$)')
    for base, _, names in os.walk(place):
        inside = '/' + os.path.relpath(base, place)
        if inside.startswith('/windows/') and not inside.startswith('/windows/drive_c/users') and inside.count('/') >= 3 or skip.search(inside) or inside.startswith(('/.cache', '/windows/dosdevices')):
            continue
        for n in names:
            f = Path(base) / n
            if not f.is_symlink() and f.is_file() and not (inside == '/windows' and n.endswith('.reg')):
                found.append(('p/' + str(f.relative_to(place)), f))
    if row:
        home = Path(row['ruta']).parent
        for base, _, names in os.walk(home):
            for n in names:
                f = Path(base) / n
                if not f.is_symlink() and f.is_file() and since and f.stat().st_mtime >= since - 5 and f.suffix.lower() not in ('.exe', '.dll', '.log', '.dmp'):
                    found.append(('j/' + str(f.relative_to(home)), f))
    out = []
    for name, f in found:
        size = f.stat().st_size
        if size <= BIG and total + size <= ALL:
            total += size
            out.append((name, f))
    return out


def history(ident):
    """Copias, de la más nueva a la más antigua: [(archivo, cuándo, MB)]."""
    return [(f, f.stat().st_mtime, f.stat().st_size / 1e6) for f in sorted((COPIES / ident).glob('*.zip'), reverse=True)]


def save(ident, since=0, note=''):
    """Una copia, solo si algo ha cambiado desde la última."""
    if not re.fullmatch(r'[0-9a-f]{10}', ident):
        raise ValueError('Juego no válido')
    old = history(ident)
    if old:                                            # lo que ya estaba en la última copia sigue contando
        with zipfile.ZipFile(old[0][0]) as z:
            inside = {n for n in z.namelist() if n.startswith('j/')}
        row = next((r for r in juegoteca.load()['exes'] if r['id'] == ident), None)
        extra = [(n, Path(row['ruta']).parent / n[2:]) for n in inside] if row else []
    else:
        extra = []
    rows = dict(saves(ident, since))
    rows.update({n: f for n, f in extra if f.is_file() and not f.is_symlink()})
    if not rows:
        return None
    mark = hashlib.sha256()
    for n, f in sorted(rows.items()):
        mark.update(n.encode() + b'\0' + hashlib.sha256(f.read_bytes()).digest())
    mark = mark.hexdigest()
    if old:
        with zipfile.ZipFile(old[0][0]) as z:
            if z.comment.decode(errors='replace') == mark:
                return None
    folder = COPIES / ident
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    target = folder / (time.strftime('%Y-%m-%d %H.%M.%S') + (' ' + note if note else '') + '.zip')
    temporary = target.with_suffix('.tmp')
    with zipfile.ZipFile(temporary, 'w', zipfile.ZIP_DEFLATED, strict_timestamps=False) as z:
        for n, f in sorted(rows.items()):
            z.write(f, n)
        z.comment = mark.encode()
    os.replace(temporary, target)
    for f, *_ in history(ident)[KEEP:]:
        f.unlink()
    return target


def restore(ident, copy):
    """Vuelve a una partida anterior. Antes guarda la de ahora."""
    if running('exe:' + ident):
        raise RuntimeError('Cierra antes el juego')
    copy = Path(copy)
    if copy.parent != COPIES / ident or not copy.is_file():
        raise ValueError('Esa copia no es de este juego')
    row = next((r for r in juegoteca.load()['exes'] if r['id'] == ident), None)
    if not row:
        raise ValueError('Ese juego ya no está en la lista')
    roots = {'p/': juegoteca.prefix(ident).resolve(), 'j/': Path(row['ruta']).parent.resolve()}
    with zipfile.ZipFile(copy) as z:
        content = {n: z.read(n) for n in z.namelist()}
        dates = {i.filename: time.mktime((*i.date_time, 0, 0, -1)) for i in z.infolist()}
    plan = []
    for n, data in content.items():
        root = roots.get(n[:2])
        target = (root / n[2:]) if root else None
        if not target or not target.parent.resolve().is_relative_to(root) or target.is_symlink():
            raise ValueError('La copia tiene una ruta rara y no la toco')
        plan.append((target, data, dates[n]))
    save(ident, time.time() - 30 * 86400, 'antes de volver')
    for target, data, date in plan:
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(target.name + '.nimbo')
        temporary.write_bytes(data)
        os.utime(temporary, (date, date))
        os.replace(temporary, target)
    return len(plan)
