"""La liga de los habitantes: partidos, goleadores, campeón de cada semana y su casita, que crece con lo que consiguen entre todos."""
import contextlib
import fcntl
import json
import time
from pathlib import Path

import nimbo_juegos as juegos
import nimbo_permisos as files

PATH = Path.home() / '.local/state/nimbo/liga.json'
HOUSE = ((0, 'Un solar con un cartel'), (25, 'Una tienda de campaña'), (90, 'Una cabaña'), (220, 'Una casa'), (450, 'Casa con jardín'), (900, 'Casa con torre'), (1500, 'Un bloque de pisos'), (2400, 'Una torre de viviendas'), (4000, 'Un rascacielos'))


def _fresh():
    return {'partidos': [], 'campeones': {}, 'casa': True, 'casa_fx': .42, 'casa_fy': 1.0, 'casa_epoch': 0.0, 'casa_vidrio': 1.0, 'casa_pasa': False, 'casa_tope': 8}


def state():
    try:
        data = json.loads(PATH.read_text())
        return {**_fresh(), **data} if isinstance(data, dict) else _fresh()
    except (OSError, ValueError):
        return _fresh()


@contextlib.contextmanager
def book():
    PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(PATH.with_suffix('.lock'), 'a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        data = state()
        yield data
        files._atomic(PATH, data)


def week(at=None):
    y, w, _ = time.strftime('%G %V x', time.localtime(at or time.time())).split()
    return f'{y}-{w}'


def match(score, overheads, now=None):
    """Apunta un partido: {nombre: goles}. Sin goles ni toques no cuenta."""
    if len(score) != 2 or not any(score.values()):
        return False
    with book() as b:
        b['partidos'] = (b['partidos'] + [{'at': now or time.time(), 'goles': score, 'chilenas': {k: v for k, v in overheads.items() if v}}])[-1500:]
    return True


def table(key=None, data=None):
    """Clasificación: [{nombre, pj, pg, pe, pp, goles, contra, chilenas, puntos}]. key: una semana; None: desde siempre."""
    rows = {}
    for m in (data or state())['partidos']:
        if key and week(m['at']) != key:
            continue
        (a, ga), (b, gb) = m['goles'].items()
        for name, mine, theirs in ((a, ga, gb), (b, gb, ga)):
            r = rows.setdefault(name, dict(nombre=name, pj=0, pg=0, pe=0, pp=0, goles=0, contra=0, chilenas=0, puntos=0))
            r['pj'] += 1
            r['pg' if mine > theirs else 'pe' if mine == theirs else 'pp'] += 1
            r['goles'] += mine
            r['contra'] += theirs
            r['chilenas'] += m.get('chilenas', {}).get(name, 0)
            r['puntos'] += 3 if mine > theirs else 1 if mine == theirs else 0
    return sorted(rows.values(), key=lambda r: (-r['puntos'], r['contra'] - r['goles'], -r['goles'], r['nombre']))


def crown(now=None):
    """Da la copa de cada semana acabada. Devuelve el último campeón nuevo, o ''."""
    data, this, new = state(), week(now), ''
    due = sorted({week(m['at']) for m in data['partidos']} - {this} - set(data['campeones']))
    if due:
        with book() as b:
            for key in due:
                if key < this:
                    top = table(key, b)
                    if top:
                        b['campeones'][key] = new = top[0]['nombre']
    return new


def savings():
    """Lo que han juntado entre todos: peces, carreras y goles."""
    j = juegos.state()
    return sum(p['n'] for p in j['peces'].values()) * 2 + len(j['carreras']) * 5 + sum(sum(m['goles'].values()) for m in state()['partidos'])


def house():
    """(nivel, nombre, ahorrado, lo que falta para el siguiente)."""
    have = savings()
    level = max(i for i, (need, _) in enumerate(HOUSE) if have >= need)
    return level, HOUSE[level][1], have, HOUSE[level + 1][0] - have if level + 1 < len(HOUSE) else 0


def show_house(value):
    with book() as b:
        b['casa'] = bool(value)


def house_pos():
    """Fracción (x, y) del monitor donde va la casita, siempre dentro de la pantalla. Por defecto: centrada, abajo."""
    row = state()
    return max(0.0, min(1.0, row['casa_fx'])), max(0.0, min(1.0, row['casa_fy']))


def move_house(fx, fy):
    # fy máximo 1.0 (borde inferior): nunca por debajo de la pantalla, para que no se pierda
    with book() as b:
        b['casa_fx'] = round(max(0.0, min(1.0, fx)), 4)
        b['casa_fy'] = round(max(0.0, min(1.0, fy)), 4)


def house_epoch():
    """Cuándo empezó a construirse la casa actual (para crecer y luego erosionarse). La fija si es 0."""
    import time
    row = state()
    if not row.get('casa_epoch'):
        with book() as b:
            b['casa_epoch'] = time.time()
        return b['casa_epoch']
    return row['casa_epoch']


def house_rebuild():
    """La casa se desgastó del todo: se derriba y empieza otra (epoch a ahora)."""
    import time
    with book() as b:
        b['casa_epoch'] = time.time()


def tune_house(**what):
    """casa_vidrio: de .15 a 1, lo opaca que se ve. casa_pasa: el ratón la atraviesa. casa_tope: hasta qué altura crece."""
    with book() as b:
        if 'vidrio' in what:
            b['casa_vidrio'] = max(.15, min(1.0, float(what['vidrio'])))
        if 'pasa' in what:
            b['casa_pasa'] = bool(what['pasa'])
        if 'tope' in what:
            b['casa_tope'] = max(1, min(8, int(what['tope'])))
