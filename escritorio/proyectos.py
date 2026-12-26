"""Tus proyectos: cada uno es una carpeta con su edificio, sus webs y las conversaciones que salieron de ella. Aquí no hay pantalla."""
import json
import os
import secrets
import time
from pathlib import Path

import hilo
from nimbo_permisos import _atomic

HOME = Path.home()
FILE = HOME / '.config/nimbo/proyectos.json'
CITY = HOME / '.local/state/nimbo/proyectos-ciudad.json'       # lo justo para dibujar: sitio, forma, altura y color
MOST = 12
COLORS = ('#ff7a5c', '#2bb8b0', '#f2b13a', '#6f8ff0', '#b06fe0', '#5cc26a', '#ef6f9a', '#3aa6e0', '#d99a4a', '#8fbf3f', '#c86a5a', '#5f7fc0')
SHAPES = ('aguja', 'esc', 'gem', 'gemelas', 'cajas', 'cil', 'templo', 'sierra')
SKIP = {'node_modules', '__pycache__', 'venv', 'dist', 'build', 'target', 'vendor'}


def load():
    try:
        return [p for p in json.loads(FILE.read_text()) if isinstance(p, dict) and p.get('id') and p.get('nombre') and p.get('carpeta')][:MOST]
    except (OSError, ValueError, TypeError):
        return []


def write(rows):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    _atomic(FILE, rows)


def get(ident):
    return next((p for p in load() if p['id'] == ident), None)


def change(ident, **what):
    rows = load()
    for p in rows:
        if p['id'] == ident:
            p.update(what)
    write(rows)


def add(folder, name=''):
    folder = os.path.realpath(os.path.expanduser(str(folder)))
    rows = load()
    if not os.path.isdir(folder):
        raise ValueError('Esa carpeta no existe.')
    if folder in (str(HOME), '/'):
        raise ValueError('Elige una carpeta concreta, no la personal entera.')
    old = next((p for p in rows if p['carpeta'] == folder), None)
    if old:
        return old
    if len(rows) >= MOST:
        raise ValueError(f'Caben {MOST} proyectos. Quita alguno antes.')
    used = {p['sitio'] for p in rows}
    spot = next(k for k in range(MOST) if k not in used)
    row = {'id': 'obra-' + secrets.token_hex(4), 'nombre': (name.strip() or os.path.basename(folder))[:40], 'carpeta': folder, 'sitio': spot,
           'color': COLORS[spot], 'forma': SHAPES[spot % len(SHAPES)], 'webs': [], 'at': time.time()}
    write(rows + [row])
    return row


def remove(ident):
    """Se quita el edificio. La carpeta no se toca."""
    write([p for p in load() if p['id'] != ident])


def add_web(ident, url, title=''):
    p = get(ident)
    if p is None or not url.startswith(('http://', 'https://')):
        return False
    change(ident, webs=([{'url': url[:900], 'titulo': (title or url)[:160]}] + [w for w in p['webs'] if w['url'] != url])[:40])
    return True


def drop_web(ident, url):
    p = get(ident)
    if p:
        change(ident, webs=[w for w in p['webs'] if w['url'] != url])


def owner(path, rows=None):
    """De qué proyecto es ese archivo; si hay uno dentro de otro, el más cercano."""
    path = os.path.realpath(path)
    mine = [p for p in (rows if rows is not None else load()) if path == p['carpeta'] or path.startswith(p['carpeta'] + '/')]
    return max(mine, key=lambda p: len(p['carpeta']), default=None)


def files(folder, most=6000):
    """(cuántos, los últimos tocados). Sin seguir enlaces ni entrar en lo oculto."""
    rows, seen = [], 0
    for base, dirs, names in os.walk(folder):
        dirs[:] = [d for d in dirs if not d.startswith('.') and d not in SKIP]
        for name in names:
            if name.startswith('.'):
                continue
            seen += 1
            try:
                path = os.path.join(base, name)
                rows.append((os.lstat(path).st_mtime, path))
            except OSError:
                pass
        if seen > most:
            break
    rows.sort(reverse=True)
    return seen, rows[:12]


def talks(p, asked):
    """Las conversaciones que trabajaron en su carpeta o dejaron algo dentro, la última primero."""
    out, inside = {}, lambda x: bool(x) and (x == p['carpeta'] or str(x).startswith(p['carpeta'] + '/'))
    for r in asked:
        if r.get('conv') and (inside(r.get('folder')) or any(inside(f) for f in r['files'])):
            old = out.get(r['conv'])
            if old is None or r['at'] > old['at']:
                out[r['conv']] = {'conv': r['conv'], 'texto': ' '.join(r['text'].split())[:140], 'at': r['at'], 'veces': (old or {}).get('veces', 0) + 1}
            else:
                old['veces'] += 1
    return sorted(out.values(), key=lambda r: -r['at'])[:20]


def sources(paths):
    """Webs y correos de los que salieron sus archivos."""
    out = {}
    for path in paths:
        for r in hilo.tell(path):
            if r['kind'] in ('web', 'correo') and r['ref'] and not r.get('dudoso'):
                out.setdefault((r['kind'], r['ref']), {**r, 'archivo': os.path.basename(path)})
    return list(out.values())


def look(p, asked=None):
    if asked is None:
        import pedidos
        asked = pedidos.collect(300)
    if not os.path.isdir(p['carpeta']):
        return {'falta': True, 'cuantos': 0, 'archivos': [], 'charlas': talks(p, asked), 'origen': []}
    many, last = files(p['carpeta'])
    return {'falta': False, 'cuantos': many, 'archivos': last, 'charlas': talks(p, asked), 'origen': sources([f for _t, f in last])}


def level(p, seen):
    """Cinco alturas: crece con lo que haces, no con lo que pesa."""
    points = min(30, seen['cuantos'] / 4) + 5 * sum(c['veces'] for c in seen['charlas']) + 2 * len(p['webs'])
    return sum(points >= n for n in (4, 14, 34, 70))


def survey():
    """Mira todos y deja escrito cómo se dibujan. Devuelve si ha cambiado algo."""
    import pedidos
    asked, rows = pedidos.collect(300), []
    for p in load():
        rows.append({'id': p['id'], 'n': p['nombre'], 'sitio': p['sitio'], 'forma': p['forma'], 'color': p['color'], 'nivel': level(p, look(p, asked))})
    try:
        before = json.loads(CITY.read_text())
    except (OSError, ValueError):
        before = []
    if before == rows:
        return False
    CITY.parent.mkdir(parents=True, exist_ok=True)
    _atomic(CITY, rows)
    return True


def ideas(most=5):
    """Carpetas que parecen proyectos: donde ya has pedido cosas o con historial de código. No se levanta nada sin que lo digas."""
    import pedidos
    have, found = {p['carpeta'] for p in load()}, {}
    for r in pedidos.collect(300):
        f = os.path.realpath(r['folder']) if r.get('folder') else ''
        if f and f.startswith(str(HOME) + '/') and '/.' not in f and os.path.isdir(f):
            found[f] = max(found.get(f, 0), r['at'])
    for base in (HOME, *(HOME / n for n in ('Documentos', 'Documents', 'Proyectos', 'proyectos', 'Projects', 'projects', 'Desarrollo', 'src', 'dev', 'code'))):
        try:
            for d in os.scandir(base):
                if d.is_dir(follow_symlinks=False) and not d.name.startswith('.') and (os.path.isdir(d.path + '/.git') or base.name in ('Proyectos', 'proyectos', 'Projects', 'projects')):
                    found.setdefault(d.path, d.stat().st_mtime)
        except OSError:
            pass
    return [f for f in sorted(found, key=lambda f: -found[f]) if f not in have][:most]
