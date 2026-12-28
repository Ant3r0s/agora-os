"""El portapapeles, sin Klipper: lo que copias sigue ahí aunque cierres el programa del que lo copiaste.

· Lo último, y solo lo último, se guarda en memoria. Lo de hace días es cosa de nimbo_portapapeles.py, si lo tienes encendido.
· Lo que un gestor de contraseñas marca como secreto ni se lee, ni se guarda, ni se devuelve.
· Contesta con el nombre y las órdenes de Klipper: quien ya le hablaba (oyente.py y otros programas) no nota el cambio.
"""
import subprocess
import threading

SPEC = '''<node><interface name="org.kde.klipper.klipper">
<method name="getClipboardContents"><arg type="s" direction="out"/></method>
<method name="setClipboardContents"><arg type="s" direction="in"/></method>
<method name="clearClipboardContents"/>
<method name="clearClipboardHistory"/>
<signal name="clipboardHistoryUpdated"/></interface></node>'''
MOST = {'text/uri-list': 1 << 20, 'image/png': 24 << 20, 'text/plain;charset=utf-8': 4 << 20}
WATCH = ['wl-paste', '--watch', 'sh', '-c', 'cat >/dev/null; echo "$CLIPBOARD_STATE"']


def kind(types):
    """De todo lo que ofrece el programa, lo que merece la pena guardar."""
    if 'text/uri-list' in types:
        return 'text/uri-list'
    if 'image/png' in types and 'text/plain' not in types:
        return 'image/png'
    if any(t.startswith('text/plain') or t in ('UTF8_STRING', 'STRING', 'TEXT') for t in types):
        return 'text/plain;charset=utf-8'
    return 'image/png' if 'image/png' in types else ''


class Portapapeles:
    def __init__(self, told):
        self.told, self.data, self.type, self.secret = told, b'', '', False      # told: avisa de que hay algo nuevo
        self.watcher, self.giver, self.lock, self.stopped = None, None, threading.Lock(), True

    def start(self):
        if self.stopped:
            self.stopped = False
            threading.Thread(target=self.watch, daemon=True).start()

    def stop(self):
        self.stopped = True
        if self.watcher:
            self.watcher.terminate()

    def watch(self):
        import time
        while not self.stopped:
            began = time.monotonic()
            try:
                self.watcher = subprocess.Popen(WATCH, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
                for line in self.watcher.stdout:
                    self.changed(line.strip())
                self.watcher.wait()
            except (OSError, ValueError) as error:
                print('Portapapeles:', type(error).__name__, flush=True)
            if not self.stopped:
                time.sleep(3 if time.monotonic() - began > 30 else 20)

    def changed(self, state):
        if state == 'sensitive':
            with self.lock:
                self.data, self.type, self.secret = b'', '', True
        elif state == 'clear':
            with self.lock:
                self.data, self.type, self.secret = b'', '', False
        elif state == 'nil':                             # se ha cerrado quien lo ofrecía
            if self.data and not self.secret:
                self.offer(self.data, self.type)
        elif state == 'data':
            self.take()
            self.told()

    def take(self):
        def get(*args):
            return subprocess.run(['wl-paste', *args], stdin=subprocess.DEVNULL, capture_output=True, timeout=4).stdout
        try:
            types = get('--list-types').decode(errors='replace').split('\n')
            if any('passwordManagerHint' in t for t in types):
                return self.changed('sensitive')
            what = kind(types)
            data = get('--no-newline', '--type', what if what != 'text/plain;charset=utf-8' else 'text') if what else b''
        except (OSError, subprocess.SubprocessError):
            what, data = '', b''
        with self.lock:
            self.data, self.type, self.secret = (data, what, False) if data and len(data) <= MOST.get(what, 0) else (b'', '', False)

    def offer(self, data, what):
        old = self.giver
        try:
            self.giver = subprocess.Popen(['wl-copy', '--foreground', '--type', what], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.giver.stdin.write(data)
            self.giver.stdin.close()
        except OSError as error:
            print('Portapapeles:', type(error).__name__, flush=True)
        if old:
            old.poll() is None and old.terminate()
            old.wait()

    def text(self):
        with self.lock:
            return '' if self.secret or self.type == 'image/png' else self.data.decode('utf-8', 'replace').replace('\0', '')

    def call(self, name, args):
        """(respuesta, ¿la da?)"""
        if name == 'getClipboardContents':
            return self.text()
        if name == 'setClipboardContents':
            self.offer(args[0].encode(), 'text/plain;charset=utf-8')
        elif name == 'clearClipboardContents':
            subprocess.run(['wl-copy', '--clear'], stdin=subprocess.DEVNULL, timeout=4, check=False)
        return None
