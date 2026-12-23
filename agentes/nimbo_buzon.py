"""Lo que dejas desde el móvil: archivos y enlaces. Se guardan en Descargas/Desde el móvil; no se ejecuta ni se abre nada solo."""
import re
import time
import unicodedata
from pathlib import Path
from urllib.parse import urlsplit

FOLDER = Path.home() / 'Downloads' / 'Desde el móvil'
LIMIT = 60_000_000
VIDEO = ('.mp4', '.mkv', '.webm', '.mov', '.mp3', '.m4a', '.ogg', '.opus', '.flac', '.wav')
PICTURE = ('.jpg', '.jpeg', '.png', '.webp', '.gif')


def folder():
    for name in ('Downloads', 'Descargas'):
        if (Path.home() / name).is_dir():
            return Path.home() / name / 'Desde el móvil'
    return FOLDER


def clean(name):
    name = unicodedata.normalize('NFC', str(name)).replace('\\', '/').rsplit('/', 1)[-1]
    name = re.sub(r'[^\w .()+-]', '_', name).strip(' .')[-90:]
    return name or time.strftime('movil-%H%M%S')


def keep(name, data):
    if not 0 < len(data) <= LIMIT:
        raise ValueError('El archivo pasa de 60 MB o está vacío')
    place = folder()
    place.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = place / clean(name)
    n = 1
    while path.exists():
        n += 1
        path = place / f'{Path(clean(name)).stem} {n}{Path(clean(name)).suffix}'
    with open(path, 'xb') as out:
        path.chmod(0o600)                         # nunca ejecutable
        out.write(data)
    return path


def find(name):
    """Solo archivos de este buzón."""
    path = (folder() / clean(name)).resolve()
    if path.parent != folder().resolve() or not path.is_file():
        raise ValueError('Ese archivo ya no está')
    return path


def link(text):
    text = str(text).strip()
    parts = urlsplit(text)
    if parts.scheme not in ('http', 'https') or not parts.hostname or parts.username or len(text) > 2000 or re.search(r'\s', text):
        raise ValueError('Eso no parece un enlace')
    return text
