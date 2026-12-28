"""Lo que hacía por detrás el escritorio de KDE (plasmashell) y seguía haciendo falta sin él. Lo lleva la isla.

· El volumen y el brillo de las teclas (isla_niveles.py).   · El portapapeles (portapapeles.py).
· Que los programas sepan que hay bandeja donde poner su icono.   · Decir que el arranque ha terminado, para que se quite su pantalla.
· Avisar si un programa se cierra de golpe (golpes.py).

    concha.py --poner     Ágora sin el escritorio de KDE detrás (se nota al momento, y en cada arranque)
    concha.py --quitar    como estaba (los atajos, con atajos_kde.py --deshacer)
Si Ágora se cae y no vuelve, o pides el rescate, sale solo nimbo-plasma.service: el escritorio de KDE, con sus paneles.
"""
import os
import subprocess
import sys
from pathlib import Path

FLAG = Path.home() / '.config/nimbo/sin-plasma'
UNITS = Path.home() / '.config/systemd/user'
DROP = UNITS / 'plasma-plasmashell.service.d/50-agora.conf'
SAVED = UNITS / 'nimbo-plasma.service'
SHELL, CLIP = 'org.kde.plasmashell', 'org.kde.klipper'
KDE_FALLS = ('drkonqi-coredump-launcher.socket', 'drkonqi-coredump-pickup.service')      # la ventana de fallos de KDE
AWAY, FIRST = 40, 150                                    # segundos sin Ágora antes de sacar el de KDE; al entrar en la sesión, más
PIECES = {
    DROP: '[Unit]\nConditionPathExists=!%h/.config/nimbo/sin-plasma\n',
    SAVED: '[Unit]\nDescription=Ágora · el escritorio de KDE, por si Ágora no puede\nConflicts=nimbo-isla.service\nAfter=nimbo-isla.service\nPartOf=graphical-session.target\n'
           '[Service]\nType=dbus\nBusName=org.kde.plasmashell\nExecStart=/usr/bin/plasmashell --no-respawn\nRestart=on-failure\n'}


def ctl(*args):
    return subprocess.run(['systemctl', '--user', *args], capture_output=True, text=True, timeout=60)


def on():
    return FLAG.exists()


class Concha:
    def __init__(self, isla):
        from gi.repository import Gio, GLib

        import isla_niveles
        from portapapeles import SPEC, Portapapeles
        self.isla, self.bus, self.GLib, self.Gio, self.missing = isla, isla.bus, GLib, Gio, 0
        self.seen = False
        self.clip = Portapapeles(lambda: GLib.idle_add(self.copied))
        for xml, path, call in ((isla_niveles.xml(), '/org/kde/osdService', self.osd), (SPEC, '/klipper', self.klipper)):
            self.bus.register_object(path, Gio.DBusNodeInfo.new_for_xml(xml).interfaces[0], call, None, None)
        own = Gio.bus_own_name_on_connection
        own(self.bus, SHELL, Gio.BusNameOwnerFlags.NONE, None, None)
        own(self.bus, CLIP, Gio.BusNameOwnerFlags.NONE, lambda *_: self.clip.start(), lambda *_: self.clip.stop())
        host = f'org.kde.StatusNotifierHost-{os.getpid()}'
        own(self.bus, host, Gio.BusNameOwnerFlags.NONE, lambda *_: self.tray(host), None)
        from golpes import Golpes
        self.falls = Golpes(lambda app, name: GLib.idle_add(self.fell, app, name))
        Gio.bus_watch_name_on_connection(self.bus, 'org.kde.StatusNotifierWatcher', Gio.BusNameWatcherFlags.NONE, lambda *_: self.tray(host), None)
        self.watch = Gio.bus_watch_name_on_connection(self.bus, 'org.nimbo.Centro', Gio.BusNameWatcherFlags.NONE, self.back, self.gone)

    def send(self, name, path, face, method, args=None):
        self.bus.call(name, path, face, method, args, None, self.Gio.DBusCallFlags.NO_AUTO_START, 3000, None, lambda bus, r: self.heard(bus, r))

    def heard(self, bus, result):
        try:
            bus.call_finish(result)
        except self.GLib.Error:                          # no está: no hay a quién decírselo
            pass

    def tray(self, host):
        self.send('org.kde.StatusNotifierWatcher', '/StatusNotifierWatcher', 'org.kde.StatusNotifierWatcher', 'RegisterStatusNotifierHost', self.GLib.Variant('(s)', (host,)))

    def osd(self, _bus, _who, _path, _face, method, args, reply):
        reply.return_value(None)
        if not self.isla.book.locked:
            self.isla.level_now.hear(method, args.unpack())
            self.isla.wake()

    def klipper(self, _bus, _who, _path, _face, method, args, reply):
        try:
            said = self.clip.call(method, args.unpack())
        except (OSError, subprocess.SubprocessError) as error:
            return reply.return_dbus_error('org.nimbo.Error', type(error).__name__)
        reply.return_value(None if said is None else self.GLib.Variant('(s)', (said,)))

    def copied(self):
        self.bus.emit_signal(None, '/klipper', 'org.kde.klipper.klipper', 'clipboardHistoryUpdated', None)
        return False

    # ----- se ha cerrado algo de golpe -----
    def fell(self, app, name):
        info = self.isla.app_info(app)
        said = info.get_display_name() if info else name
        keys = [('reabrir', 'Volver a abrirlo')] * bool(info) + [('mirar', 'Que lo mire Ágora')]
        row, show = self.isla.book.add('Ágora', said + ' se ha cerrado de golpe', 'Lo que no guardaste puede haberse perdido.', keys, asked=12000)
        row['color'], row['image'] = '#ff8f45', None
        row['do'] = {'reabrir': lambda: subprocess.Popen(['gtk-launch', info.get_id()], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True),
                     'mirar': lambda: self.send('org.nimbo.Centro', '/Centro', 'org.nimbo.Centro', 'Ir', self.GLib.Variant('(s)', (f'pregunta:El programa «{said}» ({name}) se acaba de cerrar de golpe. Mira por qué con sus registros (coredumpctl y journalctl) y dime qué hacer, en pocas palabras. No cambies nada todavía.',)))}
        if show:
            self.isla.wake()
        return False

    # ----- si falta Ágora -----
    def back(self, *_):
        self.seen = True
        if self.missing:
            self.GLib.source_remove(self.missing)
            self.missing = 0
        for stage in ('desktop', 'ready'):
            self.send('org.kde.KSplash', '/KSplash', 'org.kde.KSplash', 'setStage', self.GLib.Variant('(s)', (stage,)))

    def gone(self, *_):
        if not self.missing:
            self.missing = self.GLib.timeout_add_seconds(AWAY if self.seen else FIRST, self.rescue)

    def rescue(self):
        """Ágora no ha vuelto: que haya un escritorio con el que trabajar. Al volver, Ágora lo recoge (tidy)."""
        self.missing = 0
        if not self.isla.book.locked:
            self.send('org.freedesktop.systemd1', '/org/freedesktop/systemd1', 'org.freedesktop.systemd1.Manager', 'StartUnit', self.GLib.Variant('(ss)', ('nimbo-plasma.service', 'replace')))
        return False


TAB = Path.home() / '.local/share/kwin/tabbox/agora'      # el dibujo de Alt+Tab (kwin_cambiar)


def switcher(on=True):
    """Alt+Tab en vidrio. Las teclas siguen siendo de KWin; solo cambia el dibujo."""
    import shutil
    shutil.rmtree(TAB, ignore_errors=True)
    if on:
        shutil.copytree(Path(__file__).with_name('kwin_cambiar'), TAB)
    for key, value in (('LayoutName', 'agora'), ('HighlightWindows', 'false')):
        subprocess.run(['kwriteconfig6', '--file', 'kwinrc', '--group', 'TabBox', '--key', key, *([value] if on else ['--delete'])], timeout=10, check=False)
    subprocess.run(['busctl', '--user', 'call', 'org.kde.KWin', '/KWin', 'org.kde.KWin', 'reconfigure'], capture_output=True, timeout=10, check=False)


def tidy():
    """Ágora ha arrancado: si estaba el de KDE de repuesto, vuelve la isla, y él se va."""
    if on() and ctl('is-active', 'nimbo-plasma.service').returncode == 0:
        ctl('start', 'nimbo-isla.service')


def put():
    switcher()
    for path, text in PIECES.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    FLAG.parent.mkdir(parents=True, exist_ok=True)
    FLAG.touch()
    ctl('daemon-reload')
    ctl('mask', '--now', *KDE_FALLS)
    ctl('stop', 'plasma-plasmashell.service')
    ctl('restart', 'nimbo-isla.service')


def take_off():
    switcher(False)
    FLAG.unlink(missing_ok=True)
    ctl('restart', 'nimbo-isla.service')                 # suelta el nombre del escritorio
    ctl('stop', 'nimbo-plasma.service')
    for path in PIECES:
        path.unlink(missing_ok=True)
    ctl('unmask', *KDE_FALLS)
    ctl('daemon-reload')
    ctl('start', KDE_FALLS[0], 'plasma-plasmashell.service')


if __name__ == '__main__':
    if '--poner' in sys.argv:
        put()
    elif '--quitar' in sys.argv:
        take_off()
    else:
        sys.exit(__doc__)
    print('El escritorio de KDE:', ctl('is-active', 'plasma-plasmashell.service').stdout.strip())
