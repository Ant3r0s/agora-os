"""Los avisos sin dibujo: cuáles se ven, cuánto duran, quién usa la cámara y el micrófono. Lo pinta isla.py."""
import collections
import configparser
import datetime
import html
import os
import re
import time
from pathlib import Path

SHOWN, KEEP, STAY = 3, 100, 5.5
TONES = {'ágora': '#ff8f6b', 'nimbo': '#ff8f6b', 'claude': '#ff8a63', 'chatgpt': '#2fd3a0', 'telegram': '#29a3e0', 'google chrome': '#f5b21d', 'firefox': '#ff8038',
         'spotify': '#1fbf83', 'discord': '#5a8df0', 'obsidian': '#9b6be0', 'dolphin': '#4f9cf5', 'archivos': '#4f9cf5', 'terminal': '#7cf0b4'}
WHEEL = ('#4f7fd6', '#f08a24', '#7cc043', '#ee4f9b', '#29a3e0', '#d6457c', '#12b5c9', '#17b39b', '#c79a5b', '#9b6be0', '#f5b21d', '#8c79d8')
CAMERA, MIC, ALARM = '#1fbf83', '#ff9f2e', '#ee4438'


def plain(text, limit=600):
    """Los avisos llegan con etiquetas: aquí solo pasa el texto."""
    text = re.sub(r'<br\s*/?>|</p>', '\n', str(text)[:6000], flags=re.I)
    text = html.unescape(re.sub(r'</?[a-zA-Z][^>]*>', '', text))
    return re.sub(r'[ \t]+', ' ', re.sub(r'\s*\n\s*', '\n', text)).strip()[:limit]


def tone_for(app):
    key = app.casefold()
    return next((c for name, c in TONES.items() if name in key), WHEEL[sum(map(ord, key)) % len(WHEEL)])


def lasting(asked, urgency, words):
    """Cuántos segundos se queda. 0 es «hasta que lo cierres»: solo lo urgente y lo que lo pide."""
    if urgency == 2 or asked == 0:
        return 0
    if asked > 0:
        return min(60, max(2.5, asked / 1000))
    return min(11, STAY + max(0, words - 14) * .16)


def summary(rows):
    """«4 avisos: 3 de Telegram y 1 de Chrome», sin decir qué ponía."""
    count = collections.Counter(r['app'] or 'otros' for r in rows).most_common(3)
    said = [f'{n} de {app}' for app, n in count]
    return ', '.join(said[:-1]) + (' y ' if len(said) > 1 else '') + said[-1] if said else ''


class Book:
    """Los avisos: cuáles hay, cuáles se ven y cuáles esperan. Sin dibujo, para poder probarlo."""

    def __init__(self, clock=time.monotonic):
        self.clock, self.live, self.history, self.missed = clock, [], collections.deque(maxlen=KEEP), []
        self.next, self.locked, self.quiet_until, self.holds = 1, False, 0, {}
        self.said, self.film, self.held = {}, False, []

    def quiet(self):
        return bool(self.holds) or self.clock() < self.quiet_until

    def add(self, app, title, body, actions=(), urgency=1, asked=-1, replaces=0, brief=False, **more):
        times, now, key = 1, self.clock(), (app, title, body, urgency)
        if not replaces:                                 # el mismo aviso otra vez: se cuenta, no se repite
            same = next((r for r in self.history if r.get('key') == key and r.get('seen') and now - r['last'] < (20 if urgency == 2 else 300)), None)
            if same:
                replaces, times = same['id'], same['times'] + 1
        old = next((r for r in self.live if r['id'] == replaces), None) if replaces else None
        if replaces and old is None and not any(r['id'] == replaces for r in self.history):
            replaces = 0
        ident = replaces or self.next
        self.next = max(self.next, ident + 1) & 0xffffffff or 1
        row = dict(id=ident, key=key, times=times, last=now, app=plain(app, 40), title=plain(title, 160) + (f' (×{times})' if times > 1 else ''), body=plain(body), actions=list(actions), urgency=urgency, brief=brief,
                   at=time.strftime('%H:%M'), born=old['born'] if old else now, stay=lasting(asked, urgency, len(str(body).split()) + len(str(title).split())), leaving=0, **more)
        row['until'] = now + row['stay'] if row['stay'] else 0
        if not brief:
            self.history = collections.deque((r for r in self.history if r['id'] != ident), maxlen=KEEP)
            self.history.appendleft(row)
        if self.locked:
            if not brief:
                self.missed.append(row)
            return row, False
        if self.quiet() and urgency != 2:
            return row, False
        if self.film and urgency != 2:                   # con algo a pantalla completa espera a que acabes
            self.held = [r for r in self.held if r['id'] != ident][-19:] + [row]
            return row, False
        if times > 1 and not old:                        # ya lo viste y se fue: solo queda en la lista
            row['seen'] = True
            return row, False
        if times > 1 and old['until']:                   # y repetirse no lo deja ahí para siempre
            row['until'] = min(row['until'] or old['until'], old['born'] + 20) if now < old['born'] + 20 else now
        row['seen'] = True                               # lo que llegó en silencio no cuenta como visto
        if old:
            self.live[self.live.index(old)] = row
        else:
            first = sum(r['urgency'] == 2 for r in self.live) if urgency == 2 else len(self.live)
            self.live.insert(first, row)                 # lo urgente no hace cola
            waiting = [r for r in self.live[SHOWN:] if r['brief']]
            for r in waiting[:max(0, len(self.live) - SHOWN - 6)]:
                self.live.remove(r)
        return row, True

    def say(self, title, body):
        """Lo que dice Ágora. Llega una vez por pantalla: se enseña una."""
        key, now = (title, body), self.clock()
        self.said = {k: t for k, t in self.said.items() if now - t < 1.5}
        if key in self.said:
            return None, False
        self.said[key] = now
        return self.add('Ágora', title, body, brief=True)

    def visible(self):
        return self.live[:SHOWN]

    def due(self, held=False):
        """Los que ya se van. Con el ratón encima no se va ninguno; los que esperan turno no gastan su tiempo."""
        now = self.clock()
        for r in self.live[SHOWN:]:
            if r['stay']:
                r['until'] = now + r['stay']
        if held:
            for r in self.visible():
                if r['until']:
                    r['until'] = max(r['until'], now + 1.2)
            return []
        return [r for r in self.visible() if r['until'] and now >= r['until'] and not r['leaving']]

    def drop(self, ident):
        found = next((r for r in self.live if r['id'] == ident), None)
        if found:
            self.live.remove(found)
        return found

    def cinema(self, on):
        """Con algo a pantalla completa no sale nada que no sea urgente. Al acabar devuelve lo que esperaba: uno o dos salen; más, se resumen."""
        self.film = on
        if on:
            return []
        rows, self.held, now = self.held, [], self.clock()
        if self.locked or self.quiet():
            return []
        if len(rows) > 2:
            return [r for r in rows if not r['brief']] or rows
        for r in rows:
            if not any(x['id'] == r['id'] for x in self.live):
                r.update(seen=True, until=now + r['stay'] if r['stay'] else 0)
                self.live.append(r)
        return []

    def lock(self, on):
        """Al volver devuelve lo que llegó mientras tanto."""
        self.locked = on
        if on:
            return []
        rows, self.missed = self.missed, []
        return rows


def camera_nodes(sys_root=Path('/sys/class/video4linux')):
    """Las cámaras que podrían estar en uso. Una dormida no lo está, y mirarlo no cuesta nada."""
    awake = []
    try:
        for node in sys_root.iterdir():
            try:
                state = (node / 'device/../power/runtime_status').read_text().strip()
            except OSError:
                state = 'active'
            if state != 'suspended':
                awake.append('/dev/' + node.name)
    except OSError:
        pass
    return awake


NICE = {'chrome': 'Chrome', 'firefox': 'Firefox', 'obs': 'OBS', 'ffmpeg': 'ffmpeg', 'python': 'Ágora', 'python3': 'Ágora', 'claude-desktop': 'Claude', 'zoom': 'Zoom', 'electron': 'Una aplicación'}


def camera_users(nodes, proc=Path('/proc')):
    """Qué programas tienen abierta la cámara."""
    if not nodes:
        return []
    names = set()
    for pid in proc.iterdir():
        if not pid.name.isdigit():
            continue
        try:
            for fd in (pid / 'fd').iterdir():
                if os.readlink(fd) in nodes:
                    name = (pid / 'comm').read_text().strip()
                    if name not in ('wireplumber', 'pipewire', 'v4l2-ctl'):
                        names.add(NICE.get(name, name.capitalize()))
                    break
        except OSError:
            continue
    return sorted(names)


def mic_users(outputs, sources):
    """Quién graba de un micrófono de verdad; escuchar lo que suena en el PC no cuenta."""
    real = {s['index'] for s in sources if not s.get('name', '').endswith('.monitor')}
    names = set()
    for row in outputs:
        props = row.get('properties', {})
        if row.get('source') in real and not row.get('corked') and props.get('stream.monitor') != 'true' and not str(props.get('node.name', '')).startswith('agora_microfono_'):   # el que limpia no escucha para él
            binary = props.get('application.process.binary', '')
            name = props.get('application.name') or binary or 'Una aplicación'
            names.add(NICE.get(binary, NICE.get(name, plain(name, 30))))
    return sorted(names)


WAITING = 'Ágora, por si la llamas'


def recorder(proc=Path('/proc')):
    """De quién es la grabadora «pw-record»: Ágora a la espera de su nombre, Ágora grabando de verdad, u otro. '' si ya ha terminado."""
    found = set()
    for comm in proc.glob('[0-9]*/comm'):
        try:
            if comm.read_text().strip() != 'pw-record':
                continue
            parent = comm.with_name('stat').read_text().rpartition(')')[2].split()[1]
            words = (proc / parent / 'cmdline').read_bytes().decode(errors='replace')
        except (OSError, IndexError):
            continue
        found.add(WAITING if '/taller/oido.py' in words else 'Ágora' if '/taller/' in words or '/nimbo-centro/' in words else 'pw-record')
    return next((n for n in ('pw-record', 'Ágora', WAITING) if n in found), '')


class Oido:
    """Quién escucha, sin parpadeos: quien graba a trozos cuenta como uno solo, y se le nombra una vez."""

    REST, AGAIN = 3.5, 90

    def __init__(self, clock=time.monotonic):
        self.clock, self.live, self.last, self.told = clock, set(), {}, {}

    def hear(self, names):
        now = self.clock()
        self.last.update({n: now for n in self.live | set(names)})
        self.live = set(names)

    def now(self):
        now = self.clock()
        self.last.update({n: now for n in self.live})
        return sorted(n for n, t in self.last.items() if now - t < self.REST)

    def fresh(self, names):
        """Los que hay que decir en voz alta: los que no se han visto en un rato."""
        now = self.clock()
        found = [n for n in names if now - self.told.get(n, -1e9) > self.AGAIN]
        self.told.update({n: now for n in names})
        return found


def hour():
    """La hora del vidrio que hay elegida en Ágora."""
    conf = configparser.ConfigParser(interpolation=None)
    try:
        conf.read(Path.home() / '.config/Ágora/Apariencia.conf', encoding='utf-8')
        key = conf.get('General', 'hora_vidrio', fallback='tarde')
    except configparser.Error:
        key = 'tarde'
    if key in ('dia', 'tarde', 'noche'):
        return key
    now = datetime.datetime.now().hour
    return 'dia' if 8 <= now < 18 else 'tarde' if 18 <= now < 21 else 'noche'
