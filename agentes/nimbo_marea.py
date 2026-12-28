#!/usr/bin/python
"""La marea: cómo estaba cada carpeta en cualquier momento de los últimos treinta días.

Cada diez minutos mira tus carpetas y, de lo que ha cambiado, guarda una copia que comparte el sitio con el original (reflink de Btrfs):
no ocupa nada hasta que el archivo cambia o se borra. No mira carpetas ocultas ni las que se rehacen solas.
Es local, solo la puedes leer tú, y «Olvidar» la borra de verdad.
"""
import contextlib
import fcntl
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

HOME = Path.home()
STORE = HOME / '.local/state/nimbo/marea'
SETTINGS = HOME / '.config/nimbo/marea.json'
FICLONE = 0x40049409
DAYS, MOST, SMALL, HUGE, CROWD = 30, 8_000_000_000, 20_000_000, 4_000_000_000, 60_000
SKIP = {'node_modules', '__pycache__', 'venv', 'env', 'target', 'dist', 'build', 'lost+found', 'site-packages'}
HALF = ('.crdownload', '.part', '.parte', '.tmp', '.swp', '~', '.lock')


def _xdg(name, other):
    try:
        done = subprocess.run(['xdg-user-dir', name], capture_output=True, text=True, timeout=4).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        done = ''
    return Path(done) if done and Path(done) != HOME else HOME / other


def settings():
    try:
        row = json.loads(SETTINGS.read_text())
    except (OSError, ValueError):
        row = {}
    if not isinstance(row.get('carpetas'), list):
        row['carpetas'] = [str(_xdg(a, b)) for a, b in (('DOCUMENTS', 'Documentos'), ('DESKTOP', 'Escritorio'), ('DOWNLOAD', 'Descargas'), ('PICTURES', 'Imágenes'))]
    row['activa'] = row.get('activa', True) is True
    return row


def configure(**changes):
    row = {**settings(), **changes}
    SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    half = SETTINGS.with_suffix('.tmp')
    half.write_text(json.dumps(row, ensure_ascii=False, indent=1))
    os.replace(half, SETTINGS)
    return row


def roots():
    """Las carpetas que se recuerdan, sin repetir las que están dentro de otra."""
    rows = sorted({os.path.abspath(p) for p in settings()['carpetas']})
    return [r for r in rows if r != str(HOME) and not any(r != o and r.startswith(o + '/') for o in rows)]


def root_of(path):
    path = os.path.abspath(path)
    return next((r for r in roots() if path == r or path.startswith(r + '/')), None)


def add_root(path):
    path = os.path.abspath(path)
    if path == str(HOME) or not path.startswith(str(HOME) + '/') or '/.' in path[len(str(HOME)):]:
        raise ValueError('Elige una carpeta normal de las tuyas, no la carpeta personal entera ni una oculta.')
    configure(carpetas=[*settings()['carpetas'], path])


def connect():
    STORE.mkdir(mode=0o700, parents=True, exist_ok=True)
    db = sqlite3.connect(STORE / 'marea.db', timeout=10)
    db.execute('PRAGMA journal_mode=WAL')
    db.executescript('''CREATE TABLE IF NOT EXISTS v(id INTEGER PRIMARY KEY, path TEXT NOT NULL, at REAL NOT NULL, size INTEGER, mtime INTEGER, piece INTEGER, base INTEGER DEFAULT 0, until REAL);
        CREATE INDEX IF NOT EXISTS vp ON v(path,at);CREATE INDEX IF NOT EXISTS vu ON v(until);CREATE TABLE IF NOT EXISTS root(path TEXT PRIMARY KEY, since REAL, seen REAL);''')
    return db


def piece(ident):
    return STORE / 'piezas' / f'{ident % 256:02x}' / str(ident)


def _span(folder):
    """Todo lo que cuelga de una carpeta, en orden de ruta."""
    folder = os.path.abspath(folder).rstrip('/')
    return folder + '/', folder + '0'                    # «0» es el carácter que sigue a «/»


def _keep(source, ident, size):
    """Una copia que comparte sitio con el original. False si este disco no sabe y es grande."""
    target = piece(ident)
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with open(source, 'rb') as a, open(target, 'wb') as b:
        os.fchmod(b.fileno(), 0o600)
        try:
            fcntl.ioctl(b, FICLONE, a.fileno())
            return True
        except OSError:
            if size > SMALL:
                b.close()
                target.unlink()
                return False
            shutil.copyfileobj(a, b)
            return True


def _walk(root):
    count, todo = 0, [root]
    while todo:
        folder = todo.pop()
        with os.scandir(folder) as rows:                 # si no se puede leer, mejor no decir que se ha borrado todo
            found = list(rows)
        for r in found:
            if r.name.startswith('.') or r.is_symlink():
                continue
            if r.is_dir():
                if r.name not in SKIP and os.access(r.path, os.R_OK | os.X_OK):
                    todo.append(r.path)
            elif r.is_file() and not r.name.endswith(HALF):
                count += 1
                if count > CROWD:
                    raise OverflowError
                with contextlib.suppress(OSError):
                    info = r.stat()
                    if info.st_size <= HUGE:
                        yield r.path, info


def scan(now=None):
    """Una pasada por todas las carpetas. Devuelve cuántas versiones nuevas hay."""
    now, fresh = now or time.time(), 0
    if not settings()['activa']:
        return 0
    STORE.mkdir(mode=0o700, parents=True, exist_ok=True)
    with open(STORE / '.lock', 'a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 0
        room = shutil.disk_usage(STORE)
        if room.free < max(3e9, room.total * .04):       # con el disco lleno, lo primero es no estorbar
            with contextlib.closing(connect()) as db:
                prune(db, now, MOST // 8)
            return 0
        with contextlib.closing(connect()) as db:
            for root in roots():
                if os.path.isdir(root):
                    try:
                        fresh += _scan(db, root, now)
                    except OverflowError:
                        print('marea: demasiados archivos en', root, flush=True)
                    except OSError as error:
                        print('marea:', root, type(error).__name__, flush=True)
            prune(db, now)
    return fresh


def _scan(db, root, now):
    low, high = _span(root)
    known = {p: (i, s, m, k) for i, p, s, m, k in db.execute('SELECT id,path,size,mtime,piece FROM v WHERE path>? AND path<? AND until IS NULL', (low, high))}
    first = db.execute('SELECT 1 FROM root WHERE path=?', (root,)).fetchone() is None
    seen, fresh, n = set(), 0, 0
    top = db.execute('SELECT MAX(id) FROM v').fetchone()[0] or 0
    # Una marca antes de empezar: si se corta a medias, los números usados no se repiten.
    for path, info in _walk(root):
        seen.add(path)
        old = known.get(path)
        if old and old[3] and (old[1], old[2]) == (info.st_size, info.st_mtime_ns):
            continue
        if not old and info.st_size > SMALL and now - info.st_mtime < 20:
            continue                                     # aún se está escribiendo
        top += 1
        try:
            kept = _keep(path, top, info.st_size)
            after = os.stat(path)
        except OSError:
            piece(top).unlink(missing_ok=True)
            continue
        if not kept or (after.st_size, after.st_mtime_ns) != (info.st_size, info.st_mtime_ns):
            piece(top).unlink(missing_ok=True)           # cambió mientras se copiaba: a la próxima
            continue
        if old:
            db.execute('UPDATE v SET until=? WHERE id=?', (now, old[0]))
        db.execute('INSERT INTO v(id,path,at,size,mtime,piece,base) VALUES(?,?,?,?,?,?,?)', (top, path, now, info.st_size, info.st_mtime_ns, top, int(first)))
        fresh += 1
        n += 1
        if n % 500 == 0:
            db.commit()
    for path, old in known.items():
        if path not in seen and not os.path.lexists(path):
            db.execute('UPDATE v SET until=? WHERE id=?', (now, old[0]))
            fresh += 1
    db.execute('INSERT INTO root VALUES(?,?,?) ON CONFLICT(path) DO UPDATE SET seen=excluded.seen', (root, now, now))
    db.commit()
    return fresh


def _drop(db, rows):
    for (ident,) in rows:
        piece(ident).unlink(missing_ok=True)
        db.execute('DELETE FROM v WHERE id=?', (ident,))
    db.commit()


def prune(db, now, most=MOST):
    """Lo que dejó de estar hace más de treinta días, y lo más antiguo si entre todo ocupa demasiado."""
    _drop(db, db.execute('SELECT id FROM v WHERE until<?', (now - DAYS * 86400,)).fetchall())
    total, extra = 0, []
    for ident, size in db.execute('SELECT id,size FROM v WHERE until IS NOT NULL ORDER BY until DESC').fetchall():
        total += size
        if total > most:
            extra.append((ident,))
    _drop(db, extra)
    live = roots()
    for (root,) in db.execute('SELECT path FROM root').fetchall():
        if root not in live:                             # ya no se recuerda: fuera lo guardado
            low, high = _span(root)
            _drop(db, db.execute('SELECT id FROM v WHERE path>? AND path<?', (low, high)).fetchall())
            db.execute('DELETE FROM root WHERE path=?', (root,))
            db.commit()


# ---------- mirar ----------
def since(path):
    """Desde cuándo hay recuerdo de esa carpeta. 0 si no lo hay."""
    root = root_of(path)
    if not root or not (STORE / 'marea.db').exists():
        return 0
    with contextlib.closing(connect()) as db:
        row = db.execute('SELECT since FROM root WHERE path=?', (root,)).fetchone()
    return row[0] if row else 0


def _row(r):
    return {'id': r[0], 'path': r[1], 'at': r[2], 'size': r[3], 'mtime': r[4] / 1e9, 'until': r[5], 'archivo': str(piece(r[0]))}


def then(folder, when):
    """Qué había en una carpeta en ese momento: (archivos, subcarpetas {nombre: cuántos archivos})."""
    low, high = _span(folder)
    files, folders = [], {}
    with contextlib.closing(connect()) as db:
        for r in db.execute('SELECT id,path,at,size,mtime,until FROM v WHERE path>? AND path<? AND at<=? AND (until IS NULL OR until>?)', (low, high, when, when)):
            rest = r[1][len(low):]
            if '/' in rest:
                name = rest.split('/', 1)[0]
                folders[name] = folders.get(name, 0) + 1
            else:
                files.append(_row(r))
    return files, folders


def changes(folder, start, end):
    """Momentos en los que cambió algo dentro: [(cuándo, cuántos nuevos o cambiados, cuántos idos)]."""
    low, high = _span(folder)
    rows = {}
    with contextlib.closing(connect()) as db:
        for at, n in db.execute('SELECT at,COUNT(*) FROM v WHERE path>? AND path<? AND base=0 AND at BETWEEN ? AND ? GROUP BY at', (low, high, start, end)):
            rows[at] = [n, 0]
        for at, n in db.execute('SELECT until,COUNT(*) FROM v a WHERE path>? AND path<? AND until BETWEEN ? AND ? AND NOT EXISTS(SELECT 1 FROM v b WHERE b.path=a.path AND b.at=a.until) GROUP BY until', (low, high, start, end)):
            rows.setdefault(at, [0, 0])[1] = n
    return [(at, a, b) for at, (a, b) in sorted(rows.items())]


def what_changed(folder, start, end, limit=200):
    """Qué cambió entre dos momentos: [(ruta, 'nuevo' | 'cambiado' | 'borrado', cuándo)]."""
    low, high = _span(folder)
    out = []
    with contextlib.closing(connect()) as db:
        for path, at in db.execute('SELECT path,at FROM v WHERE path>? AND path<? AND base=0 AND at>? AND at<=? ORDER BY at DESC LIMIT ?', (low, high, start, end, limit)):
            before = db.execute('SELECT 1 FROM v WHERE path=? AND until=?', (path, at)).fetchone()
            out.append((path, 'cambiado' if before else 'nuevo', at))
        for path, at in db.execute('SELECT path,until FROM v a WHERE path>? AND path<? AND until>? AND until<=? AND NOT EXISTS(SELECT 1 FROM v b WHERE b.path=a.path AND b.at=a.until) ORDER BY until DESC LIMIT ?', (low, high, start, end, limit)):
            out.append((path, 'borrado', at))
    return sorted(out, key=lambda r: -r[2])[:limit]


def versions(path):
    """Las versiones guardadas de un archivo, de la más nueva a la más antigua, sin contar la de ahora."""
    if not (STORE / 'marea.db').exists():
        return []
    with contextlib.closing(connect()) as db:
        rows = [_row(r) for r in db.execute('SELECT id,path,at,size,mtime,until FROM v WHERE path=? ORDER BY at DESC', (os.path.abspath(path),))]
    return [{**r, 'de': 'Memoria de carpetas'} for r in rows if r['until'] or not os.path.exists(path)]


def bring(row):
    """Trae lo de entonces: a su sitio si está libre; si no, al lado, con la fecha en el nombre."""
    path, source = Path(row['path']), Path(row['archivo'])
    if not source.is_file():
        raise ValueError('Esa versión ya no se guarda.')
    path.parent.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime('%d-%m-%Y %H.%M', time.localtime(row['mtime']))
    for n in range(60):
        target = path if n == 0 else path.with_name(f"{path.stem} (como estaba el {stamp}{'' if n == 1 else ' ' + str(n)}){path.suffix}")
        try:
            with open(target, 'xb') as b, open(source, 'rb') as a:
                try:
                    fcntl.ioctl(b, FICLONE, a.fileno())
                except OSError:
                    shutil.copyfileobj(a, b)
            os.utime(target, (row['mtime'], row['mtime']))
            return str(target)
        except FileExistsError:
            continue
    raise ValueError('Ya hay demasiadas copias de esa versión.')


def forget(path):
    """Borra de verdad todo lo guardado de un archivo o de una carpeta."""
    if not (STORE / 'marea.db').exists():
        return 0
    path = os.path.abspath(path)
    low, high = _span(path)
    with contextlib.closing(connect()) as db:
        rows = db.execute('SELECT id FROM v WHERE path=? OR (path>? AND path<?)', (path, low, high)).fetchall()
        _drop(db, rows)
    return len(rows)


def weight():
    """(versiones guardadas, bytes que ocuparía lo que ya no está igual que ahora)."""
    if not (STORE / 'marea.db').exists():
        return 0, 0
    with contextlib.closing(connect()) as db:
        return db.execute('SELECT COUNT(*),COALESCE(SUM(CASE WHEN until IS NULL THEN 0 ELSE size END),0) FROM v').fetchone()


if __name__ == '__main__':
    started = time.monotonic()
    count = scan()
    if count or '-v' in sys.argv:
        print(f'marea: {count} cambios en {time.monotonic() - started:.1f} s', flush=True)
