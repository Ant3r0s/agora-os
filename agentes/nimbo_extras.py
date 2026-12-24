"""Funciones opcionales de Ágora y si están encendidas. Las que miran la pantalla o abren la red nacen apagadas."""
import json
import subprocess
from pathlib import Path

import nimbo_permisos as files

PATH = Path.home() / '.config/nimbo/extras.json'
DEFAULTS = {'habitantes': False, 'recuerdos': False, 'movil': False, 'baile': True, 'gestos': False, 'cerca': False, 'radio': False, 'portapapeles': False, 'raton': False}
UNITS = {'habitantes': 'nimbo-habitantes', 'recuerdos': 'nimbo-recuerdos', 'gestos': 'nimbo-gestos', 'cerca': 'nimbo-cerca'}


def read():
    try:
        data = json.loads(PATH.read_text())
        return {**DEFAULTS, **{k: v for k, v in data.items() if k in DEFAULTS and type(v) is bool}}
    except (OSError, ValueError, AttributeError):
        return dict(DEFAULTS)


def on(name):
    return read()[name]


def put(name, value):
    if name not in DEFAULTS or type(value) is not bool:
        raise ValueError('Opción no válida')
    files._atomic(PATH, {**read(), name: value})
    if name in UNITS:
        done = subprocess.run(['systemctl', '--user', 'enable' if value else 'disable', '--now', UNITS[name]], capture_output=True, text=True, timeout=15)
        if done.returncode and value:
            files._atomic(PATH, {**read(), name: False})
            raise RuntimeError('No pude encenderlo: ' + done.stderr.strip()[:160])
