"""Límites de la cuenta de Claude, tal y como los publica Claude Code. No lee credenciales."""
import json
import math
import os
import re
import time
from pathlib import Path

from nimbo_permisos import _atomic

CACHE = Path.home() / '.local/state/nimbo/claude-cuotas.json'
WINDOWS = (('five_hour', 'Ventana 5 h', 300), ('seven_day', 'Semanal', 10080))


def read():
    try:
        value = json.loads(CACHE.read_text())
        return value if isinstance(value, dict) and isinstance(value.get('windows'), list) else {}
    except (OSError, ValueError):
        return {}


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def normalize(info):
    """rate_limit_info → el mismo formato de ventanas que ya usa Centro para Codex."""
    unified = info.get('unifiedWindows') or {}
    if not unified and info.get('rateLimitType') and _number(info.get('utilization')):
        unified = {info['rateLimitType']: info}
    rows = []
    for key, label, minutes in WINDOWS:
        item = unified.get(key) or {}
        used = item.get('utilization')
        if not _number(used):
            continue
        used = min(100.0, max(0.0, used * 100))
        reset = item.get('resetsAt')
        if _number(reset) and reset > 1e11:      # algunas versiones lo dan en milisegundos
            reset /= 1000
        rows.append({'label': label, 'minutes': minutes, 'used': round(used, 1),
                     'remaining': round(100 - used, 1), 'reset': reset if _number(reset) and reset > 0 else None})
    return rows


def _save(rows, **extra):
    old = {row['minutes']: row for row in read().get('windows', [])}
    old.update({row['minutes']: row for row in rows})
    value = {'ok': True, 'at': time.time(), 'error': '', 'windows': [old[m] for _, _, m in WINDOWS if m in old], **extra}
    CACHE.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    _atomic(CACHE, value)
    return value


def remember(info):
    rows = normalize(info or {})
    return _save(rows) if rows else read()


def parse_usage(text):
    """Salida de «claude -p /usage», solo si esa versión publica porcentajes."""
    rows = []
    for (_, label, minutes), pattern in zip(WINDOWS, (r'current session[^%]{0,80}?(\d+(?:\.\d+)?)\s*%\s*used',
                                                     r'current week[^%]{0,80}?(\d+(?:\.\d+)?)\s*%\s*used')):
        match = re.search(pattern, text, re.I | re.S)
        if match:
            used = min(100.0, float(match[1]))
            previous = next((r for r in read().get('windows', []) if r['minutes'] == minutes), {})
            reset = previous.get('reset')
            rows.append({'label': label, 'minutes': minutes, 'used': used, 'remaining': round(100 - used, 1),
                         'reset': reset if reset and reset > time.time() else None})
    return rows


def fetch(probe=False):
    """Sin probe no gasta cuota. Con probe hace una petición mínima, solo si la persona pulsa ↻."""
    import nimbo_claude
    account = nimbo_claude.account()
    if not account['logged']:
        value = {**read(), 'ok': False, 'logged': False, 'at': time.time(), 'error': account['detail']}
        value.setdefault('windows', [])
        return value
    try:
        rows = parse_usage(nimbo_claude.usage_text())
        if rows:
            return {**_save(rows), 'logged': True}
        if probe:
            nimbo_claude.probe()
    except Exception as error:
        return {**{'windows': []}, **read(), 'ok': False, 'logged': True, 'error': str(error)[:160]}
    value = read()
    if not value:
        return {'ok': False, 'logged': True, 'windows': [], 'at': 0,
                'error': 'Claude publica sus límites al responder. Pulsa ↻ o hazle una pregunta.'}
    return {**value, 'logged': True}
