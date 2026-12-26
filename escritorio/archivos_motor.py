"""El motor de Archivos: copiar, mover, tirar y deshacer sin perder nada.

· Nunca pisa: si algo ocupa el sitio, o se guarda con otro nombre o lo de antes va a la papelera.
· Lo que se copia aparece con su nombre cuando está entero, no a medias.
· Todo queda apuntado en un diario y se puede deshacer, también otro día.
Sin ventanas: lo usa archivos.py y se prueba solo.
"""
import contextlib
import ctypes
import errno
import fcntl
import json
import os
import re
import shutil
import sqlite3
import stat
import time
import urllib.parse
import uuid
from pathlib import Path

HOME = Path.home()
STATE = HOME / '.local/state/nimbo/archivos'
CHUNK = 4 << 20
FICLONE = 0x40049409
_libc = ctypes.CDLL(None, use_errno=True)


class Parado(Exception):
    """La persona ha pulsado Parar."""


# ---------- piezas ----------
def exists(path):
    return os.path.lexists(path)


def rename(source, target):
    """Cambia de nombre sin pisar jamás. OSError con EEXIST si el sitio está ocupado."""
    if _libc.renameat2(-100, os.fsencode(source), -100, os.fsencode(target), 1):
        code = ctypes.get_errno()
        if code not in (errno.EINVAL, errno.ENOSYS):
            raise OSError(code, os.strerror(code), str(target))
        if exists(target):                               # discos que no saben hacerlo de una vez (exFAT, algunos de red)
            raise OSError(errno.EEXIST, os.strerror(errno.EEXIST), str(target))
        os.rename(source, target)


def free_name(path):
    """«foto.jpg» → «foto (2).jpg» si ya hay una."""
    path = Path(path)
    if not exists(path):
        return path
    ends = ''.join(path.suffixes[-2:]) if path.name.endswith(('.tar.gz', '.tar.xz', '.tar.zst', '.tar.bz2')) else path.suffix
    if path.is_dir() and not path.is_symlink():
        ends = ''
    base = path.name[:len(path.name) - len(ends)] if ends else path.name
    found = re.fullmatch(r'(.+) \((\d{1,4})\)', base)
    base, n = (found[1], int(found[2]) + 1) if found else (base, 2)
    while exists(path.with_name(f'{base} ({n}){ends}')):
        n += 1
    return path.with_name(f'{base} ({n}){ends}')


def valid(name):
    """El nombre limpio, o ValueError con el motivo."""
    name = name.strip()
    if not name or name in ('.', '..'):
        raise ValueError('Escribe un nombre.')
    if '/' in name or '\0' in name:
        raise ValueError('El nombre no puede llevar «/».')
    if len(os.fsencode(name)) > 255:
        raise ValueError('Ese nombre es demasiado largo.')
    return name


def inside(path, folder):
    """¿path es folder o está dentro? Mirando el sitio real."""
    path, folder = os.path.realpath(path), os.path.realpath(folder)
    return path == folder or path.startswith(folder.rstrip('/') + '/')


def guard(path):
    """Lo que sostiene tu cuenta no se mueve ni se tira."""
    path = Path(path)
    if inside(HOME, path) and not path.is_symlink():
        raise ValueError(f'«{path.name or "/"}» no se puede mover ni tirar: tu carpeta personal está ahí.')
    if path.parent == HOME and path.name in ('.config', '.local', '.ssh', '.gnupg'):
        raise ValueError(f'«{path.name}» guarda los ajustes de tu cuenta. Entra dentro si necesitas tocar algo.')


def weigh(paths, stop=lambda: False):
    """(cuántos archivos, cuántos bytes)."""
    files = size = 0
    todo = [str(p) for p in paths]
    while todo:
        if stop():
            raise Parado
        path = todo.pop()
        try:
            info = os.lstat(path)
            if stat.S_ISDIR(info.st_mode):
                with os.scandir(path) as rows:
                    todo += [r.path for r in rows]
            else:
                files += 1
                size += info.st_size if stat.S_ISREG(info.st_mode) else 0
        except OSError:
            pass
    return files, size


class Paso:
    """Cómo va una operación, para enseñarlo y para poder pararla."""

    def __init__(self, say=lambda paso: None):
        self.say, self.total, self.done, self.name, self.halt, self.last = say, 0, 0, '', False, 0.0

    def check(self):
        if self.halt:
            raise Parado

    def add(self, n, name=''):
        self.done += n
        self.name = name or self.name
        now = time.monotonic()
        if now - self.last > .08:
            self.last = now
            self.say(self)


def _copy_file(source, target, info, paso):
    """Entero o nada: se escribe con otro nombre y se pone el bueno al final."""
    half = f'{os.path.dirname(target)}/.agora-{uuid.uuid4().hex[:12]}.parte'
    try:
        with open(source, 'rb') as a, open(half, 'xb') as b:
            try:
                fcntl.ioctl(b, FICLONE, a.fileno())      # en Btrfs es instantáneo y no ocupa
                paso.add(info.st_size, os.path.basename(source))
            except OSError:
                while data := a.read(CHUNK):
                    paso.check()
                    b.write(data)
                    paso.add(len(data), os.path.basename(source))
                b.flush()
                if b.tell() < info.st_size:
                    raise OSError(errno.EIO, 'Se ha cortado a medias', str(source)) from None
                os.fsync(b.fileno())
        with contextlib.suppress(OSError):               # hay discos que no guardan permisos o etiquetas
            shutil.copystat(source, half)
        rename(half, target)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(half)
        raise


def copy_tree(source, target, paso):
    """Copia lo que sea a un sitio libre. Si falla o se para, no deja restos."""
    paso.check()
    info = os.lstat(source)
    if stat.S_ISLNK(info.st_mode):
        os.symlink(os.readlink(source), target)
    elif stat.S_ISDIR(info.st_mode):
        os.mkdir(target)
        try:
            with os.scandir(source) as rows:
                names = [r.name for r in rows]
            for name in names:
                copy_tree(os.path.join(source, name), os.path.join(target, name), paso)
            with contextlib.suppress(OSError):
                shutil.copystat(source, target)
        except BaseException:
            shutil.rmtree(target, ignore_errors=True)
            raise
    elif stat.S_ISREG(info.st_mode):
        _copy_file(source, target, info, paso)
    else:
        raise OSError(errno.EINVAL, 'No es un archivo normal', str(source))


def move_one(source, target, paso):
    """Mover: de golpe en el mismo disco; en otro, copiar entero y solo entonces quitar el de origen."""
    try:
        rename(source, target)
        return
    except OSError as error:
        if error.errno != errno.EXDEV:
            raise
    before = weigh([source])
    copy_tree(source, target, paso)
    if weigh([source]) != before or weigh([target]) != before:
        raise OSError(errno.EIO, 'Algo cambió mientras se movía: he dejado las dos copias', str(source))
    shutil.rmtree(source) if os.path.isdir(source) and not os.path.islink(source) else os.unlink(source)


# ---------- papelera ----------
def _mount(path):
    path = os.path.realpath(path)
    while not os.path.ismount(path):
        path = os.path.dirname(path)
    return path


def _bin_for(path):
    """La papelera del mismo disco: tirar algo no debe copiarlo."""
    folder, own = os.path.dirname(os.path.abspath(path)), HOME / '.local/share/Trash'
    own.mkdir(mode=0o700, parents=True, exist_ok=True)
    if os.stat(folder).st_dev == os.stat(own).st_dev:
        return own, None
    top = _mount(folder)
    return Path(top) / f'.Trash-{os.getuid()}', top


def trash(path):
    """A la papelera de siempre, la misma que ven los demás programas. Devuelve dónde ha quedado."""
    path = os.path.abspath(path)
    guard(path)
    folder, top = _bin_for(path)
    try:
        for name in ('files', 'info'):
            (folder / name).mkdir(mode=0o700, parents=True, exist_ok=True)
    except OSError:
        raise OSError(errno.EPERM, 'Este disco no deja tener papelera', path) from None
    base, n = os.path.basename(path), 1
    where = urllib.parse.quote(os.path.relpath(path, top) if top else path)
    while True:
        name = base if n == 1 else f'{n}.{base}'
        note = folder / 'info' / (name + '.trashinfo')
        try:
            if exists(folder / 'files' / name):
                raise FileExistsError
            with open(note, 'x') as f:
                f.write(f'[Trash Info]\nPath={where}\nDeletionDate={time.strftime("%Y-%m-%dT%H:%M:%S")}\n')
        except FileExistsError:
            n += 1
            continue
        try:
            rename(path, folder / 'files' / name)
        except BaseException:
            note.unlink(missing_ok=True)
            raise
        return str(folder / 'files' / name)


def bins():
    rows = [HOME / '.local/share/Trash']
    with contextlib.suppress(OSError):
        for line in Path('/proc/mounts').read_text().splitlines():
            top = line.split()[1].encode().decode('unicode_escape')
            if top.startswith(('/run/media/', '/media/', '/mnt/')):
                rows.append(Path(top) / f'.Trash-{os.getuid()}')
    return [r for r in rows if (r / 'files').is_dir()]


def _note_of(item):
    item = Path(item)
    return item.parent.parent / 'info' / (item.name + '.trashinfo')


def origin(item):
    """(de dónde era, cuándo se tiró) de algo que está en la papelera."""
    try:
        text = _note_of(item).read_text()
        where = urllib.parse.unquote(re.search(r'^Path=(.*)$', text, re.M)[1])
        when = re.search(r'^DeletionDate=(.*)$', text, re.M)
        if not where.startswith('/'):
            where = os.path.join(Path(item).parent.parent.parent, where)
        return where, time.mktime(time.strptime(when[1][:19], '%Y-%m-%dT%H:%M:%S')) if when else 0.0
    except (OSError, TypeError, ValueError):
        return '', 0.0


def in_trash():
    rows = []
    for folder in bins():
        with contextlib.suppress(OSError), os.scandir(folder / 'files') as found:
            rows += [r.path for r in found]
    return rows


def is_trashed(path):
    return any(Path(path).parent == b / 'files' for b in bins())


def restore(item, to=None):
    """Vuelve a su sitio; si ya hay otro, al lado con otro nombre."""
    if not is_trashed(item):
        raise ValueError('Eso no está en la papelera.')
    where = to or origin(item)[0] or str(HOME / Path(item).name)
    os.makedirs(os.path.dirname(where), exist_ok=True)
    note = _note_of(item)
    where = str(free_name(where))
    move_one(str(item), where, Paso())
    note.unlink(missing_ok=True)
    return where


def purge(item):
    """Borrar del todo algo de la papelera. Esto no tiene vuelta atrás: quien llama ya ha preguntado."""
    if not is_trashed(item):
        raise ValueError('Solo se borra del todo lo que ya está en la papelera.')
    note = _note_of(item)
    if os.path.isdir(item) and not os.path.islink(item):
        def open_up(fn, path, _error):                   # carpetas de solo lectura, como las de Go o Git
            os.chmod(os.path.dirname(path), 0o700)
            os.chmod(path, 0o700) if not os.path.islink(path) else None
            fn(path)
        shutil.rmtree(item, onexc=open_up)
    else:
        os.unlink(item)
    note.unlink(missing_ok=True)


# ---------- diario ----------
def _db():
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    db = sqlite3.connect(STATE / 'diario.db', timeout=5)
    db.execute('PRAGMA journal_mode=WAL')
    db.execute('CREATE TABLE IF NOT EXISTS hechos(id INTEGER PRIMARY KEY, at REAL, que TEXT, filas TEXT, deshecho INTEGER DEFAULT 0)')
    return db


def write_down(what, rows):
    """rows: [[acción, de, a]]. Se deshacen de atrás adelante."""
    if not rows:
        return 0
    with contextlib.closing(_db()) as db, db:
        db.execute('DELETE FROM hechos WHERE id<(SELECT MAX(id) FROM hechos)-600')
        return db.execute('INSERT INTO hechos(at,que,filas) VALUES(?,?,?)', (time.time(), what, json.dumps(rows))).lastrowid


def history(limit=60):
    with contextlib.closing(_db()) as db:
        return [{'id': i, 'at': at, 'que': what, 'n': len(json.loads(rows)), 'deshecho': bool(gone)} for i, at, what, rows, gone in db.execute('SELECT * FROM hechos ORDER BY id DESC LIMIT ?', (limit,))]


def last():
    return next((r for r in history(30) if not r['deshecho']), None)


def undo(ident=None):
    """Deshace una operación. Devuelve (qué se ha hecho, lo que no se ha podido)."""
    with contextlib.closing(_db()) as db:
        row = db.execute('SELECT id,que,filas FROM hechos WHERE deshecho=0 AND ' + ('id=?' if ident else '1 ORDER BY id DESC LIMIT 1'), (ident,) if ident else ()).fetchone()
    if not row:
        raise ValueError('No hay nada que deshacer.')
    ident, what, rows = row[0], row[1], json.loads(row[2])
    done, failed, left = 0, [], []
    for kind, source, target in reversed(rows):
        try:
            if kind == 'crear':                          # lo creado se tira, no se borra
                if exists(target):
                    trash(target)
            elif kind == 'mover':
                if not exists(target):
                    raise OSError(errno.ENOENT, 'ya no está', target)
                if exists(source):
                    raise OSError(errno.EEXIST, 'su sitio de antes está ocupado', source)
                os.makedirs(os.path.dirname(source), exist_ok=True)
                move_one(target, source, Paso())
            elif kind == 'tirar':
                if not exists(target):
                    raise OSError(errno.ENOENT, 'ya no está en la papelera', source)
                if exists(source):
                    raise OSError(errno.EEXIST, 'su sitio de antes está ocupado', source)
                restore(target, source)
            elif kind == 'nombres':
                _back(json.loads(source))
            done += 1
        except (OSError, ValueError) as error:
            failed.append(f'{Path(target if kind == "nombres" else source or target).name}: {plain(error)}')
            left.insert(0, [kind, source, target])
    with contextlib.closing(_db()) as db, db:            # lo que no ha podido ser queda para intentarlo otra vez
        db.execute('UPDATE hechos SET deshecho=?, filas=? WHERE id=?', (0 if left and done else 1, json.dumps(left or rows), ident))
    return what, failed


def plain(error):
    """El error, como lo diría una persona."""
    if isinstance(error, Parado):
        return 'parado'
    if not isinstance(error, OSError):
        return str(error)
    names = {errno.EACCES: 'no tienes permiso', errno.EPERM: 'no está permitido', errno.ENOSPC: 'no queda sitio en el disco', errno.ENOENT: 'ya no está ahí', errno.EROFS: 'ese disco es de solo lectura', errno.EEXIST: 'ya hay algo con ese nombre',
             errno.ENAMETOOLONG: 'el nombre es demasiado largo', errno.EIO: 'el disco no responde bien', errno.EBUSY: 'algo lo está usando', errno.EDQUOT: 'has llegado al límite del disco', errno.EFBIG: 'ese disco no admite archivos tan grandes', errno.ENOTEMPTY: 'la carpeta no está vacía'}
    own = error.strerror and error.strerror != os.strerror(error.errno or 0)
    return error.strerror if own else names.get(error.errno, error.strerror or str(error))


# ---------- operaciones enteras ----------
def clashes(sources, folder):
    """Lo que ya tiene un tocayo en el destino."""
    return [s for s in sources if exists(os.path.join(folder, os.path.basename(s))) and os.path.realpath(os.path.dirname(s)) != os.path.realpath(folder)]


def _place(source, target, moving, policy, paso, rows):
    """Pone source en target según lo que se haya decidido para los tocayos."""
    paso.check()
    if exists(target):
        both = os.path.isdir(source) and os.path.isdir(target) and not os.path.islink(source) and not os.path.islink(target)
        if policy == 'saltar' and not both:
            return False
        if policy != 'dos' and both:                     # dos carpetas con el mismo nombre se juntan
            whole = True
            for name in sorted(os.listdir(source)):
                whole &= _place(os.path.join(source, name), os.path.join(target, name), moving, policy, paso, rows) is not False
            if moving and whole and not os.listdir(source):
                rows.append(['tirar', source, trash(source)])
            return whole
        if policy == 'cambiar':
            rows.append(['tirar', target, trash(target)])
        else:
            target = str(free_name(target))
    if moving:
        move_one(source, target, paso)
        rows.append(['mover', source, target])
    else:
        copy_tree(source, target, paso)
        rows.append(['crear', '', target])
    return True


def carry(sources, folder, moving=False, policy='dos', paso=None):
    """Copia o mueve a una carpeta. policy: dos (guardar los dos), cambiar (lo de antes a la papelera) o saltar.

    Devuelve {'hechos': n, 'fallos': [texto], 'id': en el diario, 'puestos': [rutas], 'parado': bool}."""
    paso, folder = paso or Paso(), os.path.abspath(folder)
    if not os.path.isdir(folder):
        raise ValueError('Esa carpeta ya no existe.')
    if not os.access(folder, os.W_OK):
        raise ValueError(f'No tienes permiso para guardar en «{Path(folder).name}».')
    sources = [os.path.abspath(s) for s in sources]
    for s in sources:
        if os.path.isdir(s) and not os.path.islink(s) and inside(folder, s):
            raise ValueError(f'«{Path(s).name}» no cabe dentro de sí misma.')
        if moving:
            guard(s)
    there = os.stat(folder).st_dev
    heavy = [s for s in sources if exists(s) and (not moving or os.lstat(s).st_dev != there)]
    paso.total = weigh(heavy, lambda: paso.halt)[1]
    if heavy and any(os.lstat(s).st_dev != there for s in heavy) and paso.total > shutil.disk_usage(folder).free:
        raise ValueError(f'No cabe: hacen falta {size(paso.total)} y quedan {size(shutil.disk_usage(folder).free)}.')
    rows, failed, put, halted = [], [], [], False
    for s in sources:
        target = os.path.join(folder, os.path.basename(s))
        try:
            if os.path.realpath(os.path.dirname(s)) == os.path.realpath(folder):
                if moving:
                    continue                             # ya está ahí
                target = str(free_name(target))
            n = len(rows)
            _place(s, target, moving, policy, paso, rows)
            put += [r[2] for r in rows[n:] if r[0] != 'tirar' and os.path.dirname(r[2]) == folder]
        except Parado:
            halted = True
            break
        except (OSError, ValueError) as error:
            failed.append(f'{Path(s).name}: {plain(error)}')
    verb, n = ('Mover' if moving else 'Copiar'), sum(r[0] != 'tirar' for r in rows)
    ident = write_down(f'{verb} {tell(sources)} a {Path(folder).name or folder}', rows)
    return {'hechos': n, 'fallos': failed, 'id': ident, 'puestos': put, 'parado': halted}


def discard(paths):
    """A la papelera."""
    rows, failed = [], []
    for p in paths:
        try:
            rows.append(['tirar', os.path.abspath(p), trash(p)])
        except (OSError, ValueError) as error:
            failed.append(f'{Path(p).name}: {plain(error)}')
    return {'hechos': len(rows), 'fallos': failed, 'id': write_down('Tirar ' + tell(paths), rows)}


def call_it(path, name):
    """Cambiar el nombre."""
    path, name = Path(path), valid(name)
    guard(path)
    if name == path.name:
        return str(path)
    target = path.with_name(name)
    if exists(target) and not (name.casefold() == path.name.casefold() and os.path.samefile(path, target)):
        raise ValueError(f'Ya hay algo que se llama «{name}».')
    rename(path, target)
    write_down(f'Llamar «{name}» a «{path.name}»', [['mover', str(path), str(target)]])
    return str(target)


def names_for(paths, pattern, find='', put='', start=1):
    """Nombres nuevos para varios. En pattern: {nombre}, {n}, {fecha}. Devuelve [(ruta, nombre nuevo)]."""
    wide, out = max(2, len(str(start + len(paths) - 1))), []
    for k, p in enumerate(map(Path, paths)):
        ends = '' if p.is_dir() else p.suffix
        base = p.name[:len(p.name) - len(ends)] if ends else p.name
        if find:
            base = base.replace(find, put)
        when = time.strftime('%Y-%m-%d', time.localtime(p.lstat().st_mtime))
        out.append((str(p), (pattern or '{nombre}').replace('{nombre}', base).replace('{n}', str(start + k).zfill(wide)).replace('{fecha}', when) + ends))
    return out


def call_them(rows):
    """Cambiar varios nombres de una vez: o todos, o ninguno."""
    rows = [(p, valid(n)) for p, n in rows if Path(p).name != n]
    goal = [str(Path(p).with_name(n)) for p, n in rows]
    moving = {p for p, _ in rows}
    if len(set(goal)) < len(goal):
        raise ValueError('Dos acabarían llamándose igual. Añade {n} para numerarlos.')
    taken = next((g for g in goal if exists(g) and g not in moving), None)
    if taken:
        raise ValueError(f'Ya hay algo que se llama «{Path(taken).name}».')
    for p, _ in rows:
        guard(p)
    done, half = [], []
    try:
        for p, _n in rows:                               # en dos pasos, para poder cruzar nombres
            temporary = str(Path(p).with_name(f'.agora-{uuid.uuid4().hex[:12]}'))
            rename(p, temporary)
            half.append((p, temporary))
        for (p, temporary), g in zip(half, goal):
            rename(temporary, g)
            done.append((p, g))
    except OSError:
        for p, g in done:
            with contextlib.suppress(OSError):
                rename(g, p)
        for p, temporary in half[len(done):]:
            with contextlib.suppress(OSError):
                rename(temporary, p)
        raise
    write_down(f'Cambiar {len(done)} nombres', [['nombres', json.dumps(done), done[0][1]]] if done else [])
    return goal


def _back(rows):
    """Devuelve todos los nombres a la vez, aunque se hubieran cruzado."""
    now = {g for _, g in rows}
    if any(not exists(g) for g in now) or any(exists(p) and p not in now for p, _ in rows):
        raise ValueError('alguno ha cambiado después')
    half = []
    for p, g in rows:
        temporary = str(Path(g).with_name(f'.agora-{uuid.uuid4().hex[:12]}'))
        rename(g, temporary)
        half.append((temporary, p))
    for temporary, p in half:
        rename(temporary, p)


def new_folder(where, name='Carpeta nueva'):
    path = free_name(Path(where) / valid(name))
    os.mkdir(path)
    write_down(f'Crear «{path.name}»', [['crear', '', str(path)]])
    return str(path)


def new_file(where, name='Documento.txt'):
    path = free_name(Path(where) / valid(name))
    with open(path, 'x'):
        pass
    write_down(f'Crear «{path.name}»', [['crear', '', str(path)]])
    return str(path)


def pack(paths, target=None):
    """Un .zip con todo eso, al lado."""
    import zipfile
    first = Path(paths[0])
    target = free_name(target or first.with_name((first.stem if len(paths) == 1 and first.is_file() else first.name if len(paths) == 1 else first.parent.name or 'Archivos') + '.zip'))
    half = target.with_name(f'.agora-{uuid.uuid4().hex[:12]}.parte')
    try:
        with zipfile.ZipFile(half, 'x', zipfile.ZIP_DEFLATED, strict_timestamps=False) as z:
            for p in map(Path, paths):
                todo = [p]
                while todo:
                    q = todo.pop()
                    if q.is_symlink():
                        continue
                    if q.is_dir():
                        z.write(q, q.relative_to(p.parent))
                        todo += list(q.iterdir())
                    elif q.is_file():
                        z.write(q, q.relative_to(p.parent))
        rename(half, target)
    finally:
        half.unlink(missing_ok=True)
    write_down(f'Comprimir {tell(paths)}', [['crear', '', str(target)]])
    return str(target)


PACKED = ('.zip', '.7z', '.rar', '.tar', '.tgz', '.gz', '.xz', '.bz2', '.zst', '.iso', '.jar')


def unpack(path):
    """Extrae en una carpeta nueva con su nombre. Nada puede salirse de ella."""
    import subprocess
    path = Path(path)
    base = re.sub(r'(\.tar)?\.[A-Za-z0-9]+$', '', path.name) or path.name
    target = free_name(path.with_name(base))
    half = Path(path.parent) / f'.agora-{uuid.uuid4().hex[:12]}.parte'
    half.mkdir()
    try:
        tool = ['bsdtar', '-x', '--no-same-owner', '-f', str(path), '-C', str(half)] if path.suffix.lower() not in ('.7z', '.rar') else ['7z', 'x', '-y', '-p-', '-bd', f'-o{half}', '--', str(path)]
        done = subprocess.run(tool, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=1800)
        if done.returncode:
            problem = (done.stderr or done.stdout).lower()
            raise ValueError('Tiene contraseña. Ábrelo con el programa que lo creó.' if 'password' in problem or 'passphrase' in problem or 'encrypt' in problem else 'No se ha podido extraer: está dañado o no es de un tipo conocido.')
        for found in half.rglob('*'):                    # un enlace que apunte fuera no entra
            if found.is_symlink() and not inside(found.parent / os.readlink(found), half):
                found.unlink()
        only = list(half.iterdir())
        if len(only) == 1 and only[0].is_dir() and not only[0].is_symlink():
            target = free_name(path.with_name(only[0].name))
            rename(only[0], target)
            half.rmdir()
        else:
            rename(half, target)
    except BaseException:
        shutil.rmtree(half, ignore_errors=True)
        raise
    write_down(f'Extraer «{path.name}»', [['crear', '', str(target)]])
    return str(target)


# ---------- palabras ----------
def size(n):
    for unit in ('bytes', 'KB', 'MB', 'GB', 'TB'):
        if n < 1000 or unit == 'TB':
            return f'{n:.0f} {unit}' if unit in ('bytes', 'KB') or n >= 100 else f'{n:.1f} {unit}'.replace('.', ',')
        n /= 1000


def tell(paths):
    paths = list(paths)
    return f'«{Path(paths[0]).name}»' if len(paths) == 1 else f'{len(paths)} cosas'


def natural(text):
    """Orden de persona: 2 antes que 10."""
    import unicodedata
    text = ''.join(c for c in unicodedata.normalize('NFKD', text.casefold()) if not unicodedata.combining(c))
    return [(0, int(p), '') if p.isdigit() else (1, 0, p) for p in re.split(r'(\d+)', text) if p]
