"""Funciones opcionales de Ágora y si están encendidas. Las que miran la pantalla o abren la red nacen apagadas."""
import json
import os
import subprocess
from pathlib import Path

import nimbo_permisos as files

PATH = Path.home() / '.config/nimbo/extras.json'
DEFAULTS = {'habitantes': False, 'recuerdos': False, 'movil': False, 'baile': True, 'gestos': False, 'cerca': False, 'radio': False, 'portapapeles': False, 'raton': False}
UNITS = {'habitantes': 'nimbo-habitantes', 'recuerdos': 'nimbo-recuerdos', 'gestos': 'nimbo-gestos', 'cerca': 'nimbo-cerca'}


CAMERA_ON = Path(os.environ.get('XDG_RUNTIME_DIR', '/tmp')) / 'nimbo-gestos-encendidos'      # se borra al salir de la sesión: la cámara nunca se enciende sola


def read():
    try:
        data = json.loads(PATH.read_text())
        found = {**DEFAULTS, **{k: v for k, v in data.items() if k in DEFAULTS and type(v) is bool}}
        return {**found, 'gestos': found['gestos'] and CAMERA_ON.exists()}
    except (OSError, ValueError, AttributeError):
        return dict(DEFAULTS)


def on(name):
    return read()[name]


def put(name, value):
    if name not in DEFAULTS or type(value) is not bool:
        raise ValueError('Opción no válida')
    if name == 'gestos':
        CAMERA_ON.touch() if value else CAMERA_ON.unlink(missing_ok=True)
    files._atomic(PATH, {**read(), name: value})
    if name in UNITS:
        order = ['start'] if name == 'gestos' and value else ['enable' if value else 'disable', '--now']
        done = subprocess.run(['systemctl', '--user', *order, UNITS[name]], capture_output=True, text=True, timeout=15)
        if done.returncode and value:
            files._atomic(PATH, {**read(), name: False})
            raise RuntimeError('No pude encenderlo: ' + done.stderr.strip()[:160])
