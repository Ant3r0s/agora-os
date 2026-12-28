"""Un solo sitio donde preguntar «¿dónde vi yo aquello?». Junta lo que ya guarda cada pieza de Ágora; no graba nada nuevo.

Archivos, conversaciones, webs del navegador, lo copiado y las órdenes de la terminal. Todo se mira en este PC.
"""
import contextlib
import json
import re
import sqlite3
import time
from pathlib import Path

from nimbo_permisos import _atomic
from nimbo_portapapeles import PATH as CLIPS
from nimbo_portapapeles import fold, secret

HOME = Path.home()
CONF = HOME / '.config/nimbo/hallar.json'
KINDS = {'archivos': ('Archivos', '#4f9cf5'), 'charlas': ('Conversaciones', '#ff8f6b'), 'webs': ('Webs', '#9b6be0'), 'copiado': ('Copiado', '#1fbf83'), 'ordenes': ('Terminal', '#25c0c8'), 'pantalla': ('Visto en pantalla', '#ee4f9b')}


def settings():
    try:
        said = json.loads(CONF.read_text())
    except (OSError, ValueError):
        said = {}
    return {k: said.get(k) is not False for k in KINDS}


def configure(kind, on):
    if kind in KINDS:
        CONF.parent.mkdir(parents=True, exist_ok=True)
        _atomic(CONF, settings() | {kind: bool(on)})


def words(text):
    skip = {'el', 'la', 'los', 'las', 'lo', 'de', 'del', 'un', 'una', 'que', 'en', 'y', 'a', 'con', 'por', 'para', 'mi', 'aquello', 'eso'}
    every = re.findall(r'\w+', fold(text))
    return [w for w in every if w not in skip] or every


def has(text, wanted):
    plain = fold(text)
    return all(w in plain for w in wanted)


def around(text, wanted, wide=150):
    """El trozo donde aparece, no el principio."""
    text = ' '.join(text.split())
    plain = fold(text)
    spots = [plain.find(w) for w in wanted if w in plain]
    start = max(0, min(spots, default=0) - 40) if len(plain) == len(text) else 0
    return ('…' if start else '') + text[start:start + wide] + ('…' if len(text) > start + wide else '')


def _row(kind, title, detail, at, act):
    return {'kind': kind, 'title': ' '.join(str(title).split())[:140], 'detail': detail, 'at': float(at or 0), 'act': act}


def talks(wanted, most=40):
    import nimbo_agente as agente
    out = []
    for conv in agente.listing():
        best = None
        for line in agente.transcript(conv['id']):
            text = line.get('text')
            if isinstance(text, str) and has(text, wanted):
                best = _row('charlas', conv.get('title') or 'Conversación', around(text, wanted), line.get('at') or conv.get('last') or conv.get('at'), ('charla', conv['id'], conv.get('slot', '')))
        if not best and has(conv.get('title', ''), wanted):
            best = _row('charlas', conv['title'], '', conv.get('last') or conv.get('at'), ('charla', conv['id'], conv.get('slot', '')))
        if best:
            out.append(best)
        if len(out) >= most:
            break
    return out


def webs(wanted, most=40, path=None):
    path = path or HOME / '.local/state/nimbo/navegador/nav.db'
    if not path.exists():
        return []
    with contextlib.closing(sqlite3.connect(f'file:{path}?mode=ro', uri=True, timeout=3)) as db:
        rows = db.execute('SELECT url,titulo,at FROM visitas UNION ALL SELECT url,titulo,at FROM guardadas WHERE url NOT IN (SELECT url FROM visitas) ORDER BY at DESC LIMIT 8000').fetchall()
    return [_row('webs', t or u, u, at, ('web', u)) for u, t, at in rows if has(f'{t} {u}', wanted)][:most]


def clips(wanted, most=40):
    if not CLIPS.exists():
        return []
    with contextlib.closing(sqlite3.connect(f'file:{CLIPS}?mode=ro', uri=True, timeout=3)) as db:
        rows = db.execute('SELECT texto,at FROM copias ORDER BY at DESC LIMIT 3000').fetchall()
    return [_row('copiado', around(t, wanted, 90), 'Lo copiaste', at, ('copiar', t)) for t, at in rows if has(t, wanted)][:most]


def seen(wanted, most=30):
    """La memoria visual de Extras, si la tienes encendida."""
    import nimbo_recuerdos as vista
    return [_row('pantalla', r['titulo'] or r['app'], ' '.join(r['trozo'].replace('«', '').replace('»', '').split())[:200], r['at'], ('copiar', r['trozo'].replace('«', '').replace('»', ''))) for r in vista.search(' '.join(wanted), most)]


def _zsh(raw):
    """zsh guarda algunos bytes cambiados: 0x83 y el siguiente con un bit girado."""
    out, k = bytearray(), 0
    while k < len(raw):
        if raw[k] == 0x83 and k + 1 < len(raw):
            out.append(raw[k + 1] ^ 32)
            k += 1
        else:
            out.append(raw[k])
        k += 1
    return out.decode('utf-8', 'replace')


def orders(wanted, most=30, path=None):
    try:
        text = _zsh((path or HOME / '.zsh_history').read_bytes()[-3_000_000:])
    except OSError:
        return []
    out, seen = [], set()
    for line in reversed(re.split(r'\n(?=: \d+:\d+;)', text)):
        found = re.match(r'(?s): (\d+):\d+;(.*)', line)
        order = found[2].strip() if found else ''
        if order and order not in seen and has(order, wanted) and not secret(order) and not any(secret(w) for w in order.split()):
            seen.add(order)
            out.append(_row('ordenes', order, 'La escribiste en la terminal', found[1], ('copiar', order)))
        if len(out) >= most:
            break
    return out


def search(text, on=None):
    """Lo inmediato. Los archivos se buscan aparte porque tardan más."""
    wanted, on = words(text), on or settings()
    if not wanted:
        return []
    out = []
    for kind, fn in (('charlas', talks), ('webs', webs), ('copiado', clips), ('ordenes', orders), ('pantalla', seen)):
        if on.get(kind):
            with contextlib.suppress(OSError, sqlite3.Error, ValueError, KeyError):
                out += fn(wanted)
    return sorted(out, key=lambda r: -r['at'])


def day(at, now=None):
    """El rótulo de cada tramo de la línea del tiempo."""
    now = now or time.time()
    midnight = time.mktime((*time.localtime(now)[:3], 0, 0, 0, 0, 0, -1))
    if at >= midnight:
        return 'Hoy'
    if at >= midnight - 86400:
        return 'Ayer'
    if at >= midnight - 6 * 86400:
        return ('Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado', 'Domingo')[time.localtime(at).tm_wday]
    if at >= midnight - 31 * 86400:
        return 'Este último mes'
    return time.strftime('%Y', time.localtime(at)) if at else 'Sin fecha'
