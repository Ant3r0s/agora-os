#!/usr/bin/python
"""Memoria visual: lee de vez en cuando la ventana que miras y te deja buscar en ella.

Apagada de fábrica. Todo se queda en este PC: el texto y una miniatura, con caducidad. No mira aplicaciones excluidas,
ventanas privadas, la sesión bloqueada ni nada mientras esté en pausa. Ningún modelo la lee sin tu permiso para esa búsqueda.
"""
import difflib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from contextlib import closing
from pathlib import Path

import nimbo_permisos as policy

ROOT = Path.home() / '.local/state/nimbo/recuerdos'
CONFIG = Path.home() / '.config/nimbo/recuerdos.json'
EVERY, SAME = 12, 90                 # segundos entre miradas y espera mínima en una ventana que no cambia de título
MAX_BYTES = 600_000_000
DEFAULT = {'dias': 7, 'pausa': 0, 'excluidas': ['keepass', 'bitwarden', '1password', 'kwallet', 'pinentry', 'polkit', 'authenticator'],
           'palabras': ['incógnito', 'incognito', 'navegación privada', 'private browsing', 'inprivate', 'contraseña', 'password', 'iniciar sesión', 'banco', 'bbva', 'santander', 'caixabank', 'ing.es', 'paypal', 'bizum',
                        'gmail', 'outlook', 'correo', 'proton mail', 'whatsapp', 'telegram', 'historia clínica', 'mi salud']}
SECRET = re.compile(r'\b(?:\d[ -]?){13,19}\b|\b[A-Z]{2}\d{2}(?: ?\d{4}){4,5}\b|\b(?:sk|gsk|ghp|AKIA)[-_A-Za-z0-9]{12,}|\b\d{8}[A-Z]\b')


def config():
    try:
        data = json.loads(CONFIG.read_text())
        return {k: data[k] if isinstance(data.get(k), type(v)) else v for k, v in DEFAULT.items()}
    except (OSError, ValueError, AttributeError):
        return dict(DEFAULT)


def configure(**changes):
    now = config()
    for key, value in changes.items():
        if key not in DEFAULT:
            raise ValueError('Ajuste no válido')
        now[key] = value
    now['dias'] = max(1, min(30, int(now['dias'])))
    for key in ('excluidas', 'palabras'):
        now[key] = [str(w).strip()[:60] for w in now[key] if len(str(w).strip()) > 1][:100]
    policy._atomic(CONFIG, now)
    return now


def fold(text):
    import unicodedata
    return ''.join(c for c in unicodedata.normalize('NFKD', str(text).casefold()) if not unicodedata.combining(c))


def allowed(app, title, settings=None):
    settings = settings or config()
    where, what = fold(app), fold(app + ' ' + title)
    return bool(app) and not any(fold(w) in where for w in settings['excluidas']) and not any(fold(w) in what for w in settings['palabras'])


def db():
    ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    conn = sqlite3.connect(ROOT / 'indice.db', timeout=5)
    os.chmod(ROOT / 'indice.db', 0o600)
    conn.execute('pragma secure_delete=ON')
    conn.execute("create virtual table if not exists vistas using fts5(texto, titulo, app, at unindexed, foto unindexed, tokenize='unicode61 remove_diacritics 2')")
    return conn


def store(text, title, app, photo=None, at=None):
    text = SECRET.sub('▮▮▮▮', text)
    with closing(db()) as conn, conn:
        conn.execute('insert into vistas values(?,?,?,?,?)', (text[:20000], title[:300], app[:80], at or time.time(), photo or ''))


def search(query, limit=30):
    """Busca por palabras; admite el principio de una palabra. Lo más reciente, primero."""
    words = re.findall(r'\w+', query)[:8]
    if not words or not (ROOT / 'indice.db').exists():
        return []
    match = ' '.join(f'"{w}"*' for w in words)
    with closing(db()) as conn:
        rows = conn.execute("select rowid,titulo,app,at,foto,snippet(vistas,0,'«','»',' … ',22) from vistas where vistas match ? order by at desc limit ?", (match, limit)).fetchall()
    return [dict(zip(('id', 'titulo', 'app', 'at', 'foto', 'trozo'), r)) for r in rows]


def recent(limit=30):
    if not (ROOT / 'indice.db').exists():
        return []
    with closing(db()) as conn:
        rows = conn.execute('select rowid,titulo,app,at,foto,substr(texto,1,160) from vistas order by at desc limit ?', (limit,)).fetchall()
    return [dict(zip(('id', 'titulo', 'app', 'at', 'foto', 'trozo'), r)) for r in rows]


def photo(row):
    path = ROOT / 'fotos' / Path(row['foto']).name if row.get('foto') else None
    return path if path and path.is_file() else None


def forget(ident=None, since=None):
    """Borra una vista, las posteriores a un momento, o todas."""
    if ident is None and since is None:
        shutil.rmtree(ROOT, ignore_errors=True)
        return
    if not (ROOT / 'indice.db').exists():
        return
    where, value = ('rowid=?', ident) if ident is not None else ('at>?', since)
    with closing(db()) as conn, conn:
        for (name,) in conn.execute(f'select foto from vistas where {where}', (value,)).fetchall():
            if name:
                (ROOT / 'fotos' / Path(name).name).unlink(missing_ok=True)
        conn.execute(f'delete from vistas where {where}', (value,))


def clean(days):
    limit = time.time() - days * 86400
    with closing(db()) as conn, conn:
        conn.execute('delete from vistas where at<?', (limit,))
    photos = sorted((ROOT / 'fotos').glob('*.jpg'), key=lambda p: p.stat().st_mtime)
    size = sum(p.stat().st_size for p in photos)
    for path in photos:
        if path.stat().st_mtime < limit or size > MAX_BYTES:
            size -= path.stat().st_size
            path.unlink(missing_ok=True)


def stats():
    if not (ROOT / 'indice.db').exists():
        return {'vistas': 0, 'mb': 0}
    with closing(db()) as conn:
        count = conn.execute('select count(*) from vistas').fetchone()[0]
    return {'vistas': count, 'mb': round(sum(p.stat().st_size for p in ROOT.rglob('*') if p.is_file()) / 1e6, 1)}


def missing():
    """Qué falta instalar, o ''."""
    if not shutil.which('tesseract'):
        return 'sudo pacman -S tesseract tesseract-data-spa tesseract-data-eng'
    langs = subprocess.run(['tesseract', '--list-langs'], capture_output=True, text=True, timeout=10).stdout.split()
    return '' if 'spa' in langs else 'sudo pacman -S tesseract-data-spa'


# ---------- la mirada ----------
def active():
    from bridge import run
    row = run("const w=workspace.activeWindow;return w&&!w.minimized?[String(w.resourceClass||w.desktopFileName||''),String(w.caption||'')]:['',''];")
    return (str(row[0]), str(row[1])) if isinstance(row, list) and len(row) == 2 else ('', '')


def locked():
    done = subprocess.run(['qdbus6', 'org.freedesktop.ScreenSaver', '/ScreenSaver', 'org.freedesktop.ScreenSaver.GetActive'], capture_output=True, text=True, timeout=4)
    return done.stdout.strip() != 'false'


def grab(target):
    subprocess.run(['spectacle', '--new-instance', '-b', '-n', '-a', '-o', str(target)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=12, check=True)


def read_text(image):
    done = subprocess.run(['tesseract', str(image), '-', '-l', 'spa+eng', '--psm', '3'], capture_output=True, text=True, errors='replace', timeout=40, env={**os.environ, 'OMP_THREAD_LIMIT': '1'})
    lines = [' '.join(line.split()) for line in done.stdout.splitlines()]
    return '\n'.join(line for line in lines if sum(c.isalnum() for c in line) > 2)


def shrink(source, target):
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QImage
    image = QImage(str(source))
    if image.isNull():
        return False
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    ok = image.scaledToWidth(min(960, image.width()), Qt.TransformationMode.SmoothTransformation).save(str(target), 'JPG', 42)
    target.chmod(0o600)
    return ok


class Eye:
    def __init__(self):
        self.last_key, self.last_at, self.last_text = None, 0.0, ''

    def look(self, now=None):
        """Una mirada. Devuelve por qué no guardó nada, o 'guardada'."""
        now, settings = now or time.time(), config()
        if settings['pausa'] > now:
            return 'en pausa'
        policy.require('pantalla', 'Memoria visual')
        if locked():
            return 'bloqueado'
        app, title = active()
        if not allowed(app, title, settings) or 'nimbo' in app.casefold() or app == 'plasmashell':
            return 'excluida'
        key = app, title
        if key == self.last_key and now - self.last_at < SAME:
            return 'sin cambios'
        with tempfile.TemporaryDirectory(prefix='nimbo-vista-', dir=os.environ.get('XDG_RUNTIME_DIR')) as folder:      # en memoria, no en disco
            image = Path(folder) / 'vista.png'
            grab(image)
            if active() != key:                      # cambió de ventana mientras: podría ser una excluida
                return 'cambió'
            text = read_text(image)
            self.last_key, self.last_at = key, now
            if len(text) < 25 or difflib.SequenceMatcher(None, text[:3000], self.last_text[:3000]).quick_ratio() > .97:
                return 'repetida'
            if any(fold(w) in fold(text[:1500]) for w in ('contraseña', 'iniciar sesion', 'numero de tarjeta')):
                return 'delicada'
            self.last_text = text
            name = time.strftime('%Y%m%d-%H%M%S.jpg', time.localtime(now))
            store(text, title, app, name if shrink(image, ROOT / 'fotos' / name) else '', now)
        return 'guardada'


def serve():
    import nimbo_extras
    eye, cleaned = Eye(), 0
    while nimbo_extras.on('recuerdos'):
        try:
            if time.time() - cleaned > 3600:
                clean(config()['dias'])
                cleaned = time.time()
            eye.look()
        except policy.Denied:
            pass
        except Exception as error:
            print('recuerdos:', type(error).__name__, str(error)[:160], flush=True)
            time.sleep(30)
        time.sleep(EVERY)


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'buscar':
        for row in search(' '.join(sys.argv[2:])):
            print(time.strftime('%d/%m %H:%M', time.localtime(row['at'])), row['titulo'], '·', row['trozo'])
    else:
        serve()
