"""Dentro del obrador: mueve el ratón y el teclado de mentira, hace la foto y lee lo que hay en las ventanas. Solo habla con obrador.py, una petición JSON por línea.

Vive en un KWin aparte, sin tu pantalla, sin tus archivos y sin tus buses.
"""
import base64
import contextlib
import io
import json
import os
import re
import shlex
import socket
import struct
import subprocess
import sys
import threading
import time
from pathlib import Path

import gi

gi.require_version('Atspi', '2.0')
from gi.repository import Atspi, Gio, GLib  # noqa: E402

BUTTONS = {'izquierdo': 0x110, 'derecho': 0x111, 'central': 0x112}
KEYS = {'enter': 0xff0d, 'intro': 0xff0d, 'return': 0xff0d, 'tab': 0xff09, 'escape': 0xff1b, 'esc': 0xff1b, 'backspace': 0xff08, 'borrar': 0xff08, 'delete': 0xffff, 'supr': 0xffff, 'space': 0x20, 'espacio': 0x20,
        'left': 0xff51, 'up': 0xff52, 'right': 0xff53, 'down': 0xff54, 'home': 0xff50, 'end': 0xff57, 'pageup': 0xff55, 'pagedown': 0xff56, 'ctrl': 0xffe3, 'control': 0xffe3, 'shift': 0xffe1, 'alt': 0xffe9,
        **{f'f{n}': 0xffbd + n for n in range(1, 13)}}


def keysym(char):
    code = ord(char)
    return 0xff0d if char == '\n' else 0xff09 if char == '\t' else code if 0x20 <= code <= 0x7e or 0xa0 <= code <= 0xff else 0x1000000 | code


class Manos:
    """Un cliente de Wayland mínimo: solo sabe pedir org_kde_kwin_fake_input. KWin lo admite porque este KWin es el de aquí dentro."""

    def __init__(self):
        self.wire = socket.socket(socket.AF_UNIX)
        self.wire.connect(os.path.join(os.environ['XDG_RUNTIME_DIR'], os.environ['WAYLAND_DISPLAY']))
        self.send(1, 1, struct.pack('<I', 2))            # wl_display.get_registry → 2
        self.send(1, 0, struct.pack('<I', 3))            # wl_display.sync → 3
        name = version = None
        rest = b''
        while True:
            rest += self.wire.recv(65536)
            done = False
            while len(rest) >= 8:
                who, word = struct.unpack('<II', rest[:8])
                size, code = word >> 16, word & 0xffff
                if len(rest) < size:
                    break
                body, rest = rest[8:size], rest[size:]
                if who == 2 and code == 0:
                    n, long = struct.unpack('<II', body[:8])
                    if body[8:8 + long - 1] == b'org_kde_kwin_fake_input':
                        name, version = n, struct.unpack('<I', body[-4:])[0]
                done = done or who == 3
            if done:
                break
        if name is None:
            raise RuntimeError('Este KWin no deja mover el ratón.')
        self.version = min(version, 6)
        self.send(2, 0, struct.pack('<I', name) + self.text('org_kde_kwin_fake_input') + struct.pack('<II', self.version, 4))
        self.send(4, 0, self.text('Obrador') + self.text('Los agentes de Ágora'))
        self.at = (0, 0)

    @staticmethod
    def text(said):
        raw = said.encode() + b'\0'
        return struct.pack('<I', len(raw)) + raw + b'\0' * (-len(raw) % 4)

    def send(self, who, code, body=b''):
        self.wire.sendall(struct.pack('<II', who, (len(body) + 8) << 16 | code) + body)

    def move(self, x, y):
        self.at = (x, y)
        self.send(4, 9, struct.pack('<ii', round(x * 256), round(y * 256)))

    def glide(self, x, y):
        ax, ay = self.at
        for k in range(1, 7):                            # como una mano: hay menús que no se enteran de un salto
            self.move(ax + (x - ax) * k / 6, ay + (y - ay) * k / 6)
            time.sleep(.012)

    def click(self, button='izquierdo', times=1):
        for _ in range(times):
            for state in (1, 0):
                self.send(4, 2, struct.pack('<II', BUTTONS[button], state))
                time.sleep(.03)

    def hold(self, down):
        self.send(4, 2, struct.pack('<II', 0x110, int(down)))

    def wheel(self, way, many):
        axis, sign = {'up': (0, -1), 'down': (0, 1), 'left': (1, -1), 'right': (1, 1)}[way]
        for _ in range(many):
            self.send(4, 3, struct.pack('<Ii', axis, sign * 15 * 256))
            time.sleep(.03)

    def key(self, sym, state):
        self.send(4, 12, struct.pack('<II', sym, state))

    def write(self, text):
        for char in text:
            self.key(keysym(char), 1)
            self.key(keysym(char), 0)
            time.sleep(.008)

    def combo(self, keys):
        syms = [KEYS.get(k.lower()) or (keysym(k) if len(k) == 1 else None) for k in re.split(r'\s*\+\s*', keys.strip())]
        if None in syms:
            raise ValueError('No conozco esa tecla. Ejemplos: ctrl+s, Enter, F5.')
        for s in syms:
            self.key(s, 1)
            time.sleep(.02)
        for s in reversed(syms):
            self.key(s, 0)


def photo(wide=0, quality=78):
    """Lo que se ve, en JPEG."""
    from PIL import Image
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    r, w = os.pipe()
    fds = Gio.UnixFDList.new()
    k = fds.append(w)
    os.close(w)
    data = []
    reader = threading.Thread(target=lambda: data.append(open(r, 'rb').read()), daemon=True)
    reader.start()
    got, _ = bus.call_with_unix_fd_list_sync('org.kde.KWin', '/org/kde/KWin/ScreenShot2', 'org.kde.KWin.ScreenShot2', 'CaptureWorkspace', GLib.Variant('(a{sv}h)', ({'include-cursor': GLib.Variant('b', True)}, k)), None, 0, 8000, fds, None)
    del fds
    reader.join(6)
    m = got.unpack()[0]
    order = 'BGRA' if m['format'] in (4, 5, 6) else 'RGBA'      # QImage: 4-6 son ARGB32, 16-18 son RGBA8888
    im = Image.frombuffer('RGBA', (m['width'], m['height']), data[0], 'raw', order, m['stride'], 1).convert('RGB')
    if wide and im.width > wide:
        im = im.resize((wide, round(im.height * wide / im.width)))
    out = io.BytesIO()
    im.save(out, 'JPEG', quality=quality)
    return out.getvalue(), im.size


NOISE = {'panel', 'filler', 'scroll pane', 'viewport', 'layered pane', 'separator', 'section', 'redundant object', 'unknown', 'grouping', 'scroll bar', 'split pane'}
CAN = {'push button', 'button', 'toggle button', 'check box', 'radio button', 'menu item', 'menu', 'check menu item', 'radio menu item', 'link', 'entry', 'text', 'password text', 'combo box', 'page tab', 'list item', 'tree item', 'table cell', 'slider', 'spin button', 'document web', 'document text', 'terminal', 'icon'}


class Ojos:
    """Los programas abiertos y sus piezas, por accesibilidad."""

    def __init__(self):
        Atspi.init()
        self.known = []

    def windows(self):
        out, desk = [], Atspi.get_desktop(0)
        for a in range(desk.get_child_count()):
            with contextlib.suppress(GLib.Error, AttributeError):
                app = desk.get_child_at_index(a)
                for k in range(app.get_child_count()):
                    w = app.get_child_at_index(k)
                    if w and w.get_role_name() in ('frame', 'window', 'dialog', 'file chooser', 'alert') and w.get_state_set().contains(Atspi.StateType.SHOWING):
                        out.append((app.get_name() or '', w.get_name() or '', w))
        return out

    @staticmethod
    def front(rows):
        """La ventana de delante: la que tiene el teclado o, si ninguna lo dice, la última que se abrió."""
        for _app, _title, w in rows:
            with contextlib.suppress(GLib.Error, AttributeError):
                if w.get_state_set().contains(Atspi.StateType.ACTIVE):
                    return w
        return rows[-1][2] if rows else None

    def read(self, want='', most=160):
        """[n] pieza «nombre»: lo que se ve. Con want, solo lo que lo contiene."""
        self.known, lines, until = [], [], time.monotonic() + 6
        want = want.casefold()

        def walk(node, deep):
            if len(self.known) >= most or time.monotonic() > until or deep > 40:
                return
            for k in range(min(node.get_child_count(), 400)):
                with contextlib.suppress(GLib.Error, AttributeError):
                    kid = node.get_child_at_index(k)
                    states = kid.get_state_set()
                    if not states.contains(Atspi.StateType.SHOWING):
                        continue
                    role, name = kid.get_role_name(), ' '.join((kid.get_name() or '').split())
                    said = ''
                    if role not in ('password text', 'document web') and kid.is_text():
                        with contextlib.suppress(GLib.Error):
                            said = ' '.join(Atspi.Text.get_text(kid, 0, 300).replace('\ufffc', ' ').split())
                    if (role in CAN or (role not in NOISE and (name or said))) and want in f'{role} {name} {said}'.casefold():
                        marks = [t for s, t in ((Atspi.StateType.CHECKED, 'marcado'), (Atspi.StateType.FOCUSED, 'con el foco'), (Atspi.StateType.SELECTED, 'elegido')) if states.contains(s)]
                        if not states.contains(Atspi.StateType.SENSITIVE) and role in CAN:
                            marks.append('apagado')
                        self.known.append(kid)
                        lines.append(f'[{len(self.known) - 1}] {role}' + (f' «{name[:120]}»' if name else '') + (f' = {said[:200]}' if said and said != name else '') + (f" ({', '.join(marks)})" if marks else ''))
                    walk(kid, deep + 1)
        every = self.windows()
        front = self.front(every)
        for app, title, w in every:
            if w is front:
                lines.append(f'# Delante: {app} · {title}')
                walk(w, 0)
        lines += [f'# Detrás (op=ventana con su título): {app} · {title}' for app, title, w in every if w is not front]
        return '\n'.join(lines) or 'No hay ninguna ventana abierta.'

    def focused(self):
        """La casilla donde caería lo que se escriba."""
        until = time.monotonic() + 1.5

        def find(node, deep=0):
            if deep > 40 or time.monotonic() > until:
                return None
            for k in range(min(node.get_child_count(), 300)):
                with contextlib.suppress(GLib.Error, AttributeError):
                    kid = node.get_child_at_index(k)
                    states = kid.get_state_set()
                    if states.contains(Atspi.StateType.FOCUSED) and kid.get_role_name() in ('entry', 'text', 'password text', 'document text', 'terminal'):
                        return kid
                    if states.contains(Atspi.StateType.SHOWING) and (got := find(kid, deep + 1)):
                        return got
            return None
        front = self.front(self.windows())
        return find(front) if front else None

    def one(self, n):
        try:
            return self.known[int(n)]
        except IndexError:
            raise ValueError('Ese número ya no vale. Vuelve a leer con op=leer.') from None

    def press(self, n):
        """Pulsa sin ratón si la pieza sabe hacerlo; si no, dice dónde está."""
        node = self.one(n)
        with contextlib.suppress(GLib.Error, AttributeError):
            for k in range(Atspi.Action.get_n_actions(node)):
                if Atspi.Action.get_action_name(node, k).lower() in ('click', 'press', 'activate', 'toggle', 'jump', 'showmenu', 'select', 'pulsar'):
                    Atspi.Action.do_action(node, k)
                    return None
        box = Atspi.Component.get_extents(node, Atspi.CoordType.WINDOW)
        if box.width <= 0:
            raise ValueError('No sé dónde está. Usa op=mirar y pulsa con x,y.')
        return box.x + box.width / 2, box.y + box.height / 2

    def put(self, n, text):
        node = self.one(n)
        with contextlib.suppress(GLib.Error, AttributeError):
            if Atspi.EditableText.set_text_contents(node, text):
                return True
        with contextlib.suppress(GLib.Error, AttributeError):
            Atspi.Component.grab_focus(node)
        return False


def bring(title):
    """Pone delante la ventana que lleve ese título."""
    file = Path(os.environ['XDG_RUNTIME_DIR']) / f'delante-{time.monotonic_ns()}.js'
    file.write_text('const want = ' + json.dumps(title.casefold()) + "; for (const w of workspace.windowList()) if (w.normalWindow || w.dialog) if (w.caption.toLowerCase().includes(want)) { w.minimized = false; workspace.activeWindow = w; break; }")
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    n = bus.call_sync('org.kde.KWin', '/Scripting', 'org.kde.kwin.Scripting', 'loadScript', GLib.Variant('(s)', (str(file),)), None, 0, 3000, None).unpack()[0]
    bus.call_sync('org.kde.KWin', f'/Scripting/Script{n}', 'org.kde.kwin.Script', 'run', None, None, 0, 3000, None)
    time.sleep(.3)


def programs():
    """{id: (nombre, orden)} de lo que se puede abrir aquí."""
    out = {}
    for info in Gio.AppInfo.get_all():
        if info.should_show() and info.get_commandline() and not NEVER.search(info.get_id() + ' ' + (info.get_categories() or '')):
            out[info.get_id().removesuffix('.desktop')] = (info.get_name(), info.get_commandline())
    return out


NEVER = re.compile(r'terminal|konsole|alacritty|kitty|\bfoot|yakuake|xterm|wezterm|ghostty|keepass|bitwarden|1password|kwallet|seahorse|systemsettings|discover|octopi|pamac|gparted|partition|nimbo|agora|taller|steam|virt-manager|virtualbox|claude|codex', re.I)


def launch(command):
    return subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def web(url):
    for exe, more in (('google-chrome-stable', ()), ('chromium', ()), ('brave', ())):
        if subprocess.run(['which', exe], capture_output=True).returncode == 0:
            return launch([exe, '--force-renderer-accessibility', '--no-first-run', '--no-default-browser-check', '--password-store=basic', '--disable-features=Translate,TranslateUI', '--disable-sync', '--ozone-platform=wayland', '--start-maximized', url])
    return launch(['firefox', '--no-remote', url])


def serve():
    out = os.fdopen(os.dup(1), 'w')                      # el canal es solo mío: lo que impriman las bibliotecas va a otro sitio
    os.dup2(2, 1)
    hands, eyes = Manos(), Ojos()
    hands.move(640, 400)

    def do(a):
        op = a['op']
        if op == 'foto':
            raw, size = photo(a.get('ancho', 0), a.get('calidad', 78))
            return {'foto': base64.b64encode(raw).decode(), 'mide': size}
        if op == 'leer':
            return {'texto': eyes.read(str(a.get('texto') or ''))}
        if op == 'ventana':
            bring(str(a.get('texto') or ''))
            return {'texto': eyes.read('', 40)}
        if op == 'programas':
            want = str(a.get('texto') or '').casefold()
            return {'texto': '\n'.join(f'{k}: {n}' for k, (n, _) in sorted(programs().items()) if want in f'{k} {n}'.casefold())[:6000]}
        if op == 'abrir':
            what = str(a.get('programa') or '').removesuffix('.desktop')
            row = programs().get(what)
            if not row:
                raise ValueError('Ese programa no se puede abrir aquí. Mira op=programas.')
            files = [f for f in a.get('archivos') or []]
            words = [w for w in shlex.split(row[1]) if not re.fullmatch('%[a-zA-Z]', w)]
            if re.search('chrom|brave|electron', words[0]):
                words += ['--force-renderer-accessibility', '--ozone-platform=wayland']
            launch(words + files)
            return {'texto': f'Abriendo {row[0]}.'}
        if op == 'web':
            web(a['url'])
            return {'texto': 'Abriendo la página.'}
        if op == 'pulsar':
            if a.get('n') is not None:
                at = eyes.press(a['n'])
                if at is None:
                    return {'texto': 'Pulsado.'}
            else:
                at = float(a['x']), float(a['y'])
            hands.glide(*at)
            hands.click(a.get('boton') or 'izquierdo', min(3, int(a.get('veces') or 1)))
            return {'texto': f'Pulsado en {round(at[0])},{round(at[1])}.'}
        if op == 'arrastrar':
            hands.glide(float(a['x']), float(a['y']))
            hands.hold(True)
            time.sleep(.12)
            hands.glide(float(a['x2']), float(a['y2']))
            time.sleep(.12)
            hands.hold(False)
            return {'texto': 'Arrastrado.'}
        if op == 'escribir':
            text = str(a.get('texto') or '')[:20000]
            if a.get('n') is not None and eyes.put(a['n'], text):
                return {'texto': 'Escrito.'}
            hands.write(text)
            return {'texto': 'Escrito.'}
        if op == 'tecla':
            hands.combo(str(a['texto']))
            return {'texto': 'Hecho.'}
        if op == 'rueda':
            hands.wheel(a.get('hacia') or 'down', min(30, int(a.get('veces') or 4)))
            return {'texto': 'Hecho.'}
        if op == 'cual':                                 # antes de tocar: qué pieza es y en qué ventana
            name = role = ''
            if a.get('n') is not None:
                node = eyes.one(a['n'])
                name, role = node.get_name() or '', node.get_role_name()
            else:
                focus = eyes.focused()
                role = focus.get_role_name() if focus else ''
            every = eyes.windows()
            front = eyes.front(every)
            return {'pieza': name[:200], 'secreto': role == 'password text', 'ventana': next((f'{t} · {n}' for n, t, w in every if w is front), '')[:300]}
        if op == 'ventanas':
            return {'ventanas': [[n, t] for n, t, _ in eyes.windows()]}
        raise ValueError('Eso no se puede hacer aquí.')

    print(json.dumps({'listo': True, 'manos': hands.version}), file=out, flush=True)
    for line in sys.stdin:
        ask = {}
        try:
            ask = json.loads(line)
            answer = do(ask)
        except Exception as error:
            answer = {'fallo': f'{error}'[:300] or type(error).__name__}
        print(json.dumps({'id': ask.get('id'), **answer}, ensure_ascii=False), file=out, flush=True)


if __name__ == '__main__':
    Path(os.environ['XDG_RUNTIME_DIR']).chmod(0o700)
    serve()
