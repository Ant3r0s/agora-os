"""Bloqueo y apagado de Ágora. Todo en tu carpeta, sin ser administrador.   python instalar.py [--quitar]

Se lo dice solo a KWin (que lanza el bloqueo) y al aviso de apagado: el escritorio de Plasma sigue con el suyo.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = Path(os.environ.get('XDG_DATA_HOME', Path.home() / '.local/share'))
NAME = 'org.agoraia.shell'
SHELL = DATA / 'plasma/shells' / NAME
KWIN = Path.home() / '.config/systemd/user/plasma-kwin_wayland.service.d/50-agora-bloqueo.conf'
LOGOUT = DATA / 'dbus-1/services/org.kde.LogoutPrompt.service'


def put(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def install():
    fresh = SHELL.with_name(NAME + '.nuevo')
    shutil.rmtree(fresh, ignore_errors=True)
    fresh.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(HERE / NAME, fresh)
    shutil.rmtree(SHELL, ignore_errors=True)
    fresh.rename(SHELL)
    put(KWIN, f'[Service]\nEnvironment=PLASMA_DEFAULT_SHELL={NAME}\n')
    put(LOGOUT, f'[D-BUS Service]\nName=org.kde.LogoutPrompt\nExec=/usr/bin/env PLASMA_DEFAULT_SHELL={NAME} /usr/lib/ksmserver-logout-greeter\n')


def remove():
    KWIN.unlink(missing_ok=True)
    LOGOUT.unlink(missing_ok=True)
    shutil.rmtree(SHELL, ignore_errors=True)


if __name__ == '__main__':
    remove() if '--quitar' in sys.argv else install()
    subprocess.run(['systemctl', '--user', 'daemon-reload'], check=False)
    subprocess.run(['busctl', '--user', 'call', 'org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus', 'ReloadConfig'], check=False)
    print('Quitado. ' if '--quitar' in sys.argv else 'Puesto. ', 'El bloqueo cambia al volver a entrar en la sesión.', sep='')
