"""Mesas: un proyecto entero guardado. Qué ventanas, dónde, con qué carpetas y pestañas, y con quién hablabas.

Los programas de Ágora cuentan lo que tienen abierto y vuelven tal cual. De los demás se sabe cuál era y dónde estaba.
Nunca se guardan órdenes de la terminal: solo carpetas.
"""
import json
import re
import time
import uuid
from pathlib import Path

from nimbo_permisos import _atomic

PATH = Path.home() / '.config/nimbo/mesas.json'
OWN = {'org.nimbo.Archivos': 'archivos.py', 'org.nimbo.Terminal': 'terminal.py', 'org.nimbo.Navegador': 'navegador.py',
       'org.nimbo.Visor': 'visor.py', 'org.nimbo.Editor': 'editor.py', 'org.nimbo.Correo': 'correo.py'}
MOST = 24


def load():
    try:
        return [m for m in json.loads(PATH.read_text()) if isinstance(m, dict) and m.get('id') and m.get('nombre') and isinstance(m.get('ventanas'), list)]
    except (OSError, ValueError, TypeError):
        return []


def write(rows):
    PATH.parent.mkdir(parents=True, exist_ok=True)
    _atomic(PATH, rows)


def swap(tree, names):
    """El mismo reparto con otras claves; lo que no tiene pareja desaparece y su vecina se queda el hueco."""
    if isinstance(tree, str):
        return names.get(tree)
    if not isinstance(tree, dict):
        return None
    a, b = swap(tree.get('a'), names), swap(tree.get('b'), names)
    return {'d': tree['d'], 's': tree['s'], 'a': a, 'b': b} if a and b else a or b


def picture(clients, trees, selection, current, inside, talks):
    """La foto. inside: {programa: [estado de cada ventana, con su título]}; talks: {pantalla: [(quién, conversación)]}."""
    rows, names, left = [], {}, {app: list(states) for app, states in inside.items()}
    for key, m in list(clients.items())[:MOST]:
        app = str(m.get('app') or '').removesuffix('.desktop')
        if not re.fullmatch(r'[A-Za-z0-9._+-]+', app):
            continue
        row = {'app': app, 'pantalla': str(m.get('screen', '')), 'espacio': int(m.get('space', 0))}
        mine = left.get(app) or []
        state = next((s for s in mine if s.get('titulo') == m.get('title')), mine[0] if len(mine) == 1 else None)
        if state:
            mine.remove(state)
            row['dentro'] = {k: v for k, v in state.items() if k != 'titulo'}
        elif app in OWN and app in inside:
            continue                                     # una ventana privada, o una que se está cerrando: no se guarda
        names[key] = f'v{len(rows)}'
        rows.append(row)
    kept = {k: t for k, v in trees.items() if '|antes' not in k and (t := swap(v, names))}
    return {'ventanas': rows, 'reparto': kept, 'delante': {k: names[v] for k, v in selection.items() if v in names}, 'espacios': {k: int(v) for k, v in current.items()}, 'charlas': {s: [list(t) for t in ts] for s, ts in talks.items() if ts}}


def save(name, photo, ident=None):
    name = ' '.join(name.split())[:40]
    if not name:
        raise ValueError('Ponle un nombre a la mesa.')
    if not photo['ventanas'] and not photo['charlas']:
        raise ValueError('No hay nada abierto que guardar.')
    rows = load()
    old = next((m for m in rows if m['id'] == ident or m['nombre'].casefold() == name.casefold()), None)
    row = {'id': old['id'] if old else uuid.uuid4().hex[:10], 'nombre': name, 'at': time.time(), **photo}
    if old:                                              # lo que había se puede recuperar una vez
        row['antes'] = {k: v for k, v in old.items() if k != 'antes'}
    write([row] + [m for m in rows if m is not old])
    return row


def back(ident):
    rows = load()
    for k, m in enumerate(rows):
        if m['id'] == ident and isinstance(m.get('antes'), dict):
            now = {x: v for x, v in m.items() if x != 'antes'}
            rows[k] = {**m['antes'], 'antes': now}
            write(rows)
            return rows[k]
    return None


def remove(ident):
    write([m for m in load() if m['id'] != ident])


def same(state, other):
    """¿Esa ventana ya está abierta con lo mismo dentro?"""
    pick = lambda s: json.dumps({k: v for k, v in (s or {}).items() if k not in ('titulo', 'at', 'pair')}, sort_keys=True)
    return pick(state) == pick(other)


def plan(mesa, clients, inside, screens):
    """[(fila, clave de una ventana que ya está o '')]. Lo que ya tienes abierto se recoloca, no se duplica."""
    taken, out = set(), []
    for k, row in enumerate(mesa['ventanas'][:MOST]):
        row = {**row, 'clave': f'v{k}', 'pantalla': row['pantalla'] if row['pantalla'] in screens else screens[0], 'espacio': row['espacio'] if row.get('espacio') in range(4) else 0}
        free = [key for key, m in clients.items() if key not in taken and str(m.get('app', '')).removesuffix('.desktop') == row['app']]
        if row['app'] in OWN and row.get('dentro'):
            titles = {s.get('titulo') for s in inside.get(row['app'], []) if same(s, row['dentro'])}
            free = [key for key in free if clients[key].get('title') in titles]
        if free:
            taken.add(free[0])
        out.append((row, free[0] if free else ''))
    return out


def told(mesa, name=lambda app: app):
    apps = list(dict.fromkeys(name(w['app']) or w['app'] for w in mesa['ventanas']))
    talks = sum(len(t) for t in (mesa.get('charlas') or {}).values())
    return ', '.join(apps[:5]) + (f' y {len(apps) - 5} más' if len(apps) > 5 else '') + (f'{", " if apps else ""}{talks} conversaci{"ón" if talks == 1 else "ones"}' if talks else '')
