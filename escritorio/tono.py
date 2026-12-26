"""Los colores de la carátula que suena. La isla los saca y los deja escritos; el escritorio, los programas y los habitantes los leen."""
import colorsys
import json
import os
from pathlib import Path

FOLDER = Path(os.environ.get('XDG_RUNTIME_DIR') or '/tmp') / 'nimbo-color'
FILE = FOLDER / 'musica.json'
BINS, FAR = 36, 30                                       # tramos de tono; a menos de FAR grados es el mismo color


def apart(a, b):
    d = abs(a - b) % 360
    return min(d, 360 - d)


def palette(data, stride, channels, wide, high, most=4):
    """De uno a cuatro colores vivos, con el peso de cada uno. Lo negro, lo blanco y lo gris no cuentan: no tiñen."""
    bins, total, light = [[0.0, 0.0, 0.0, 0.0] for _ in range(BINS)], 0, 0.0
    for y in range(high):
        for x in range(wide):
            r, g, b = (v / 255 for v in data[y * stride + x * channels:y * stride + x * channels + 3])
            h, s, v = colorsys.rgb_to_hsv(r, g, b)
            total, light = total + 1, light + v
            if s < .22 or v < .16:
                continue
            w = s * v * (.4 + .6 * v)
            box = bins[int(h * BINS) % BINS]
            for k, value in enumerate((w, r * w, g * w, b * w)):
                box[k] += value
    if sum(b[0] for b in bins) < total * .012:           # en blanco y negro: plata
        return [{'c': '#a9b8c6' if light / max(1, total) > .4 else '#7f93a8', 'p': 1.0}]
    smooth = [bins[k][0] + .6 * (bins[k - 1][0] + bins[(k + 1) % BINS][0]) for k in range(BINS)]
    found = []
    for k in sorted(range(BINS), key=lambda k: -smooth[k]):
        if smooth[k] < max(smooth) * .13 or len(found) == most:
            break
        near = [bins[k - 1], bins[k], bins[(k + 1) % BINS]]
        w = sum(b[0] for b in near)
        if not w:
            continue
        h, s, v = colorsys.rgb_to_hsv(*(sum(b[j] for b in near) / w for j in (1, 2, 3)))
        if any(apart(h * 360, o[0]) < FAR for o in found):
            continue
        r, g, b = colorsys.hsv_to_rgb(h, min(.88, max(.5, s * 1.1)), max(.88, v))
        found.append((h * 360, '#%02x%02x%02x' % tuple(round(255 * c) for c in (r, g, b)), smooth[k]))
    whole = sum(f[2] for f in found)
    return [{'c': f[1], 'p': round(f[2] / whole, 3)} for f in found]


def turned(color, degrees, light=1.0):
    r, g, b = (int(color[k:k + 2], 16) / 255 for k in (1, 3, 5))
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    return '#%02x%02x%02x' % tuple(round(255 * c) for c in colorsys.hsv_to_rgb((h + degrees / 360) % 1, s, min(1, v * light)))


def four(rows):
    """Siempre cuatro manchas: si la carátula tiene menos colores, vecinos suyos, para que el fondo tenga vida."""
    rows = [(r['c'], r['p']) for r in rows][:4]
    if not rows:
        return []
    turns = iter(((15, 1), (-13, .86), (8, .93)))
    base = list(rows)
    while len(rows) < 4:
        c, p = base[(len(rows) - len(base)) % len(base)]
        d, light = next(turns)
        rows.append((turned(c, d, light), p * .7))
    return rows


def write(row):
    FOLDER.mkdir(mode=0o700, exist_ok=True)
    new = FOLDER / '.nuevo'
    new.write_text(json.dumps(row, ensure_ascii=False))
    new.replace(FILE)


def read():
    try:
        row = json.loads(FILE.read_text())
        rows = [{'c': r['c'], 'p': float(r['p'])} for r in row.get('colores') or [] if len(r['c']) == 7 and r['c'][0] == '#' and int(r['c'][1:], 16) >= 0]
        return {'colores': rows[:4], 'suena': bool(row.get('suena')), 'titulo': str(row.get('titulo') or '')[:200], 'autor': str(row.get('autor') or '')[:120]}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {'colores': [], 'suena': False, 'titulo': '', 'autor': ''}
