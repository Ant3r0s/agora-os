"""Modo reserva: qué hace Ágora cuando Claude y ChatGPT se quedan sin cuota.

Primero contesta lo que sabe sin IA; después, una IA gratuita si basta con hablar; y lo que necesita
manos de verdad espera en la cola y sigue solo cuando vuelve la cuota. Aquí no hay pantalla.
"""
import ast
import datetime
import json
import operator
import os
import re
import threading
import time
import urllib.request
import uuid
from pathlib import Path

import nimbo_agente as agente
import nimbo_permisos as policy
import nimbo_routing
import pedidos

CONFIG = pedidos.HOME / '.config/nimbo/reserva.json'
QUEUE = pedidos.HOME / '.local/state/nimbo/cola-reserva.json'
GRATIS = 50                                            # lo que da OpenRouter al día sin pagar
_lock = threading.RLock()


# ---------- cómo está la cosa ----------
def config():
    value = agente._read(CONFIG, {})
    return {'ahorro': False, 'gratis': True, **(value if isinstance(value, dict) else {})}


def configure(**changes):
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    policy._atomic(CONFIG, {**config(), **changes})


def _windows(engine):
    from importlib import import_module
    try:
        return (import_module('nimbo_cuotas_claude' if engine == 'claude' else 'nimbo_cuotas').read() or {}).get('windows', [])
    except Exception:                                  # sin datos de cuota no se da nada por agotado
        return []


def active():
    """Las dos IA agotadas, o el ahorro encendido a mano."""
    return bool(config()['ahorro']) or agente.spent('claude') and agente.spent('codex')


def back():
    """Cuándo vuelve la primera de las dos, en segundos de reloj; 0 si no se sabe o no falta nada."""
    ends = []
    for engine in ('claude', 'codex'):
        gone = [w.get('reset') or 0 for w in _windows(engine) if w.get('remaining', 100) <= 0 and (w.get('reset') or 0) > time.time()]
        if not gone:
            return 0
        ends.append(max(gone))
    return min(ends)


def moment(at):
    if not at:
        return ''
    t, now = time.localtime(at), time.localtime()
    clock = time.strftime('%H:%M', t)
    if t[:3] == now[:3]:
        return 'hoy a las ' + clock
    if t[:3] == time.localtime(time.time() + 86400)[:3]:
        return 'mañana a las ' + clock
    return time.strftime('el %d/%m a las ', t) + clock


# ---------- la cola ----------
def queue():
    with _lock:
        return [r for r in agente._read(QUEUE, []) if isinstance(r, dict) and r.get('id')]


def _save(rows):
    QUEUE.parent.mkdir(parents=True, exist_ok=True)
    policy._atomic(QUEUE, rows)


def add(slot, conv, text, files=(), context='', route=None, after=0):
    row = {'id': uuid.uuid4().hex[:10], 'slot': slot, 'conv': conv, 'text': text, 'files': [str(f) for f in files], 'context': context, 'route': route, 'after': after, 'at': time.time()}
    with _lock:
        rows = queue()
        if len(rows) >= 60:
            raise ValueError('La cola está llena: quita algo antes de añadir más.')
        _save(rows + [row])
    return row


def remove(ident):
    with _lock:
        _save([r for r in queue() if r['id'] != ident])


def due(now=None):
    """Lo primero que ya se puede lanzar. No lo quita: eso se hace al lanzarlo de verdad."""
    now = now or time.time()
    return next((r for r in queue() if r['after'] <= now), None)


def tonight(now=None):
    """Las dos de la madrugada que vienen."""
    now = datetime.datetime.fromtimestamp(now or time.time())
    at = now.replace(hour=2, minute=0, second=0, microsecond=0)
    return (at if at > now else at + datetime.timedelta(days=1)).timestamp()


# ---------- sin IA ----------
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.USub: operator.neg, ast.UAdd: operator.pos}


def sums(text):
    """Una cuenta escrita como se dice: «15 % de 80», «(12,5 + 3) x 4». None si no es una cuenta."""
    text = re.sub(r'(?i)^\W*(?:cu[aá]nto (?:es|son|da)|calcula(?:me)?)\s+', '', text.strip()).rstrip(' ?=.')
    text = re.sub(r'(?<=\d)\.(?=\d{3}(?!\d))', '', text).replace(',', '.')
    text = re.sub(r'(?i)(\d+(?:\.\d+)?)\s*%\s*de\s*', r'\1/100*', text)
    text = re.sub(r'(?<=[\d)])\s*[x×]\s*(?=[\d(])', '*', text).replace('÷', '/').replace('€', '')
    if len(text) > 120 or not re.fullmatch(r'[\d\s.+\-*/()]+', text) or not re.search(r'[+\-*/]', text) or '**' in text or '//' in text or re.fullmatch(r'\s*\d{1,4}[-/]\d{1,2}[-/]\d{1,4}\s*', text):        # una fecha no es una resta
        return None

    def walk(node):
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in OPS:
            return OPS[type(node.op)](walk(node.left), walk(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in OPS:
            return OPS[type(node.op)](walk(node.operand))
        raise ValueError
    try:
        value = walk(ast.parse(text, mode='eval').body)
    except ZeroDivisionError:
        return 'No se puede dividir entre cero.'
    except (ValueError, SyntaxError, RecursionError, OverflowError):
        return None
    return f'{value:,.4f}'.rstrip('0').rstrip('.').replace(',', ' ').replace('.', ',')


def find_files(words, limit=12, seconds=4):
    """Archivos tuyos cuyo nombre lleva todas esas palabras; los más recientes primero."""
    keys, found, until = [pedidos.plain(w) for w in words], [], time.monotonic() + seconds
    for base, dirs, names in os.walk(pedidos.HOME):
        dirs[:] = [d for d in dirs if not d.startswith('.') and d not in ('node_modules', '__pycache__', 'venv')]
        if time.monotonic() > until:
            break
        for name in names:
            low = pedidos.plain(name)
            if not name.startswith('.') and all(k in low for k in keys):
                path = os.path.join(base, name)
                try:
                    found.append((os.stat(path).st_mtime, path))
                except OSError:
                    pass
    return [p for _at, p in sorted(found, reverse=True)[:limit]]


_apps = {}


def apps():
    """{nombre sencillo: (id, nombre)} de lo que se puede abrir."""
    if not _apps:
        for folder in ('/usr/share/applications', pedidos.HOME / '.local/share/applications', '/var/lib/flatpak/exports/share/applications'):
            for path in Path(folder).glob('*.desktop'):
                try:
                    head = path.read_text(errors='replace').split('\n[', 1)[0]
                except OSError:
                    continue
                name = re.search(r'^Name\[es\]=(.+)$', head, re.M) or re.search(r'^Name=(.+)$', head, re.M)
                if name and not re.search(r'^(?:NoDisplay|Hidden)=true', head, re.M | re.I):
                    _apps[pedidos.plain(name[1])] = (path.stem, name[1])
    return _apps


def local(text, launch=None, cables=None):
    """Lo que Ágora contesta por sí misma, o None."""
    ask, low = ' '.join(text.split()), pedidos.plain(' '.join(text.split()))
    if (value := sums(ask)) is not None:
        return value if value.startswith('No') else f'**{value}**'
    if re.match(r'\W*(que hora es|que dia es|a que (dia|fecha) estamos)', low):
        days = ('lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo')
        return f"Son las {time.strftime('%H:%M')} del {days[time.localtime().tm_wday]} {time.strftime('%d/%m/%Y')}."
    if len(low) < 90 and re.search(r'\b(bateria|disco|memoria ram|ram|espacio libre)\b', low) and re.match(r'\W*(cuant|como (esta|va|anda)|que tal|estado|hay|queda|me queda)', low):
        import shutil

        import psutil
        power, disk, ram = psutil.sensors_battery(), shutil.disk_usage('/'), psutil.virtual_memory()
        rows = [f'- Disco: {disk.free / 1e9:.0f} GB libres de {disk.total / 1e9:.0f}', f'- Memoria: {ram.available / 1e9:.1f} GB libres de {ram.total / 1e9:.1f}']
        return '\n'.join(([f"- Batería: {power.percent:.0f} %{', enchufado' if power.power_plugged else ''}"] if power else []) + rows)
    if m := re.match(r'\W*(?:abre|abreme|lanza)\s+(?:el |la |los |las )?(.{2,40})$', low):
        want = m[1].strip(' .')
        hit = apps().get(want) or next((v for k, v in sorted(apps().items(), key=lambda r: len(r[0])) if want in k), None)
        if hit and launch:
            launch(*hit)
            return f'Abro {hit[1]}.'
    if cables and (m := re.match(r'\W*(?:ejecuta|lanza|pon en marcha|activa) (?:el cable |el )?(.{2,60})$', low)):
        if name := cables(m[1].strip(' .«»"')):
            return f'En marcha: {name}.'
    if m := re.match(r'\W*(?:busca|encuentra|localiza|donde (?:esta|tengo|puse|guarde))\s+(?:mi |mis |el |la |los |las |un |una )?(?:archivos? |ficheros? |documentos? |fotos? )?(?:de |del |que se llam[ae]n? |llamad[oa]s? )?(.{3,60})$', low):
        words = [w for w in re.findall(r'\w+', m[1]) if len(w) > 2 and w not in pedidos.SKIP][:5]
        rows = find_files(words) if words else []
        if rows:
            return 'He encontrado esto por el nombre:\n\n' + '\n'.join(f'- **{Path(p).name}** en {pedidos.short(Path(p).parent)}' for p in rows)
    if m := re.match(r'\W*(?:que sabes|que recuerdas|que hay) (?:de|del|sobre) (.{3,60})$', low):
        import nimbo_mapa
        rows = nimbo_mapa.ask(m[1].strip(' ?.'))
        if isinstance(rows, list) and rows:
            return 'En tu mapa hay esto:\n\n' + '\n'.join(f"- **{r['que']}** ({r['tipo'].lower()}{', ' + r['cuando'] if r['cuando'] else ''})" + (': ' + str(r['detalle'])[:140] if r['detalle'] else '') for r in rows)
    return None


# ---------- una IA gratuita, solo para hablar ----------
def used_today():
    value = config().get('uso') or ['', 0]
    return value[1] if value[0] == time.strftime('%Y-%m-%d') else 0


def talk_only(text, files=()):
    """Basta con hablar: no hay que mirar ni tocar nada del PC."""
    return not files and not nimbo_routing.needs_tools(text)


def free(messages, stop=lambda: False):
    """Trozos de respuesta de OpenRouter gratis. Solo viaja lo que hay en messages: ni archivos ni carpetas."""
    request = nimbo_routing.cloud_request(nimbo_routing.AUTO, {'messages': messages, 'max_tokens': 2500, 'temperature': .3, 'stream': True})
    configure(uso=[time.strftime('%Y-%m-%d'), used_today() + 1])
    with urllib.request.urlopen(request, timeout=90) as response:
        for line in response:
            if stop():
                return
            if not line.startswith(b'data:') or b'[DONE]' in line:
                continue
            data = json.loads(line[5:])
            if data.get('error'):
                raise ValueError('La IA gratuita no ha podido contestar')
            piece = ((data.get('choices') or [{}])[0].get('delta') or {}).get('content') or ''
            if piece:
                yield piece


def free_text(text, system='Responde en español, claro y breve.'):
    return ''.join(free([{'role': 'system', 'content': system}, {'role': 'user', 'content': text}])).strip()


class Turno(agente.Turn):
    """Un mensaje mientras no hay cuota. Por fuera es un turno como los demás."""
    LABEL = {**agente.Turn.LABEL, 'openrouter': 'IA gratuita', 'reserva': 'Ágora'}
    launch = cables = None

    def run(self):
        with agente._lock(self.conv['id'], block=False):
            return self.reserve()

    def heard(self):
        agente.note(self.conv['id'], 'tu', self.text, files=[str(f) for f in self.files])

    def later(self, why):
        """A la cola. En la conversación queda dicho; el mensaje se apunta cuando se lance."""
        add(self.conv['slot'], self.conv['id'], self.text, self.files, self.context, self.route)
        when = moment(back())
        self.say('aviso', f"En cola: «{' '.join(self.text.split())[:120]}». {why} Sigue solo {when or 'en cuanto haya cuota'}.")

    def reserve(self):
        self.conv = agente.load(self.conv['id'])
        self.halt.unlink(missing_ok=True)
        self.engine, ok = 'reserva', True
        if not self.conv['title']:
            self.conv['title'] = ' '.join(self.text.split())[:70] or 'Conversación'
        self.conv['last'] = time.time()
        agente.save(self.conv)
        self.board = agente.Board(self.conv, self.text, 'reserva')
        try:
            answer = None if self.files else local(self.text, self.launch, self.cables)
            if answer:
                self.heard()
                self.delta(answer)
            elif not talk_only(self.text, self.files):
                self.later('Esto necesita trabajar con tus archivos o tus programas.')
            elif not config()['gratis']:
                self.later('La IA gratuita está apagada.')
            else:
                self.engine, said = 'openrouter', [r for r in agente.transcript(self.conv['id']) if r['rol'] in ('tu', 'nimbo')][-8:]
                messages = [{'role': 'system', 'content': 'Eres Ágora, el asistente del PC de quien te escribe. Responde en español, claro y sin rodeos. Ahora mismo no puedes ver ni tocar su PC: no digas que has hecho nada en él.'}]
                messages += [{'role': 'user' if r['rol'] == 'tu' else 'assistant', 'content': r['text'][:3000]} for r in said] + [{'role': 'user', 'content': self.text}]
                try:
                    policy.require('nube', 'IA gratuita en modo reserva')
                    for piece in free(messages, self.stopped.is_set):
                        if not self.parts:
                            self.heard()
                        self.delta(piece)
                except Exception as error:
                    print('Ágora: IA gratuita', type(error).__name__, str(error)[:120], flush=True)
                if not self.parts and not self.stopped.is_set():
                    self.engine = 'reserva'
                    self.later('La IA gratuita no ha contestado.')
        except Exception:
            ok = False
            raise
        finally:
            answer = ''.join(self.parts).strip()
            self.flush()
            if self.stopped.is_set():
                self.say('aviso', 'Detenido por ti.')
            self.board.close(ok)
            self.emit({'t': 'fin', 'ok': ok, 'text': answer})
        return answer


def rescue(turn, error):
    """Las dos se han agotado a mitad de trabajo: se apunta para seguir donde se quedó. Devuelve si lo ha hecho."""
    if not agente.limit_reached(error) or not (agente.spent('claude') and agente.spent('codex')):
        return False
    add(turn.conv['slot'], turn.conv['id'], 'Continúa mi última petición desde donde se quedó. Comprueba antes qué está ya hecho.', (), turn.context, turn.route)
    return True
