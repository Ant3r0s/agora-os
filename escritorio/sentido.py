"""Buscar por lo que recuerdas y no por el nombre: «aquel papel del seguro del coche» encuentra scan_0043.pdf. Todo dentro de este PC.

Un modelo pequeño convierte cada texto en una posición; lo que habla de lo mismo queda cerca. El índice guarda esa posición y un trocito para enseñarlo, solo para ti.
    sentido.py --repasa [segundos]    lee lo nuevo, despacio (lo llama Ágora cuando no haces nada)
    sentido.py --sirve                contesta búsquedas, una por línea; lo enciende la lupa y se apaga solo
"""
import contextlib
import json
import os
import re
import secrets
import select
import shutil
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import modelos

BOOK = Path(os.environ.get('AGORA_SENTIDO') or Path.home() / '.local/share/nimbo/sentido.db')
CONF = Path.home() / '.config/nimbo/sentido.json'
KINDS = ('.pdf', '.docx', '.odt', '.xlsx', '.pptx', '.txt', '.md', '.png', '.jpg', '.jpeg', '.webp', '.tif', '.tiff')
PICTURES = ('.png', '.jpg', '.jpeg', '.webp', '.tif', '.tiff')
SECRET = re.compile(r'contrase|password|passwd|clave|credencial|recovery|semilla|\bseed\b|\btoken|wallet|\.env', re.I)
SKIP = ('node_modules', '__pycache__', 'venv', 'site-packages', 'dist', 'build')
PIECE, PIECES, MOST, IDLE = 800, 6, 25 << 20, 60
CLOSE, LEAD = .56, .045                                  # lo que hay que parecerse, y lo que hay que destacar de lo normal


def ready():
    return modelos.ready('buscar') and shutil.which('llama-server') is not None


def conf(**new):
    try:
        got = json.loads(CONF.read_text())
    except (OSError, ValueError):
        got = {}
    if new:
        got.update(new)
        CONF.parent.mkdir(parents=True, exist_ok=True)
        CONF.write_text(json.dumps(got))
    return {'activo': got.get('activo') is not False}


def on():
    return ready() and conf()['activo']


def book():
    BOOK.parent.mkdir(parents=True, exist_ok=True)
    fresh = not BOOK.exists()
    db = sqlite3.connect(BOOK, timeout=10)
    if fresh:
        BOOK.chmod(0o600)
    db.execute('PRAGMA journal_mode=WAL')
    db.executescript('''CREATE TABLE IF NOT EXISTS cosas(clase TEXT, ref TEXT, titulo TEXT, at REAL, marca TEXT, PRIMARY KEY(clase, ref));
        CREATE TABLE IF NOT EXISTS trozos(clase TEXT, ref TEXT, n INT, asoma TEXT, sitio BLOB);
        CREATE INDEX IF NOT EXISTS por_cosa ON trozos(clase, ref);''')
    return db


def forget_all():
    for end in ('', '-wal', '-shm'):
        BOOK.with_name(BOOK.name + end).unlink(missing_ok=True)


def count():
    if not BOOK.exists():
        return 0
    with contextlib.closing(book()) as db:
        return db.execute('SELECT count(*) FROM cosas WHERE marca NOT LIKE "-%"').fetchone()[0]


# ---------- el modelo ----------
class Modelo:
    def __init__(self):
        self.proc = None

    def start(self):
        if self.proc and self.proc.poll() is None:
            return
        import psutil
        if psutil.virtual_memory().available < 700e6:
            raise RuntimeError('Ahora mismo no hay memoria libre para buscar así.')
        with socket.socket() as s:
            s.bind(('127.0.0.1', 0))
            self.port = s.getsockname()[1]
        self.key = secrets.token_hex(16)
        self.proc = subprocess.Popen(['choom', '-n', '900', '--', 'nice', '-n', '10', 'llama-server', '-m', str(modelos.path('buscar', 'granite-107m-q8.gguf')), '--embedding', '--pooling', 'cls', '--host', '127.0.0.1', '--port', str(self.port),
                                      '--device', 'none', '-ngl', '0', '-t', '3', '-c', '2048', '-b', '512', '-ub', '512', '-np', '4', '--no-ui', '--offline'], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                     env={**os.environ, 'LLAMA_API_KEY': self.key})
        until = time.monotonic() + 20
        while time.monotonic() < until and self.proc.poll() is None:
            with contextlib.suppress(OSError), urllib.request.urlopen(f'http://127.0.0.1:{self.port}/health', timeout=1) as answer:
                if answer.status == 200:
                    return
            time.sleep(.05)
        self.stop()
        raise RuntimeError('El buscador no ha arrancado.')

    def stop(self):
        proc, self.proc = self.proc, None
        if proc and proc.poll() is None:
            proc.terminate()
            with contextlib.suppress(subprocess.TimeoutExpired):
                proc.wait(3)

    def place(self, texts):
        """La posición de cada texto: filas de longitud uno."""
        import numpy as np
        self.start()
        request = urllib.request.Request(f'http://127.0.0.1:{self.port}/v1/embeddings', json.dumps({'input': texts}).encode(), {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + self.key})
        try:
            with urllib.request.urlopen(request, timeout=60) as answer:
                rows = sorted(json.load(answer)['data'], key=lambda d: d['index'])
        except urllib.error.HTTPError:                   # demasiadas palabras raras para una sola lectura: con la mitad se entiende
            if max(map(len, texts)) < 100:
                raise
            return self.place([t[:max(90, len(t) // 2)] for t in texts])
        got = np.array([d['embedding'] for d in rows], np.float32)
        return got / np.maximum(np.linalg.norm(got, axis=1, keepdims=True), 1e-9)


# ---------- qué se lee ----------
def folders():
    import casa
    home = Path.home()
    return list(dict.fromkeys(p for p in (casa.special('Documentos'), casa.special('Descargas'), casa.special('Escritorio')) if p.is_dir() and p != home))


def paths(roots=None):
    """(ruta, fecha, peso) de tus documentos, sin carpetas ocultas ni de programas, y sin lo que por el nombre guarde claves."""
    for root in roots or folders():
        for base, dirs, names in os.walk(root):
            if '.git' in dirs or 'package.json' in names or 'pyvenv.cfg' in names:
                dirs[:] = []
                continue
            dirs[:] = [d for d in dirs if not d.startswith('.') and d not in SKIP and not SECRET.search(d)]
            for name in names:
                if name.startswith('.') or not name.lower().endswith(KINDS) or SECRET.search(name):
                    continue
                path = os.path.join(base, name)
                with contextlib.suppress(OSError):
                    st = os.lstat(path)
                    if os.path.stat.S_ISREG(st.st_mode) and 0 < st.st_size < MOST:
                        yield path, st.st_mtime, st.st_size


def read(path):
    """El texto, también si es un papel escaneado."""
    import ia_local
    path = Path(path)
    if path.suffix.lower() in PICTURES:
        out = ia_local.read(path)
        return out if len(re.findall(r'[a-záéíóúñ]{4,}', out.lower())) >= 8 else ''       # una foto sin letras da ruido
    try:
        return ia_local.read(path)
    except ValueError:
        if path.suffix.lower() != '.pdf':
            raise
    import tempfile
    with tempfile.TemporaryDirectory(prefix='agora-') as d:                              # un PDF que es una foto: se leen las dos primeras hojas
        subprocess.run(['pdftoppm', '-r', '130', '-l', '2', '-png', str(path), d + '/h'], capture_output=True, timeout=40, check=False)
        return '\n'.join(subprocess.run(['tesseract', str(p), '-', '-l', 'spa+eng'], capture_output=True, text=True, timeout=60, check=False).stdout for p in sorted(Path(d).glob('*.png')))


def cut(text):
    """Trozos de unas ciento treinta palabras, partidos donde respira el texto."""
    text, out = re.sub(r'[ \t]+', ' ', re.sub(r'([^\w\s])\1{3,}', r'\1', text)).strip(), []
    while text and len(out) < PIECES:
        if len(text) <= PIECE:
            out.append(text)
            break
        k = max(text.rfind('\n', 300, PIECE), text.rfind('. ', 300, PIECE) + 1, 0) or max(text.rfind(' ', 300, PIECE), 0) or PIECE
        out.append(text[:k].strip())
        text = text[k:].strip()
    return [t for t in out if len(t) > 15]


def pretty(name):
    return re.sub(r'[_\-.]+', ' ', os.path.splitext(name)[0]).strip()


def things():
    """Todo lo que se puede encontrar: (clase, ref, título, fecha, marca, cómo leerlo)."""
    for path, at, big in sorted(paths(), key=lambda r: (r[0].lower().endswith(PICTURES), -r[1])):       # lo que cuesta poco y lo más nuevo, antes
        yield 'archivo', path, os.path.basename(path), at, f'{at:.0f}/{big}', lambda p=path: read(p)
    with contextlib.suppress(Exception):
        import notas_motor
        for n in notas_motor.everything():
            yield 'nota', n['id'] or n['ruta'], n['titulo'], n['at'], f"{n['at']:.0f}", lambda n=n: n['texto']
    with contextlib.suppress(Exception):
        import fotos_motor
        with fotos_motor.base() as db:
            rows = db.execute("SELECT ruta, nombre, at, leido FROM fotos WHERE length(leido) > 40").fetchall()
        for r in rows:
            yield 'foto', r['ruta'], r['nombre'], r['at'], str(len(r['leido'])), lambda r=r: r['leido']
    with contextlib.suppress(Exception):
        import correo_motor
        for account in correo_motor.accounts():
            box = correo_motor.Cuenta(account)
            with box.db() as db:
                rows = db.execute("SELECT ident, asunto, asoma, nombre, max(fecha) AS fecha FROM mensajes WHERE carpeta NOT IN (SELECT nombre FROM carpetas WHERE papel IN ('basura','papelera')) GROUP BY ident ORDER BY fecha DESC LIMIT 4000").fetchall()
            for r in rows:
                yield 'correo', r['ident'], r['asunto'] or '(sin asunto)', r['fecha'], '1', lambda r=r: f"{r['nombre'] or ''}: {r['asoma'] or ''}"


def tidy(seconds=60, stop=lambda: False, source=things, model=None):
    """Lee lo nuevo y olvida lo que ya no está. Devuelve cuántas ha leído y cuántas quedan."""
    model, until, read_now, left, seen, batch = model or Modelo(), time.monotonic() + seconds, 0, 0, set(), []
    with contextlib.closing(book()) as db:
        known = {(k, r): m for k, r, m in db.execute('SELECT clase, ref, marca FROM cosas')}

        def put():
            nonlocal read_now
            if not batch:
                return
            texts = [(k, t) for k, row in enumerate(batch) for t in row[5]]
            vectors = model.place([f'{pretty(batch[k][2])}. {t}' for k, t in texts])
            with db:
                for kind, ref, title, at, mark, pieces in batch:
                    db.execute('DELETE FROM trozos WHERE clase=? AND ref=?', (kind, ref))
                    db.execute('INSERT OR REPLACE INTO cosas VALUES(?,?,?,?,?)', (kind, ref, title, at, mark))
                for n, ((k, t), v) in enumerate(zip(texts, vectors)):
                    db.execute('INSERT INTO trozos VALUES(?,?,?,?,?)', (batch[k][0], batch[k][1], n, ' '.join(t.split())[:200], (v * 127).round().astype('int8').tobytes()))
            read_now += len(batch)
            batch.clear()
        try:
            for kind, ref, title, at, mark, load in source():
                seen.add((kind, ref))
                if known.get((kind, ref), '').lstrip('-') == mark:
                    continue
                if stop() or time.monotonic() > until:
                    left += 1
                    continue
                try:
                    pieces = cut(load())
                except Exception:                        # un archivo roto no para a los demás; no se reintenta hasta que cambie
                    pieces = []
                if not pieces:
                    with db:
                        db.execute('DELETE FROM trozos WHERE clase=? AND ref=?', (kind, ref))
                        db.execute('INSERT OR REPLACE INTO cosas VALUES(?,?,?,?,?)', (kind, ref, title, at, '-' + mark))
                    continue
                batch.append((kind, ref, title, at, mark, pieces))
                if sum(len(b[5]) for b in batch) >= 12:
                    put()
            put()
            gone = [k for k in known if k not in seen]
            with db:
                for kind, ref in gone:
                    db.execute('DELETE FROM trozos WHERE clase=? AND ref=?', (kind, ref))
                    db.execute('DELETE FROM cosas WHERE clase=? AND ref=?', (kind, ref))
        finally:
            model.stop()
    return read_now, left


# ---------- buscar ----------
class Indice:
    """El índice en memoria; se vuelve a leer solo si ha cambiado."""

    def __init__(self, model=None):
        self.model, self.mark, self.rows, self.all = model or Modelo(), None, [], None

    def fresh(self):
        import numpy as np
        mark = [p.stat().st_mtime for p in (BOOK, BOOK.with_name(BOOK.name + '-wal')) if p.exists()]
        if mark == self.mark:
            return
        with contextlib.closing(book()) as db:
            got = db.execute('SELECT t.clase, t.ref, c.titulo, t.asoma, c.at, t.sitio FROM trozos t JOIN cosas c ON c.clase=t.clase AND c.ref=t.ref').fetchall()
        self.mark, self.rows = mark, [r[:5] for r in got]
        self.all = np.frombuffer(b''.join(r[5] for r in got), np.int8).reshape(len(got), -1).astype(np.float32) / 127 if got else None

    def search(self, words, most=5):
        self.fresh()
        if self.all is None:
            return []
        scores = self.all @ self.model.place([words])[0]
        normal, out = float(scores.mean()), {}
        for k in scores.argsort()[::-1][:most * 8]:
            kind, ref, title, peek, at = self.rows[k]
            if scores[k] < CLOSE or (len(self.rows) > 20 and scores[k] - normal < LEAD * 2) or len(out) >= most:
                break
            if (kind, ref) not in out and (kind not in ('archivo', 'foto') or os.path.exists(ref)):
                out[kind, ref] = {'clase': kind, 'ref': ref, 'titulo': title, 'detalle': peek, 'at': at, 'parecido': round(float(scores[k]), 3)}
        return list(out.values())


class Criado:
    """Quien pregunta (la lupa, los agentes) habla con un proceso aparte: así no carga con el modelo."""

    def __init__(self):
        self.job, self.lock = None, threading.Lock()

    def ask(self, words, most=5, wait=8):
        with self.lock:
            if self.job is None or self.job.poll() is not None:
                self.job = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), '--sirve'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
            try:
                self.job.stdin.write(json.dumps({'busca': words, 'n': most}, ensure_ascii=False) + '\n')
                self.job.stdin.flush()
                line = self.job.stdout.readline() if select.select([self.job.stdout], [], [], wait)[0] else ''
                return json.loads(line)
            except (OSError, ValueError):
                self.job.kill()
                self.job.wait()
                return []


_servant = Criado()


def search(words, most=5):
    words = ' '.join(str(words).split())[:300]
    return _servant.ask(words, most) if len(words.split()) >= 2 and on() and BOOK.exists() else []


def serve():
    index = Indice()
    try:
        while select.select([sys.stdin], [], [], IDLE)[0]:
            line = sys.stdin.readline()
            if not line:
                break
            try:
                ask = json.loads(line)
                got = index.search(ask['busca'], ask.get('n', 5))
            except Exception as error:
                print('sentido', type(error).__name__, file=sys.stderr)
                got = []
            print(json.dumps(got, ensure_ascii=False), flush=True)
    finally:
        index.model.stop()


if __name__ == '__main__':
    if sys.argv[1:2] == ['--sirve']:
        serve()
    elif sys.argv[1:2] == ['--repasa']:
        import fcntl
        import signal
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
        BOOK.parent.mkdir(parents=True, exist_ok=True)
        with open(BOOK.with_suffix('.llave'), 'w') as key:
            try:
                fcntl.flock(key, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                sys.exit(0)
            if on():
                print(json.dumps(tidy(float((sys.argv[2:] or ['60'])[0]))))
    else:
        for r in search(' '.join(sys.argv[1:])):
            print(r['parecido'], r['clase'], '·', r['titulo'][:60])
