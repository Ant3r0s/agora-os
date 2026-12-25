"""Juegos de los habitantes: pesca, carreras con monedas de mentira, fugas al móvil y récords. Las monedas no valen nada."""
import contextlib
import fcntl
import json
import os
import random
import time
from pathlib import Path

import nimbo_permisos as files

STATE = Path.home() / '.local/state/nimbo/juegos.json'
R = Path(os.environ.get('XDG_RUNTIME_DIR', f'/run/user/{os.getuid()}'))
RACE, AWAY, PHONE = R / 'nimbo-carrera.json', R / 'nimbo-fuga.json', R / 'nimbo-movil.json'
START = 100
# clave: (nombre, dibujo, rareza, lo que dice el pescador)
FISH = {'bota': ('Bota vieja', '🥾', 24, '¡Una bota!… vieja.'), 'pixel': ('Píxel perdido', '🟦', 22, 'Un píxel. Alguien lo echará de menos.'), 'sardina': ('Sardina', '🐟', 20, '¡Una sardina!'), 'calcetin': ('Calcetín suelto', '🧦', 14, 'El otro calcetín. ¡Existe!'),
        'cookie': ('Cookie caducada', '🍪', 12, 'Una cookie. Caducó ayer.'), 'cangrejo': ('Cangrejo', '🦀', 9, '¡Me ha pellizcado!'), 'pestana': ('Pestaña olvidada', '📑', 8, 'Una pestaña abierta desde marzo.'), 'pulpo': ('Pulpo programador', '🐙', 5, 'Ocho brazos y ningún comentario.'),
        'tortuga': ('Tortuga', '🐢', 4, 'Venía muy tranquila.'), 'botella': ('Mensaje en una botella', '🍾', 3, 'Dice: «reinicia el router».'), 'globo': ('Pez globo', '🐡', 3, '¡No lo asustes!'), 'tesoro': ('Cofre del tesoro', '💰', 1.5, '¡Cincuenta monedas!'),
        'ballena': ('La Ballena de la RAM', '🐋', 0, '¡LA BALLENA! ¡Existía!')}


def read(path=None, default=None):
    try:
        data = json.loads((path or STATE).read_text())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return default if default is not None else {}


@contextlib.contextmanager
def book():
    """El libro de récords, con turno: lo escriben Centro y los habitantes."""
    STATE.parent.mkdir(parents=True, exist_ok=True)
    with open(STATE.with_suffix('.lock'), 'a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        data = {'monedas': START, 'peces': {}, 'carreras': [], 'caidas': {}, 'bichos': 0, 'fugas': 0, **read()}
        yield data
        files._atomic(STATE, data)


def state():
    return {'monedas': START, 'peces': {}, 'carreras': [], 'caidas': {}, 'bichos': 0, 'fugas': 0, **read()}


def count(what, who=None):
    with book() as b:
        if who:
            b[what][who] = b[what].get(who, 0) + 1
        else:
            b[what] += 1


# ----- pesca -----
def fish(who, rng=random, now=None):
    """Una captura. La ballena sale como mucho una vez al mes, y casi nunca."""
    month = time.strftime('%Y-%m', time.localtime(now or time.time()))
    with book() as b:
        if b.get('ballena') != month and rng.random() < .012:
            kind, b['ballena'] = 'ballena', month
        else:
            kinds = [k for k in FISH if FISH[k][2]]
            kind = rng.choices(kinds, [FISH[k][2] for k in kinds])[0]
        row = b['peces'].setdefault(kind, {'n': 0, 'quien': who, 'at': now or time.time()})
        row['n'] += 1
        if kind == 'tesoro':
            b['monedas'] += 50
    return kind


# ----- carreras -----
STARS = {'claude': 'Pluma', 'codex': 'Codex', 'local': 'Candil'}       # quién sale según con quién pienses


def racers(engine):
    return [STARS.get(engine, 'Codex'), 'Noa', 'Teo']


def bet(who, coins, names):
    coins = int(coins)
    now = read(RACE)
    if now.get('estado') in ('pedida', 'corriendo') and time.time() - now['at'] < 90:
        raise ValueError('Ya hay una carrera en marcha')
    if who not in names:
        raise ValueError('Ese no corre hoy')
    with book() as b:
        if b['monedas'] < 5:
            b['monedas'] = 25                          # nadie se queda fuera por arruinarse
        if not 0 < coins <= b['monedas']:
            raise ValueError(f"Tienes {b['monedas']} monedas")
        b['monedas'] -= coins
    files._atomic(RACE, {'estado': 'pedida', 'at': time.time(), 'por': who, 'monedas': coins, 'corren': names, 'podio': []})


def finish(podium):
    """Cierra la carrera. podium vacío: anulada, y se devuelve la apuesta."""
    row = read(RACE)
    if row.get('estado') not in ('pedida', 'corriendo'):
        return 0
    won = row['monedas'] if not podium else row['monedas'] * len(row['corren']) if podium[0] == row['por'] else 0
    with book() as b:
        b['monedas'] += won
        if podium:
            b['carreras'] = (b['carreras'] + [{'at': time.time(), 'podio': podium, 'por': row['por'], 'apuesta': row['monedas'], 'gana': won}])[-200:]
    files._atomic(RACE, {**row, 'estado': 'acabada' if podium else 'anulada', 'podio': podium, 'gana': won, 'at': time.time()})
    return won


def wins():
    out = {}
    for r in state()['carreras']:
        out[r['podio'][0]] = out.get(r['podio'][0], 0) + 1
    return dict(sorted(out.items(), key=lambda x: -x[1]))


# ----- fuga al móvil -----
def phone_here(wait=15):
    return time.time() - read(PHONE).get('at', 0) < wait


def away():
    """Quién está en el móvil ahora, o {}."""
    row = read(AWAY)
    return row if row.get('estado') == 'movil' and time.time() - row.get('at', 0) < 1800 else {}


def escape(ident, name, kind, color):
    if away() or not phone_here(40):
        return False
    files._atomic(AWAY, {'estado': 'movil', 'id': ident, 'nombre': name, 'tipo': kind, 'color': color, 'at': time.time()})
    count('fugas')
    return True


def come_back():
    row = read(AWAY)
    if row.get('estado') == 'movil':
        files._atomic(AWAY, {**row, 'estado': 'vuelve', 'at': time.time()})


CALL = R / 'nimbo-llamada.json'
TOLD = R / 'nimbo-recado.json'


def call():
    """Desde el móvil: que venga alguien."""
    files._atomic(CALL, {'at': time.time()})


def called():
    """True una sola vez por llamada reciente."""
    row = read(CALL)
    if row:
        CALL.unlink(missing_ok=True)
    return time.time() - row.get('at', 0) < 30


def message():
    """El recado que Ágora le da a un vecino para que te lo diga. Se lee una vez."""
    row = read(TOLD)
    if row:
        TOLD.unlink(missing_ok=True)
    return str(row.get('texto', ''))[:220] if time.time() - row.get('at', 0) < 20 else ''
