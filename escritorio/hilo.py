"""El hilo: de dónde salió cada archivo. Se apunta en este PC y no sale de él.

Cada archivo lleva un número propio pegado (un atributo del disco), así que se le sigue aunque cambie de nombre o de carpeta.
Si un programa lo guarda de nuevo y pierde el número, se le reconoce por el sitio.
"""
import contextlib
import os
import secrets
import sqlite3
import time
import urllib.parse
from pathlib import Path

FILE = Path.home() / '.local/share/nimbo-hilo/hilo.sqlite'
MARK = 'user.nimbo.hilo'
KINDS = {'web': 'Se bajó de', 'correo': 'Llegó en un correo de', 'charla': 'Salió de la conversación', 'archivo': 'Se hizo a partir de', 'captura': 'Captura de'}


def _db():
    FILE.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fresh = not FILE.exists()
    db = sqlite3.connect(FILE, timeout=4)
    if fresh:
        FILE.chmod(0o600)
    db.execute('CREATE TABLE IF NOT EXISTS hilo(ident TEXT, path TEXT, kind TEXT, what TEXT, ref TEXT, at REAL)')
    db.execute('CREATE INDEX IF NOT EXISTS por_ident ON hilo(ident)')
    db.execute('CREATE INDEX IF NOT EXISTS por_sitio ON hilo(path)')
    db.execute('CREATE INDEX IF NOT EXISTS por_origen ON hilo(kind, ref)')
    db.row_factory = sqlite3.Row
    return db


def _mark(path):
    with contextlib.suppress(OSError, UnicodeDecodeError):
        return os.getxattr(path, MARK).decode()
    return ''


def clean(url):
    """Una dirección sin lo que va detrás de la interrogación ni usuario: ahí suelen ir las llaves."""
    p = urllib.parse.urlsplit(url)
    host = p.hostname or ''
    return urllib.parse.urlunsplit((p.scheme, host + (f':{p.port}' if p.port else ''), p.path, '', '')) if p.scheme in ('http', 'https') and host else ''


def note(path, kind, what, ref=''):
    path = os.path.realpath(path)
    if kind not in KINDS or not os.path.isfile(path):
        return False
    ident = _mark(path)
    if not ident:
        ident = secrets.token_hex(8)
        try:
            os.setxattr(path, MARK, ident.encode())
        except OSError:
            ident = ''                                   # una memoria USB no admite el número: queda el sitio
    with contextlib.closing(_db()) as db, db:
        db.execute('INSERT INTO hilo VALUES(?,?,?,?,?,?)', (ident, path, kind, ' '.join(str(what).split())[:240], str(ref)[:900], time.time()))
    return True


def tell(path):
    """Lo que se sabe de ese archivo, lo último primero."""
    if not FILE.exists():
        return []
    path, ident = os.path.realpath(path), ''
    ident = _mark(path)
    with contextlib.closing(_db()) as db, db:
        rows = [dict(r) for r in db.execute('SELECT * FROM hilo WHERE ident=? ORDER BY at DESC LIMIT 6', (ident,))] if ident else []
        if ident and rows and rows[0]['path'] != path:
            db.execute('UPDATE hilo SET path=? WHERE ident=?', (path, ident))       # se ha movido
        if not rows and not ident:
            try:
                born = os.stat(path).st_mtime
            except OSError:
                return []
            # Sin número y cambiado después: puede ser el mismo, guardado de nuevo, o uno distinto que ocupa su sitio. Se dice así.
            rows = [{**dict(r), 'dudoso': born > r['at'] + 5 or bool(r['ident'])} for r in db.execute('SELECT * FROM hilo WHERE path=? ORDER BY at DESC LIMIT 6', (path,))]
    return rows


def said(row):
    what = row['what'] or urllib.parse.urlsplit(row['ref']).hostname or ''
    if row['kind'] == 'web':
        host = (urllib.parse.urlsplit(row['ref']).hostname or '').removeprefix('www.')
        what = f'{host}, en «{what}»' if host and what and what != host else host or what
    elif row['kind'] in ('charla', 'archivo'):
        what = f'«{what}»'
    text = f'{KINDS[row["kind"]]} {what}'.strip() + '.'
    return 'El archivo que había aquí con este nombre: ' + text[0].lower() + text[1:] if row.get('dudoso') else text


def same(row, but=''):
    """Los otros archivos que salieron del mismo sitio y siguen existiendo."""
    if not row.get('ref') or not FILE.exists():
        return []
    with contextlib.closing(_db()) as db, db:
        rows = db.execute('SELECT path, MAX(at) FROM hilo WHERE kind=? AND ref=? GROUP BY path ORDER BY 2 DESC LIMIT 60', (row['kind'], row['ref'])).fetchall()
    but = os.path.realpath(but) if but else ''
    return [r[0] for r in rows if r[0] != but and os.path.isfile(r[0])]


def forget(path=''):
    """Olvidar un archivo, o todo."""
    if not FILE.exists():
        return
    with contextlib.closing(_db()) as db, db:
        if path:
            db.execute("DELETE FROM hilo WHERE path=? OR (ident<>'' AND ident=?)", (os.path.realpath(path), _mark(path)))
        else:
            db.execute('DELETE FROM hilo')
    if path:
        with contextlib.suppress(OSError):
            os.removexattr(path, MARK)
