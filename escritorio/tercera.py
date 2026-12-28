"""El móvil o la tableta como una pantalla más: Ágora se extiende en él y se toca con los dedos.

La pantalla nueva la crea krfb-virtualmonitor y viaja por la conexión que ya tienes con el aparato (cable, o la inalámbrica de «Tu móvil»):
va cifrada, no pasa por la red y no abre nada en el cortafuegos. En el aparato la enseña AVNC, que es libre y gratis.
La contraseña es nueva cada vez y no se guarda. Al quitarla, o si se suelta el cable, las otras pantallas vuelven a donde estaban.

    tercera.py cuida SERIE orden…     lo lanza start(): la quita sola cuando el aparato se va
"""
import json
import os
import re
import secrets
import shutil
import socket
import string
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlencode

import equipo_motor as equipo
from telefono_motor import adb, phones

UNIT, TOOL = 'nimbo-tercera.service', 'krfb-virtualmonitor'
GET = 'sudo pacman -S --needed krfb'
APP = 'https://play.google.com/store/apps/details?id=com.gaurav.avnc'
BEFORE = Path(os.environ.get('XDG_RUNTIME_DIR') or '/tmp') / 'nimbo-tercera.json'      # cómo estaban las pantallas


class SinVisor(ValueError):
    """El aparato no tiene con qué enseñarla."""


def alive():
    return subprocess.run(['systemctl', '--user', 'is-active', '--quiet', UNIT], timeout=8, check=False).returncode == 0


def launch(argv):
    done = subprocess.run(['systemd-run', '--user', '--quiet', '--collect', '--unit=' + UNIT, '--property=MemoryMax=400M', *argv], capture_output=True, text=True, timeout=10, check=False)
    if done.returncode:
        raise ValueError('No ha llegado a arrancar.')


def halt():
    subprocess.run(['systemctl', '--user', 'stop', UNIT], capture_output=True, timeout=12, check=False)


def state():
    """{'puesto': si está la pieza, 'on', 'aparatos': [(serie, nombre)]}"""
    try:
        rows = phones()['moviles']
    except ValueError:
        rows = {}
    return {'puesto': bool(shutil.which(TOOL)), 'on': alive(), 'aparatos': [(s, n) for s, (how, n) in rows.items() if how == 'device'], 'dudan': [n for how, n in rows.values() if how == 'unauthorized']}


def fit(said, most=1920):
    """El tamaño, tumbado y con la forma del aparato. said: lo que contesta «wm size»."""
    found = re.findall(r'(\d{3,5})x(\d{3,5})', said)
    w, h = sorted(map(int, found[-1]), reverse=True) if found else (1280, 800)
    k = min(1, most / w, 1200 / h)
    return round(w * k) // 8 * 8, round(h * k) // 8 * 8



def recall():
    try:
        return json.loads(BEFORE.read_text())
    except (OSError, ValueError):
        return []


def free():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def address(port, key):
    return f'vnc://127.0.0.1:{port}?' + urlencode({'ConnectionName': 'Ágora', 'VncPassword': key, 'SecurityType': 2})


def settle(was, new=''):
    """Cada una a su sitio de antes, y la nueva a la derecha del todo."""
    now, old = equipo.places(), {r['id']: r for r in was}
    if not old or not all(r['id'] in old or r['id'] == new for r in now):
        return
    rows = [{**r, **{k: old[r['id']][k] for k in ('x', 'y')}} if r['id'] in old else dict(r) for r in now]
    edge = max((r for r in rows if r['id'] != new), key=lambda r: r['x'] + r['w'], default=None)
    for r in rows:
        if r['id'] == new and edge:
            r['x'], r['y'] = edge['x'] + edge['w'], edge['y']
    main = next((r['id'] for r in was if r['principal']), '')
    if [(r['id'], r['x'], r['y'], r['principal']) for r in now] != [(r['id'], r['x'], r['y'], r['id'] == main) for r in rows]:
        equipo.places_set(rows, main)


def start(serial):
    """Crea la pantalla y la abre en el aparato."""
    if not shutil.which(TOOL):
        raise ValueError('Falta la pieza que crea la pantalla.')
    if alive():
        stop()
    before = equipo.places()
    BEFORE.write_text(json.dumps(before))
    known = {r['id'] for r in before}
    w, h = fit(adb('-s', serial, 'shell', 'wm', 'size'))
    port, key = free(), ''.join(secrets.choice(string.ascii_letters + string.digits) for _ in range(8))      # ocho es lo máximo que admite
    launch(['/usr/bin/python', __file__, 'cuida', serial, TOOL, '--resolution', f'{w}x{h}', '--name', 'agora', '--password', key, '--port', str(port)])
    new = ''
    for _ in range(40):
        new = next((r['id'] for r in equipo.places() if r['id'] not in known), '')
        if new:
            break
        time.sleep(.2)
    if not new:
        stop()
        raise ValueError('La pantalla no ha llegado a crearse. No ha cambiado nada.')
    try:
        time.sleep(.6)                                   # KDE coloca las pantallas a su aire al ver una nueva
        settle(before, new)
        said = adb('-s', serial, 'reverse', f'tcp:{port}', f'tcp:{port}')
        if 'error' in said.lower():
            raise ValueError('El aparato no deja pasar la imagen. Desbloquéalo y vuelve a intentarlo.')
        said = adb('-s', serial, 'shell', f"am start -a android.intent.action.VIEW -d '{address(port, key)}'")
        if 'unable to resolve' in said.lower() or 'no activity found' in said.lower():
            raise SinVisor('En tu aparato falta AVNC, la aplicación que enseña la pantalla.')
        if 'error' in said.lower():
            raise ValueError('El aparato no ha podido abrirla. Desbloquéalo y vuelve a intentarlo.')
    except Exception:
        stop()
        raise
    return new


def back():
    """Ya no está la nueva: las demás, a su sitio."""
    was = recall()
    if was:
        names = {r['id'] for r in was}
        for _ in range(20):
            if {r['id'] for r in equipo.places()} <= names:
                break
            time.sleep(.2)
        time.sleep(.4)
        settle(was)
        BEFORE.unlink(missing_ok=True)


def stop():
    halt()
    back()
    try:
        for serial in [s for s, (how, _n) in phones()['moviles'].items() if how == 'device']:
            for port in re.findall(r'tcp:(\d+) tcp:\1\b', adb('-s', serial, 'reverse', '--list')):
                adb('-s', serial, 'reverse', '--remove', f'tcp:{port}')
    except ValueError:
        pass
    return True


def watch(serial, argv):
    """Mientras el aparato esté; al irse, fuera pantalla: si no, quedarían ventanas donde nadie las ve."""
    screen = subprocess.Popen(argv)
    gone = subprocess.Popen(['adb', '-s', serial, 'wait-for-disconnect'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    while screen.poll() is None and gone.poll() is None:
        time.sleep(1)
    left = screen.poll() is None
    for p in (screen, gone):
        if p.poll() is None:
            p.terminate()
    screen.wait(timeout=10)
    if left:
        back()


if __name__ == '__main__' and sys.argv[1:2] == ['cuida']:
    watch(sys.argv[2], sys.argv[3:])
