"""Lo que se elige al grabar la pantalla, sin cargar el vídeo. Lo comparten grabar.py y Capturas."""
import json
from pathlib import Path

FILE = Path.home() / '.config/nimbo/grabar.json'


def choices(**new):
    """Qué se oye en el vídeo, y el permiso que diste. El permiso solo le sirve a este programa."""
    try:
        data = json.loads(FILE.read_text())
    except (OSError, ValueError):
        data = {}
    if new:
        from nimbo_permisos import _atomic
        data.update(new)
        _atomic(FILE, data)
    return {'sonido': True, 'micro': False, 'permiso': '', **data}
