"""Contador local de tokens por motor. Solo cifras: nunca guarda textos ni respuestas."""
import sqlite3
import time
from contextlib import closing
from pathlib import Path

FILE = Path.home() / '.local/state/nimbo/consumo.db'
HOURS_5, WEEK = 5 * 3600, 7 * 86400


def _connect():
    FILE.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    db = sqlite3.connect(FILE, timeout=3)
    db.execute('create table if not exists uso(motor text,at real,entrada int,cache int,salida int)')
    return db


def record(engine, entrada=0, cache=0, salida=0):
    """entrada = tokens de entrada sin caché; cache = entrada servida desde caché."""
    values = [max(0, int(v or 0)) for v in (entrada, cache, salida)]
    if not any(values):
        return
    with closing(_connect()) as db, db:
        db.execute('insert into uso values(?,?,?,?,?)', (engine, time.time(), *values))
        db.execute('delete from uso where at<?', (time.time() - 2 * WEEK,))


def total(engine, seconds):
    if not FILE.exists():
        return 0
    with closing(_connect()) as db:
        row = db.execute('select sum(entrada+cache+salida) from uso where motor=? and at>=?',
                         (engine, time.time() - seconds)).fetchone()
    return int(row[0] or 0)


def summary(engine):
    try:
        return {'5h': total(engine, HOURS_5), '7d': total(engine, WEEK)}
    except (OSError, sqlite3.Error):
        return {'5h': 0, '7d': 0}


def short(n):
    if n < 1000:
        return str(n)
    if n < 999_500:
        return f'{n / 1000:.0f} mil'
    return f'{n / 1e6:.1f} M'.replace('.', ',')


def record_codex(params):
    """Aviso thread/tokenUsage/updated del app-server de Codex."""
    last = ((params or {}).get('tokenUsage') or {}).get('last') or {}
    cached = int(last.get('cachedInputTokens') or 0)
    record('codex', int(last.get('inputTokens') or 0) - cached, cached, last.get('outputTokens'))
