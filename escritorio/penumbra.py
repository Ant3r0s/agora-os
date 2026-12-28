#!/usr/bin/python
"""Atenuar la pantalla cuando no hay nadie, y devolverla SIEMPRE.

    penumbra.py vigila     espera (lo lleva nimbo-penumbra.service)
    penumbra.py baja|sube  lo que pasa al irte y al volver
Lo hacía KDE, pero al volver de apagarse la pantalla a veces la deja al 30 % creyendo que está al 100 % (fallo conocido de Plasma 6.6 a 6.8, bugs.kde.org 513809 y 529395).
Aquí no se toca el nivel que hayas puesto: solo la penumbra que va encima, y al volver se mira de verdad que se ha quitado."""
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

FILE = Path.home() / '.config/nimbo/penumbra.json'
MARK = Path(os.environ.get('XDG_RUNTIME_DIR', '/tmp')) / 'nimbo-penumbra'          # está mientras no hay nadie
LEVEL = 30
AFTER = {'enchufado': 300, 'bateria': 120}
AGAIN = (0, 1, 3, 8, 20)                 # al despertar, las pantallas tardan en estar listas


def settings(**new):
    try:
        on = json.loads(FILE.read_text()).get('activo') is not False
    except (OSError, ValueError, AttributeError):
        on = True
    now = {'activo': on} | new
    if new:
        FILE.parent.mkdir(parents=True, exist_ok=True)
        fresh = FILE.with_suffix('.nuevo')
        fresh.write_text(json.dumps(now))
        fresh.replace(FILE)
    return now


def _tell(*argv):
    try:
        return subprocess.run(argv, capture_output=True, text=True, timeout=8, stdin=subprocess.DEVNULL).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ''


def screens():
    """{pantalla: lo que se ve de su brillo, de 0 a 100}; solo las que se dejan."""
    rows, name = {}, ''
    for row in re.sub(r'\x1b\[[0-9;]*m', '', _tell('kscreen-doctor', '-o')).splitlines():
        if found := re.match(r'Output: \d+ (\S+)', row.strip()):
            name = found[1]
        elif name and (found := re.search(r'Brightness control: supported.*dimming to (\d+)\s*%', row)):
            rows[name] = int(found[1])
    return rows


def put(level):
    """Pone la penumbra donde no esté ya. Devuelve si ha hecho falta."""
    wrong = [name for name, now in screens().items() if now != level]
    if wrong:
        _tell('kscreen-doctor', *(f'output.{name}.dimming.{level}' for name in wrong))
    return bool(wrong)


def down(only=''):
    import dia
    if not settings()['activo'] or only == 'bateria' and not dia.on_battery():
        return
    MARK.write_text(str(time.monotonic()))
    put(LEVEL)


def up(waits=AGAIN, sleep=time.sleep):
    MARK.unlink(missing_ok=True)
    gone = 0
    for at in waits:
        sleep(at - gone)
        gone = at
        if MARK.exists():                # te has vuelto a ir
            return
        put(100)


def take_over():
    """KDE deja de atenuar: los dos a la vez se pelearían, y el suyo es el que se atasca."""
    import ajustes_motor as motor
    changed = False
    for where in ('AC', 'Battery', 'LowBattery'):
        if motor.config('powerdevilrc', f'{where}/Display', 'DimDisplayWhenIdle') != 'false':
            motor.write('powerdevilrc', f'{where}/Display', 'DimDisplayWhenIdle', False)
            changed = True
    if changed:
        for method in ('reparseConfiguration', 'refreshStatus'):
            _tell('busctl', '--user', 'call', 'org.kde.Solid.PowerManagement', '/org/kde/Solid/PowerManagement', 'org.kde.Solid.PowerManagement', method)


def watch():
    take_over()
    up((0, 2))
    me = f'/usr/bin/python {Path(__file__).resolve()}'
    back = f'{me} sube &'
    os.execvp('swayidle', ['swayidle', '-w', 'timeout', str(AFTER['bateria']), f'{me} baja bateria', 'resume', back,
                           'timeout', str(AFTER['enchufado']), f'{me} baja', 'resume', back, 'after-resume', back, 'unlock', back])


if __name__ == '__main__':
    what = sys.argv[1] if len(sys.argv) > 1 else ''
    if what == 'vigila':
        watch()
    elif what == 'baja':
        down(*sys.argv[2:3])
    elif what == 'sube':
        up()
