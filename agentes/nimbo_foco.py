"""Concentración: un rato de trabajo y un descanso. Los avisos callan y los habitantes hablan bajito."""
import json
import os
import time
from pathlib import Path

import nimbo_permisos as files

R = Path(os.environ.get('XDG_RUNTIME_DIR', f'/run/user/{os.getuid()}'))
PATH = R / 'nimbo-foco.json'
BOOK = Path.home() / '.local/state/nimbo/foco.json'


def state(now=None):
    """{'fase': 'foco'|'pausa'|'', 'queda': segundos, 'para': qué}."""
    now = now or time.time()
    try:
        row = json.loads(PATH.read_text())
        end = row['desde'] + row['foco'] * 60
        rest = end + row['pausa'] * 60
        if now < end:
            return {'fase': 'foco', 'queda': round(end - now), 'para': row.get('para', '')}
        if now < rest:
            return {'fase': 'pausa', 'queda': round(rest - now), 'para': row.get('para', '')}
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return {'fase': '', 'queda': 0, 'para': ''}


def start(minutes=25, rest=5, what=''):
    files._atomic(PATH, {'desde': time.time(), 'foco': max(1, min(180, int(minutes))), 'pausa': max(0, min(60, int(rest))), 'para': ' '.join(what.split())[:80]})


def stop():
    PATH.unlink(missing_ok=True)


def book():
    try:
        return {k: v for k, v in json.loads(BOOK.read_text()).items() if isinstance(v, int)}
    except (OSError, ValueError, AttributeError):
        return {}


def done(now=None):
    """Apunta un rato completo."""
    day, rows = time.strftime('%Y-%m-%d', time.localtime(now or time.time())), book()
    rows[day] = rows.get(day, 0) + 1
    files._atomic(BOOK, dict(sorted(rows.items())[-400:]))
    return rows[day]
