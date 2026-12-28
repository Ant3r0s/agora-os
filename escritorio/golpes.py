"""Un programa se ha cerrado de golpe: dicho en la isla, con lo que se puede hacer. Antes salía la ventana de fallos de KDE.

Solo mira lo tuyo y solo el nombre del programa. No manda ningún informe a nadie.
"""
import json
import os
import re
import subprocess
import threading
import time

IDENT = 'fc2e22bc6ee647b6b90729ab34a250b1'                # así marca systemd un cierre de golpe
QUIET = {'python3', 'python', 'python3.14', 'sh', 'bash', 'zsh', 'node', 'crashpad_handler', 'chrome_crashpad_handler', 'QtWebEngineProc', 'QtWebEngineProcess'}
FIELDS = 'COREDUMP_COMM,COREDUMP_EXE,COREDUMP_UID,COREDUMP_USER_UNIT'


def owner(unit):
    """El programa al que pertenece: app-org.kde.kate-1234.scope → org.kde.kate."""
    m = re.fullmatch(r'app-(?:[a-z]+-)?(.+?)(?:@[0-9a-f]+|-\d+)?\.(?:scope|service)', re.sub(r'\\x([0-9a-f]{2})', lambda x: chr(int(x[1], 16)), unit or ''))
    return m[1] if m else ''


class Golpes:
    """tell(programa, nombre del proceso) corre en su hilo."""

    def __init__(self, tell):
        self.tell, self.last, self.stopped, self.reader = tell, {}, False, None
        threading.Thread(target=self.watch, daemon=True).start()

    def watch(self):
        while not self.stopped:
            try:
                self.reader = subprocess.Popen(['journalctl', '--follow', '--lines=0', '--output=json', '--output-fields=' + FIELDS, 'MESSAGE_ID=' + IDENT], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
                for line in self.reader.stdout:
                    self.heard(line)
                self.reader.wait()
            except OSError as error:
                print('Golpes:', type(error).__name__, flush=True)
            time.sleep(30)

    def heard(self, line, now=None):
        try:
            row = json.loads(line)
        except ValueError:
            return False
        name, app = str(row.get('COREDUMP_COMM') or ''), owner(str(row.get('COREDUMP_USER_UNIT') or ''))
        if str(row.get('COREDUMP_UID')) != str(os.getuid()) or not name or name in QUIET and not app or app.startswith('org.chromium.Chromium') and name in QUIET:
            return False
        now, key = now or time.monotonic(), app or name
        if now - self.last.get(key, -999) < 120:         # si se cae sin parar, se dice una vez
            return False
        self.last[key] = now
        self.tell(app, name)
        return True

    def stop(self):
        self.stopped = True
        if self.reader:
            self.reader.terminate()
