#!/usr/bin/python
"""Bloquea el PC cuando tu móvil se aleja. Nunca lo desbloquea: volver a entrar siempre pide tu contraseña.

Llama al móvil por Bluetooth, como para saludar, y mira si contesta. No lee nada de él.
Solo bloquea si llevas un rato sin tocar el PC y el móvil falla varias veces seguidas.
"""
import errno
import json
import re
import socket
import subprocess
import time
from pathlib import Path

import nimbo_permisos as files

CONFIG = Path.home() / '.config/nimbo/cerca.json'
EVERY, MISSES, IDLE, SURE = 12, 4, 45, 14


def config():
    try:
        data = json.loads(CONFIG.read_text())
    except (OSError, ValueError):
        data = {}
    mac = str(data.get('mac', ''))
    return {'mac': mac if re.fullmatch(r'(?:[0-9A-F]{2}:){5}[0-9A-F]{2}', mac) else '', 'nombre': str(data.get('nombre', ''))[:60]}


def choose(mac, name):
    if not re.fullmatch(r'(?:[0-9A-F]{2}:){5}[0-9A-F]{2}', mac):
        raise ValueError('Ese aparato no vale')
    files._atomic(CONFIG, {'mac': mac, 'nombre': name[:60]})


def paired():
    try:
        out = subprocess.run(['bluetoothctl', 'devices', 'Paired'], capture_output=True, text=True, timeout=6).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    return re.findall(r'^Device ((?:[0-9A-F]{2}:){5}[0-9A-F]{2}) (.+)$', out, re.M)


def near(mac, wait=6):
    """¿Contesta? True, False, o None si el Bluetooth de este PC está apagado."""
    try:
        with socket.socket(socket.AF_BLUETOOTH, socket.SOCK_SEQPACKET, socket.BTPROTO_L2CAP) as link:
            link.settimeout(wait)
            link.connect((mac, 1))             # servicio de descubrimiento: lo tienen todos y no pide permiso
            return True
    except ConnectionRefusedError:
        return True                            # dice que no, pero está ahí
    except TimeoutError:
        return False
    except (OSError, AttributeError) as error:
        return False if getattr(error, 'errno', 0) in (errno.EHOSTDOWN, errno.EHOSTUNREACH, errno.ECONNRESET, errno.ECONNABORTED) else None


def idle():
    """Segundos sin tocar el PC, o None si KDE no lo dice."""
    try:
        out = subprocess.run(['qdbus6', 'org.freedesktop.ScreenSaver', '/ScreenSaver', 'org.freedesktop.ScreenSaver.GetSessionIdleTime'], capture_output=True, text=True, timeout=4)
        return int(out.stdout.strip()) / 1000 if out.returncode == 0 else None
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


class Guard:
    """Decide. Solo se arma tras ver el móvil cerca, y tras bloquear espera a volver a verlo."""

    def __init__(self):
        self.armed, self.missed, self.clock = False, 0, False

    def look(self, seen, quiet):
        self.clock = self.clock or bool(quiet and quiet > 8)      # ¿KDE cuenta de verdad el tiempo sin tocar?
        if seen is None:
            self.missed = 0
            return False
        if seen:
            self.armed, self.missed = True, 0
            return False
        self.missed += 1
        if quiet is not None and not self.clock and self.missed >= SURE:
            quiet = None
        if self.armed and self.missed >= MISSES and (quiet is None or quiet >= IDLE):
            self.armed, self.missed = False, 0
            return True
        return False


def serve():
    guard, mac = Guard(), ''
    while True:
        now = config()['mac']
        if now != mac:
            guard, mac = Guard(), now
        if mac and guard.look(near(mac), idle() if guard.missed >= MISSES - 1 else 0):
            subprocess.run(['loginctl', 'lock-session'], check=False)
        time.sleep(EVERY if not guard.missed else 5)


if __name__ == '__main__':
    serve()
