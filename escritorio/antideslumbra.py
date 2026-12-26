"""Antideslumbrante: de noche, lo muy blanco de las ventanas baja solo. Lo oscuro, los vídeos, las fotos y los juegos se quedan como son.

No mira la pantalla: es un filtro de KWin (efecto-noche/) que se pone al caer la noche y se quita por la mañana. Lo lleva la isla.
Si KWin se cayera justo al ponerlo, a la vuelta no se pone otra vez: se apaga y lo dice.
"""
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

HOME, NAME = Path.home(), 'agora_antideslumbrante'
CONF, TRYING = HOME / '.config/nimbo/antideslumbrante.json', HOME / '.local/state/nimbo/antideslumbrante-probando.json'
SOURCE, PLACE = Path(__file__).with_name('efecto-noche'), HOME / '.local/share/kwin/effects' / NAME
PROOF = 90                                               # segundos en marcha para darlo por bueno


def settings(**changes):
    try:
        now = json.loads(CONF.read_text())
    except (OSError, ValueError):
        now = {}
    now = {'activo': not isinstance(now, dict) or now.get('activo') is not False} | changes
    if changes:
        CONF.parent.mkdir(parents=True, exist_ok=True)
        new = CONF.with_suffix('.nuevo')
        new.write_text(json.dumps(now))
        new.replace(CONF)
        if changes.get('activo'):
            TRYING.unlink(missing_ok=True)
    return now


def night(hour=None):
    """Por el reloj, no por el color del vidrio que tengas elegido."""
    hour = time.localtime().tm_hour if hour is None else hour
    return hour >= 21 or hour < 8


def ask(what, *args):
    out = subprocess.run(['busctl', '--user', '--timeout=6', 'call', 'org.kde.KWin', '/Effects', 'org.kde.kwin.Effects', what, 's', NAME, *args], capture_output=True, text=True, timeout=9)
    if out.returncode:
        raise OSError(out.stderr[:120])
    return 'true' in out.stdout


def kwin():
    """El proceso de KWin, para saber si es el mismo."""
    out = subprocess.run(['busctl', '--user', '--json=short', 'call', 'org.freedesktop.DBus', '/', 'org.freedesktop.DBus', 'GetConnectionUnixProcessID', 's', 'org.kde.KWin'], capture_output=True, text=True, timeout=6)
    return json.loads(out.stdout)['data'][0]


def install():
    """Copia el filtro donde KWin lo busca, si falta o ha cambiado. Devuelve si lo ha tocado."""
    files = [p.relative_to(SOURCE) for p in SOURCE.rglob('*') if p.is_file()]
    if all((PLACE / f).is_file() and (PLACE / f).read_bytes() == (SOURCE / f).read_bytes() for f in files):
        return False
    PLACE.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(SOURCE, PLACE, dirs_exist_ok=True)
    return True


def verdict(mark, pid, now, boot):
    """Qué hacer con una prueba anterior: 'bien', 'espera' o 'cayo'. mark: {'kwin', 'at', 'boot'}."""
    if not mark:
        return 'bien'
    if mark.get('boot') != boot:                         # se apagó el equipo sin terminar de probar: no dice nada de KWin
        return 'bien'
    if mark.get('kwin') != pid:
        return 'cayo'
    return 'bien' if now - mark.get('at', 0) > PROOF else 'espera'


def sync(night):
    """Pone o quita el filtro según la hora y el interruptor. Devuelve algo que decir, o ''."""
    want = bool(night and settings()['activo'])
    boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    try:
        mark = json.loads(TRYING.read_text())
    except (OSError, ValueError):
        mark = {}
    pid = kwin()
    said = verdict(mark, pid, time.time(), boot)
    if said == 'cayo':
        settings(activo=False)
        TRYING.unlink(missing_ok=True)
        return 'La pantalla se reinició al bajar los blancos de noche. Lo he apagado; está en Ajustes, Aspecto.'
    if said == 'bien' and mark:
        TRYING.unlink(missing_ok=True)
    on = ask('isEffectLoaded')
    if want and not on:
        install()
        TRYING.parent.mkdir(parents=True, exist_ok=True)
        TRYING.write_text(json.dumps({'kwin': pid, 'at': time.time(), 'boot': boot}))
        ask('loadEffect')
    elif not want and on:
        ask('unloadEffect')
        TRYING.unlink(missing_ok=True)
    return ''


if __name__ == '__main__':
    os.umask(0o077)
    import sys
    print(sync(sys.argv[1:] == ['noche'] or night()))
