"""Volver a un día: qué se pidió, qué archivos quedaron y qué pasó en la ciudad. Sin pantalla."""
import datetime
import os
import time

import cables
import medico
import pedidos

COPPER = '#ff8f6b'


def bounds(day):
    start = datetime.datetime.combine(day, datetime.time())
    return start.timestamp(), (start + datetime.timedelta(days=1)).timestamp()


def files_of(since, until, limit=160, seconds=5):
    """Tus archivos cuya última versión es de ese día."""
    found, seen, stop = [], set(), time.monotonic() + seconds
    for base in dict.fromkeys([*pedidos.bases().values(), cables.downloads()]):
        if base == pedidos.HOME:
            continue
        for here, dirs, names in os.walk(base):
            dirs[:] = [d for d in dirs if not d.startswith('.') and d not in ('node_modules', '__pycache__', 'venv', 'build', 'dist', 'target')]
            if time.monotonic() > stop:
                break
            for name in names:
                path = os.path.join(here, name)
                if name.startswith('.') or path in seen:
                    continue
                seen.add(path)
                try:
                    at = os.stat(path).st_mtime
                except OSError:
                    continue
                if since <= at < until:
                    found.append((at, path))
    found.sort()
    if len(found) > limit:                               # un volcado de miles de archivos no tapa el resto del día
        step = len(found) / limit
        found = [found[int(k * step)] for k in range(limit)]
    return found


def day(when, asked):
    """El día entero. hour va de 0 a 24."""
    since, until = bounds(when)
    hour, rows = (lambda at: (at - since) / (until - since) * 24), []
    for r in asked:
        if since <= r['at'] < until:
            end = time.time() if r['busy'] else max(r['end'] or 0, r['at'] + 20)
            rows.append({'kind': 'pedido', 'h': hour(r['at']), 'end': min(24, hour(end)), 'at': r['at'], 'text': ' '.join(r['text'].split()), 'team': list(r['team']), 'motor': 'claude' if any(m.startswith('claude') for m in r['motor']) else 'local' if 'local' in r['motor'] else 'codex', 'files': r['files'], 'ok': not r['fail'], 'row': r})
    for r in cables.log(since, until):
        rows.append({'kind': 'cable', 'h': hour(r['at']), 'end': hour(r['at']) + .05, 'at': r['at'], 'text': r['note'], 'team': [r['de'], r['a']], 'motor': '', 'files': [r['file']] if r['file'] and os.path.isfile(r['file']) else [], 'ok': r['ok']})
    for c in medico.book()['casos']:
        if since <= c['at'] < until:
            rows.append({'kind': 'cierre', 'h': hour(c['at']), 'end': hour(c['at']) + .05, 'at': c['at'], 'text': f"{c['name']} se cerró de golpe", 'team': ['seguridad'], 'motor': '', 'files': [], 'ok': False})
    try:
        import nimbo_mapa
        with nimbo_mapa.connect() as db:
            for name, detail, at in db.execute("select nombre, detalle, desde from nodos where tipo='suceso' and desde>=? and desde<? order by desde limit 60", (since, until)).fetchall():
                rows.append({'kind': 'suceso', 'h': hour(at), 'end': hour(at) + .05, 'at': at, 'text': name, 'team': [], 'motor': '', 'files': [], 'ok': True})
    except Exception as error:                           # sin mapa, el día se ve igual
        print('Ágora: sucesos del día', type(error).__name__, flush=True)
    rows.sort(key=lambda r: r['h'])
    return {'day': when, 'rows': rows, 'files': [(hour(at), path) for at, path in files_of(since, until)], 'until': 24 if until <= time.time() else hour(time.time())}


def resume(data):
    """El día en una línea."""
    asks = [r for r in data['rows'] if r['kind'] == 'pedido']
    places = {k for r in asks for k in r['team']}
    say = lambda n, one, many: f'{n} {one if n == 1 else many}'
    bits = [say(len(asks), 'pedido', 'pedidos')] if asks else []
    bits += [say(len(places), 'edificio', 'edificios')] if places else []
    bits += [say(len(data['files']), 'archivo', 'archivos')] if data['files'] else []
    return ', '.join(bits) or 'Un día tranquilo'
