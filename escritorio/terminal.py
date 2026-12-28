#!/usr/bin/python
"""La terminal de Ágora.

    terminal.py [carpeta]              abre una ventana ahí
    terminal.py [carpeta] -e orden…    abre una ventana con esa orden
    terminal.py --baja                 la que baja desde arriba con F12, y se recoge

El emulador es VTE, el de la terminal de GNOME: lo que funciona en una terminal normal funciona aquí.
Encima lleva cristal, un vidrio por cada orden (verde si salió bien, coral si falló), división de la ventana y «dilo con tus palabras».
Va en su propio proceso: reiniciar Ágora no cierra lo que haya abierto.
"""
import contextlib
import json
import math
import os
import re
import shlex
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import cairo
import gi

gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
gi.require_version('Vte', '2.91')
from gi.repository import Gdk, Gio, GLib, Gtk, Pango, Vte  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(Path.home() / '.local/share/taller')]
from avisos import hour  # noqa: E402
from isla import rgb, rounded  # noqa: E402
from terminal_colores import FACES, sixteen  # noqa: E402

APP, HOME, FILE = 'org.nimbo.Terminal', Path.home(), Path.home() / '.config/nimbo/terminal.json'
ORDER = Vte.install_termprop('vte.ext.agora.orden', Vte.PropertyType.STRING, Vte.PropertyFlags.EPHEMERAL)
GOOD, BAD, BUSY = '#1fbf83', '#ff7d5a', '#25c0c8'
LINK = r'''(?:https?|ftp)://[^\s<>"'`\x1b]+[^\s<>"'`.,;:!?)\]}\x1b]'''
PLACE = r'''(?:~|\.{1,2})?/[\w.@%+\-/áéíóúñÁÉÍÓÚÑ]*[\w/]'''
RISK = re.compile(r'\brm\b|\bdd\b|mkfs|wipefs|shred|>\s*/dev/|\bchmod\s+-R|\bchown\s+-R|--force|-Rns?\b|:\(\)|\bkill(all)?\b|\breboot\b|\bshutdown\b|\btruncate\b|\bdelete\b|reset --hard|clean -[a-z]*f')
CTRL, SHIFT, ALT = Gdk.ModifierType.CONTROL_MASK, Gdk.ModifierType.SHIFT_MASK, Gdk.ModifierType.MOD1_MASK


def memory(**changes):
    try:
        data = json.loads(FILE.read_text())
    except (OSError, ValueError):
        data = {}
    if changes:
        from nimbo_permisos import _atomic
        data.update(changes)
        _atomic(FILE, data)
    return data


def color(text, alpha=1.0):
    c = Gdk.RGBA()
    c.parse(text)
    c.alpha = alpha
    return c


def lasted(seconds):
    seconds = round(seconds)
    return f'{seconds} s' if seconds < 60 else f'{seconds // 60} min {seconds % 60} s' if seconds < 3600 else f'{seconds // 3600} h {seconds % 3600 // 60} min'


def one_line(text):
    """Una orden propuesta, sin nada que pueda ejecutarla sola."""
    text = re.sub(r'^```\w*\n?|\n?```$', '', text.strip()).strip()
    lines = [x.strip() for x in text.splitlines() if x.strip() and not x.strip().startswith('#')]
    return re.sub(r'[\x00-\x1f\x7f-\x9f]', ' ', lines[0]).strip('` ')[:1500] if lines else ''


def button(text, fn, tip='', name=''):
    b = Gtk.Button(label=text)
    b.set_focus_on_click(False)
    b.set_can_focus(False)
    if tip:
        b.set_tooltip_text(tip)
    if name:
        b.get_style_context().add_class(name)
    b.connect('clicked', lambda *_: fn())
    return b


class Panel(Gtk.Box):
    """Una terminal con su columna de vidrios."""

    def __init__(self, window, folder, argv=None):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL)
        self.window, self.argv, self.folder, self.marks, self.now, self.at_prompt, self.row = window, argv, folder, [], None, False, None
        self.pid, self.over, self.cols, self.ended, self.fitting, self.batch = 0, None, 0, False, 0, {}
        self.side = Gtk.DrawingArea()
        self.side.set_size_request(18, -1)
        self.side.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.side.connect('draw', self.glasses)
        self.side.connect('button-press-event', self.press)
        self.side.connect('motion-notify-event', self.point)
        self.side.connect('leave-notify-event', lambda *_: self.light(None))
        t = self.vte = Vte.Terminal()
        t.set_clear_background(False)
        t.set_scrollback_lines(20000)
        t.set_mouse_autohide(True)
        t.set_allow_hyperlink(True)
        t.set_bold_is_bright(False)
        t.set_enable_sixel(True) if hasattr(t, 'set_enable_sixel') else None
        t.set_cursor_shape(Vte.CursorShape.BLOCK)
        t.set_audible_bell(False)
        t.set_scroll_on_output(False)
        t.set_scroll_on_keystroke(True)
        t.set_font(Pango.FontDescription(', '.join(FACES) + ' 10'))
        t.set_font_scale(window.scale)
        self.tags = {}
        for kind, pattern in (('web', LINK), ('sitio', PLACE)):
            tag = t.match_add_regex(Vte.Regex.new_for_match(pattern, -1, 0x400 | 0x80000), 0)       # multilínea y UTF
            t.match_set_cursor_name(tag, 'pointer')
            self.tags[tag] = kind
        t.connect('termprop-changed', self.hear)
        t.connect('key-press-event', self.key)
        t.connect('button-press-event', self.click)
        t.connect('child-exited', self.exited)
        t.connect('window-title-changed', lambda *_: self.window.name_tabs())
        t.connect('focus-in-event', lambda *_: self.window.took(self))
        t.connect('size-allocate', self.sized)
        t.connect('contents-changed', lambda *_: self.marks and self.side.queue_draw())
        t.connect('bell', lambda *_: self.window.ring(self))
        t.drag_dest_set(Gtk.DestDefaults.ALL, [Gtk.TargetEntry.new('text/uri-list', 0, 1), Gtk.TargetEntry.new('UTF8_STRING', 0, 2)], Gdk.DragAction.COPY)
        t.connect('drag-data-received', self.dropped)
        bar = Gtk.Scrollbar(orientation=Gtk.Orientation.VERTICAL, adjustment=t.get_vadjustment())
        t.get_vadjustment().connect('value-changed', lambda *_: self.side.queue_draw())
        self.pack_start(self.side, False, False, 0)
        self.pack_start(t, True, True, 0)
        self.pack_start(bar, False, False, 0)
        self.dress()
        self.start()

    def dress(self):
        dark = self.window.dark
        self.vte.set_colors(color('#eef3ee' if dark else '#17394a'), color('#0f2c38' if dark else '#f2f7f5'), [color(c) for c in sixteen(dark)])
        self.vte.set_color_cursor(color('#ff8f6b'))
        self.vte.set_color_cursor_foreground(color('#1b2a30'))
        self.vte.set_color_highlight(color('#2f7de0' if dark else '#a9d3ff'))
        self.vte.set_color_highlight_foreground(color('#ffffff' if dark else '#10262d'))

    # ----- arrancar y acabar -----
    def start(self):
        shell = os.environ.get('SHELL') or '/usr/bin/zsh'
        env = {k: v for k, v in os.environ.items() if k not in ('COLUMNS', 'LINES', 'GDK_BACKEND', 'NIMBO_PRUEBA', 'INVOCATION_ID', 'JOURNAL_STREAM')}
        env.update(TERM='xterm-256color', COLORTERM='truecolor', TERM_PROGRAM='agora')
        argv = self.argv or [shell]
        if not self.argv and Path(shell).name == 'zsh':
            if env.get('ZDOTDIR'):
                env['AGORA_ZDOTDIR'] = env['ZDOTDIR']
            env['ZDOTDIR'] = str(HERE / 'terminal_zsh')
            env['AGORA_RED'] = str(HOME / '.local/share/taller/nimbo_red.py')
        self.ended, self.at_prompt = False, False

        def ready(_t, pid, error, *_):
            self.pid = pid if error is None else 0
            if error is not None:
                self.vte.feed(('\r\nNo se ha podido abrir: ' + error.message + '\r\n').encode())
        self.vte.spawn_async(Vte.PtyFlags.DEFAULT, self.folder, argv, [f'{k}={v}' for k, v in env.items()], GLib.SpawnFlags.SEARCH_PATH, None, None, -1, None, ready)

    def exited(self, _t, status):
        self.pid, self.ended = 0, True
        if self.argv:                                    # una orden suelta: que dé tiempo a leer cómo ha acabado
            code = os.waitstatus_to_exitcode(status) if status >= 0 else 1
            self.window.say(('Ha terminado bien.' if not code else f'Ha terminado con un error ({code}).'), ('Repetir', self.start), ('Cerrar', lambda: self.window.close_panel(self)))
        else:
            self.window.close_panel(self)

    def running(self):
        """El programa que tiene la terminal ahora, o '' si solo está el shell."""
        if not self.pid:
            return ''
        try:
            group = os.tcgetpgrp(self.vte.get_pty().get_fd())
            return '' if group == self.pid and not self.argv else Path(f'/proc/{group}/comm').read_text().strip()
        except (OSError, AttributeError):
            return ''

    def cwd(self):
        try:
            return os.readlink(f'/proc/{self.pid}/cwd')
        except OSError:
            return self.folder

    def end(self):
        if self.pid:
            for who in (os.killpg, os.kill):
                try:
                    who(self.pid, signal.SIGHUP)
                except OSError:
                    pass

    # ----- lo que cuenta el shell -----
    def hear(self, t, name):
        """VTE junta los avisos: una orden rápida trae su principio y su final en el mismo lote, sin orden. Se apuntan y se miran juntos."""
        if name in ('vte.ext.agora.orden', Vte.TERMPROP_SHELL_PREEXEC, Vte.TERMPROP_SHELL_POSTEXEC, Vte.TERMPROP_SHELL_PRECMD):
            if not self.batch:
                GLib.idle_add(self.news, priority=GLib.PRIORITY_HIGH)
            self.batch[name] = (t.dup_termprop_string(name) or [''])[0] if name.endswith('orden') else t.get_termprop_uint(name) if name == Vte.TERMPROP_SHELL_POSTEXEC else True
        return False

    def news(self):
        names, self.batch = self.batch, {}
        first, last = Vte.TERMPROP_SHELL_PREEXEC in names, Vte.TERMPROP_SHELL_POSTEXEC in names
        code = names.get(Vte.TERMPROP_SHELL_POSTEXEC, (False, 0))
        before = self.now is not None
        if last and before:                              # acaba la que había
            self.finish(code)
        if first:
            self.begin(names.get('vte.ext.agora.orden') or '')
            if last and not before:                      # empieza y acaba de golpe
                self.finish(code)
        if Vte.TERMPROP_SHELL_PRECMD in names:
            self.at_prompt = self.now is None
        if first or last or Vte.TERMPROP_SHELL_PRECMD in names:
            self.window.name_tabs()
            self.side.queue_draw()
        return False

    def begin(self, said):
        row, cols = self.row if self.row is not None else max(0, self.vte.get_cursor_position()[1] - 1), self.vte.get_column_count()
        for _ in range(8):                               # una orden larga ocupa varias líneas: el vidrio va en la primera
            if row < 1 or len(self.line(row - 1)) < cols - 1 or any(m['row'] == row for m in self.marks[-1:]):
                break
            row -= 1
        self.now = {'row': row, 'que': said, 'at': time.monotonic(), 'clock': time.time(), 'code': None, 'took': 0, 'text': self.line(row)}
        self.marks = [m for m in self.marks if m['row'] < row][-1500:] + [self.now]
        self.at_prompt, self.row = False, None

    def finish(self, code):
        m, self.now = self.now, None
        m['code'], m['took'] = int(code[1]) if code[0] else 0, time.monotonic() - m['at']
        self.window.done(self, m)

    def line(self, row):
        got = self.vte.get_text_range_format(Vte.Format.TEXT, row, 0, row, self.vte.get_column_count())
        return ((got[0] if isinstance(got, tuple) else got) or '').rstrip()

    def output(self, mark):
        """Lo que escribió esa orden."""
        k = self.marks.index(mark)
        last = self.marks[k + 1]['row'] - 1 if k + 1 < len(self.marks) else self.vte.get_cursor_position()[1]
        got = self.vte.get_text_range_format(Vte.Format.TEXT, mark['row'] + 1, 0, last, self.vte.get_column_count())
        lines = ((got[0] if isinstance(got, tuple) else got) or '').rstrip().split('\n')
        if self.at_prompt or k + 1 < len(self.marks):    # el prompt siguiente no es parte de la salida
            while lines and (not lines[-1].strip() or re.match(r'\s*[❯➜$%#>λ]', lines[-1])):
                lines.pop()
        return '\n'.join(x.rstrip() for x in lines)

    def sized(self, *_):
        """Al cambiar el ancho las líneas se recolocan: los vidrios buscan otra vez la suya."""
        cols = self.vte.get_column_count()
        if self.cols and cols != self.cols and self.marks and not self.fitting:
            self.fitting = GLib.timeout_add(250, self.refit)
        self.cols = cols

    def refit(self):
        self.fitting = 0
        first, last = max(0, int(self.vte.get_vadjustment().get_lower())), self.vte.get_cursor_position()[1]
        first = max(first, last - 6000)
        cols, at, kept = self.vte.get_column_count(), last, []
        rows = [self.line(r) for r in range(first, last + 1)]
        for m in reversed(self.marks[-400:]):
            want = m['text'][:max(4, cols - 1)]
            k = next((k for k in range(min(at, last) - first, -1, -1) if want and rows[k].startswith(want)), None)
            if k is None:
                continue
            m['row'] = first + k
            at = m['row'] - 1
            kept.append(m)
        self.marks = kept[::-1]
        self.side.queue_draw()
        return False

    # ----- los vidrios -----
    def seen(self):
        adj, h = self.vte.get_vadjustment(), self.vte.get_char_height()
        top, low, end = adj.get_value(), adj.get_lower(), adj.get_upper()
        for k, m in enumerate(self.marks):
            if m['row'] < low or m['row'] > end:
                continue
            until = self.marks[k + 1]['row'] if k + 1 < len(self.marks) else self.vte.get_cursor_position()[1] + (0 if self.at_prompt else 1)
            y, y2 = (m['row'] - top) * h + 3, (until - top) * h + 3
            if y2 > 0 and y < self.side.get_allocated_height():
                yield m, y, max(y + h, y2), h

    def glasses(self, _w, c):
        for m, y, end, h in self.seen():
            tone, over = BUSY if m['code'] is None else GOOD if not m['code'] else BAD, m is self.over
            c.set_source_rgba(*rgb(tone), .55 if over else .22)       # hasta dónde llega lo que escribió
            rounded(c, 8, y + h - 1, 2, max(0, end - y - h - 3), 1)
            c.fill()
            x, s = 4, 10 + 2 * over
            top = y + (h - s - 1) / 2
            cut = [(x, top + 2), (x + s * .7, top), (x + s, top + s * .55), (x + s * .5, top + s), (x, top + s * .8)]
            for a, light in ((0, .3), (1, 0), (2, -.15), (3, .1), (4, .45)):
                c.move_to(x + s * .45, top + s * .5)
                c.line_to(*cut[a])
                c.line_to(*cut[(a + 1) % 5])
                c.close_path()
                c.set_source_rgba(*rgb(tone, light), 1)
                c.fill_preserve()
                c.set_source_rgba(1, 1, 1, .55)
                c.set_line_width(.7)
                c.stroke()

    def under(self, y):
        return next((m for m, a, b, _h in self.seen() if a <= y < b), None)

    def light(self, mark):
        if mark is not self.over:
            self.over = mark
            self.side.queue_draw()
        return False

    def point(self, _w, event):
        m = self.under(event.y)
        self.light(m)
        self.side.set_tooltip_text(None if m is None else f'{m["que"][:120]}\n' + ('En marcha' if m['code'] is None else ('Bien' if not m['code'] else f'Error {m["code"]}') + f', {lasted(m["took"])}') + '\nToca para ver qué hacer con ello')
        return False

    def press(self, _w, event):
        m = self.under(event.y)
        if m is None:
            return False
        menu = Gtk.Menu()
        menu.attach_to_widget(self.side)
        rows = [('Copiar lo que escribió', lambda: self.window.copy(self.output(m))), ('Copiar la orden', lambda: self.window.copy(m['que'])), ('Escribirla otra vez', lambda: self.type(m['que']))]
        rows.append(('Que me lo expliquen', lambda: self.window.explain(self, m)))
        for text, fn in rows:
            item = Gtk.MenuItem(label=text)
            item.connect('activate', lambda _i, fn=fn: fn())
            menu.append(item)
        menu.show_all()
        menu.popup_at_pointer(event)
        return True

    def type(self, text):
        """Deja la orden escrita. Intro lo das tú."""
        if self.at_prompt:
            self.vte.feed_child(re.sub(r'[\x00-\x1f\x7f-\x9f]', ' ', text).encode())
        self.vte.grab_focus()

    # ----- manos -----
    def key(self, t, event):
        mods, name = event.state & (CTRL | SHIFT | ALT), Gdk.keyval_name(event.keyval)
        if name in ('Return', 'KP_Enter') and not mods and self.at_prompt:
            self.row = t.get_cursor_position()[1]
        return self.window.key(self, mods, name)

    def click(self, t, event):
        if event.button == 3 and not event.state & SHIFT:
            self.window.menu(self, event)
            return True
        if event.button == 1 and event.state & CTRL:
            link = t.hyperlink_check_event(event)
            text, tag = (link, None) if link else t.match_check_event(event)
            if text:
                self.follow(text, 'web' if link else self.tags.get(tag))
                return True
        return False

    def follow(self, text, kind):
        if kind == 'web' and re.match(r'(https?|ftp|mailto):', text):
            Gio.AppInfo.launch_default_for_uri(text, None)
            return
        path = text.removeprefix('file://')
        path = os.path.normpath(os.path.join(self.cwd(), os.path.expanduser(path)))
        if os.path.exists(path):
            subprocess.Popen(['systemd-run', '--user', '--scope', '--quiet', '--collect', sys.executable, str(HERE / 'archivos.py'), path], start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            self.window.say(f'«{path}» no existe.')

    def dropped(self, _w, _ctx, _x, _y, data, info, _time):
        if info == 1:
            paths = [GLib.filename_from_uri(u)[0] if u.startswith('file:') else u for u in data.get_uris()]
            self.vte.feed_child((' '.join(shlex.quote(re.sub(r'[\x00-\x1f\x7f]', '', p)) for p in paths) + ' ').encode())
        elif data.get_text():
            self.paste(data.get_text())
        self.vte.grab_focus()

    def paste(self, text=None):
        """Pegar varias líneas de golpe pregunta: es como se cuelan las órdenes que no querías."""
        if text is None:
            text = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_text() or ''
        lines = text.strip().splitlines()
        if self.at_prompt and (len(lines) > 1 or text.endswith('\n') and lines):
            joined = ' '.join(x.strip() for x in lines)
            self.window.say(f'Vas a pegar {len(lines)} línea{"s" * (len(lines) != 1)}: «{lines[0].strip()[:70]}»' + ('…' if len(lines) > 1 else ''), ('Pegar', lambda: self.put(text.rstrip('\n'))), *([('En una sola línea', lambda: self.put(joined))] if len(lines) > 1 else []))
        elif text:
            self.put(text)

    def put(self, text):
        self.vte.paste_text(text)
        self.vte.grab_focus()


class Ventana(Gtk.ApplicationWindow):
    def __init__(self, app, folder, argv=None):
        super().__init__(application=app, title='Terminal')
        self.dark, self.scale, self.tabs, self.current, self.panel, self.sure, self.child = hour() != 'dia', float(memory().get('escala', 1.0)), [], 0, None, False, None
        self.set_default_size(940, 560)
        self.set_icon_name('utilities-terminal')
        self.set_app_paintable(True)
        self.connect('draw', self.back)
        self.connect('delete-event', self.leaving)
        self.connect('notify::is-active', lambda *_: self.queue_draw())
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.add(root)
        head = Gtk.Box(spacing=4)
        head.get_style_context().add_class('cabeza')
        self.strip = Gtk.Box(spacing=4)
        room = Gtk.ScrolledWindow(vscrollbar_policy=Gtk.PolicyType.NEVER, hscrollbar_policy=Gtk.PolicyType.EXTERNAL)
        room.add(self.strip)
        head.pack_start(room, True, True, 0)
        for text, fn, tip in (('＋', lambda: self.new_tab(), 'Otra pestaña (Ctrl+Mayús+T)'), ('Dividir', lambda: self.split(False), 'Otra terminal al lado (Ctrl+Mayús+D). Debajo, Ctrl+Mayús+E'), ('Dilo con tus palabras', self.ask, 'Escribe qué quieres hacer y te propone la orden (Ctrl+Mayús+Espacio)'), ('⋯', self.more, 'Más')):
            b = button(text, fn, tip)
            head.pack_start(b, False, False, 0)
            self.more_button = b
        root.pack_start(head, False, False, 0)
        self.body = Gtk.Stack()
        root.pack_start(self.body, True, True, 0)
        self.shelf = Gtk.Revealer(transition_type=Gtk.RevealerTransitionType.SLIDE_UP, transition_duration=140)
        self.bar = Gtk.Box(spacing=8)
        self.bar.get_style_context().add_class('barra')
        self.shelf.add(self.bar)
        root.pack_start(self.shelf, False, False, 0)
        self.new_tab(folder, argv)
        self.place()
        self.show_all()
        self.panel.vte.grab_focus()
        self.clock = GLib.timeout_add_seconds(2, self.look)

    def place(self):
        """Antes de enseñarse. La que baja aquí se cuelga del borde de la pantalla."""

    # ----- cristal -----
    def back(self, _w, c):
        w, h = self.get_allocated_width(), self.get_allocated_height()
        c.set_source_rgb(*rgb('#0f2c38' if self.dark else '#f2f7f5'))
        c.paint()
        points = [(0, h), (0, h * .66), (w * .16, h * .8), (w * .12, h), (w * .34, h * .9), (w * .30, h), (w, 0), (w * .66, 0), (w * .82, h * .16), (w, h * .26), (w * .9, h * .4), (w, h * .56)]
        for k, tri in enumerate(((0, 1, 2), (0, 2, 3), (3, 2, 4), (3, 4, 5), (6, 7, 8), (6, 8, 9), (9, 8, 10), (9, 10, 11))):
            for j, p in enumerate(tri):
                (c.line_to if j else c.move_to)(*points[p])
            c.close_path()
            c.set_source_rgba(*rgb(('#1fbf83', '#5a8df0', '#ff8f6b', '#f5b21d', '#9b6be0')[k % 5]), .11 if self.dark else .13)
            c.fill_preserve()
            c.set_source_rgba(1, 1, 1, .05 if self.dark else .6)
            c.set_line_width(1)
            c.stroke()
        if getattr(self, 'risky', False):                # con permisos de administrador el borde se pone coral
            c.rectangle(1.5, 1.5, w - 3, h - 3)
            c.set_source_rgba(*rgb(BAD), .95)
            c.set_line_width(3)
            c.stroke()
        return False

    def look(self):
        dark = hour() != 'dia'
        if dark != self.dark:
            self.dark = dark
            self.get_application().dress(dark)
            for p in self.panels():
                p.dress()
            self.queue_draw()
        name = self.panel.running() if self.panel and self.is_active() else ''
        risky = name in ('sudo', 'su', 'doas', 'pkexec', 'run0')
        if risky != getattr(self, 'risky', False):
            self.risky = risky
            self.queue_draw()
        return True

    # ----- pestañas y divisiones -----
    def panels(self, tab=None):
        out = []

        def walk(w):
            if isinstance(w, Panel):
                out.append(w)
            elif isinstance(w, Gtk.Container):
                for x in w.get_children():
                    walk(x)
        for t in ([tab] if tab else self.tabs):
            walk(t['box'])
        return out

    def new_tab(self, folder=None, argv=None):
        folder = folder or (self.panel.cwd() if self.panel else str(HOME))
        box = Gtk.Box()
        panel = Panel(self, folder, argv)
        box.pack_start(panel, True, True, 0)
        tab = {'box': box, 'panel': panel, 'news': False}
        self.tabs.append(tab)
        box.show_all()
        self.body.add(box)
        self.go(len(self.tabs) - 1)

    def go(self, k):
        if not self.tabs:
            return
        self.current = k % len(self.tabs)
        tab = self.tabs[self.current]
        tab['news'] = False
        self.body.set_visible_child(tab['box'])
        self.panel = tab['panel']
        self.panel.vte.grab_focus()
        self.name_tabs()

    def took(self, panel):
        self.panel = panel
        for t in self.tabs:
            if panel in self.panels(t):
                t['panel'] = panel
        self.name_tabs()
        return False

    def split(self, below):
        old = self.panel
        parent = old.get_parent()
        size = old.get_allocated_height() if below else old.get_allocated_width()
        if size < (220 if below else 420):
            return self.say('No cabe otra aquí. Agranda la ventana o abre una pestaña.')
        pane = Gtk.Paned(orientation=Gtk.Orientation.VERTICAL if below else Gtk.Orientation.HORIZONTAL)
        new = Panel(self, old.cwd())
        if isinstance(parent, Gtk.Paned):
            first = parent.get_child1() is old
            parent.remove(old)
            (parent.pack1 if first else parent.pack2)(pane, True, False)
        else:
            parent.remove(old)
            parent.pack_start(pane, True, True, 0)
        pane.pack1(old, True, False)
        pane.pack2(new, True, False)
        pane.set_position(size // 2)
        pane.show_all()
        new.vte.grab_focus()
        return self.took(new)

    def close_panel(self, panel, sure=False):
        name = panel.running()
        if name and not sure:
            return self.say(f'«{name}» sigue en marcha.', ('Cerrar igualmente', lambda: self.close_panel(panel, True)))
        tab = next((t for t in self.tabs if panel in self.panels(t)), None)
        if tab is None:
            return None
        panel.end()
        parent = panel.get_parent()
        if isinstance(parent, Gtk.Paned):                # la vecina se queda con el sitio
            other = parent.get_child2() if parent.get_child1() is panel else parent.get_child1()
            up = parent.get_parent()
            first = isinstance(up, Gtk.Paned) and up.get_child1() is parent
            parent.remove(other)
            up.remove(parent)
            (up.pack1(other, True, False) if first else up.pack2(other, True, False)) if isinstance(up, Gtk.Paned) else up.pack_start(other, True, True, 0)
            parent.destroy()
            tab['panel'] = self.panels(tab)[0]
            self.go(self.tabs.index(tab))
            return None
        k = self.tabs.index(tab)
        self.tabs.remove(tab)
        tab['box'].destroy()
        if not self.tabs:
            self.sure = True
            return self.close()
        return self.go(max(0, k - 1) if self.current >= k else self.current)

    def name_tabs(self):
        """Cada pestaña dice la carpeta y, si hay algo en marcha, qué."""
        if not self.tabs:
            return
        names = []
        for t in self.tabs:
            p = t['panel']
            place = p.cwd()
            place = 'Carpeta personal' if place == str(HOME) else Path(place).name or '/'
            busy = p.now['que'].split()[0].rsplit('/', 1)[-1] if p.now and p.now['que'].split() else Path(p.argv[0]).name if p.argv and not p.ended else ''
            names.append((f'{busy[:18]}, {place[:22]}' if busy else place[:28]) + ('  ●' if t['news'] else ''))
        mark = (names, self.current)
        if mark == getattr(self, 'named', None):
            return
        self.named = mark
        for w in self.strip.get_children():
            w.destroy()
        for k, name in enumerate(names):
            b = button(name, lambda k=k: self.go(k), '', 'pestana')
            b.connect('button-press-event', lambda _b, e, k=k: e.button == 2 and (self.close_panel(self.tabs[k]['panel']), True)[1])
            if k == self.current:
                b.get_style_context().add_class('puesta')
            self.strip.pack_start(b, False, False, 0)
        self.strip.show_all()
        self.set_title(names[self.current].replace('  ●', '') + ' - Terminal')

    # ----- la IA que tienes al lado -----
    def facing(self):
        rows = self.panels()
        return next((p for p in rows if p.vte.has_focus()), getattr(self, 'panel', None) if getattr(self, 'panel', None) in rows else rows[0])

    def on_view(self):
        """Las últimas líneas del panel en el que estás."""
        p = self.facing()
        last = p.vte.get_cursor_position()[1]
        lines = [p.line(k) for k in range(max(0, last - 160), last + 1)]
        return {'titulo': self.get_title(), 'sitio': p.cwd(), 'texto': '\n'.join(lines).strip()}

    def do(self, what):
        """Escribe la orden; pulsar Intro es cosa tuya."""
        text, p = str(what.get('texto', '')).strip(), self.facing()
        if what.get('op') != 'escribir' or not text:
            return '!Falta la orden.'
        if len(text) > 4000 or any(ord(c) < 32 or ord(c) == 127 for c in text):
            return '!Tiene que ser una sola línea.'
        if not p.at_prompt:
            return '!La terminal está ocupada con otra cosa.'
        p.put(text)
        return 'Escrita en la terminal, sin ejecutar. La persona decide si pulsa Intro.'

    # ----- mesas -----
    def state(self):
        """Pestañas, divisiones y carpetas. Las órdenes no se cuentan a nadie."""
        def walk(w):
            if isinstance(w, Panel):
                return w.cwd()
            if isinstance(w, Gtk.Paned):
                tall = w.get_orientation() == Gtk.Orientation.VERTICAL
                size = w.get_allocated_height() if tall else w.get_allocated_width()
                return {'d': 'v' if tall else 'h', 's': round(min(.85, max(.15, w.get_position() / max(1, size))), 2), 'a': walk(w.get_child1()), 'b': walk(w.get_child2())}
            return walk(w.get_children()[0])
        return {'titulo': self.get_title(), 'tabs': [walk(t['box']) for t in self.tabs], 'at': self.current}

    def mount(self, row):
        """Vuelve a poner lo guardado sobre una ventana recién abierta."""
        def build(tree, deep=0):
            if not isinstance(tree, dict) or deep > 5:
                return Panel(self, tree if isinstance(tree, str) and os.path.isdir(tree) else str(HOME))
            tall = tree.get('d') == 'v'
            pane = Gtk.Paned(orientation=Gtk.Orientation.VERTICAL if tall else Gtk.Orientation.HORIZONTAL)
            pane.pack1(build(tree.get('a'), deep + 1), True, False)
            pane.pack2(build(tree.get('b'), deep + 1), True, False)
            part = tree.get('s') if isinstance(tree.get('s'), (int, float)) else .5

            def put(w, box):
                if not getattr(w, 'put', False) and (box.height if tall else box.width) > 60:
                    w.put = True
                    GLib.idle_add(lambda: w.set_position(int((box.height if tall else box.width) * part)) and False)
            pane.connect('size-allocate', put)
            return pane
        first = self.tabs[0]
        for tree in [t for t in row.get('tabs', []) if isinstance(t, (str, dict))][:12]:
            box = Gtk.Box()
            box.pack_start(build(tree), True, True, 0)
            tab = {'box': box, 'panel': None, 'news': False}
            self.tabs.append(tab)
            tab['panel'] = self.panels(tab)[0]
            box.show_all()
            self.body.add(box)
        if len(self.tabs) > 1:
            for p in self.panels(first):
                p.end()
            self.tabs.remove(first)
            first['box'].destroy()
        at = row.get('at', 0)
        self.go(at if isinstance(at, int) and 0 <= at < len(self.tabs) else 0)

    # ----- la barra de abajo -----
    def clear_bar(self):
        if self.child is not None and self.child.poll() is None:
            self.child.terminate()
        self.child = None
        for w in self.bar.get_children():
            w.destroy()

    def shut_bar(self, focus=True):
        self.shelf.set_reveal_child(False)
        if focus and self.panel:
            self.panel.vte.grab_focus()

    def say(self, text, *buttons, tone=''):
        self.clear_bar()
        line = Gtk.Label(label=text, xalign=0, ellipsize=Pango.EllipsizeMode.END, hexpand=True)
        line.set_tooltip_text(text)
        self.bar.pack_start(line, True, True, 0)
        for words, fn in buttons:
            self.bar.pack_start(button(words, lambda fn=fn: (self.shut_bar(), fn()), name='fuerte' if words == buttons[0][0] else ''), False, False, 0)
        self.bar.pack_start(button('✕', self.shut_bar, 'Quitar'), False, False, 0)
        self.bar.show_all()
        self.shelf.set_reveal_child(True)
        mark = self.saying = object()
        if not buttons:
            GLib.timeout_add_seconds(6, lambda: (self.saying is mark and self.shut_bar(False), False)[1])

    def done(self, panel, mark):
        """Ha acabado una orden. Si falla, se puede preguntar; si era larga y no la mirabas, avisa."""
        away = not self.is_active() or panel not in self.panels(self.tabs[self.current])
        if away:
            t = next((t for t in self.tabs if panel in self.panels(t)), None)
            if t and t is not self.tabs[self.current]:
                t['news'] = True
        said = mark['que'].strip()[:60]
        if said:                                         # un alias puede esconder un rm: se mira siempre si hay nota
            threading.Thread(target=self.net, args=(panel, mark), daemon=True).start()
        if away and mark['took'] > 12:
            text = f'«{said}» ' + ('ha terminado bien' if not mark['code'] else f'ha fallado (error {mark["code"]})') + f' en {lasted(mark["took"])}.'
            Gio.bus_get_sync(Gio.BusType.SESSION).call('org.nimbo.Isla', '/Isla', 'org.nimbo.Isla', 'Decir', GLib.Variant('(ss)', ('Terminal', text)), None, 0, 3000, None, None)
        if mark['code'] and mark['code'] not in (130, 141, 143, 148) and said and said.split()[0] not in ('grep', 'rg', 'test', '[', '[[', 'diff', 'false', 'exit'):
            self.say(f'«{said}» ha fallado (error {mark["code"]}).', ('Que me lo expliquen', lambda: self.explain(panel, mark)), ('Escribirla otra vez', lambda: panel.type(mark['que'])))
        elif self.shelf.get_reveal_child() and self.child is None and not self.asking():
            self.shut_bar(False)

    def net(self, panel, mark):
        """¿Esa orden se llevó algo por delante? Si lo tengo guardado, lo ofrezco. En un hilo: mira el disco."""
        import nimbo_red
        with contextlib.suppress(OSError, ValueError, KeyError):
            note = nimbo_red.last(panel.pid, mark['clock'] - 8)
            text = note and not nimbo_red.quiet(note) and nimbo_red.tell(note)
            if text:
                GLib.idle_add(lambda: (panel in self.panels() and not self.asking() and self.child is None and self.say(text, ('Devolver', lambda: self.bring(note['id']))), False)[1])

    def bring(self, ident=None):
        import nimbo_red

        def work():
            try:
                note, n = nimbo_red.undo(ident)
                text = f'Devuelto. «{note["orden"][:60]}» ya no cuenta.' if n else 'Todo estaba ya como antes.'
            except (OSError, ValueError) as error:
                text = str(error)
            GLib.idle_add(lambda: (self.say(text), False)[1])
        threading.Thread(target=work, daemon=True).start()

    def nets(self):
        """Lo guardado de los últimos días, para devolverlo cuando quieras."""
        import nimbo_red
        menu, rows = Gtk.Menu(), []
        menu.attach_to_widget(self.more_button)
        for n in [n for n in nimbo_red.notes() if not n.get('hecho')][:12]:
            order = ' '.join(n['orden'].split())
            rows.append((time.strftime('%d/%m %H:%M  ', time.localtime(n['at'])) + order[:50] + ('…' if len(order) > 50 else ''), lambda n=n: self.say(f'¿Dejo como estaba lo que tocó «{" ".join(n["orden"].split())[:50]}»?', ('Devolver', lambda: self.bring(n['id'])))))
        on = nimbo_red.active()
        rows += ([None] if rows else [('No hay nada que devolver', lambda: None), None]) + [('Apagar la red' if on else 'Encender la red', lambda: (nimbo_red.configure(not on), self.say('Red apagada: lo que borres aquí no se podrá devolver.' if on else 'Red encendida.')))]
        self.pop(menu, rows)
        menu.popup_at_widget(self.more_button, Gdk.Gravity.SOUTH_EAST, Gdk.Gravity.NORTH_EAST, None)

    def explain(self, panel, mark):
        """Lleva la orden y lo que escribió a la conversación de Ágora. Allí decides si lo mandas."""
        out = panel.output(mark)
        text = f'$ {mark["que"]}\n{out[-6000:]}\n(' + ('sigue en marcha' if mark['code'] is None else f'código {mark["code"]}') + ')'

        def answer(bus, result):
            try:
                bus.call_finish(result)
            except GLib.Error:
                self.say('Ágora no está abierta ahora mismo.')
        Gio.bus_get_sync(Gio.BusType.SESSION).call('org.nimbo.Centro', '/Centro', 'org.nimbo.Centro', 'Contar', GLib.Variant('(ss)', (text, '')), None, 0, 5000, None, answer)

    def asking(self):
        return any(isinstance(w, Gtk.Entry) for w in self.bar.get_children())

    def ask(self):
        """«Dilo con tus palabras»: propone la orden y la deja escrita, sin darle a Intro."""
        if not self.panel.at_prompt:
            return self.say('Espera a que acabe lo que está en marcha.')
        import gota_motor
        who = gota_motor.settings()['quien']
        self.clear_bar()
        entry = Gtk.Entry(hexpand=True, placeholder_text='Por ejemplo: enséñame los diez archivos más grandes de aquí')
        entry.connect('activate', lambda e: e.get_text().strip() and self.propose(e.get_text().strip(), who))
        entry.connect('key-press-event', lambda _e, ev: Gdk.keyval_name(ev.keyval) == 'Escape' and (self.shut_bar(), True)[1])
        self.bar.pack_start(entry, True, True, 0)
        self.bar.pack_start(Gtk.Label(label='Lo lee ' + gota_motor.WHO[who].replace('La IA', 'la IA')), False, False, 0)
        self.bar.pack_start(button('✕', self.shut_bar, 'Quitar (Esc)'), False, False, 0)
        self.bar.show_all()
        self.shelf.set_reveal_child(True)
        return entry.grab_focus()

    def propose(self, text, who):
        self.say('Pensando la orden…', ('Parar', lambda: None))
        panel = self.panel
        proc = self.child = subprocess.Popen([sys.executable, str(HERE / 'gota_motor.py'), 'orden', who], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)

        def work():
            out, error = proc.communicate(text.encode())
            GLib.idle_add(ready, one_line(out.decode('utf-8', 'ignore')), error.decode('utf-8', 'ignore').strip()[-200:])

        def ready(order, error):
            if proc is not self.child:
                return False
            self.child = None
            if not order:
                self.say(error or 'No me ha salido una orden para eso. Prueba a decirlo de otra manera.', ('Otra vez', self.ask))
            else:
                self.shut_bar()
                panel.type(order)
                risk = RISK.search(order)
                self.say('Ojo: esta orden borra, para o cambia cosas. Léela antes de darle a Intro.' if risk else 'Ahí la tienes. Si te parece bien, dale a Intro.')
                panel.vte.grab_focus()
            return False
        threading.Thread(target=work, daemon=True).start()

    # ----- buscar -----
    def find(self):
        self.clear_bar()
        entry = Gtk.Entry(hexpand=True, placeholder_text='Buscar en esta terminal')

        def look(back=True):
            text = entry.get_text()
            self.panel.vte.search_set_regex(Vte.Regex.new_for_search(re.escape(text), -1, 0x400 | 0x8 | 0x80000) if text else None, 0)
            self.panel.vte.search_set_wrap_around(True)
            if text:
                self.panel.vte.search_find_previous() if back else self.panel.vte.search_find_next()
        entry.connect('activate', lambda *_: look())
        entry.connect('key-press-event', lambda _e, ev: Gdk.keyval_name(ev.keyval) == 'Escape' and (self.shut_bar(), True)[1])
        self.bar.pack_start(entry, True, True, 0)
        self.bar.pack_start(button('Anterior', look), False, False, 0)
        self.bar.pack_start(button('Siguiente', lambda: look(False)), False, False, 0)
        self.bar.pack_start(button('✕', self.shut_bar, 'Quitar (Esc)'), False, False, 0)
        self.bar.show_all()
        self.shelf.set_reveal_child(True)
        entry.grab_focus()

    # ----- teclas y menús -----
    def key(self, panel, mods, name):
        if mods == CTRL | SHIFT:
            fn = {'C': lambda: panel.vte.copy_clipboard_format(Vte.Format.TEXT), 'V': panel.paste, 'T': self.new_tab, 'W': lambda: self.close_panel(panel), 'D': lambda: self.split(False), 'E': lambda: self.split(True), 'F': self.find, 'N': lambda: self.get_application().open_window(panel.cwd()),
                  'space': self.ask, 'Up': lambda: self.jump(-1), 'Down': lambda: self.jump(1), 'plus': lambda: self.zoom(1), 'asterisk': lambda: self.zoom(1), 'Tab': lambda: self.go(self.current - 1), 'ISO_Left_Tab': lambda: self.go(self.current - 1), 'K': self.clean}.get(name)
        elif mods == CTRL:
            fn = {'plus': lambda: self.zoom(1), 'minus': lambda: self.zoom(-1), '0': lambda: self.zoom(0), 'Tab': lambda: self.go(self.current + 1), 'Page_Down': lambda: self.go(self.current + 1), 'Page_Up': lambda: self.go(self.current - 1)}.get(name)
            if name == 'c' and panel.vte.get_has_selection():      # con algo elegido, copia; si no, corta el programa como siempre
                panel.vte.copy_clipboard_format(Vte.Format.TEXT)
                panel.vte.unselect_all()
                return True
            if name == 'v' and panel.at_prompt:
                fn = panel.paste
        elif mods == ALT and name in ('Left', 'Right', 'Up', 'Down') and len(self.panels(self.tabs[self.current])) > 1:
            rows = self.panels(self.tabs[self.current])
            fn = lambda: rows[(rows.index(panel) + (1 if name in ('Right', 'Down') else -1)) % len(rows)].vte.grab_focus()      # noqa: E731
        elif not mods and name == 'F11':
            fn = lambda: self.unfullscreen() if self.get_window().get_state() & Gdk.WindowState.FULLSCREEN else self.fullscreen()      # noqa: E731
        else:
            return False
        if fn is None:
            return False
        fn()
        return True

    def jump(self, side):
        """A la orden anterior o a la siguiente."""
        adj = self.panel.vte.get_vadjustment()
        at = round(adj.get_value())
        rows = [m['row'] for m in self.panel.marks]
        found = [r for r in rows if (r < at if side < 0 else r > at)]
        if found:
            adj.set_value(min(found[-1] if side < 0 else found[0], adj.get_upper() - adj.get_page_size()))

    def zoom(self, step):
        self.scale = 1.0 if not step else min(3, max(.6, self.scale * (1.1 if step > 0 else 1 / 1.1)))
        for p in self.panels():
            p.vte.set_font_scale(self.scale)
        memory(escala=round(self.scale, 3))

    def clean(self):
        self.panel.vte.reset(False, True)
        self.panel.marks, self.panel.now = [], None
        if self.panel.at_prompt:
            self.panel.vte.feed_child(b'\x0c')

    def copy(self, text):
        Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(text, -1)
        self.say('Copiado.')

    def ring(self, panel):
        if panel not in self.panels(self.tabs[self.current]):
            next(t for t in self.tabs if panel in self.panels(t))['news'] = True
            self.name_tabs()

    def menu(self, panel, event):
        self.took(panel)
        menu, text = Gtk.Menu(), panel.vte.match_check_event(event)[0]
        menu.attach_to_widget(panel.vte)
        rows = []
        if text:
            rows += [('Abrir ' + (text if len(text) < 44 else text[:42] + '…'), lambda: panel.follow(text, 'web' if '://' in text else 'sitio')), ('Copiar eso', lambda: self.copy(text)), None]
        if panel.vte.get_has_selection():
            rows.append(('Copiar', lambda: panel.vte.copy_clipboard_format(Vte.Format.TEXT)))
        rows += [('Pegar', panel.paste), None, *self.common(panel)]
        self.pop(menu, rows)
        menu.popup_at_pointer(event)

    def common(self, panel):
        return [('Buscar', self.find), ('Abrir esta carpeta en Archivos', lambda: panel.follow(panel.cwd(), 'sitio')), ('Limpiar', self.clean), None, ('Dividir al lado', lambda: self.split(False)), ('Dividir debajo', lambda: self.split(True)), ('Otra ventana', lambda: self.get_application().open_window(panel.cwd())),
                ('Cerrar esta', lambda: self.close_panel(panel))]

    @staticmethod
    def pop(menu, rows):
        for row in rows:
            item = Gtk.SeparatorMenuItem() if row is None else Gtk.MenuItem(label=row[0])
            if row:
                item.connect('activate', lambda _i, fn=row[1]: fn())
            menu.append(item)
        menu.show_all()

    def more(self):
        menu = Gtk.Menu()
        menu.attach_to_widget(self.more_button)
        self.pop(menu, [*self.common(self.panel), None, ('Devolver lo borrado o cambiado', self.nets), None, ('Letra más grande', lambda: self.zoom(1)), ('Letra más pequeña', lambda: self.zoom(-1))])
        menu.popup_at_widget(self.more_button, Gdk.Gravity.SOUTH_EAST, Gdk.Gravity.NORTH_EAST, None)

    def leaving(self, *_):
        names = [n for n in (p.running() for p in self.panels()) if n]
        if names and not self.sure:
            self.say(('Sigue en marcha ' if len(names) == 1 else 'Siguen en marcha ') + ', '.join(f'«{n}»' for n in names[:4]) + '.', ('Cerrar igualmente', lambda: (setattr(self, 'sure', True), self.close())))
            return True
        with contextlib.suppress(GLib.Error, TypeError):     # por si te arrepientes de cerrarla
            isinstance(self, Baja) or Gio.bus_get_sync(Gio.BusType.SESSION).call('org.nimbo.Centro', '/Centro', 'org.nimbo.Centro', 'Rota', GLib.Variant('(ss)', (APP, json.dumps(self.state()))), None, Gio.DBusCallFlags.NO_AUTO_START, 3000, None, None)
            Gio.bus_get_sync(Gio.BusType.SESSION).flush_sync()
        GLib.source_remove(self.clock)
        self.clear_bar()
        for p in self.panels():
            p.end()
        return False


class Baja(Ventana):
    """La terminal que baja: siempre la misma, con lo que dejaste en marcha. F12 la trae y la recoge."""
    TOP, FALL = 46, .14                                  # deja sitio a la isla; lo que tarda en bajar, en segundos

    def place(self):
        self.edge = None
        self.set_title('Terminal que baja')
        self.set_visual(self.get_screen().get_rgba_visual() or self.get_visual())
        try:
            gi.require_version('GtkLayerShell', '0.1')
            from gi.repository import GtkLayerShell as edge
        except (ValueError, ImportError):
            return
        if not edge.is_supported():
            return
        self.edge = edge
        edge.init_for_window(self)
        edge.set_namespace(self, 'nimbo-terminal')
        edge.set_layer(self, edge.Layer.TOP)
        edge.set_anchor(self, edge.Edge.TOP, True)
        self.fit()

    def fit(self):
        """En la pantalla donde trabajas, ancha y a media altura."""
        from lienzo import App as Lienzo
        monitor = Lienzo.monitor_here()
        g = monitor.get_geometry()
        self.edge.set_monitor(self, monitor)
        self.edge.set_margin(self, self.edge.Edge.TOP, self.TOP)
        self.edge.set_keyboard_mode(self, self.edge.KeyboardMode.EXCLUSIVE)      # al bajar se escribe sin tocar nada
        self.set_size_request(round(min(1500, g.width * .9)), round(g.height * .5))
        GLib.timeout_add(350, self.share)
        if self.get_settings().get_property('gtk-enable-animations'):
            begun = time.monotonic()

            def fall(*_):
                part = min(1, (time.monotonic() - begun) / self.FALL)
                self.edge.set_margin(self, self.edge.Edge.TOP, round(self.TOP - 60 * (1 - part) ** 3))
                Gtk.Widget.set_opacity(self, .2 + .8 * part)
                return part < 1
            Gtk.Widget.set_opacity(self, .2)
            self.add_tick_callback(fall)

    def share(self):
        """Ya tiene el teclado: desde aquí, quien toques se lo queda y ella sigue a la vista."""
        self.edge.set_keyboard_mode(self, self.edge.KeyboardMode.ON_DEMAND)
        return False

    def toggle(self):
        if self.get_visible():
            return self.hide()
        if self.edge:
            self.fit()
        self.show()
        self.present()
        return self.panel.vte.grab_focus()

    def back(self, w, c):
        c.save()
        c.set_operator(cairo.OPERATOR_SOURCE)
        c.set_source_rgba(0, 0, 0, 0)
        c.paint()
        c.set_operator(cairo.OPERATOR_OVER)
        W, H = self.get_allocated_width(), self.get_allocated_height()
        rounded(c, 1, 1, W - 2, H - 2, 18)
        c.clip()
        c.push_group()
        super().back(w, c)
        c.pop_group_to_source()
        c.paint_with_alpha(.95)
        c.restore()
        rounded(c, 1, 1, W - 2, H - 2, 18)
        c.set_source_rgba(*rgb(BAD if getattr(self, 'risky', False) else '#1fbf83'), .8)
        c.set_line_width(1.6)
        c.stroke()
        return False


class Programa(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=APP, flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.css = Gtk.CssProvider()

    def do_startup(self):
        Gtk.Application.do_startup(self)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), self.css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
        self.dress(hour() != 'dia')
        with contextlib.suppress(GLib.Error, TypeError):     # sin bus la terminal sirve igual
            one = '<arg type="s" direction="out"/>'
            node = Gio.DBusNodeInfo.new_for_xml(f'<node><interface name="{APP}"><method name="Baja"/><method name="Estado">{one}</method><method name="Mirar"><arg type="s" direction="in"/>{one}</method>'
                                                f'<method name="Hacer"><arg type="s" direction="in"/>{one}</method></interface></node>')
            self.get_dbus_connection().register_object('/Terminal', node.interfaces[0], self.called, None, None)

    def called(self, _link, _who, _path, _face, method, args, back):
        """Lo que piden Ágora y la IA que tengas al lado."""
        if method == 'Baja':
            self.drop()
            return back.return_value(None)
        try:
            rows = [w for w in self.get_windows() if isinstance(w, Ventana) and (not isinstance(w, Baja) or method != 'Estado' and w.get_visible())]          # GTK pone delante la última que se tocó
            if method == 'Estado':
                said = json.dumps([w.state() for w in rows])
            else:
                text = args.unpack()[0]
                title = text if method == 'Mirar' else str(json.loads(text).get('titulo', ''))
                w = next((w for w in rows if title and w.get_title() and w.get_title() in title), rows[0] if rows else None)
                said = ('{}' if method == 'Mirar' else '!Ya no hay ninguna terminal.') if w is None else json.dumps(w.on_view()) if method == 'Mirar' else w.do(json.loads(text))
        except (ValueError, TypeError, AttributeError, KeyError, IndexError) as error:
            print('terminal:', method, type(error).__name__, error, file=sys.stderr, flush=True)
            said = '{}' if method == 'Mirar' else '!No he entendido eso.'
        return back.return_value(GLib.Variant('(s)', (said,)))

    def drop(self):
        w = next((w for w in self.get_windows() if isinstance(w, Baja)), None)
        return w.toggle() if w else Baja(self, str(HOME))

    def dress(self, dark):
        ink, soft, plate, line, solid = ('#eef6f4', 'rgba(238,246,244,.72)', 'rgba(255,255,255,.09)', 'rgba(255,255,255,.18)', '#143645') if dark else ('#10262d', 'rgba(16,38,45,.72)', 'rgba(255,255,255,.62)', 'rgba(16,60,70,.18)', '#ffffff')
        self.css.load_from_data(f'''
            * {{ font-family: "Adwaita Sans", sans-serif; }}
            .cabeza {{ padding: 6px 10px 5px 10px; }} .barra {{ padding: 7px 10px; background: {solid}; border-top: 1px solid {line}; }}
            window button {{ background: transparent; background-image: none; border: 1px solid transparent; border-radius: 9px; box-shadow: none; text-shadow: none; padding: 3px 10px; min-height: 22px; color: {soft}; font-size: 12.5px; font-weight: 600; }}
            window button:hover {{ background: {plate}; border-color: {line}; color: {ink}; }}
            window button.puesta {{ background: {plate}; border-color: rgba(255,143,107,.75); color: {ink}; }}
            window button.fuerte {{ background: rgba(255,143,107,.28); border-color: #ff8f6b; color: {ink}; }}
            window button label, window button:backdrop label, menuitem label {{ color: inherit; }}
            .barra label {{ color: {ink}; font-size: 13px; }}
            entry {{ background: {plate}; background-image: none; color: {ink}; caret-color: #ff8f6b; border: 1px solid {line}; border-radius: 9px; box-shadow: none; padding: 3px 10px; min-height: 26px; font-size: 13px; }} entry:focus {{ border-color: #ff8f6b; }}
            scrolledwindow, viewport, stack, paned, box {{ background: transparent; border: 0; }} vte-terminal {{ padding: 3px 4px; }}
            paned > separator {{ background: {line}; min-width: 5px; min-height: 5px; }}
            scrollbar {{ background: transparent; border: 0; }} scrollbar slider {{ background: {line}; border-radius: 4px; min-width: 6px; min-height: 30px; border: 0; }} scrollbar slider:hover {{ background: rgba(255,143,107,.8); }}
            menu {{ background: {solid}; border: 1px solid {line}; border-radius: 10px; padding: 5px; }} menuitem {{ color: {ink}; padding: 5px 12px; border-radius: 7px; }} menuitem:hover {{ background: rgba(255,143,107,.3); color: {ink}; }}
            tooltip {{ background: {solid}; color: {ink}; border-radius: 8px; }} tooltip label {{ color: {ink}; }}'''.encode())

    def do_command_line(self, line):
        args, argv = list(line.get_arguments())[1:], None
        if args[:1] == ['--montar'] and len(args) > 1:
            with contextlib.suppress(ValueError, TypeError, AttributeError):
                for row in json.loads(args[1])[:8]:
                    self.open_window(str(HOME)).mount(row)
            return 0
        if args[:1] == ['--baja']:
            self.drop()
            return 0
        if '-e' in args:
            k = args.index('-e')
            args, argv = args[:k], args[k + 1:] or None
        folder = args[0] if args else line.get_cwd() or str(HOME)
        folder = os.path.abspath(os.path.join(line.get_cwd() or str(HOME), os.path.expanduser(folder)))
        self.open_window(folder if os.path.isdir(folder) else str(HOME), argv)
        return 0

    def open_window(self, folder, argv=None):
        window = Ventana(self, folder, argv)
        window.present()
        return window


def main():
    GLib.set_prgname(APP)
    GLib.set_application_name('Terminal')
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    return Programa().run(sys.argv)


if __name__ == '__main__':
    sys.exit(main())
