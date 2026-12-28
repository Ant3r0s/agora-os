"""Lo que está en marcha, en la isla: copias, descargas, actualizaciones, cuentas atrás. Antes lo recogía el escritorio de KDE.

Llegan por cuatro sitios, y se ven igual:
· Los programas de KDE (org.kde.JobViewServer, los dos idiomas que hablan).
· Los que hablan el de Ubuntu (com.canonical.Unity.LauncherEntry): progreso, y un número para su icono de la barra.
· Los de Ágora: org.nimbo.Isla.Actividad(json), desde actividad.py.
· Las cuentas atrás del Reloj, de su archivo.
La barra de Ágora recibe lo mismo por la señal Tareas. No se guarda nada en disco.
"""
import json
import math
import re
import time
from pathlib import Path

import cairo
import gi

gi.require_version('PangoCairo', '1.0')
from gi.repository import Gio, GLib, PangoCairo  # noqa: E402

from isla_formas import leaded, rgb, rounded, spring

SERVER, ROOT = 'org.kde.JobViewServer', '/org/kde/notificationmanager/jobs/JobView_'
UNITY = 'com.canonical.Unity'
CLOCK = Path.home() / '.config/nimbo/reloj.json'
QUICK, MANY, ROW, WIDE = 1.2, 4, 62, 380                 # lo que acaba antes de esto ni se enseña


def _args(sign, way='in'):
    return ''.join(f'<arg type="{t}" direction="{way}"/>' for t in re.findall(r'a\{sv\}|\w', sign))


def _face(name, methods, signals=()):
    return (f'<interface name="{name}">' + ''.join(f'<method name="{m}">{_args(i)}{_args(o, "out")}</method>' for m, i, o in methods)
            + ''.join(f'<signal name="{s}"/>' for s in signals) + '</interface>')


ASKS = ('suspendRequested', 'resumeRequested', 'cancelRequested')
SERVERS = '<node>' + _face('org.kde.JobViewServer', [('requestView', 'ssi', 'o')]) + _face('org.kde.JobViewServerV2', [('requestView', 'sia{sv}', 'o')]) + '</node>'
KUI = '<node>' + _face('org.kde.kuiserver', [('registerService', 'ss', ''), ('emitJobUrlsChanged', '', ''), ('requiresJobTracker', '', 'b'), ('registeredJobContacts', '', 'as')]) + '</node>'
VIEWS = ('<node>' + _face('org.kde.JobViewV3', [('terminate', 'usa{sv}', ''), ('update', 'a{sv}', '')], ('updateRequested', *ASKS))
         + _face('org.kde.JobViewV2', [('terminate', 's', ''), ('setSuspended', 'b', ''), ('setTotalAmount', 'ts', ''), ('setProcessedAmount', 'ts', ''), ('setPercent', 'u', ''), ('setSpeed', 't', ''),
                                       ('setInfoMessage', 's', ''), ('setDescriptionField', 'uss', 'b'), ('clearDescriptionField', 'u', ''), ('setDestUrl', 'v', ''), ('setError', 'u', '')], ASKS) + '</node>')


def size(n):
    for unit in ('B', 'KB', 'MB', 'GB', 'TB'):
        if n < 1000 or unit == 'TB':
            return f'{n:.0f} {unit}' if unit in ('B', 'KB') or n >= 100 else f'{n:.1f} {unit}'.replace('.', ',')
        n /= 1000


def lasts(seconds):
    seconds = max(0, math.ceil(seconds))
    if seconds < 90:
        return f'{seconds} s'
    return f'{round(seconds / 60)} min' if seconds < 5400 else f'{seconds / 3600:.1f} h'.replace('.', ',')


def face(seconds):
    s = max(0, math.ceil(seconds))
    return f'{s // 3600}:{s % 3600 // 60:02}:{s % 60:02}' if s >= 3600 else f'{s // 60}:{s % 60:02}'


def plain(text, most=200):
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]{0,200}>', '', str(text or ''))).strip()[:most]


def part(value):
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    return max(0.0, min(1.0, value)) if math.isfinite(value) else None


def told(r, now=None):
    """La segunda línea de una tarea."""
    if r.get('fallo'):
        return r['fallo']
    if r['suelta']:
        return 'En pausa'
    if r.get('fin'):
        return r['detalle'] or 'Cuenta atrás'
    bits = [r['detalle']] if r['detalle'] else []
    if r['total'] and r['hecho']:
        if not bits:
            bits.append(f"{size(r['hecho'])} de {size(r['total'])}")
        if r['prisa']:
            left = (r['total'] - r['hecho']) / r['prisa']
            bits.append('quedan ' + lasts(left) if left > 1 else size(r['prisa']) + '/s')
    return ' · '.join(bits)


def short(r, now):
    """Lo que cabe en la cápsula."""
    if r.get('fin'):
        return face(r['fin'] - now)
    return f"{math.floor(r['parte'] * 100)} %" if r['parte'] is not None else ''


class Tareas:
    def __init__(self, isla, kde=True):
        self.isla, self.bus, self.rows, self.count, self.said, self.later = isla, isla.bus, {}, 0, '', 0
        self.wide, self.turned, self.paths, self.badges = False, -9, {}, {}
        own = Gio.bus_own_name_on_connection
        if kde:                                          # solo sin el escritorio de KDE detrás: si no, ya lo recoge él
            for xml, path, call in ((SERVERS, '/JobViewServer', self.server), (KUI, '/JobViewServer', self.kui), (KUI, '/kuiserver', self.kui)):
                for one in Gio.DBusNodeInfo.new_for_xml(xml).interfaces:
                    self.bus.register_object(path, one, call, None, None)
            for name in (SERVER, 'org.kde.kuiserver', UNITY):
                own(self.bus, name, Gio.BusNameOwnerFlags.NONE, None, None)
        self.views = Gio.DBusNodeInfo.new_for_xml(VIEWS).interfaces
        self.bus.signal_subscribe(None, UNITY + '.LauncherEntry', 'Update', None, None, 0, lambda _b, who, _p, _i, _s, a: self.unity(who, *a.unpack()))
        self.watch = Gio.File.new_for_path(str(CLOCK)).monitor_file(Gio.FileMonitorFlags.WATCH_MOVES, None)
        self.watch.connect('changed', lambda *_: self.clocks())
        self.clocks()

    # ----- lo que entra -----
    def row(self, ident, app, who, kind, **more):
        now = time.monotonic()
        r = {'id': ident, 'app': app.removesuffix('.desktop')[:120], 'titulo': '', 'detalle': '', 'parte': None, 'suelta': False, 'total': 0, 'hecho': 0, 'prisa': 0, 'fin': 0, 'sitio': '', 'para': False, 'pausa': False,
             'de': kind, 'quien': who, 'nace': now, 'color': '', **more}
        info = self.isla.app_info(r['app'])
        r['nombre'] = info.get_name() if info else more.get('nombre', '')
        if not r['color']:
            from avisos import tone_for
            r['color'] = tone_for(r['nombre'] or r['app'] or 'Ágora')
        self.rows[ident] = r
        GLib.timeout_add(int(QUICK * 1000) + 60, self.changed)
        return r

    def server(self, _bus, who, _path, iface, _method, args, reply):
        if len(self.rows) >= 60:
            return reply.return_dbus_error('org.nimbo.Error', 'Demasiadas a la vez')
        a = args.unpack()
        entry, can, hints = (a[0], a[1], a[2]) if iface.endswith('V2') else (a[0], a[2], {})
        self.count += 1
        path = ROOT + str(self.count)
        r = self.row(path, str(entry), who, 'kde', para=bool(can & 1), pausa=bool(can & 2))
        self.paths[path] = [self.bus.register_object(path, one, self.view, None, None) for one in self.views]
        self.update(r, hints)
        reply.return_value(GLib.Variant('(o)', (path,)))

    @staticmethod
    def kui(_bus, _who, _path, _face_, method, _args_, reply):
        reply.return_value({'requiresJobTracker': GLib.Variant('(b)', (False,)), 'registeredJobContacts': GLib.Variant('(as)', ([],))}.get(method))

    def view(self, _bus, who, path, _iface, method, args, reply):
        a, r = args.unpack(), self.rows.get(path)
        reply.return_value(GLib.Variant('(b)', (True,)) if method == 'setDescriptionField' else None)
        if r is None or r['quien'] != who:               # cada uno, solo lo suyo
            return
        if method == 'terminate':
            code, why = (a[0], a[1]) if len(a) == 3 else (r.get('codigo', 0), a[0])
            return self.end(r, code, why)
        if method == 'update':
            self.update(r, a[0])
        elif method == 'setError':
            r['codigo'] = a[0]
        elif method == 'setSuspended':
            self.update(r, {'suspended': a[0]})
        elif method in ('setTotalAmount', 'setProcessedAmount') and a[1] == 'bytes':
            self.update(r, {'totalBytes' if 'Total' in method else 'processedBytes': a[0]})
        elif method == 'setPercent':
            self.update(r, {'percent': a[0]})
        elif method == 'setSpeed':
            self.update(r, {'speed': a[0]})
        elif method == 'setInfoMessage':
            self.update(r, {'title': a[0]})
        elif method == 'setDescriptionField':
            self.update(r, {f'descriptionValue{a[0] + 1}': a[2]})
        elif method == 'setDestUrl':
            self.update(r, {'destUrl': a[0]})

    def update(self, r, new):
        for key, name in (('totalBytes', 'total'), ('processedBytes', 'hecho'), ('speed', 'prisa')):
            if key in new:
                r[name] = max(0, int(new[key]))
        if 'percent' in new:
            r['parte'] = part(new['percent'] / 100)
        elif r['total'] and 'processedBytes' in new:
            r['parte'] = part(r['hecho'] / r['total'])
        if 'suspended' in new:
            r['suelta'] = bool(new['suspended'])
        if new.get('title') or new.get('infoMessage'):
            r['titulo'] = plain(new.get('title') or new['infoMessage'], 90)
        if new.get('descriptionValue1'):
            r['detalle'] = plain(str(new['descriptionValue1']).rstrip('/').rpartition('/')[2] or new['descriptionValue1'], 80)
        if new.get('destUrl'):
            r['sitio'] = str(new['destUrl'])[:2000]
        self.changed()

    def unity(self, who, uri, new):
        app = str(uri).removeprefix('application://').removesuffix('.desktop')[:120]
        if not app:
            return
        ident, now = 'u:' + app, new.get('count-visible')
        if now is not None or 'count' in new:
            old = self.badges.get(app, (0, True, who))
            number, seen = int(new.get('count', old[0])), bool(old[1] if now is None else now)
            self.badges[app] = (number, seen, who)
        r = self.rows.get(ident)
        shown = new.get('progress-visible', r is not None)
        if shown and not any(x['app'] == app and x['de'] == 'kde' for x in self.rows.values()):
            r = r or self.row(ident, app, who, 'ubuntu', titulo='Trabajando')
            if 'progress' in new:
                r['parte'] = part(new['progress'])
        elif r:
            self.rows.pop(ident)
        self.changed()

    def mine(self, who, text):
        """Un programa de Ágora: {id, app, titulo, detalle, parte, total, hecho, prisa, fin, sitio, para, pausa, suelta, color, acaba, fallo}"""
        try:
            new = json.loads(text[:20000])
            ident = 'a:' + str(new['id'])[:80]
        except (ValueError, KeyError, TypeError):
            return
        r = self.rows.get(ident)
        if new.get('acaba'):
            return self.end(r, 1 if new.get('fallo') is None else 2, new.get('fallo') or '', bool(new.get('bien'))) if r and r['quien'] == who else None
        if r is not None and r['quien'] != who or r is None and len(self.rows) >= 60:
            return
        color = new.get('color') if re.fullmatch('#[0-9a-fA-F]{6}', str(new.get('color') or '')) else ''
        r = r or self.row(ident, str(new.get('app') or ''), who, 'agora', color=color)
        for key in ('titulo', 'detalle'):
            if key in new:
                r[key] = plain(new[key], 90)
        for key in ('total', 'hecho', 'prisa', 'fin'):
            if isinstance(new.get(key), (int, float)) and math.isfinite(new[key]):
                r[key] = max(0, new[key])
        for key in ('para', 'pausa', 'suelta'):
            if key in new:
                r[key] = bool(new[key])
        if 'sitio' in new:
            r['sitio'] = str(new['sitio'] or '')[:2000]
        if 'parte' in new:
            r['parte'] = part(new['parte'])
        elif r['total']:
            r['parte'] = part(r['hecho'] / r['total'])
        self.changed()
        return None

    def clocks(self):
        """Las cuentas atrás en marcha."""
        try:
            counts = [c for c in json.loads(CLOCK.read_text()).get('cuentas', []) if c.get('fin') and c['fin'] > time.time() and not c.get('dicho')]
        except (OSError, ValueError, AttributeError, TypeError):
            counts = []
        want = {'r:' + str(c['id']): c for c in counts}
        for ident in [k for k in self.rows if k.startswith('r:') and k not in want]:
            self.rows.pop(ident)
        for ident, c in want.items():
            r = self.rows.get(ident) or self.row(ident, 'org.nimbo.Reloj', '', 'reloj', nace=-99, color='#f5b21d')
            r.update(fin=c['fin'], dura=max(1, c.get('dura') or 1), titulo=plain(c.get('nombre'), 80) or 'Temporizador')
        self.changed()

    # ----- lo que se acaba -----
    def end(self, r, code, why, well=False):
        self.drop(r['id'])
        took, book = time.monotonic() - r['nace'], self.isla.book
        well = well or not code
        if well and took > 12 and not r['suelta']:
            keys = [('abrir', 'Verlo en su carpeta')] * bool(r['sitio'])
            row, show = book.add(r['nombre'] or 'Ágora', (r['titulo'] or 'Tarea') + ': listo', r['detalle'], keys, asked=6000, brief=True)
        elif code > 1 and why:                           # 1 es que lo has parado tú
            row, show = book.add(r['nombre'] or 'Ágora', (r['titulo'] or 'Tarea') + ': no ha podido acabar', plain(why), [], asked=12000)
        else:
            return self.changed()
        row['color'], row['image'], row['do'] = r['color'], None, {'abrir': lambda: self.open(r)}
        if show:
            self.isla.wake()
        return self.changed()

    def drop(self, ident):
        self.rows.pop(ident, None)
        for number in self.paths.pop(ident, ()):
            self.bus.unregister_object(number)

    def gone(self, name):
        """El programa se ha ido sin despedirse."""
        lost = [k for k, r in self.rows.items() if r['quien'] == name]
        marks = [k for k, v in self.badges.items() if v[2] == name]
        for k in lost:
            self.drop(k)
        for k in marks:
            self.badges.pop(k)
        if lost or marks:
            self.changed()

    # ----- contarlo -----
    def shown(self):
        if self.isla.book.locked:
            return []
        now = time.monotonic()
        return [r for r in self.rows.values() if now - r['nace'] >= QUICK and (not r['fin'] or r['fin'] > time.time())]

    def changed(self):
        if not self.later:                               # como mucho, cuatro veces por segundo
            self.later = GLib.timeout_add(250, self.tell)
        return False

    def tell(self):
        self.later, apps = 0, {}
        for r in self.shown():
            if r['app'] and not r['fin']:
                apps.setdefault(r['app'], []).append(r['parte'])
        out = {app: {'parte': None if None in rows else round(sum(rows) / len(rows), 2)} for app, rows in apps.items()}
        for app, (number, seen, _who) in self.badges.items():
            if seen and number > 0:
                out.setdefault(app, {})['cuenta'] = min(number, 9999)
        text = json.dumps(out, sort_keys=True)
        if text != self.said:
            self.said = text
            self.bus.emit_signal(None, '/Isla', 'org.nimbo.Isla', 'Tareas', GLib.Variant('(s)', (text,)))
        if not self.shown():
            self.wide = False
        self.isla.wake() if self.shown() and not self.isla.full else self.isla.w.queue_draw()
        return False

    def moving(self, now):
        return now - self.turned < .4

    def ticking(self):
        """Hay una cuenta atrás, o algo que no dice cuánto le queda: hay que repintar cada poco."""
        return not self.isla.full and any(r['fin'] or r['parte'] is None and not r['suelta'] for r in self.shown())

    def grow(self):
        """0, la cápsula; 1, la lista. Con el ratón encima crece."""
        want = bool(self.isla.over and self.isla.over[0] == 't') and not self.isla.full
        now = time.monotonic()
        if want != self.wide:
            self.wide, self.turned = want, now
            self.isla.pace(16)
        t = now - self.turned
        if self.isla.still:
            return float(want)
        return spring(t / .32) if want else max(0.0, 1 - t / .18)

    def do(self, key):
        what, _, ident = key.partition('|')
        r = self.rows.get(ident)
        if r is None:
            return
        if what == 'ver':
            return self.open(r)
        if r['de'] == 'kde':
            name = 'cancelRequested' if what == 'para' else 'resumeRequested' if r['suelta'] else 'suspendRequested'
            for iface in ('org.kde.JobViewV3', 'org.kde.JobViewV2'):
                self.bus.emit_signal(r['quien'], ident, iface, name, None)
        elif r['de'] == 'agora':
            self.bus.emit_signal(r['quien'], '/Isla', 'org.nimbo.Isla', 'Pulsa', GLib.Variant('(ss)', (ident[2:], what)))

    def open(self, r):
        """Al sitio de lo que se copia o se baja, o al programa."""
        place = r['sitio']
        if place.startswith('/'):
            place = Gio.File.new_for_path(place).get_uri()
        if place.startswith('file://'):
            self.bus.call('org.freedesktop.FileManager1', '/org/freedesktop/FileManager1', 'org.freedesktop.FileManager1', 'ShowItems', GLib.Variant('(ass)', ([place], '')), None, 0, 5000, None, None)
        elif r['app']:
            self.bus.call('org.nimbo.Centro', '/Centro', 'org.nimbo.Centro', 'Enfrente', GLib.Variant('(ss)', (r['app'], '')), None, Gio.DBusCallFlags.NO_AUTO_START, 3000, None, None)

    # ----- pintar -----
    def ring(self, c, x, y, r, row, now, thick=3.2):
        """El aro emplomado: ocho vidrios que se encienden."""
        full = 1 - max(0, row['fin'] - now) / row['dura'] if row['fin'] and row.get('dura') else row['parte']
        lit = 0 if full is None else full
        spin = 0 if full is not None or self.isla.still else (time.monotonic() * 1.6) % math.tau
        c.set_line_width(thick)
        c.set_line_cap(cairo.LINE_CAP_BUTT)
        gap = .16
        for k in range(8):
            a, b = k * math.tau / 8 - math.pi / 2 + gap / 2, (k + 1) * math.tau / 8 - math.pi / 2 - gap / 2
            c.arc(x, y, r, a, b)
            c.set_source_rgba(*self.isla.ink(), .2)
            c.stroke()
            share = min(1, max(0, lit * 8 - k))
            if full is None:
                share = 1 if k in (int(spin / math.tau * 8), (int(spin / math.tau * 8) + 7) % 8) else 0
            if share > 0:
                c.arc(x, y, r, a, a + (b - a) * share)
                c.set_source_rgb(*rgb(row['color'], (.12, 0, .22, -.08)[k % 4]))
                c.stroke()

    def draw(self, c, mid, y, high, now, colors, alone):
        """La cápsula, y con el ratón encima la lista. alone: no hay nada más arriba, y lleva también la lupa y las luces. Devuelve hasta dónde llega."""
        rows, isla = self.shown(), self.isla
        if not rows or isla.full:
            return y
        clock, grow = time.time(), self.grow()
        words = isla.text(c, short(rows[0], clock) if len(rows) == 1 else str(len(rows)) + ' en marcha', 12.5, True, 130)
        long = words.get_pixel_size()[0]
        lens = 26 + 11 * len(colors) if alone else 0
        rings = min(3, len(rows))
        small = 16 + lens + rings * 20 + (long + 6 if long else 0)
        listed = rows[:MANY]
        tall = 14 + ROW * len(listed) + (20 if len(rows) > MANY else 0)
        w, h = small + (WIDE - small) * grow, high + (tall - high) * grow
        x = mid - w / 2
        isla.glass(c, x, y, w, h, min(h / 2, 22), rows[0]['color'], 1, rows[1]['color'] if len(rows) > 1 else '')
        isla.hits.append((x, 0 if alone else y, w, h + (y if alone else 0), 't', ''))
        if grow < .5:
            show, line = 1 - grow * 2, y + high / 2
            c.push_group()
            at = mid - small / 2 + 8
            if alone:
                isla.lens_of(c, at, line - 9, 18)
                isla.hits.insert(0, (at - 6, 0, 28, y + high, 'p', '')) if grow < .05 else None
                at += 24
                for color in colors:
                    c.arc(at + 3, line, 3.4, 0, 6.2832)
                    c.set_source_rgb(*rgb(color, .1))
                    c.fill()
                    at += 11
                at += 2
            for r in rows[:rings]:
                self.ring(c, at + 8, line, 6.4, r, clock)
                at += 20
            c.move_to(at + 2, line - words.get_pixel_size()[1] / 2)
            c.set_source_rgb(*isla.ink())
            PangoCairo.show_layout(c, words)
            c.pop_group_to_source()
            c.paint_with_alpha(max(0, show))
        else:
            show = min(1, (grow - .5) / .35)
            c.save()
            rounded(c, x, y, w, h, min(h / 2, 22))
            c.clip()
            c.push_group()
            for k, r in enumerate(listed):
                self.line(c, mid - WIDE / 2, y + 7 + ROW * k, r, clock)
            if len(rows) > MANY:
                t = isla.text(c, f'y {len(rows) - MANY} más', 12, True, 200)
                c.move_to(mid - t.get_pixel_size()[0] / 2, y + tall - 23)
                c.set_source_rgba(*isla.ink(), .75)
                PangoCairo.show_layout(c, t)
            c.pop_group_to_source()
            c.paint_with_alpha(show)
            c.restore()
        return y + h + 8

    def line(self, c, x, y, r, clock):
        isla, buttons = self.isla, [k for k in ('pausa', 'para') if r[k]]
        room = WIDE - 78 - 32 * len(buttons) - (58 if r['fin'] else 46)
        leaded(c, x + 12, y + 12, 38, r['color'], .34)
        self.ring(c, x + 31, y + 31, 12, r, clock, 4.6)
        title = isla.text(c, r['titulo'] or r['nombre'] or 'Trabajando', 13.5, True, room)
        under = isla.text(c, told(r) or r['nombre'], 12, False, room)
        for t, dy, a in ((title, 13, 1), (under, 32, .82)):
            c.move_to(x + 62, y + dy)
            c.set_source_rgba(*isla.ink(), a)
            PangoCairo.show_layout(c, t)
        number = isla.text(c, short(r, clock), 14, True, 70)
        at = x + WIDE - 14 - 32 * len(buttons)
        c.move_to(at - number.get_pixel_size()[0] - 4, y + 31 - number.get_pixel_size()[1] / 2)
        c.set_source_rgb(*isla.ink())
        PangoCairo.show_layout(c, number)
        isla.hits.insert(0, (x + 6, y, WIDE - 12, ROW - 2, 't', 'ver|' + r['id']))
        for k in buttons:
            key = k + '|' + r['id']
            on = isla.over == ('t', key)
            c.arc(at + 17, y + 31, 13, 0, 6.2832)
            c.set_source_rgba(*rgb(r['color']), .6 if on else .28)
            c.fill()
            c.set_source_rgb(*isla.ink())
            if k == 'para':
                rounded(c, at + 13, y + 27, 8, 8, 2)
                c.fill()
            elif r['suelta']:
                c.move_to(at + 14, y + 26)
                c.line_to(at + 22, y + 31)
                c.line_to(at + 14, y + 36)
                c.close_path()
                c.fill()
            else:
                for dx in (12.5, 18.5):
                    c.rectangle(at + dx, y + 26.5, 3, 9)
                c.fill()
            isla.hits.insert(0, (at + 2, y + 15, 30, 32, 't', key))
            at += 32
