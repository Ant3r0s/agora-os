"""Qué ocupa sitio: los archivos más grandes y los repetidos exactos de tu carpeta. A la papelera, nunca borrado directo."""
import hashlib
import os
import subprocess
from pathlib import Path

HOME = Path.home()
SKIP = {'node_modules', '__pycache__', 'venv', 'site-packages', 'Trash'}


def walk(root=None):
    """Archivos visibles tuyos; ni carpetas ocultas ni proyectos de programación por dentro."""
    root = Path(root or HOME)
    for base, folders, names in os.walk(root):
        folders[:] = [f for f in folders if not f.startswith('.') and f not in SKIP and not os.path.islink(os.path.join(base, f)) and not os.path.ismount(os.path.join(base, f))]
        for n in names:
            path = os.path.join(base, n)
            try:
                info = os.lstat(path)
            except OSError:
                continue
            if not n.startswith('.') and (info.st_mode & 0o170000) == 0o100000 and info.st_size:
                yield info.st_size, path, info.st_ino, info.st_mtime


def _mark(path, most=None):
    out = hashlib.blake2b()
    with open(path, 'rb') as f:
        if most:
            out.update(f.read(most))
        else:
            while block := f.read(1 << 20):
                out.update(block)
    return out.digest()


def scan(root=None, big=40, floor=1_000_000):
    """{'grandes': [(bytes, ruta)], 'repes': [[bytes, ruta que se queda, rutas de más]], 'gana'}."""
    rows, sizes = [], {}
    for size, path, node, when in walk(root):
        rows.append((size, path))
        if size >= floor:
            sizes.setdefault(size, {}).setdefault(node, (when, path))      # dos nombres del mismo archivo no ocupan doble
    twins = []
    for size, found in sizes.items():
        if len(found) < 2:
            continue
        groups = {}
        for when, path in sorted(found.values()):
            try:
                groups.setdefault(_mark(path, 65536), []).append(path)
            except OSError:
                pass
        for near in groups.values():
            if len(near) < 2:
                continue
            same = {}
            for path in near:
                try:
                    same.setdefault(_mark(path), []).append(path)
                except OSError:
                    pass
            twins += [[size, paths[0], paths[1:]] for paths in same.values() if len(paths) > 1]
    twins.sort(key=lambda t: -t[0] * len(t[2]))
    return {'grandes': sorted(rows, reverse=True)[:big], 'repes': twins[:big], 'gana': sum(s * len(p) for s, _, p in twins)}


def trash(paths, run=subprocess.run):
    """A la papelera, de donde se puede recuperar. Solo archivos de tu carpeta."""
    count = 0
    for p in paths:
        path = Path(p)
        if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(HOME.resolve()):
            continue
        if run(['gio', 'trash', '--', str(path)], capture_output=True, text=True, timeout=30).returncode == 0:
            count += 1
    return count
