"""El vestuario de los habitantes: pieles de vidrio que se ganan jugando o se compran con las monedas de las carreras."""
import json
from pathlib import Path

import nimbo_juegos as juegos
import nimbo_liga as liga
import nimbo_permisos as files

PATH = Path.home() / '.local/state/nimbo/vestuario.json'
# clave: (nombre, monedas, cómo se gana, cuenta que lo dice)
SKINS = {'vidriera': ('Vidriera', 0, 'La de siempre', lambda n: (1, 1)),
         'hielo': ('Hielo', 60, 'Pescar cinco cosas distintas', lambda n: (n['especies'], 5)),
         'mosaico': ('Mosaico', 90, 'Correr tres Grandes Premios', lambda n: (n['carreras'], 3)),
         'roseton': ('Rosetón', 140, 'Meter quince goles entre todos', lambda n: (n['goles'], 15)),
         'noche': ('Noche estrellada', 180, 'Marcar tres chilenas', lambda n: (n['chilenas'], 3)),
         'oro': ('Oro', 260, 'Acertar tres ganadores', lambda n: (n['aciertos'], 3)),
         'opalo': ('Ópalo', 500, 'Pescar la Ballena de la RAM', lambda n: (n['ballena'], 1))}
# quién vive fuera: nombre → (figura, color, edificio)
PEOPLE = {'Pluma': ('pluma', '#ff8a63', 'hq'), 'Codex': ('codex', '#2fd3a0', 'hq'), 'Candil': ('candil', '#a99bff', 'hq'),
          'Noa': ('gato', '#ee4f9b', 'diseno'), 'Teo': ('seta', '#6cc24a', 'nuevo'), 'Lía': ('estrella', '#3f8fe0', 'audit')}


def _read():
    try:
        data = json.loads(PATH.read_text())
        return {'puesto': dict(data.get('puesto') or {}), 'comprado': list(data.get('comprado') or [])}
    except (OSError, ValueError, AttributeError, TypeError):
        return {'puesto': {}, 'comprado': []}


def tally():
    j, matches = juegos.state(), liga.state()['partidos']
    return {'especies': len(j['peces']), 'ballena': int('ballena' in j['peces']), 'carreras': len(j['carreras']), 'aciertos': sum(r.get('gana', 0) > 0 for r in j['carreras']),
            'goles': sum(sum(m['goles'].values()) for m in matches), 'chilenas': sum(sum((m.get('chilenas') or {}).values()) for m in matches)}


def closet():
    """[(clave, nombre, precio, cómo, llevas, hacen falta, es tuya)]"""
    numbers, bought = tally(), _read()['comprado']
    rows = []
    for key, (name, price, how, count) in SKINS.items():
        have, need = count(numbers)
        rows.append((key, name, price, how, min(have, need), need, have >= need or key in bought))
    return rows


def owned():
    return {row[0] for row in closet() if row[6]}


def wearing(name):
    key = _read()['puesto'].get(name, 'vidriera')
    return key if key in SKINS else 'vidriera'


def wear(name, key):
    if name not in PEOPLE or key not in SKINS:
        raise ValueError('Esa piel no existe')
    if key not in owned():
        raise ValueError('Esa piel aún no es tuya')
    data = _read()
    files._atomic(PATH, {**data, 'puesto': {**data['puesto'], name: key}})


def buy(key):
    """Con las monedas de mentira de las carreras."""
    if key not in SKINS or key in owned():
        raise ValueError('Ya es tuya' if key in SKINS else 'Esa piel no existe')
    price = SKINS[key][1]
    with juegos.book() as b:
        if b['monedas'] < price:
            raise ValueError(f"Cuesta {price} monedas y tienes {b['monedas']}")
        b['monedas'] -= price
    data = _read()
    files._atomic(PATH, {**data, 'comprado': [*data['comprado'], key]})
