"""El Editor sin ventana: leer y escribir sin estropear el archivo, y recordar todas sus versiones."""
import contextlib
import difflib
import hashlib
import os
import shutil
import sqlite3
import time
import uuid
import zlib
from pathlib import Path

STORE = Path.home() / '.local/share/nimbo-editor/versiones.sqlite'
BIG, HUGE, KEEP, DAYS = 700_000, 40_000_000, 150, 60
CODES = ('utf-8', 'cp1252', 'latin-1')


class Raro(Exception):
    """Con palabras para quien lo lee."""


def read(path):
    """(texto, forma): la forma recuerda codificación, saltos y marca, para devolverlo igual."""
    path = Path(path)
    if path.stat().st_size > HUGE:
        raise Raro('Pasa de 40 MB. Ábrelo desde la terminal con «less».')
    raw = path.read_bytes()
    for mark, code in ((b'\xef\xbb\xbf', 'utf-8-sig'), (b'\xff\xfe', 'utf-16'), (b'\xfe\xff', 'utf-16')):
        if raw.startswith(mark):
            text, code = raw.decode(code, 'replace'), code
            break
    else:
        if b'\0' in raw[:20000]:
            raise Raro('No es texto: es un archivo de programa o de datos.')
        for code in CODES:
            with contextlib.suppress(UnicodeDecodeError):
                text = raw.decode(code)
                break
    lines = '\r\n' if text.count('\r\n') * 2 > text.count('\n') and '\r\n' in text else '\n'
    return text.replace('\r\n', '\n').replace('\r', '\n') if lines == '\r\n' or '\r' in text else text, {'code': code, 'lines': lines, 'raro': '\r' in text and lines == '\n'}


def write(path, text, shape):
    """Entero o nada: si se va la luz a medias, el de antes sigue ahí."""
    real = Path(os.path.realpath(path))                  # un enlace se queda como enlace
    if shape['lines'] != '\n':
        text = text.replace('\n', shape['lines'])
    try:
        raw = text.encode(shape['code'])
    except UnicodeEncodeError:
        raw, shape['code'] = text.encode('utf-8'), 'utf-8'      # le has puesto algo que no cabía en la de antes
    there = real.exists()
    if there and real.stat().st_nlink > 1 or not os.access(real.parent, os.W_OK):
        real.write_bytes(raw)
        return real.stat().st_mtime_ns
    half = real.with_name(f'.agora-{uuid.uuid4().hex[:12]}.parte')
    try:
        with open(half, 'xb') as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        if there:
            shutil.copymode(real, half)
            with contextlib.suppress(OSError):
                for name in os.listxattr(real):
                    os.setxattr(half, name, os.getxattr(real, name))
        half.replace(real)
    finally:
        half.unlink(missing_ok=True)
    return real.stat().st_mtime_ns


# ---------- versiones ----------
@contextlib.contextmanager
def _db():
    STORE.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fresh = not STORE.exists()
    db = sqlite3.connect(STORE, timeout=15)
    try:
        with db:
            db.execute('CREATE TABLE IF NOT EXISTS versiones(id INTEGER PRIMARY KEY, ruta TEXT, cuando REAL, huella TEXT, texto BLOB)')
            db.execute('CREATE INDEX IF NOT EXISTS por_ruta ON versiones(ruta, cuando)')
            yield db
    finally:
        db.close()
    if fresh:
        STORE.chmod(0o600)


def secret(path):
    """De los archivos con claves no se guardan copias."""
    p = Path(path)
    return p.name.startswith('.env') or p.suffix in ('.pem', '.key', '.kdbx', '.gpg') or p.name in ('id_rsa', 'id_ed25519', 'credentials.json', '.netrc', '.pgpass') or '.ssh' in p.parts or '.gnupg' in p.parts


def remember(path, text, gap=0):
    """Guarda esta versión si ha cambiado. Con gap, la última se pisa si es más joven que eso."""
    if secret(path) or len(text) > 5_000_000:
        return
    path, mark, now = str(path), hashlib.sha256(text.encode('utf-8', 'replace')).hexdigest(), time.time()
    with _db() as db:
        last = db.execute('SELECT id, cuando, huella FROM versiones WHERE ruta=? ORDER BY cuando DESC LIMIT 2', (path,)).fetchall()
        if last and last[0][2] == mark:
            return
        if gap and len(last) > 1 and now - last[1][1] < gap:
            db.execute('DELETE FROM versiones WHERE id=?', (last[0][0],))
        db.execute('INSERT INTO versiones(ruta, cuando, huella, texto) VALUES(?,?,?,?)', (path, now, mark, zlib.compress(text.encode('utf-8', 'replace'))))
        db.execute('DELETE FROM versiones WHERE ruta=? AND id NOT IN (SELECT id FROM versiones WHERE ruta=? ORDER BY cuando DESC LIMIT ?)', (path, path, KEEP))
        db.execute('DELETE FROM versiones WHERE cuando<?', (now - DAYS * 86400,))


def versions(path):
    with _db() as db:
        return db.execute('SELECT id, cuando FROM versiones WHERE ruta=? ORDER BY cuando DESC', (str(path),)).fetchall()


def version(ident):
    with _db() as db:
        row = db.execute('SELECT texto FROM versiones WHERE id=?', (ident,)).fetchone()
    return zlib.decompress(row[0]).decode() if row else ''


def forget(path):
    with _db() as db:
        db.execute('DELETE FROM versiones WHERE ruta=?', (str(path),))


def differences(old, new):
    """[(signo, línea)] con tres líneas de alrededor."""
    out = []
    for line in difflib.unified_diff(old.split('\n'), new.split('\n'), lineterm='', n=3):
        if line.startswith(('---', '+++')):
            continue
        out.append(('@', '') if line.startswith('@@') else (line[:1], line[1:]))
        if len(out) > 4000:
            break
    return out


# ---------- color y forma ----------
def lexer(path, text=''):
    from pygments.lexers import TextLexer, get_lexer_for_filename, guess_lexer
    from pygments.util import ClassNotFound
    try:
        return get_lexer_for_filename(Path(path).name if path else 'a.txt', text[:3000], stripnl=False, ensurenl=False)
    except ClassNotFound:
        if text.startswith('#!'):
            with contextlib.suppress(ClassNotFound):
                return guess_lexer(text[:2000], stripnl=False, ensurenl=False)
        return TextLexer(stripnl=False, ensurenl=False)


KINDS = (('Comment', 'comment'), ('Literal.String', 'string'), ('Literal.Number', 'number'), ('Keyword', 'key'), ('Name.Function', 'fn'), ('Name.Class', 'fn'), ('Name.Builtin', 'builtin'), ('Name.Decorator', 'builtin'),
         ('Name.Tag', 'key'), ('Name.Attribute', 'fn'), ('Name.Constant', 'number'), ('Operator.Word', 'key'), ('Generic.Heading', 'fn'), ('Generic.Subheading', 'fn'), ('Generic.Strong', 'key'), ('Generic.Inserted', 'string'), ('Generic.Deleted', 'comment'))


def paint(lex, text):
    """[[(desde, largo, color)] por línea]"""
    rows, x, names = [[]], 0, {}
    for kind, value in lex.get_tokens(text):
        if kind not in names:
            said = str(kind).removeprefix('Token.')
            names[kind] = next((c for k, c in KINDS if said.startswith(k)), '')
        for k, piece in enumerate(value.split('\n')):
            if k:
                rows.append([])
                x = 0
            n = len(piece.encode('utf-16-le')) // 2 if not piece.isascii() else len(piece)      # Qt cuenta en UTF-16
            if n and names[kind]:
                rows[-1].append((x, n, names[kind]))
            x += n
    return rows


def indent_of(text):
    """Con qué se sangra aquí."""
    import re
    seen = {}
    for line in text.split('\n')[:1500]:
        m = re.match(r'(\t| +)\S', line)
        if m:
            key = '\t' if m[1] == '\t' else ' ' * (len(m[1]) if len(m[1]) in (2, 3, 4, 8, 1) else 0)
            seen[key] = seen.get(key, 0) + 1
    seen.pop('', None)
    if not seen:
        return '    '
    best = max(seen, key=seen.get)
    return best if best == '\t' or len(best) > 1 or seen[best] > 5 else '    '


COMMENTS = {'#': 'python bash sh zsh fish ruby perl yaml toml make docker ini conf cfg r nginx', '//': 'javascript js typescript ts tsx jsx c cpp java go rust kotlin swift php scss css3 csharp json5 qml', '--': 'sql lua haskell', '%': 'tex latex matlab'}


def comment_of(lex):
    names = {a.lower() for a in lex.aliases}
    return next((sign for sign, row in COMMENTS.items() if names & set(row.split())), '#')


def files_in(folder, most=6000):
    """Los archivos de un proyecto, sin lo que se rehace solo."""
    from nimbo_marea import SKIP
    out, todo, folder = [], [str(folder)], str(folder)
    while todo and len(out) < most:
        here = todo.pop(0)
        with contextlib.suppress(OSError):
            for e in sorted(os.scandir(here), key=lambda e: e.name.lower()):
                if e.name.startswith('.') or e.name in SKIP:
                    continue
                if e.is_dir(follow_symlinks=False):
                    todo.append(e.path)
                elif e.is_file():
                    out.append(os.path.relpath(e.path, folder))
    return out
