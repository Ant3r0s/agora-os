#!/usr/bin/python
"""Los programas propios de Ágora en lugar de Dolphin y Konsole, que siguen instalados.

    propios.py --poner      Archivos abre las carpetas, la terminal es la de Ágora, y arrancan la gota y la memoria de carpetas
    propios.py --quitar     todo como estaba antes, sin borrar nada tuyo
    propios.py --estado
"""
import json
import subprocess
import sys
from pathlib import Path

HERE, HOME = Path(__file__).resolve().parent, Path.home()
LIVE = HOME / '.local/share/nimbo-centro'
STATE = HOME / '.local/state/nimbo/propios.json'
FILES, TERM, WEB = 'org.nimbo.Archivos', 'org.nimbo.Terminal', 'org.nimbo.Navegador'
OLD = {'org.kde.dolphin': FILES, 'org.kde.konsole': TERM}
UNITS = HOME / '.config/systemd/user'


def on():
    try:
        return json.loads(STATE.read_text()).get('puestos') is True
    except (OSError, ValueError, AttributeError):
        return False


def pins(rows):
    """Los anclados de siempre, con los nuestros en el sitio de los que sustituyen."""
    names = OLD if on() else {new: old for old, new in OLD.items()}
    return list(dict.fromkeys(names.get(r.removesuffix('.desktop'), r) for r in rows))


def ours(app):
    """Una petición de abrir Dolphin o Konsole con argumentos, dicha con los programas de Ágora. Lo demás pasa igual."""
    args = [str(a) for a in app.get('argv') or []]
    if not args or not on():
        return app
    name = Path(args[0]).name
    if name == 'dolphin':
        places = [a for a in args[1:] if not a.startswith('--')]
        if any(':' in p.split('/')[0] and not p.startswith('file:') for p in places):
            return app                                   # red y móviles: eso sigue siendo cosa de Dolphin
        return {**app, 'id': FILES + '.desktop', 'argv': ['/usr/bin/python', str(HERE / 'archivos.py'), *places], 'any_new': True}
    if name == 'konsole':
        folder, order, k = str(HOME), [], 1
        while k < len(args):
            if args[k] == '-e':
                order = args[k:]
                break
            if args[k] == '--workdir' and k + 1 < len(args):
                folder = args[k + 1]
            k += 2 if args[k] in ('--workdir', '-p', '--profile') else 1
        return {**app, 'id': TERM + '.desktop', 'argv': ['/usr/bin/python', str(HERE / 'terminal.py'), folder, *order], 'any_new': True}
    return app


# ---------- poner y quitar ----------
def said(*args):
    return subprocess.run(args, capture_output=True, text=True, timeout=25).stdout.strip()


def do(*args):
    done = subprocess.run(args, capture_output=True, text=True, timeout=40)
    if done.returncode:
        print('  aviso:', ' '.join(args[:5]), '·', (done.stderr or done.stdout).strip()[:200])
    return done.returncode == 0


def pieces():
    py = '/usr/bin/python ' + str(LIVE)
    entry = '[Desktop Entry]\nType=Application\nName={}\nComment={}\nExec={}\nIcon={}\nCategories={}\nStartupWMClass={}\n{}'
    unit = '[Unit]\nDescription={}\n{}\n[Service]\n{}\n'
    return {
        HOME / f'.local/share/applications/{FILES}.desktop': entry.format('Archivos', 'Tus carpetas, y cómo estaban otros días', f'{py}/archivos.py %U', FILES, 'System;FileTools;FileManager;Qt;', FILES, 'MimeType=inode/directory;\n'),
        HOME / f'.local/share/applications/{TERM}.desktop': entry.format('Terminal', 'La terminal de Ágora', f'{py}/terminal.py', TERM, 'System;TerminalEmulator;GTK;', TERM, 'X-TerminalArgExec=-e\nX-TerminalArgDir=\n'),
        HOME / f'.local/share/applications/{WEB}.desktop': entry.format('Navegador', 'Chromium por dentro, vidrio por fuera', f'{py}/navegador.py %U', WEB, 'Network;WebBrowser;Qt;', WEB, 'MimeType=text/html;x-scheme-handler/http;x-scheme-handler/https;\nActions=privada;\n\n[Desktop Action privada]\nName=Ventana privada\nExec=' + py + '/navegador.py --privada\n'),
        HOME / f'.local/share/dbus-1/services/{FILES}.service': f'[D-BUS Service]\nName={FILES}\nExec={py}/archivos.py --servicio\n',
        HOME / '.local/share/dbus-1/services/org.freedesktop.FileManager1.service': f'[D-BUS Service]\nName=org.freedesktop.FileManager1\nExec={py}/archivos.py --servicio\n',
        UNITS / 'nimbo-gota.service': unit.format('Ágora · la gota: qué hacer con un texto elegido', 'PartOf=graphical-session.target\nAfter=plasma-kwin_wayland.service nimbo-isla.service\nConditionEnvironment=XDG_CURRENT_DESKTOP=KDE', f'Type=dbus\nBusName=org.nimbo.Gota\nExecStart={py}/gota.py\nRestart=on-failure\nRestartSec=5\nEnvironment=GDK_BACKEND=wayland\nMemoryMax=900M') + '[Install]\nWantedBy=graphical-session.target\n',
        UNITS / 'nimbo-dia.service': unit.format('Ágora · tu día en la ciudad cuando no hay nadie', 'PartOf=graphical-session.target\nAfter=plasma-kwin_wayland.service\nConditionEnvironment=XDG_CURRENT_DESKTOP=KDE', f'ExecStart={py}/dia.py vigila\nRestart=on-failure\nRestartSec=20\nMemoryMax=600M\nCPUQuota=80%') + '[Install]\nWantedBy=graphical-session.target\n',
        UNITS / 'nimbo-marea.service': unit.format('Ágora · recordar cómo está cada carpeta', '', f'Type=oneshot\nExecStart=/usr/bin/python {HOME}/.local/share/taller/nimbo_marea.py\nNice=19\nIOSchedulingClass=idle\nMemoryMax=400M\nTimeoutStartSec=300'),
        UNITS / 'nimbo-marea.timer': '[Unit]\nDescription=Ágora · mirar las carpetas cada diez minutos\n[Timer]\nOnStartupSec=3min\nOnUnitActiveSec=10min\nAccuracySec=1min\n[Install]\nWantedBy=timers.target\n'}


def icons():
    """El icono de cada uno, el mismo que en la barra."""
    import os
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication(['propios'])
    import vitral_ciudad as ciudad
    for name, piece in ((FILES, 'archivos'), (TERM, 'terminal'), (WEB, 'navegador')):
        for side in (48, 128, 256):
            place = HOME / f'.local/share/icons/hicolor/{side}x{side}/apps/{name}.png'
            place.parent.mkdir(parents=True, exist_ok=True)
            ciudad.pixmap(piece, side).save(str(place))
    return app


CONF = (('TerminalApplication', f'/usr/bin/python {LIVE}/terminal.py'), ('TerminalService', TERM + '.desktop'))


def folders():
    """Quién abre las carpetas. xdg-mime da por roto un lanzador con «Exec = …» y contesta otro: se lee lo que está escrito."""
    import configparser
    for name in ('kde-mimeapps.list', 'mimeapps.list'):
        conf = configparser.ConfigParser(interpolation=None, strict=False, delimiters=('=',))
        conf.optionxform = str
        try:
            conf.read(HOME / '.config' / name, encoding='utf-8')
            for app in conf.get('Default Applications', 'inode/directory', fallback='').split(';'):
                if app.strip():
                    return app.strip()
        except configparser.Error:
            pass
    return said('xdg-mime', 'query', 'default', 'inode/directory')


def put():
    from nimbo_permisos import _atomic
    if not on():
        lists = HOME / '.config/xdg-terminals.list'
        before = {'carpetas': folders(), 'terminales': lists.read_text() if lists.is_file() else None, 'nuevos': [str(p) for p in pieces() if not p.exists()],
                  'conf': {k: said('kreadconfig6', '--file', 'kdeglobals', '--group', 'General', '--key', k) for k, _ in CONF}}
    else:
        before = json.loads(STATE.read_text())['antes']
        before['nuevos'] = list(dict.fromkeys(before['nuevos'] + [str(p) for p in pieces() if not p.exists()]))      # lo que se añade después también se quita
    for path, text in pieces().items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    icons()
    _atomic(STATE, {'puestos': True, 'antes': before})
    do('update-desktop-database', str(HOME / '.local/share/applications'))
    do('xdg-mime', 'default', FILES + '.desktop', 'inode/directory')
    for key, value in CONF:
        do('kwriteconfig6', '--file', 'kdeglobals', '--group', 'General', '--key', key, value)
    (HOME / '.config/xdg-terminals.list').write_text(TERM + '.desktop\n')
    do('kbuildsycoca6')
    do('systemctl', '--user', 'daemon-reload')
    do('busctl', '--user', 'call', 'org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus', 'ReloadConfig')
    do('systemctl', '--user', 'enable', '--now', 'nimbo-gota.service', 'nimbo-marea.timer', 'nimbo-dia.service')
    do('systemctl', '--user', 'start', '--no-block', 'nimbo-marea.service')


def take():
    """Vuelta atrás. Lo que recuerda la memoria de carpetas se queda, por si vuelves."""
    from nimbo_permisos import _atomic
    if not on():
        return print('No estaban puestos.')
    before = json.loads(STATE.read_text())['antes']
    do('systemctl', '--user', 'disable', '--now', 'nimbo-gota.service', 'nimbo-marea.timer', 'nimbo-dia.service')
    for path in pieces():
        if str(path) in before['nuevos']:
            path.unlink(missing_ok=True)
    if before['carpetas']:
        do('xdg-mime', 'default', before['carpetas'], 'inode/directory')
    for key, value in before['conf'].items():
        do('kwriteconfig6', '--file', 'kdeglobals', '--group', 'General', '--key', key, *([value] if value else ['--delete']))
    lists = HOME / '.config/xdg-terminals.list'
    lists.unlink(missing_ok=True) if before['terminales'] is None else lists.write_text(before['terminales'])
    _atomic(STATE, {'puestos': False, 'antes': before})
    do('update-desktop-database', str(HOME / '.local/share/applications'))
    do('kbuildsycoca6')
    do('systemctl', '--user', 'daemon-reload')
    do('busctl', '--user', 'call', 'org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus', 'ReloadConfig')
    return None


def main():
    sys.path[:0] = [str(HERE), str(HOME / '.local/share/taller')]
    what = sys.argv[1] if len(sys.argv) > 1 else ''
    if what == '--poner':
        put()
    elif what == '--quitar':
        take()
    elif what != '--estado':
        return print(__doc__)
    print('Puestos' if on() else 'Quitados', '· las carpetas las abre', said('xdg-mime', 'query', 'default', 'inode/directory'))
    return None


if __name__ == '__main__':
    sys.exit(main())
