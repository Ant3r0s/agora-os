#!/usr/bin/env python3
"""La actualización, en un proceso aparte de Ágora: si Ágora se reinicia o se desenchufa una pantalla, sigue como si nada.

Tiene la terminal y la enseña por un enchufe local, solo para tu usuario. Lo que tecleas va directo a la terminal: ni se apunta ni se repite.
Lo arranca actualizar_vista.py con systemd-run; mientras dura, el equipo no se suspende ni se apaga.
"""
import fcntl
import json
import os
import pty
import selectors
import socket
import struct
import subprocess
import sys
import termios
import time
from pathlib import Path

PLUG, KEEP = Path(os.environ.get('XDG_RUNTIME_DIR') or f'/run/user/{os.getuid()}') / 'nimbo-actualizar.sock', 300_000


class Obra:
    def __init__(self, argv):
        self.said, self.views = b'', {}
        self.master, slave = pty.openpty()
        self.size(24, 90)
        self.child = subprocess.Popen(argv, stdin=slave, stdout=slave, stderr=slave, cwd=Path.home(), env={**os.environ, 'TERM': 'xterm-256color'}, start_new_session=True,
                                      preexec_fn=lambda: fcntl.ioctl(0, termios.TIOCSCTTY, 0))
        os.close(slave)
        self.door = socket.socket(socket.AF_UNIX)
        PLUG.unlink(missing_ok=True)
        self.door.bind(str(PLUG))
        self.door.listen(4)
        self.eyes = selectors.DefaultSelector()
        self.eyes.register(self.master, selectors.EVENT_READ, self.output)
        self.eyes.register(self.door, selectors.EVENT_READ, self.enter)

    def size(self, rows, columns):
        fcntl.ioctl(self.master, termios.TIOCSWINSZ, struct.pack('HHHH', min(200, max(4, rows)), min(400, max(20, columns)), 0, 0))

    def output(self, _):
        try:
            piece = os.read(self.master, 65536)
        except OSError:
            piece = b''
        if not piece:
            self.eyes.unregister(self.master)
            self.master_open = False
            return
        self.said = (self.said + piece)[-KEEP:]
        for view in list(self.views):
            self.tell(view, piece)

    master_open = True

    def tell(self, view, piece):
        try:
            view.sendall(piece)
        except OSError:                                  # una ventana atascada o cerrada no frena la actualización
            self.leave(view)

    def enter(self, _):
        view, _ = self.door.accept()
        view.settimeout(.5)
        self.views[view] = b''
        self.eyes.register(view, selectors.EVENT_READ, self.input)
        self.tell(view, self.said)

    def leave(self, view):
        if self.views.pop(view, None) is not None:
            self.eyes.unregister(view)
            view.close()

    def input(self, view):
        try:
            piece = view.recv(65536)
        except OSError:
            piece = b''
        if not piece:
            return self.leave(view)
        *rows, self.views[view] = (self.views[view] + piece).split(b'\n')
        for row in rows:
            try:
                what = json.loads(row)
                if 'tecla' in what:
                    os.write(self.master, str(what['tecla']).encode())
                elif 'talla' in what:
                    self.size(*map(int, what['talla']))
            except (ValueError, TypeError, AttributeError, OSError):
                pass
        return None

    def run(self):
        while self.master_open:
            for key, _ in self.eyes.select(1):
                if key.fileobj in self.views or key.fileobj in (self.master, self.door):
                    key.data(key.fileobj)
        code = self.child.wait()
        time.sleep(.3)
        for view in list(self.views):
            self.leave(view)
        PLUG.unlink(missing_ok=True)
        return code


if __name__ == '__main__':
    os.umask(0o077)
    sys.exit(Obra(sys.argv[1:]).run() if len(sys.argv) > 1 else print(__doc__))
