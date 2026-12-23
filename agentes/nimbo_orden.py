"""Ordenar Descargas: propone, tú apruebas y se puede deshacer. Mueve; nunca borra ni pisa."""
import hashlib
import json
import time
from pathlib import Path

import nimbo_permisos as files

LOG = Path.home() / '.local/state/nimbo/orden.json'
KINDS = {'Imágenes': 'jpg jpeg png gif webp svg heic avif bmp tif tiff ico', 'Documentos': 'pdf doc docx odt txt md rtf epub ppt pptx odp', 'Hojas y datos': 'xls xlsx ods csv tsv json xml sqlite db', 'Vídeo': 'mp4 mkv webm mov avi m4v',
         'Música y voz': 'mp3 ogg opus flac wav m4a oga', 'Comprimidos': 'zip rar 7z tar gz xz zst bz2 tgz', 'Instaladores': 'appimage deb rpm iso exe msi flatpakref zst.sig dmg apk', 'Código': 'py js ts html css sh sql java c cpp rs go php ipynb',
         'Diseño': 'psd ai fig sketch xcf kra blend ttf otf woff woff2'}
OF = {ext: kind for kind, exts in KINDS.items() for ext in exts.split()}
PARTIAL = ('.crdownload', '.part', '.tmp', '.download')


def downloads():
    return next((p for n in ('Downloads', 'Descargas') if (p := Path.home() / n).is_dir()), Path.home() / 'Downloads')


def mark(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        while piece := f.read(1 << 20):
            h.update(piece)
    return h.hexdigest()


def propose(folder=None, now=None):
    """[{archivo, destino, porque}] para lo suelto. No toca carpetas, ocultos ni descargas a medias."""
    folder, now, rows, sizes = Path(folder or downloads()), now or time.time(), [], {}
    if not folder.is_dir():
        return []
    for path in sorted(folder.iterdir(), key=lambda p: -p.lstat().st_mtime):
        if path.is_symlink() or not path.is_file() or path.name.startswith('.') or path.suffix.lower() in PARTIAL or now - path.stat().st_mtime < 120:
            continue
        size = path.stat().st_size
        kind = OF.get(path.suffix.lower().lstrip('.'), 'Otros')
        same = next((o for o in sizes.get(size, []) if size and size < 500_000_000 and mark(o) == mark(path)), None)
        sizes.setdefault(size, []).append(path)
        days = int((now - path.stat().st_mtime) / 86400)
        why = f'Es igual que «{same.name}»' if same else f'Lleva {days} días ahí' if kind == 'Instaladores' and days > 45 else ''
        rows.append({'archivo': path.name, 'destino': 'Repetidos' if same else kind, 'porque': why, 'mb': round(size / 1e6, 1)})
    return rows


def move(rows, folder=None):
    folder, done = Path(folder or downloads()), []
    for row in rows:
        source = folder / Path(row['archivo']).name
        if row['destino'] not in {*KINDS, 'Otros', 'Repetidos'} or not source.is_file() or source.is_symlink():
            continue
        place = folder / row['destino']
        place.mkdir(exist_ok=True)
        target, n = place / source.name, 1
        while target.exists():
            n += 1
            target = place / f'{source.stem} ({n}){source.suffix}'
        source.rename(target)
        done.append([str(source), str(target)])
    if done:
        files._atomic(LOG, {'at': time.time(), 'movidos': done})
    return len(done)


def last():
    try:
        return json.loads(LOG.read_text())
    except (OSError, ValueError):
        return {}


def undo():
    """Devuelve cada archivo a su sitio, salvo que ya lo hayas movido o haya otro con su nombre."""
    row, back = last(), 0
    for source, target in reversed(row.get('movidos', [])):
        a, b = Path(source), Path(target)
        if b.is_file() and not a.exists():
            b.rename(a)
            back += 1
    for folder in {Path(t).parent for _, t in row.get('movidos', [])}:
        if folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()
    LOG.unlink(missing_ok=True)
    return back
