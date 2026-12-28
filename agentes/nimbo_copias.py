#!/usr/bin/python
"""Copia previa de cada archivo que un motor va a cambiar, y vuelta atrás.

Cubre lo que hacen las herramientas de edición. Lo que cambie una orden de terminal no se puede deshacer desde aquí, y así se dice.
"""
import hashlib
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

ROOT = Path.home() / '.local/state/nimbo/copias'
BIG = 25_000_000
KEEP = 60


def _folder(conv, turn):
    if not re.fullmatch(r'c[0-9a-f]{15}', conv) or not re.fullmatch(r'\d{10,20}', str(turn)):
        raise ValueError('Copia no válida')
    return ROOT / conv / str(turn)


def _digest(path):
    path = Path(path)
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() and path.stat().st_size <= BIG else None


def _index(folder):
    try:
        return json.loads((folder / 'indice.json').read_text())
    except (OSError, ValueError):
        return {}


def _write(folder, index):
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    temporary = folder / f'.{os.getpid()}.tmp'
    temporary.write_text(json.dumps(index))
    os.replace(temporary, folder / 'indice.json')


def keep(conv, turn, path, content=False):
    """Guarda cómo estaba antes. Solo la primera vez en cada turno. content permite dar el original ya conocido (None = no existía)."""
    import fcntl
    folder, path = _folder(conv, turn), Path(path).expanduser()
    if not path.is_absolute():
        return
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    with open(folder / '.lock', 'a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        index = _index(folder)
        if str(path) in index:
            return
        row = {'antes': None, 'modo': None}
        if content is not False:
            data = content
        elif path.is_symlink() or path.exists() and (not path.is_file() or path.stat().st_size > BIG):
            return
        else:
            data = path.read_bytes() if path.exists() else None
        if path.exists():
            row['modo'] = path.stat().st_mode & 0o7777
        if data is not None:
            row['antes'] = f'{len(index)}.bin'
            (folder / row['antes']).write_bytes(data)
            (folder / row['antes']).chmod(0o600)
        index[str(path)] = row
        _write(folder, index)


def close(conv, turn):
    """Al terminar el turno: qué ha cambiado de verdad."""
    folder = _folder(conv, turn)
    index, rows = _index(folder), []
    for name, row in list(index.items()):
        path = Path(name)
        row['despues'] = _digest(path)
        before = _digest(folder / row['antes']) if row['antes'] else None
        if before == row['despues']:
            del index[name]
        else:
            rows.append({'path': name, 'tipo': 'nuevo' if not row['antes'] else 'borrado' if not path.exists() else 'cambiado'})
    if index:
        _write(folder, index)
    else:
        shutil.rmtree(folder, ignore_errors=True)
    old = sorted(ROOT.glob('c*/*'), key=lambda p: p.name)[:-KEEP]
    for item in old:
        shutil.rmtree(item, ignore_errors=True)
    return rows


def undo(conv, turn):
    """Deja los archivos como antes del turno. Lo que hayas tocado tú después se respeta. Se puede volver a llamar para rehacer."""
    folder = _folder(conv, turn)
    index, done, skipped = _index(folder), [], []
    if not index:
        raise ValueError('Ya no guardo copia de ese cambio.')
    for name, row in index.items():
        path = Path(name)
        if path.is_symlink() or _digest(path) != row.get('despues'):
            skipped.append(name)
            continue
        now = path.read_bytes() if path.exists() else None
        old = (folder / row['antes']).read_bytes() if row['antes'] else None
        if old is None:
            path.unlink(missing_ok=True)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_name(f'.{path.name}.nimbo-{os.getpid()}')
            temporary.write_bytes(old)
            temporary.chmod(row['modo'] or 0o644)
            os.replace(temporary, path)
        if now is None:
            row['antes'] = None
        else:
            row['antes'] = row['antes'] or 'r' + hashlib.sha256(name.encode()).hexdigest()[:16] + '.bin'
            (folder / row['antes']).write_bytes(now)
        row['despues'] = _digest(path)
        done.append(name)
    _write(folder, index)
    home = str(Path.home())
    text = f'{len(done)} ' + ('archivo devuelto' if len(done) == 1 else 'archivos devueltos') + ' a como estaba antes.' if done else 'No he tocado nada.'
    return text + (' No toco ' + ', '.join(s.replace(home, '~') for s in skipped) + ': han cambiado después.' if skipped else '')


def reverse(after, diff):
    """Texto original a partir del texto final y su diff unificado. None si no cuadra."""
    lines, out, at = after.splitlines(keepends=True), [], 0
    rows = diff.splitlines()
    i = 0
    while i < len(rows):
        head = re.match(r'@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@', rows[i])
        i += 1
        if not head:
            continue
        start = max(0, int(head[1]) - (0 if head[2] == '0' else 1))
        out += lines[at:start]
        at = start
        while i < len(rows) and not rows[i].startswith('@@'):
            mark, text = rows[i][:1], rows[i][1:]
            if mark in ('+', ' ', ''):
                if at >= len(lines) or lines[at].rstrip('\r\n') != text.rstrip('\r'):
                    return None
                if mark != '+':
                    out.append(lines[at])
                at += 1
            elif mark == '-':
                out.append(text + '\n')
            i += 1
    return ''.join(out + lines[at:])


def hook():
    """PreToolUse de Claude Code: copia antes de que la herramienta escriba. Nunca bloquea el trabajo."""
    try:
        args = json.load(sys.stdin).get('tool_input') or {}
        path = args.get('file_path') or args.get('notebook_path')
        if path:
            keep(os.environ['ÁGORA_CONV'], os.environ['ÁGORA_TURNO'], path)
    except Exception as error:
        print('copia previa: ' + str(error)[:200], file=sys.stderr)


def stamp():
    return str(time.time_ns() // 1000)


if __name__ == '__main__':
    hook()
