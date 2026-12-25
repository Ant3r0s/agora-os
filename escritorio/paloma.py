"""La paloma: lleva archivos del PC al móvil por tu wifi. Solo lo que tú eliges, y caduca en una hora."""
import secrets
import threading
import time
from pathlib import Path

LIMIT, PIECE, LIFE = 300_000_000, 1 << 20, 3600
_bag, _lock = {}, threading.Lock()


def offer(path):
    """Le ata el archivo a la pata. Devuelve su ficha."""
    path = Path(path).resolve()
    if not path.is_file():
        raise ValueError('Ese archivo ya no está')
    size = path.stat().st_size
    if not 0 < size <= LIMIT:
        raise ValueError('La paloma lleva hasta 300 MB')
    row = {'id': secrets.token_hex(8), 'path': path, 'nombre': path.name, 'peso': size, 'mtime': path.stat().st_mtime_ns, 'at': time.time(), 'va': 0, 'hecho': False, 'ritmo': 0.0, 'antes': 0.0}
    with _lock:
        _bag[row['id']] = row
    return row


def waiting(now=None):
    """Lo que hay por entregar o en vuelo."""
    now = now or time.time()
    with _lock:
        for key in [k for k, r in _bag.items() if now - r['at'] > LIFE]:
            del _bag[key]
        return [dict(r) for r in _bag.values()]


def forget(ident):
    with _lock:
        _bag.pop(ident, None)


def piece(ident, start):
    """Un trozo del archivo. Si ha cambiado por el camino, no se entrega a medias."""
    with _lock:
        row = _bag.get(str(ident))
    if row is None:
        raise ValueError('La paloma ya se ha ido. Mándalo otra vez desde el PC.')
    start, stat = int(start), row['path'].stat()
    if stat.st_size != row['peso'] or stat.st_mtime_ns != row['mtime']:
        forget(ident)
        raise ValueError('El archivo ha cambiado mientras volaba. Mándalo otra vez.')
    if not 0 <= start < row['peso']:
        raise ValueError('Ese trozo no existe')
    with open(row['path'], 'rb') as file:
        file.seek(start)
        data = file.read(PIECE)
    now = time.time()
    with _lock:
        if row['antes'] and now > row['antes']:
            row['ritmo'] = len(data) / (now - row['antes'])
        row['antes'], row['va'] = now, max(row['va'], start + len(data))
        row['hecho'] = row['va'] >= row['peso']
    return data


def flight(now=None):
    """(de 0 a 1, despeinada de 0 a 1) de la que está volando, o None."""
    now = now or time.time()
    row = next((r for r in waiting(now) if r['va'] and now - r['antes'] < (3 if r['hecho'] else 20)), None)
    if row is None:
        return None
    pace = min(row['ritmo'] or 4e6, 4e6 if now - row['antes'] < 3 else 2e5)
    return row['va'] / row['peso'], round(max(0.0, min(1.0, 1 - (pace - 2e5) / 2.5e6)), 1)
