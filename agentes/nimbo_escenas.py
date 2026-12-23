"""Retomar un proyecto: qué aplicaciones, carpetas y enlaces tenías, y en qué pantalla y espacio."""
import json
import re
import time
import urllib.parse
import uuid
from pathlib import Path

import nimbo_permisos as files

PATH = Path.home() / '.config/nimbo/proyectos.json'


def load():
    try:
        rows = json.loads(PATH.read_text())
        return [r for r in rows if isinstance(r, dict) and r.get('id') and r.get('nombre')]
    except (OSError, ValueError, TypeError):
        return []


def links(text):
    """Enlaces válidos de un texto, uno por línea o separados por espacios."""
    out = []
    for word in text.split():
        parts = urllib.parse.urlsplit(word if '://' in word else 'https://' + word)
        if parts.scheme not in ('http', 'https') or not parts.hostname or '.' not in parts.hostname and parts.hostname != 'localhost' or parts.username:
            raise ValueError('No parece un enlace: ' + word[:60])
        out.append(parts.geturl())
    return list(dict.fromkeys(out))[:20]


def snapshot(clients):
    """De las ventanas de Espacios, qué aplicación y dónde. Sin títulos."""
    rows = []
    for c in clients:
        app = str(c.get('app') or '').removesuffix('.desktop')
        row = {'app': app, 'pantalla': c.get('screen', ''), 'espacio': int(c.get('space', 0))}
        if re.fullmatch(r'[A-Za-z0-9._+-]+', app) and row not in rows:
            rows.append(row)
    return rows[:16]


def save(name, apps, folders=(), web=(), ident=None):
    name = ' '.join(name.split())[:50]
    if not name:
        raise ValueError('Ponle un nombre')
    folders = [str(Path(f).expanduser()) for f in folders if str(f).strip()]
    for f in folders:
        if not Path(f).is_dir():
            raise ValueError('No encuentro la carpeta ' + f)
    if not apps and not folders and not web:
        raise ValueError('No hay nada que guardar: abre algo o añade una carpeta o un enlace')
    rows = load()
    old = next((r for r in rows if r['id'] == ident or r['nombre'].casefold() == name.casefold()), None)
    row = {'id': old['id'] if old else uuid.uuid4().hex[:10], 'nombre': name, 'apps': list(apps), 'carpetas': folders[:10], 'webs': list(web), 'at': time.time()}
    files._atomic(PATH, [row] + [r for r in rows if r is not old])
    return row


def remove(ident):
    files._atomic(PATH, [r for r in load() if r['id'] != ident])
