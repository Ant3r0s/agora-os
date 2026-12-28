"""Lo que hace sonar: un mpv sin ventana, gobernado por su puerta, y la ficha MPRIS para que lo manejen los gestos, el móvil, la barra y las teclas."""
import json
import os
from pathlib import Path

from PyQt6.QtCore import QObject, QProcess, QTimer, pyqtSignal
from PyQt6.QtNetwork import QLocalSocket

RUN = Path(os.environ.get('XDG_RUNTIME_DIR', '/tmp'))


class Sonido(QObject):
    """play, pause, seek, volume. Señales: cambia (pausa, tiempo, duración…), acaba (True si terminó bien)."""
    moved, ended, meta = pyqtSignal(), pyqtSignal(bool), pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.path = str(RUN / f'nimbo-musica-{os.getpid()}.sock')
        self.proc, self.sock, self.wait, self.todo = None, None, None, []
        self.paused, self.at, self.long, self.busy, self.loaded, self.volume = True, 0.0, 0.0, False, False, 100
        self.eq = [0] * 10
        self.fix = QTimer(self, singleShot=True, interval=900)
        self.fix.timeout.connect(self.settle)

    def settle(self):
        from ecualizador import chain
        if self.proc:
            self.tell('af', 'set', chain(self.eq))

    def start(self):
        if self.proc and self.proc.state() != QProcess.ProcessState.NotRunning:
            return
        self.proc = QProcess(self)
        args = ['--idle=yes', '--no-video', '--no-config', '--load-scripts=no', '--no-terminal', '--force-window=no', '--input-ipc-server=' + self.path, '--ytdl-format=bestaudio/best', '--audio-client-name=Música', '--gapless-audio=weak', '--cache=yes', '--demuxer-max-bytes=24MiB',
                '--demuxer-max-back-bytes=8MiB', '--network-timeout=20', '--replaygain=track', f'--volume={self.volume}']
        if ao := os.environ.get('NIMBO_AO'):
            args.append('--ao=' + ao)
        if any(self.eq):
            from ecualizador import chain
            args.append('--af=' + chain(self.eq))
        self.proc.setStandardOutputFile(QProcess.nullDevice())
        self.proc.setStandardErrorFile(QProcess.nullDevice())
        self.proc.finished.connect(self.died)
        self.proc.start('mpv', args)
        self.sock, self.rest = QLocalSocket(self), b''
        self.sock.connected.connect(self.hello)
        self.sock.readyRead.connect(self.read)
        self.wait = QTimer(self, interval=60)
        self.wait.timeout.connect(lambda: self.sock.state() == QLocalSocket.LocalSocketState.UnconnectedState and self.sock.connectToServer(self.path))
        self.wait.start()

    def hello(self):
        self.wait.stop()
        for k, name in enumerate(('pause', 'time-pos', 'duration', 'core-idle', 'media-title')):
            self.write('observe_property', k + 1, name)
        for row in self.todo:
            self.write(*row)
        self.todo = []

    def write(self, *what):
        self.sock.write(json.dumps({'command': what}).encode() + b'\n')

    def tell(self, *what):
        self.start()
        if self.sock.state() == QLocalSocket.LocalSocketState.ConnectedState:
            self.write(*what)
        else:
            self.todo.append(what)

    def died(self, *_):
        lost, self.proc = self.loaded, None
        if self.sock:
            self.wait.stop()
            self.sock.deleteLater()
            self.sock = None
        self.todo = []
        if lost:
            self.loaded, self.paused = False, True
            self.ended.emit(False)

    def read(self):
        self.rest += bytes(self.sock.readAll())
        *rows, self.rest = self.rest.split(b'\n')
        for row in rows:
            try:
                data = json.loads(row)
            except ValueError:
                continue
            event = data.get('event')
            if event == 'property-change':
                name, value = data.get('name'), data.get('data')
                if name == 'pause':
                    self.paused = bool(value)
                elif name == 'time-pos':
                    was, self.at = int(self.at), float(value or 0)
                    if int(self.at) == was:
                        continue
                    self.busy = False
                elif name == 'duration':
                    self.long = float(value or 0)
                elif name == 'core-idle':
                    self.busy = bool(value) and self.loaded and not self.paused
                elif name == 'media-title' and value:
                    self.meta.emit(str(value))
                self.moved.emit()
            elif event == 'end-file' and data.get('reason') in ('eof', 'error'):
                self.loaded = False
                self.ended.emit(data['reason'] == 'eof')

    def play(self, url, at=0, paused=False):
        self.at, self.long, self.loaded, self.busy, self.paused = float(at), 0.0, True, True, paused
        self.tell('set_property', 'pause', paused)
        self.tell('set_property', 'start', str(at or 'none'))
        self.tell('loadfile', url, 'replace')
        self.moved.emit()

    def pause(self, on):
        self.paused = on
        self.tell('set_property', 'pause', on)
        self.moved.emit()

    def seek(self, at):
        self.at = max(0.0, at)
        self.tell('seek', self.at, 'absolute')
        self.moved.emit()

    def loud(self, value):
        self.volume = max(0, min(100, int(value)))
        if self.proc:
            self.tell('set_property', 'volume', self.volume)

    def tone(self, rows):
        """El ecualizador (ecualizador.py). Con uno ya puesto se mueven sus mandos y no se corta el sonido."""
        from ecualizador import chain
        was, self.eq = self.eq, list(rows)
        if not self.proc or was == self.eq:
            return
        if any(was) and any(self.eq):
            self.tell('af-command', 'eq', 'volume', f'{-max(0, *self.eq)}dB', 'volume@pre')
            for k, g in enumerate(self.eq):
                if g != was[k]:
                    self.tell('af-command', 'eq', 'g', str(g), f'equalizer@b{k}')
            self.fix.start()                             # y la receta entera, para la canción que venga
        else:
            self.tell('af', 'set', chain(self.eq))

    def stop(self):
        self.loaded = False
        if self.proc:
            self.proc.finished.disconnect(self.died)
            self.proc.terminate()
            if not self.proc.waitForFinished(1500):
                self.proc.kill()
                self.proc.waitForFinished(500)
            self.proc = None
        Path(self.path).unlink(missing_ok=True)


XML = '''<node><interface name="org.mpris.MediaPlayer2"><method name="Raise"/><method name="Quit"/><property name="CanQuit" type="b" access="read"/><property name="CanRaise" type="b" access="read"/><property name="HasTrackList" type="b" access="read"/>
<property name="Identity" type="s" access="read"/><property name="DesktopEntry" type="s" access="read"/><property name="SupportedUriSchemes" type="as" access="read"/><property name="SupportedMimeTypes" type="as" access="read"/></interface>
<interface name="org.mpris.MediaPlayer2.Player"><method name="Next"/><method name="Previous"/><method name="Pause"/><method name="PlayPause"/><method name="Stop"/><method name="Play"/><method name="Seek"><arg name="o" type="x" direction="in"/></method>
<method name="SetPosition"><arg name="t" type="o" direction="in"/><arg name="p" type="x" direction="in"/></method><method name="OpenUri"><arg name="u" type="s" direction="in"/></method><signal name="Seeked"><arg name="p" type="x"/></signal>
<property name="PlaybackStatus" type="s" access="read"/><property name="LoopStatus" type="s" access="readwrite"/><property name="Rate" type="d" access="read"/><property name="Shuffle" type="b" access="readwrite"/><property name="Metadata" type="a{sv}" access="read"/><property name="Volume" type="d" access="readwrite"/>
<property name="Position" type="x" access="read"/><property name="MinimumRate" type="d" access="read"/><property name="MaximumRate" type="d" access="read"/><property name="CanGoNext" type="b" access="read"/><property name="CanGoPrevious" type="b" access="read"/><property name="CanPlay" type="b" access="read"/>
<property name="CanPause" type="b" access="read"/><property name="CanSeek" type="b" access="read"/><property name="CanControl" type="b" access="read"/></interface></node>'''


class Ficha:
    """org.mpris.MediaPlayer2.agora_musica. `disco` es el Programa: next, back, toggle, song, sound, loop, mix."""

    def __init__(self, disco):
        from gi.repository import Gio, GLib
        self.disco, self.Gio, self.GLib, self.last = disco, Gio, GLib, {}
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        for face in Gio.DBusNodeInfo.new_for_xml(XML).interfaces:
            self.bus.register_object('/org/mpris/MediaPlayer2', face, self.call, self.get, self.put)
        self.name = Gio.bus_own_name_on_connection(self.bus, 'org.mpris.MediaPlayer2.agora_musica', Gio.BusNameOwnerFlags.NONE, None, None)

    def call(self, _bus, _who, _path, _face, method, args, reply):
        d, a = self.disco, args.unpack()
        fn = {'Next': d.next, 'Previous': d.back, 'PlayPause': d.toggle, 'Play': lambda: d.toggle(True), 'Pause': lambda: d.toggle(False), 'Stop': d.halt, 'Raise': lambda: d.open([]), 'Quit': d.leave,
              'Seek': lambda: d.sound.seek(d.sound.at + a[0] / 1e6), 'SetPosition': lambda: d.sound.seek(a[1] / 1e6), 'OpenUri': lambda: d.open([a[0]])}[method]
        reply.return_value(None)
        QTimer.singleShot(0, fn)

    def values(self):
        d, V, s = self.disco, self.GLib.Variant, self.disco.song
        meta = {'mpris:trackid': V('o', '/org/nimbo/Musica/' + ('t' + str(d.turn) if s else 'nada'))}
        if s:
            live = d.live if s.get('vivo') else ''                 # en una radio, la canción que ponen; la emisora va de autor
            meta |= {'xesam:title': V('s', live or s['titulo']), 'xesam:artist': V('as', [s['titulo']] if live else [s['autor']] if s['autor'] else []), 'xesam:album': V('s', s.get('album') or '')}
            if long := int((d.sound.long or s['dura'] or 0) * 1e6):
                meta['mpris:length'] = V('x', long)
            if d.art:
                meta['mpris:artUrl'] = V('s', self.GLib.filename_to_uri(d.art, None))
        return {'PlaybackStatus': V('s', 'Stopped' if not s else 'Paused' if d.sound.paused else 'Playing'), 'LoopStatus': V('s', {'': 'None', 'una': 'Track', 'todas': 'Playlist'}[d.loop]), 'Shuffle': V('b', d.mix), 'Metadata': V('a{sv}', meta), 'Volume': V('d', d.sound.volume / 100),
                'CanGoNext': V('b', bool(s)), 'CanGoPrevious': V('b', bool(s)), 'CanPlay': V('b', bool(s)), 'CanPause': V('b', bool(s)), 'CanSeek': V('b', bool(s and not s.get('vivo')))}

    def get(self, _bus, _who, _path, _face, name):
        V = self.GLib.Variant
        fixed = {'CanQuit': V('b', True), 'CanRaise': V('b', True), 'HasTrackList': V('b', False), 'Identity': V('s', 'Música'), 'DesktopEntry': V('s', 'org.nimbo.Musica'), 'SupportedUriSchemes': V('as', ['file', 'http', 'https']), 'SupportedMimeTypes': V('as', []),
                 'Rate': V('d', 1.0), 'MinimumRate': V('d', 1.0), 'MaximumRate': V('d', 1.0), 'CanControl': V('b', True)}
        return V('x', int(self.disco.sound.at * 1e6)) if name == 'Position' else fixed.get(name) or self.values()[name]

    def put(self, _bus, _who, _path, _face, name, value):
        v, d = value.unpack(), self.disco
        QTimer.singleShot(0, {'Volume': lambda: d.volume(v * 100), 'Shuffle': lambda: d.set_mix(v), 'LoopStatus': lambda: d.set_loop({'None': '', 'Track': 'una', 'Playlist': 'todas'}.get(v, ''))}[name])
        return True

    def tell(self):
        now = self.values()
        new = {k: v for k, v in now.items() if k not in self.last or not v.equal(self.last[k])}
        if new:
            self.last = now
            self.bus.emit_signal(None, '/org/mpris/MediaPlayer2', 'org.freedesktop.DBus.Properties', 'PropertiesChanged', self.GLib.Variant('(sa{sv}as)', ('org.mpris.MediaPlayer2.Player', new, [])))
