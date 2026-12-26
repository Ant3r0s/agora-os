"""Los trazos de la pizarra: guardarlos, tocarlos y convertir un garabato en la forma que querías hacer. Sin Qt.

Cada cosa es {t: tipo, c: color, g: grosor, p: [[x, y], …], x: texto}. Tipos: trazo, marca, linea, flecha, caja, ovalo, triangulo, texto.
"""
import json
import math
from pathlib import Path

FOLDER = Path.home() / '.local/state/nimbo/pizarra'
KINDS = ('trazo', 'marca', 'linea', 'flecha', 'caja', 'ovalo', 'triangulo', 'texto')


def clean(rows):
    out = []
    for r in rows if isinstance(rows, list) else []:
        try:
            pts = [[float(x), float(y)] for x, y in r['p']][:6000]
            if r['t'] in KINDS and pts and all(math.isfinite(v) and abs(v) < 1e6 for q in pts for v in q):
                out.append({'t': r['t'], 'c': str(r['c'])[:9], 'g': min(80.0, max(1.0, float(r['g']))), 'p': pts, 'x': str(r.get('x', ''))[:2000]})
        except (KeyError, TypeError, ValueError):
            continue
    return out


def load(name='pizarra'):
    try:
        return clean(json.loads((FOLDER / f'{name}.json').read_text()))
    except (OSError, ValueError):
        return []


def keep(rows, name='pizarra'):
    from nimbo_permisos import _atomic
    FOLDER.mkdir(parents=True, exist_ok=True)
    _atomic(FOLDER / f'{name}.json', rows)


def box(pts):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def far(p, a, b):
    """Distancia de un punto a un segmento."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy))) if dx or dy else 0
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def outline(r):
    """La línea por la que se le toca."""
    if r['t'] in ('caja', 'ovalo', 'triangulo'):
        x, y, u, v = box(r['p'])
        if r['t'] == 'caja':
            return [(x, y), (u, y), (u, v), (x, v), (x, y)]
        if r['t'] == 'triangulo':
            return [((x + u) / 2, y), (u, v), (x, v), ((x + u) / 2, y)]
        return [((x + u) / 2 + (u - x) / 2 * math.cos(k * math.tau / 32), (y + v) / 2 + (v - y) / 2 * math.sin(k * math.tau / 32)) for k in range(33)]
    return r['p']


def touches(r, at, reach):
    if r['t'] == 'texto':
        x, y = r['p'][0]
        lines = r['x'].split('\n')
        size = r['g'] * 4 + 10
        return x - reach <= at[0] <= x + max(map(len, lines)) * size * .6 + reach and y - reach <= at[1] <= y + len(lines) * size * 1.25 + reach
    pts, reach = outline(r), reach + r['g'] / 2
    return any(far(at, a, b) <= reach for a, b in zip(pts, pts[1:])) if len(pts) > 1 else math.dist(pts[0], at) <= reach


def thin(pts, step):
    """Menos puntos con el mismo dibujo (Douglas-Peucker, sin recursión)."""
    if len(pts) < 3:
        return list(pts)
    keep_, todo = {0, len(pts) - 1}, [(0, len(pts) - 1)]
    while todo:
        a, b = todo.pop()
        best, at = max(((far(pts[k], pts[a], pts[b]), k) for k in range(a + 1, b)), default=(0, 0))
        if best > step:
            keep_.add(at)
            todo += [(a, at), (at, b)]
    return [pts[k] for k in sorted(keep_)]


def guess(pts):
    """(tipo, puntos) de la forma que parece, o None si es un garabato y hay que dejarlo como está."""
    x, y, u, v = box(pts)
    long = math.hypot(u - x, v - y)
    if len(pts) < 4 or long < 30:
        return None
    if max(far(p, pts[0], pts[-1]) for p in pts) < long * .055:
        a, b = list(pts[0]), list(pts[-1])
        if abs(a[1] - b[1]) < long * .06:
            b[1] = a[1]
        elif abs(a[0] - b[0]) < long * .06:
            b[0] = a[0]
        return 'linea', [a, b]
    if math.dist(pts[0], pts[-1]) > long * .24 or min(u - x, v - y) < long * .12:
        return None
    size = (u - x, v - y)

    def error(kind):
        edge = outline({'t': kind, 'p': [[x, y], [u, v]]})
        return sum(min(far(p, a, b) for a, b in zip(edge, edge[1:])) for p in pts) / len(pts) / long
    score = {k: error(k) for k in ('ovalo', 'caja', 'triangulo')}
    kind = min(score, key=score.get)
    if score[kind] > .045:
        return None
    if kind != 'triangulo' and abs(size[0] - size[1]) < max(size) * .14:       # casi redondo o casi cuadrado: del todo
        side, cx, cy = sum(size) / 2, (x + u) / 2, (y + v) / 2
        x, y, u, v = cx - side / 2, cy - side / 2, cx + side / 2, cy + side / 2
    return kind, [[x, y], [u, v]]


def extent(rows):
    """Lo que ocupa todo, con aire."""
    if not rows:
        return 0, 0, 0, 0
    parts = []
    for r in rows:
        x, y, u, v = box(r['p'])
        if r['t'] == 'texto':
            size, lines = r['g'] * 4 + 10, r['x'].split('\n')
            u, v = x + max(map(len, lines)) * size * .62, y + len(lines) * size * 1.3
        g = r['g'] * (2 if r['t'] == 'flecha' else 1)
        parts.append((x - g, y - g, u + g, v + g))
    return min(p[0] for p in parts) - 24, min(p[1] for p in parts) - 24, max(p[2] for p in parts) + 24, max(p[3] for p in parts) + 24
