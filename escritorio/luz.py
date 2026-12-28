"""El brillo de cada pantalla: el del portátil con brightnessctl y el de las de fuera hablándoles por el cable (DDC). Y bajarlas solas de noche."""
import json
import os
import re
import subprocess
import threading
from pathlib import Path

DRM = Path('/sys/class/drm')
FILE = Path.home() / '.config/nimbo/luz.json'
LEAST = 4                       # nunca a oscuras del todo
_line = threading.Lock()        # el cable del monitor atiende de uno en uno


def out(*argv, wait=6):
    try:
        done = subprocess.run(argv, capture_output=True, text=True, timeout=wait, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout if done.returncode == 0 else None


def wires():
    """{conector: número del cable de datos} de las pantallas de fuera encendidas."""
    rows = {}
    for card in sorted(DRM.glob('card*-*')):
        name = card.name.split('-', 1)[1]
        try:
            if name.startswith(('eDP', 'LVDS', 'DSI')) or (card / 'status').read_text().strip() != 'connected':
                continue
            found = re.fullmatch(r'i2c-(\d+)', os.path.basename(os.path.realpath(card / 'ddc')))
        except OSError:
            continue
        if found:
            rows[name] = int(found[1])
    return rows


def ask(bus):
    """(ahora, el tope) según el monitor, o None si no contesta."""
    with _line:
        text = out('ddcutil', '--bus', str(bus), '--brief', 'getvcp', '10') or ''
    found = re.search(r'VCP 10 C (\d+) (\d+)', text)
    return (int(found[1]), int(found[2])) if found and int(found[2]) else None


def screens():
    """[{'id', 'nombre', 'valor'}], del portátil a las de fuera; solo las que dejan cambiarlo."""
    rows = []
    got = (out('brightnessctl', '-m', '-c', 'backlight') or '').split(',')
    if len(got) > 3:
        rows.append({'id': 'portatil', 'nombre': 'El portátil', 'valor': int(got[3].strip('%\n'))})
    for name, bus in wires().items():
        now = ask(bus)
        if now:
            rows.append({'id': name, 'nombre': 'La pantalla de fuera' if len(wires()) == 1 else name.replace('-A-', ' '), 'valor': round(now[0] * 100 / now[1])})
    return rows


def put(ident, value):
    """Devuelve si ha podido."""
    value = max(LEAST, min(100, int(value)))
    if ident == 'portatil':
        return out('brightnessctl', '-q', '-c', 'backlight', 'set', f'{value}%') is not None
    bus = wires().get(ident)
    now = ask(bus) if bus is not None else None
    if not now:
        return False
    with _line:
        return out('ddcutil', '--bus', str(bus), '--noverify', 'setvcp', '10', str(round(value * now[1] / 100))) is not None


# ---------- de noche ----------
def settings():
    try:
        row = json.loads(FILE.read_text())
    except (OSError, ValueError):
        row = {}
    row = row if isinstance(row, dict) else {}
    level = row.get('nivel')
    return {'noche': row.get('noche') is True, 'nivel': level if type(level) is int and LEAST <= level <= 100 else 40,
            'antes': {k: v for k, v in row['antes'].items() if type(v) is int} if isinstance(row.get('antes'), dict) else None}


def save(**what):
    row = {**settings(), **what}
    FILE.parent.mkdir(parents=True, exist_ok=True)
    fresh = FILE.with_suffix('.tmp')
    fresh.write_text(json.dumps(row))
    fresh.replace(FILE)
    return row


def follow(dark):
    """Al hacerse de noche las baja y al volver el día las deja como estaban. Lo que cambies tú entre medias se respeta."""
    row = settings()
    night = bool(dark and row['noche'])
    if night == (row['antes'] is not None):
        return False
    if night:
        was = {s['id']: s['valor'] for s in screens()}
        for ident, value in was.items():
            if value > row['nivel']:
                put(ident, row['nivel'])
        save(antes=was)
    else:
        for s in screens():
            if s['valor'] == min(row['nivel'], row['antes'].get(s['id'], -1)):      # sigue como la dejé
                put(s['id'], row['antes'][s['id']])
        save(antes=None)
    return True
