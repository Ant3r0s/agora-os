"""Seguir donde lo dejaste: qué tenías abierto antes de apagar, tus últimas conversaciones y archivos."""
import json
import time
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path

import nimbo_permisos as files

STATE = Path.home() / '.local/state/nimbo/seguir.json'
PHOTO = STATE.with_name('ventanas.json')               # aparte y solo tuyo: lleva carpetas y pestañas, nunca las privadas
XBEL = Path.home() / '.local/share/recently-used.xbel'


def boot():
    try:
        return Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    except OSError:
        return ''


def read():
    try:
        data = json.loads(STATE.read_text())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def remember(clients, now=None, ident=None):
    """Guarda las aplicaciones abiertas. Al cambiar de arranque, lo de antes pasa a «anterior». Sin títulos: solo qué aplicación."""
    ident, old = ident or boot(), read()
    if old.get('arranque') and old['arranque'] != ident:
        old = {'anterior': old.get('apps', []), 'cuando': old.get('at', 0), 'visto': False}
    apps = list(dict.fromkeys(str(c.get('app')) for c in clients if c.get('app')))[:12]
    if not apps and old.get('arranque') == ident:
        return old                                  # al apagar se cierran antes: no borrar lo que había
    data = {**old, 'arranque': ident, 'apps': apps, 'at': now or time.time()}
    files._atomic(STATE, data)
    return data


def seen():
    files._atomic(STATE, {**read(), 'visto': True})


def photo():
    """Las ventanas de ahora y las de antes de apagar: {'arranque', 'at', 'foto', 'antes': {'at', 'foto'}}."""
    try:
        data = json.loads(PHOTO.read_text())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def keep_photo(shot, now=None, ident=None):
    """Guarda cómo está todo. Al cambiar de arranque, lo último pasa a «antes». Vacía no borra nada: al apagar se cierran antes. Devuelve si ha escrito."""
    ident, old = ident or boot(), photo()
    turned = bool(old.get('arranque')) and old['arranque'] != ident
    if turned:
        last = {'at': old.get('at', 0), 'foto': old['foto']} if (old.get('foto') or {}).get('ventanas') else old.get('antes')
        old = {'antes': last} if last else {}
    shot = shot if (shot or {}).get('ventanas') else old.get('foto') or {}
    if not turned and shot == (old.get('foto') or {}):
        return False
    files._atomic(PHOTO, {**old, 'arranque': ident, 'at': now or time.time(), 'foto': shot})
    PHOTO.chmod(0o600)
    return True


def before():
    """Las ventanas de la última vez que se apagó, o None: {'at', 'foto'}. Vale desde el primer segundo, antes de la primera foto nueva."""
    old = photo()
    row = old.get('antes') if old.get('arranque') == boot() else {'at': old.get('at', 0), 'foto': old.get('foto')} if (old.get('foto') or {}).get('ventanas') else old.get('antes')
    return row if row and (row.get('foto') or {}).get('ventanas') else None


def documents(count=5, path=None):
    """Archivos recientes que siguen existiendo, de los que apunta el escritorio."""
    try:
        root = ET.parse(path or XBEL).getroot()
    except (OSError, ET.ParseError):
        return []
    rows = []
    for mark in root.iter('bookmark'):
        url = urllib.parse.urlsplit(mark.get('href', ''))
        file = Path(urllib.parse.unquote(url.path))
        if url.scheme == 'file' and file.is_file() and not any(p.startswith('.') for p in file.parts[1:]) and not str(file).startswith('/tmp'):
            rows.append((mark.get('modified') or mark.get('visited') or '', str(file)))
    return [f for _, f in sorted(rows, reverse=True)][:count]


def card():
    import nimbo_agente
    now = read()
    return {'apps': now.get('anterior', []), 'cuando': now.get('cuando', 0), 'nuevo': bool(now.get('anterior')) and not now.get('visto', True),
            'charlas': [{'id': c['id'], 'slot': c['slot'], 'titulo': c['title'], 'at': c.get('last', c['at'])} for c in nimbo_agente.listing()[:4]], 'archivos': documents()}
