#!/usr/bin/python
"""Red de seguridad de la terminal: antes de una orden que borra o pisa, guarda cómo estaba lo que toca.

    nimbo_red.py antes PID_DEL_SHELL    la orden llega por la entrada; la carpeta es la actual
    nimbo_red.py deshacer [ID]          devuelve lo último, o esa

En btrfs la copia comparte el sitio con el original, así que es instantánea. No ejecuta nada de la orden: solo la lee.
Si algo no se puede guardar, lo dice. Con sudo, en otros equipos o fuera de tu carpeta no promete nada.
"""
import contextlib
import glob
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import time
import uuid
from pathlib import Path

HOME = Path.home()
STORE = HOME / '.local/state/nimbo/red'
CONF = HOME / '.config/nimbo/red.json'
DAYS, ENTRIES, WEIGHT, FILES, SECONDS = 3, 60, 4 << 30, 30000, 4
EASY = {'node_modules', '__pycache__', '.cache', '.venv', 'venv', '.pytest_cache', '.mypy_cache', '.ruff_cache'}
WRAP = {'command', 'builtin', 'noglob', 'nocorrect', 'nice', 'time', 'ionice', 'nohup', 'env'}


def active():
    try:
        return json.loads(CONF.read_text()).get('activa') is not False
    except (OSError, ValueError, AttributeError):
        return True


def configure(on):
    from nimbo_permisos import _atomic
    CONF.parent.mkdir(parents=True, exist_ok=True)
    _atomic(CONF, {'activa': bool(on)})


# ---------- leer la orden ----------
def pieces(text):
    """La orden partida en órdenes sencillas: [(palabras, archivos que pisa con >)]."""
    lexer = shlex.shlex(text, posix=True, punctuation_chars='();<>|&\n')
    lexer.whitespace, lexer.whitespace_split, lexer.commenters = ' \t\r', True, ''
    out, words, over, want = [], [], [], ''
    # Se marca lo que iba entre comillas o con barra para no tomar sus asteriscos por comodines.
    for token in lexer:
        if set(token) <= set('();<>|&\n'):
            if token in ('>', '>|', '&>', '>&'):
                want = 'pisa'
            elif token in ('>>', '<', '<<', '<<<', '&>>'):
                want = 'nada'
            else:
                out.append((words, over))
                words, over, want = [], [], ''
        elif want:
            if want == 'pisa' and not re.fullmatch(r'\d|-', token):
                over.append(token)
            want = ''
        else:
            words.append(token)
    out.append((words, over))
    return [(w, o) for w, o in out if w or o]


def spread(word, cwd):
    """Los archivos que nombra una palabra. None: no se puede saber sin ejecutar algo."""
    if re.search(r'\$\(|`|\$\{[^}]*[^\w}]|<\(', word):
        return None
    word = os.path.expandvars(os.path.expanduser(word))
    if '$' in word:
        return None
    names, m = [word], re.fullmatch(r'(.*?)\{([^{}]*,[^{}]*)\}(.*)', word)
    if m:
        names = [m[1] + x + m[3] for x in m[2].split(',')]
    out = []
    for name in names:
        path = os.path.join(cwd, name)
        if os.path.lexists(path):
            out.append(path)
        elif re.search(r'[*?\[]', name):
            found = glob.glob(path, recursive=True)
            if not found and re.search(r'\([^)]*\)$|[#^~]', name):
                return None                              # comodines propios de zsh
            out += found
        else:
            out.append(path)
    return [os.path.normpath(p) for p in out]


def _plain(args, takes=()):
    """Los argumentos que no son opciones."""
    out, skip, ends = [], False, False
    for a in args:
        if skip:
            skip = False
        elif ends or not a.startswith('-') or a == '-':
            out.append(a)
        elif a == '--':
            ends = True
        elif a in takes:
            skip = True
    return out


def repo(cwd):
    p = Path(cwd)
    return next((str(d) for d in (p, *p.parents) if (d / '.git').exists()), '')


def targets(text, cwd):
    """(qué guardar, qué aparecerá nuevo, por qué no se puede). Vacío: la orden no borra ni pisa nada conocido."""
    keep, fresh, why = [], [], ''

    def add(words, base):
        nonlocal why
        for w in words:
            got = spread(w, base)
            if got is None:
                why = 'no sé a qué archivos afecta sin ejecutarla'
            else:
                keep.extend(got)
    try:
        orders = pieces(text)
    except ValueError:
        return [], [], ''
    for words, over in orders:
        add([w for w in over if not w.startswith('/dev/')], cwd)
        while words and (re.fullmatch(r'\w+=.*', words[0]) or words[0] in WRAP):
            words = words[1:]
        if not words:
            continue
        name, args = os.path.basename(words[0].lstrip('\\')), words[1:]
        if name in ('sudo', 'doas', 'run0', 'su', 'pkexec', 'ssh'):
            inner = next((a for a in args if a in ('rm', 'mv', 'dd', 'truncate', 'mkfs', 'rsync', 'chmod', 'chown', 'tee')), '')
            if inner:
                why = 'con ' + name + ' no guardo copia'
        elif name == 'cd':
            got = spread(args[0], cwd) if args else [str(HOME)]
            cwd = got[0] if got and os.path.isdir(got[0]) else cwd
        elif name in ('rm', 'unlink', 'rmdir'):
            add(_plain(args), cwd)
        elif name == 'truncate':
            add(_plain(args, ('-s', '--size', '-r')), cwd)
        elif name in ('mv', 'cp', 'install', 'ln'):
            if name == 'ln' and not any(re.match(r'-\w*f|--force', a) for a in args):
                continue
            files, into = _plain(args, ('-t', '-S', '--suffix', '-m', '-o', '-g')), next((args[k + 1] for k, a in enumerate(args[:-1]) if a == '-t'), None)
            last = into or (files[-1] if len(files) > 1 else None)
            sources = files if into else files[:-1]
            if last is None:
                continue
            if name == 'mv':
                add(sources, cwd)
            ends = spread(last, cwd)
            if ends is None:
                why = 'no sé a qué archivos afecta sin ejecutarla'
                continue
            for s in sources:
                for one in spread(s, cwd) or []:
                    end = os.path.join(ends[0], os.path.basename(one)) if os.path.isdir(ends[0]) else ends[0]
                    if os.path.lexists(end):
                        if not os.path.isdir(end):
                            keep.append(end)
                        elif name == 'cp' and os.path.isdir(one):
                            keep.append(end)
                    else:
                        fresh.append(end)
        elif name in ('sed', 'perl') and any(re.match(r'-\w*i|--in-place', a) for a in args):
            files = _plain(args, ('-e', '-f', '--expression', '--file'))
            add(files if any(a in ('-e', '-f') or a.startswith('--expression') or name == 'perl' and re.fullmatch(r'-\w*e', a) for a in args) else files[1:], cwd)
            if name == 'perl':
                keep[:] = [k for k in keep if os.path.lexists(k)]
        elif name == 'tee' and not any(re.match(r'-\w*a|--append', a) for a in args):
            add(_plain(args), cwd)
        elif name == 'dd':
            add([a[3:] for a in args if a.startswith('of=') and not a.startswith('of=/dev/')], cwd)
        elif name == 'rsync' and any(a.startswith('--del') or a == '--remove-source-files' for a in args):
            files = _plain(args, ('-e', '--exclude', '--include', '--filter', '-f'))
            if files and ':' in files[-1]:
                why = 'el destino está en otro equipo'
            else:
                add(files if '--remove-source-files' in args else files[-1:], cwd)
        elif name == 'find' and ('-delete' in args or any(a in ('-exec', '-execdir', '-ok') and k + 1 < len(args) and os.path.basename(args[k + 1]) in ('rm', 'mv', 'sed', 'truncate') for k, a in enumerate(args))):
            starts = []
            for a in args:
                if a.startswith(('-', '(', '!')):
                    break
                starts.append(a)
            add(starts or ['.'], cwd)
        elif name in ('fd', 'fdfind') and any(a in ('-x', '-X', '--exec', '--exec-batch') for a in args) and 'rm' in args or name == 'xargs' and any(os.path.basename(a) in ('rm', 'mv', 'sed', 'truncate') for a in args):
            add(['.'], cwd)
        elif name == 'git' and args:
            rest = [a for k, a in enumerate(args) if a not in ('-C',) and (not k or args[k - 1] != '-C')]
            base = next((spread(args[k + 1], cwd) or [cwd] for k, a in enumerate(args[:-1]) if a == '-C'), [cwd])[0]
            sub, top = rest[0] if rest else '', repo(base)
            wild = sub == 'reset' and '--hard' in rest or sub == 'clean' and any(re.match(r'-\w*f|--force', a) for a in rest) or sub == 'restore' and not ('--staged' in rest and '--worktree' not in rest) \
                or sub in ('checkout', 'switch') and any(a in ('-f', '--force', '--', '.', '--discard-changes') for a in rest) or sub == 'rm' and '--cached' not in rest
            if wild and top:
                keep.append(top)
        elif name == 'shred':
            why = 'shred borra a propósito sin dejar rastro'
    return list(dict.fromkeys(keep)), list(dict.fromkeys(fresh)), why


# ---------- guardar ----------
def weigh(path, end):
    """(archivos, bytes). Se para en cuanto se pasa."""
    info = os.lstat(path)
    if not stat.S_ISDIR(info.st_mode):
        return 1, info.st_size
    files = size = 0
    for root, folders, names in os.walk(path):
        folders[:] = [f for f in folders if f not in EASY]
        for n in names:
            with contextlib.suppress(OSError):
                size += os.lstat(os.path.join(root, n)).st_size
            files += 1
        files += len(folders)
        if files > FILES or size > WEIGHT or time.monotonic() > end:
            raise ValueError('es demasiado grande para guardarlo en un momento')
    return files, size


def _copy(source, target, size):
    """Copia que comparte el sitio; si el disco no sabe, copia normal solo de lo pequeño."""
    def one(a, b, *, follow_symlinks=True):
        if os.path.islink(a):
            os.symlink(os.readlink(a), b)
            return b
        if not stat.S_ISREG(os.lstat(a).st_mode):
            return b                                     # tuberías y enchufes: no hay nada que guardar
        with open(a, 'rb') as x, open(b, 'xb') as y:
            try:
                import fcntl
                fcntl.ioctl(y.fileno(), 0x40049409, x.fileno())      # FICLONE
            except OSError as error:
                if size > 300 << 20:
                    raise ValueError('pesa demasiado para este disco') from error
                shutil.copyfileobj(x, y, 1 << 20)
        shutil.copystat(a, b, follow_symlinks=False)
        return b
    if os.path.isdir(source) and not os.path.islink(source):
        shutil.copytree(source, target, symlinks=True, copy_function=one, ignore=lambda _d, names: [n for n in names if n in EASY], dirs_exist_ok=False)
    else:
        one(source, target)


def _mine(path):
    """Solo lo que es tuyo y está en tu carpeta. Ni la carpeta entera, ni el propio almacén."""
    real = os.path.join(os.path.realpath(os.path.dirname(path)), os.path.basename(path))
    home, store = str(HOME.resolve()), str(STORE)
    if real == home or home.startswith(real + '/'):
        raise ValueError('es tu carpeta entera')
    if not real.startswith(home + '/'):
        raise ValueError('está fuera de tu carpeta personal')
    if real.startswith(store) or store.startswith(real + '/'):
        raise ValueError('ahí es donde guardo las copias')
    return real


def before(text, cwd, shell=0):
    """Guarda lo que toca. Devuelve la nota, o None si la orden no lo necesita."""
    if not active():
        return None
    keep, fresh, why = targets(text, cwd)
    end, ident, rows, files, total = time.monotonic() + SECONDS, time.strftime('%Y%m%d-%H%M%S-') + uuid.uuid4().hex[:6], [], 0, 0
    spot = STORE / ident
    # Si ya se guarda una carpeta, lo de dentro va con ella.
    keep = [k for k in keep if os.path.lexists(k) and os.path.basename(k) not in EASY]
    keep = [k for k in keep if not any(k != o and k.startswith(o + '/') for o in keep)]
    try:
        for k, path in enumerate(keep):
            real = _mine(path)
            n, size = weigh(real, end)
            files, total = files + n, total + size
            if files > FILES or total > WEIGHT:
                raise ValueError('es demasiado grande para guardarlo en un momento')
            STORE.mkdir(parents=True, exist_ok=True)
            STORE.chmod(0o700)
            spot.mkdir(exist_ok=True, mode=0o700)
            _copy(real, str(spot / str(k)), size)
            rows.append({'de': real, 'copia': str(k)})
        new = []
        for path in fresh:
            with contextlib.suppress(ValueError):
                new.append(_mine(path))
    except (OSError, ValueError, shutil.Error) as error:
        shutil.rmtree(spot, ignore_errors=True)
        why = str(error) if isinstance(error, ValueError) else 'no he podido copiarlo'
        rows, new = [], []
    if not rows:
        return {'id': '', 'por': why} if why else None
    note = {'id': ident, 'orden': text[:400], 'at': time.time(), 'shell': shell, 'cwd': cwd, 'filas': rows, 'nuevos': new, 'archivos': files, 'bytes': total, 'por': why}
    (spot / 'nota.json').write_text(json.dumps(note, ensure_ascii=False))
    return note


# ---------- mirar y devolver ----------
def notes():
    out = []
    for path in STORE.glob('*/nota.json'):
        with contextlib.suppress(OSError, ValueError):
            note = json.loads(path.read_text())
            if note.get('id') == path.parent.name:
                out.append(note)
    return sorted(out, key=lambda n: -n['at'])


def last(shell, since):
    return next((n for n in notes() if n['shell'] == shell and n['at'] >= since and not n.get('hecho')), None)


def _alike(a, b):
    """¿Sigue igual que la copia? Compara nombre, tamaño y fecha, sin leer todo."""
    try:
        x, y = os.lstat(a), os.lstat(b)
    except OSError:
        return False
    if stat.S_IFMT(x.st_mode) != stat.S_IFMT(y.st_mode):
        return False
    if stat.S_ISLNK(x.st_mode):
        return os.readlink(a) == os.readlink(b)
    if not stat.S_ISDIR(x.st_mode):
        return x.st_size == y.st_size and x.st_mtime_ns == y.st_mtime_ns
    one, two = ({n for n in os.listdir(p) if n not in EASY} for p in (a, b))
    return one == two and all(_alike(os.path.join(a, n), os.path.join(b, n)) for n in one)


def changed(note):
    """Qué de lo guardado ya no está o ha cambiado."""
    spot = STORE / note['id']
    return [r for r in note['filas'] if not _alike(str(spot / r['copia']), r['de'])]


def quiet(note):
    """Solo cambió de sitio o de nombre: se puede deshacer, pero no hace falta decirlo cada vez."""
    return bool(note['nuevos']) and len(note['nuevos']) >= len(note['filas'])


def tell(note):
    rows = changed(note)
    gone = [r for r in rows if not os.path.lexists(r['de'])]
    if not rows:
        return ''
    name = os.path.basename(rows[0]['de'])
    what = f'«{name}»' if len(rows) == 1 else f'{len(rows)} cosas'
    return f'Tengo guardado cómo {"estaba" if len(rows) == 1 else "estaban"} {what} antes de ' + ('irse.' if len(gone) == len(rows) else 'cambiar.')


def undo(ident=None):
    """Devuelve lo guardado. Lo que haya ahora en su sitio se aparta dentro de la misma nota, no se pierde."""
    note = next((n for n in notes() if (n['id'] == ident if ident else not n.get('hecho'))), None)
    if note is None:
        raise ValueError('No tengo nada guardado de esa orden.')
    spot = STORE / note['id']
    aside, back = spot / f'apartado-{uuid.uuid4().hex[:6]}', 0
    for k, row in enumerate(changed(note)):
        path = Path(row['de'])
        path.parent.mkdir(parents=True, exist_ok=True)
        if not row['de'].startswith(str(HOME.resolve()) + '/') or os.path.realpath(path.parent) != str(path.parent):
            raise ValueError(f'La carpeta de «{path.name}» ha cambiado de sitio: no lo toco.')
        fresh = path.parent / f'.red-{uuid.uuid4().hex[:8]}'
        size = 0
        with contextlib.suppress(OSError, ValueError):
            size = weigh(str(spot / row['copia']), time.monotonic() + 20)[1]
        try:
            _copy(str(spot / row['copia']), str(fresh), size)
            if path.is_dir() and not path.is_symlink() and fresh.is_dir():
                for name in EASY & set(os.listdir(path)):    # lo que no se copió por ser fácil de rehacer, que siga
                    if not os.path.lexists(fresh / name):
                        os.rename(path / name, fresh / name)
            if os.path.lexists(path):
                aside.mkdir(exist_ok=True)
                os.rename(path, aside / f'{k}-{path.name}')
            os.rename(fresh, path)
        except (OSError, shutil.Error) as error:
            shutil.rmtree(fresh, ignore_errors=True) if fresh.is_dir() else fresh.unlink(missing_ok=True)
            raise ValueError(f'No he podido devolver «{path.name}»: {error}') from error
        back += 1
    for k, new in enumerate(note['nuevos']):             # lo que la orden creó en otro sitio al mover
        if os.path.lexists(new) and any(_alike(str(spot / r['copia']), new) for r in note['filas']):      # si lo has tocado después, se queda
            aside.mkdir(exist_ok=True)
            os.rename(new, aside / f'n{k}-{os.path.basename(new)}')
    note['hecho'] = time.time()
    (spot / 'nota.json').write_text(json.dumps(note, ensure_ascii=False))
    return note, back


def tidy():
    """Tres días, sesenta órdenes; y si el disco va justo, fuera lo más viejo."""
    if not STORE.is_dir():
        return
    now = time.time()
    rows = notes()
    known = {n['id'] for n in rows}
    for d in STORE.iterdir():
        if d.is_dir() and d.name not in known and now - d.stat().st_mtime > 3600:
            shutil.rmtree(d, ignore_errors=True)
    free = shutil.disk_usage(STORE)
    tight = free.free < free.total * .08
    for k, n in enumerate(rows):
        if k >= ENTRIES or now - n['at'] > DAYS * 86400 or tight and k > 2:
            shutil.rmtree(STORE / n['id'], ignore_errors=True)


def main():
    if len(sys.argv) > 2 and sys.argv[1] == 'antes':
        note = before(sys.stdin.read()[:20000], os.getcwd(), int(sys.argv[2]))
        if note and note.get('por'):
            print('\033[2m  Sin red: ' + note['por'] + '.\033[0m', file=sys.stderr)
        if note and note.get('id'):
            subprocess.Popen([sys.executable, __file__, 'limpiar'], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    elif len(sys.argv) > 1 and sys.argv[1] == 'limpiar':
        tidy()
    elif len(sys.argv) > 1 and sys.argv[1] == 'deshacer':
        try:
            note, n = undo(sys.argv[2] if len(sys.argv) > 2 else None)
            print(f'Devuelto: {n} de «{note["orden"][:80]}»')
        except ValueError as error:
            sys.exit(str(error))
    else:
        print(__doc__)


if __name__ == '__main__':
    main()
