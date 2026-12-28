"""Forasteros: los agentes que abres fuera de Ágora, en su aplicación o en una terminal. Aquí no hay pantalla.

Claude y Codex dejan en este PC un registro de cada sesión. De ahí se saca solo quién es, en qué carpeta está, qué herramienta usa,
a quién ha mandado y si espera algo de ti. Lo que habláis no se guarda, ni se copia, ni sale de aquí. No gasta cuota.
"""
import contextlib
import json
import os
import time
from datetime import datetime, timedelta
from pathlib import Path

HOME = Path.home()
CLAUDE, CODEX = HOME / '.claude/projects', HOME / '.codex/sessions'
CONF = HOME / '.config/nimbo/forasteros.json'
TAIL = 1_500_000                    # lo que se lee del final la primera vez: hay registros de cientos de megas
STEP = 6_000_000                    # y lo más que se lee de una vez después
FRESH, QUIET, LONG, STAY = 1800, 900, 5400, 420
WAIT = 45                           # sin arrancar en este tiempo, una orden suele estar esperando permiso

PLACE = {'Read': 'files', 'Grep': 'files', 'Glob': 'files', 'LS': 'files', 'Edit': 'forge', 'Write': 'forge', 'MultiEdit': 'forge', 'NotebookEdit': 'forge', 'apply_patch': 'forge', 'js': 'forge',
         'Bash': 'system', 'exec': 'system', 'exec_command': 'system', 'shell': 'system', 'shell_command': 'system', 'write_stdin': 'system', 'WebSearch': 'web', 'WebFetch': 'web', 'web_search': 'web',
         'TodoWrite': 'arquitecto', 'TaskCreate': 'arquitecto', 'TaskUpdate': 'arquitecto', 'update_plan': 'arquitecto', 'view_image': 'diseno'}
SAYS = {'files': 'Lee tus archivos', 'forge': 'Escribe código', 'system': 'Ejecuta órdenes', 'web': 'Busca en internet', 'arquitecto': 'Ordena el plan', 'diseno': 'Mira una imagen'}
ASKS = ('AskUserQuestion', 'ExitPlanMode', 'request_user_input', 'request_user_input_async')
TEAM = ('Agent', 'Task', 'spawn_agent')
KIND = {'explore': 'files', 'plan': 'arquitecto', 'code-reviewer': 'audit', 'reviewer': 'audit', 'claude-code-guide': 'research'}
MINE = ('nimbo',)                   # Codex lanzado desde Ágora: ese ya sale en la ciudad por su sitio


def conf(**changes):
    try:
        now = json.loads(CONF.read_text())
    except (OSError, ValueError):
        now = {}
    now = {'ver': now.get('ver') is not False, 'avisar': now.get('avisar') is not False} | changes
    if changes:
        from nimbo_permisos import _atomic
        CONF.parent.mkdir(parents=True, exist_ok=True)
        _atomic(CONF, now)
    return now


def stamp(text):
    try:
        return datetime.fromisoformat(str(text).replace('Z', '+00:00')).timestamp()
    except ValueError:
        return 0.0


def spot(tool):
    """El edificio de una herramienta, o '' si no es de ninguno."""
    if tool in PLACE:
        return PLACE[tool]
    low = tool.lower()
    if low.startswith('mcp__'):
        return 'web' if any(w in low for w in ('browser', 'chrome', 'playwright', 'web')) else 'files' if any(w in low for w in ('memory', 'drive', 'file', 'docs')) else ''
    return ''


class Registro:
    """Un archivo de sesión, leído a trozos según crece."""

    def __init__(self, path, engine):
        self.path, self.engine, self.at, self.rest, self.size = path, engine, None, b'', 0
        self.who, self.cwd, self.boss, self.skip = '', '', '', False
        self.state, self.since, self.last, self.tool = '', 0.0, 0.0, ''
        self.open, self.begun, self.marks = {}, set(), False
        if engine == 'codex':
            self.first()

    def first(self):
        with contextlib.suppress(OSError, ValueError, KeyError, TypeError), open(self.path, 'rb') as file:
            meta = json.loads(file.readline(4_000_000))['payload']
            origin, source = str(meta.get('originator') or ''), meta.get('source')
            self.cwd, self.who = str(meta.get('cwd') or ''), 'terminal' if 'cli' in origin.lower() or source in ('cli', 'exec') else 'aplicación'
            self.skip = origin.lower() in MINE
            if isinstance(source, dict):                 # un ayudante de otra sesión; los que solo revisan permisos no salen
                born = source.get('subagent')
                born = born.get('thread_spawn') if isinstance(born, dict) else None
                self.boss = str((born or {}).get('parent_thread_id') or '')
                self.skip = self.skip or not self.boss
            return
        self.skip = True

    def read(self):
        """Lo nuevo desde la última vez."""
        size = self.path.stat().st_size
        if size == self.size:
            return
        if self.at is None or size < self.at:            # la primera vez, o se ha empezado de nuevo
            self.at, self.rest = max(0, size - TAIL), b''
            cut = self.at > 0
        else:
            cut = size - self.at > STEP
            if cut:
                self.at, self.rest = size - TAIL, b''
        with open(self.path, 'rb') as file:
            file.seek(self.at)
            data = self.rest + file.read(size - self.at)
        self.at = self.size = size
        *lines, self.rest = data.split(b'\n')
        for line in lines[1:] if cut else lines:
            if self.engine == 'claude' and not (b'"tool_' in line or b'"stop_reason"' in line or b'"call-started"' in line or b'"type":"user"' in line):
                continue
            with contextlib.suppress(ValueError, TypeError, AttributeError, KeyError):
                self.take(json.loads(line))

    def turn(self, state, at):
        if state == 'trabaja' and self.state != 'trabaja':
            self.since = at
        if state != 'trabaja':
            self.open.clear()
            self.begun.clear()
        self.state = state

    def take(self, d):
        at = stamp(d.get('timestamp')) or self.last
        self.last = max(self.last, at)
        (self.claude if self.engine == 'claude' else self.codex)(d, at)

    def claude(self, d, at):
        kind = d.get('type')
        if kind == 'call-started':
            self.marks = True
            self.begun.add(d.get('toolUseId'))
            return
        if kind not in ('assistant', 'user'):
            return
        self.cwd = d.get('cwd') or self.cwd
        door = d.get('entrypoint') or ''
        if door:
            self.skip, self.who = door.startswith('sdk'), 'aplicación' if 'desktop' in door else 'terminal' if door == 'cli' else 'editor'
        message = d.get('message') or {}
        body = message.get('content')
        if kind == 'assistant':
            if self.state != 'trabaja':
                self.turn('trabaja', at)
            for part in body if isinstance(body, list) else []:
                if part.get('type') == 'tool_use':
                    self.use(part['id'], part.get('name') or '', at)
            if message.get('stop_reason') in ('end_turn', 'stop_sequence', 'max_tokens', 'refusal'):
                self.turn('acabado', at)
            return
        if d.get('isMeta'):
            return
        parts = body if isinstance(body, list) else [{'type': 'text', 'text': body or ''}]
        results = [p for p in parts if p.get('type') == 'tool_result']
        for p in results:
            self.open.pop(p.get('tool_use_id'), None)
        if any(str(p.get('text') or '').startswith('[Request interrupted') for p in parts):
            self.turn('acabado', at)
        elif self.state != 'trabaja' and (not results):
            self.turn('trabaja', at)

    def codex(self, d, at):
        p = d.get('payload') or {}
        kind = p.get('type')
        if d.get('type') == 'turn_context':
            self.cwd = p.get('cwd') or self.cwd
        elif kind == 'task_started':
            self.turn('acabado', at)
            self.turn('trabaja', at)
        elif kind in ('task_complete', 'turn_aborted'):
            self.turn('acabado', at)
        elif kind in ('function_call', 'custom_tool_call', 'local_shell_call', 'web_search_call'):
            if kind == 'web_search_call':
                self.tool = 'web_search'
            else:
                self.use(p.get('call_id') or p.get('id'), p.get('name') or 'shell', at)
        elif str(kind).endswith('_output'):
            self.open.pop(p.get('call_id'), None)

    def use(self, ident, name, at):
        self.open[ident], self.tool = (name, at), name

    def now(self, clock):
        """trabaja, pregunta, permiso, acabado o '' si ya no hay nadie."""
        quiet = clock - max(self.last, 0)
        if self.skip or not self.state:
            return ''
        if self.state == 'acabado':
            return 'acabado' if quiet < STAY else ''
        if any(name in ASKS for name, _at in self.open.values()):
            return 'pregunta' if quiet < LONG else ''
        if self.marks and self.open and not self.begun & set(self.open) and self.tool == 'Bash' and quiet > WAIT:
            return 'permiso' if quiet < LONG else ''
        return 'trabaja' if quiet < (LONG if self.open else QUIET) else ''

    def place(self):
        live = [name for name, _at in self.open.values()]
        tool = next((t for t in reversed(live) if spot(t)), self.tool)
        return spot(tool)


_books = {}


def _recent(clock):
    """Los registros tocados hace poco: [(ruta, motor)]."""
    found = []
    with contextlib.suppress(OSError):
        for folder in os.scandir(CLAUDE):
            if folder.is_dir(follow_symlinks=False):
                with contextlib.suppress(OSError):
                    found += [(f, 'claude') for f in os.scandir(folder.path) if f.name.endswith('.jsonl')]
    day = datetime.fromtimestamp(clock)
    for back in range(-1, 8):
        with contextlib.suppress(OSError):
            found += [(f, 'codex') for f in os.scandir(CODEX / f'{day - timedelta(days=back):%Y/%m/%d}') if f.name.endswith('.jsonl')]
    out = []
    for f, engine in found:
        with contextlib.suppress(OSError):
            if clock - f.stat().st_mtime < (LONG if Path(f.path) in _books else FRESH):
                out.append((Path(f.path), engine))
    return out


def _book(path, engine):
    if path not in _books:
        _books[path] = Registro(path, engine)
    book = _books[path]
    with contextlib.suppress(OSError):
        book.read()
    return book


def _helpers(path, clock):
    """Los subagentes de una sesión de Claude que siguen trabajando: [(id, especialidad)]."""
    out = []
    with contextlib.suppress(OSError):
        for f in os.scandir(path.with_suffix('') / 'subagents'):
            if not f.name.endswith('.jsonl') or clock - f.stat().st_mtime > QUIET:
                continue
            book = _book(Path(f.path), 'claude')
            book.skip = False
            if book.now(clock) != 'trabaja':
                continue
            kind = ''
            with contextlib.suppress(OSError, ValueError):
                kind = str(json.loads(Path(f.path).with_suffix('.meta.json').read_text()).get('agentType') or '')
            out.append((f.name[6:-6], book.place() or KIND.get(kind.lower(), 'nuevo')))
    return out


def folder(cwd):
    path = Path(cwd or HOME)
    return 'Tu carpeta personal' if path == HOME else path.name or str(path)


def look(clock=None):
    """[{id, motor, desde, proyecto, carpeta, estado, sitio, dice, desde_cuando, equipo}], quien te espera primero."""
    clock = clock or time.time()
    rows, team = [], {}
    recent = _recent(clock)
    for path, engine in recent:
        book = _book(path, engine)
        state = book.now(clock)
        if not state:
            continue
        ident = path.stem if engine == 'claude' else path.stem[-36:]
        place = book.place()
        if book.boss:                                    # ayudante de Codex: va con su jefe
            if state != 'acabado':
                team.setdefault(book.boss, []).append((ident, place or 'nuevo'))
            continue
        helpers = _helpers(path, clock) if engine == 'claude' else []
        says = {'pregunta': 'Te ha hecho una pregunta', 'permiso': 'Parece que espera tu permiso', 'acabado': 'Ha terminado'}.get(state) or ('Tiene gente trabajando' if book.tool in TEAM and helpers else SAYS.get(place, 'Pensando'))
        rows.append({'id': ident, 'motor': engine, 'desde': book.who, 'proyecto': folder(book.cwd), 'carpeta': book.cwd, 'estado': state, 'sitio': place or 'plaza', 'dice': says,
                     'inicio': book.since, 'visto': book.last, 'equipo': helpers})
    for row in rows:
        row['equipo'] = (row['equipo'] + team.get(row['id'], []))[:8]
    keep = {p for p, _e in recent}
    for path in [p for p in _books if p not in keep and p.parent.name != 'subagents' or p.parent.name == 'subagents' and p.parent.parent.with_suffix('.jsonl') not in keep]:
        del _books[path]
    order = {'pregunta': 0, 'permiso': 0, 'trabaja': 1, 'acabado': 2}
    return sorted(rows, key=lambda r: (order[r['estado']], r['inicio']))[:8]


NAMES = {'claude': 'Claude', 'codex': 'ChatGPT'}


def title(row):
    return f"{NAMES[row['motor']]} en «{row['proyecto']}»"
