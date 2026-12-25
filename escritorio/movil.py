"""El móvil como mando de Ágora, dentro de tu wifi. Apagado de fábrica.

La clave viaja en el QR y nunca por la red: cada petición va firmada (HMAC-SHA256), con hora y de un solo uso.
El contenido no va cifrado, así que es para una wifi de confianza. Solo hay acciones de una lista cerrada.
"""
import hashlib
import hmac
import ipaddress
import json
import re
import secrets
import socket
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

from PyQt6.QtCore import QObject, pyqtSignal

import nimbo_agente as agente
import nimbo_buzon as buzon
import nimbo_juegos as juegos
import nimbo_permisos as files
import nimbo_routing
import nimbo_sofa as sofa
import paloma
import vitral_ciudad as vidrio

PORT = 17850
CONFIG = Path.home() / '.config/nimbo/movil.json'
PAGE = Path(__file__).with_name('movil.html')
SINK, KWIN = '@DEFAULT_AUDIO_SINK@', ('qdbus6', 'org.kde.kglobalaccel', '/component/kwin', 'org.kde.kglobalaccel.Component.invokeShortcut')
BUTTONS = {
    'anterior': ('playerctl', 'previous'), 'pausa': ('playerctl', 'play-pause'), 'siguiente': ('playerctl', 'next'), 'atras10': ('playerctl', 'position', '10-'), 'adelante10': ('playerctl', 'position', '10+'),
    'mas': ('wpctl', 'set-volume', '-l', '1', SINK, '5%+'), 'menos': ('wpctl', 'set-volume', SINK, '5%-'), 'mudo': ('wpctl', 'set-mute', SINK, 'toggle'),
    'brillo+': ('brightnessctl', 'set', '+10%'), 'brillo-': ('brightnessctl', 'set', '10%-'), 'bloquear': ('loginctl', 'lock-session'),
    'vista': (*KWIN, 'Overview'), 'maximizar': (*KWIN, 'Window Maximize'), 'minimizar': (*KWIN, 'Window Minimize'), 'completa': (*KWIN, 'Window Fullscreen'), 'cambiar': (*KWIN, 'Walk Through Windows'),
    'mesa-': (*KWIN, 'Switch One Desktop to the Left'), 'mesa+': (*KWIN, 'Switch One Desktop to the Right')}
CONTEXT = (('media', 'Suena ahora', ('anterior', 'atras10', 'pausa', 'adelante10', 'siguiente')), ('web', 'Navegando', ('completa', 'cambiar', 'vista')), ('app', 'Ventana', ('maximizar', 'minimizar', 'cambiar', 'vista')))


# a qué edificio va cada cosa que lanzas desde el móvil, si no apuntas a ninguno
KINDS = (('ilustrador', ('.jpg', '.jpeg', '.png', '.webp', '.gif', '.svg', '.heic')), ('media', buzon.VIDEO), ('research', ('.pdf', '.epub')), ('redactor', ('.doc', '.docx', '.odt', '.txt', '.md', '.rtf')),
         ('datos', ('.csv', '.xls', '.xlsx', '.ods', '.json')), ('forge', ('.py', '.js', '.html', '.css', '.zip')))


def building(name):
    end = Path(name).suffix.lower()
    return next((k for k, ends in KINDS if end in ends), 'files')


def page():
    """La página del mando, con los iconos de vidrio de la barra puestos en su sitio."""
    return re.sub(r'<!--icono:(\w+)-->', lambda m: vidrio.svg(m[1]).replace('<svg ', '<svg aria-hidden="true" ', 1), PAGE.read_text()).encode()


def key(new=False):
    try:
        value = '' if new else json.loads(CONFIG.read_text())['clave']
    except (OSError, ValueError, KeyError, TypeError):
        value = ''
    if len(value) < 26:
        value = secrets.token_hex(16)
        files._atomic(CONFIG, {'clave': value})
    return value


def address():
    """La dirección de este PC en la red local."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(('192.0.2.1', 9))          # no envía nada: solo elige la interfaz
            ip = probe.getsockname()[0]
        except OSError:
            return ''
    return ip if ipaddress.ip_address(ip).is_private and not ip.startswith('127.') else ''


def sign(secret, stamp, nonce, body):
    return hmac.new(secret.encode(), f'{stamp}.{nonce}.{body}'.encode(), hashlib.sha256).hexdigest()


class Gatekeeper:
    def __init__(self, secret):
        self.secret, self.used, self.bad, self.lock = secret, {}, [], threading.Lock()

    def check(self, stamp, nonce, body, signature, now=None):
        now = now or time.time()
        with self.lock:
            self.bad = [t for t in self.bad if now - t < 60]
            if len(self.bad) >= 15:
                return False
            try:
                fresh = abs(now - int(stamp)) < 120
            except (TypeError, ValueError):
                fresh = False
            good = fresh and 8 <= len(str(nonce)) <= 64 and nonce not in self.used and hmac.compare_digest(sign(self.secret, stamp, nonce, body), str(signature))
            if not good:
                self.bad.append(now)
                return False
            self.used = {n: t for n, t in self.used.items() if now - t < 300}
            self.used[nonce] = now
            return True


class Remote(QObject):
    ask = pyqtSignal(object)          # del hilo del servidor al de la interfaz

    def __init__(self, hub):
        super().__init__()
        self.hub, self.server, self.pictures, self.app, self.app_at = hub, None, {}, '', 0.0
        self.host, self.phones, self.gate, self._mouse = '', {}, None, None
        self.ask.connect(lambda job: job())

    @property
    def url(self):
        return f'http://{self.host}:{PORT}/#{key()}' if self.server else ''

    def start(self):
        if self.server:
            return self.url
        self.host = address()
        if not self.host:
            raise RuntimeError('No estás en una red local. Conéctate a tu wifi.')
        remote, self.gate = self, Gatekeeper(key())

        class Handler(BaseHTTPRequestHandler):
            server_version, sys_version, timeout = 'Ágora', '', 15

            def log_message(self, *_):
                pass

            def reply(self, code, body, kind='application/json; charset=utf-8'):
                self.send_response(code)
                for name, value in (('Content-Type', kind), ('Content-Length', len(body)), ('Cache-Control', 'no-store'), ('X-Content-Type-Options', 'nosniff'), ('Referrer-Policy', 'no-referrer'),
                                    ('Content-Security-Policy', "default-src 'none'; img-src 'self' blob:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")):
                    self.send_header(name, str(value))
                self.end_headers()
                self.wfile.write(body)

            def outsider(self):
                """Solo la red local y solo por su dirección: corta webs que intenten colarse por el navegador."""
                try:
                    private = ipaddress.ip_address(self.client_address[0]).is_private
                except ValueError:
                    private = False
                origin = self.headers.get('Origin')
                return not private or self.headers.get('Host') != f'{remote.host}:{PORT}' or origin not in (None, f'http://{remote.host}:{PORT}')

            def do_GET(self):
                if self.outsider():
                    return self.reply(403, b'{}')
                if self.path == '/':
                    return self.reply(200, page(), 'text/html; charset=utf-8')
                return self.reply(404, b'{}')

            def upload(self, size):
                """La firma cubre nombre y huella, y se comprueba antes de leer el archivo."""
                name, mark = unquote(self.headers.get('X-Nombre') or '')[:200], self.headers.get('X-Huella') or ''
                if self.outsider() or not 0 < size <= buzon.LIMIT:
                    return self.reply(403, '{"error":"El archivo pasa de 60 MB"}'.encode())
                if not remote.gate.check(self.headers.get('X-Hora'), self.headers.get('X-Uso') or '', name + '.' + mark, self.headers.get('X-Firma')):
                    return self.reply(401, '{"error":"Vuelve a escanear el QR de Ágora"}'.encode())
                data = self.rfile.read(size)
                if len(data) != size or hashlib.sha256(data).hexdigest() != mark:
                    return self.reply(400, '{"error":"El archivo ha llegado dañado"}'.encode())
                path = buzon.keep(name, data)
                return self.reply(200, json.dumps({'ok': True, 'nombre': path.name, 'video': path.suffix.lower() in buzon.VIDEO}, ensure_ascii=False).encode())

            def do_POST(self):
                try:
                    size = int(self.headers.get('Content-Length') or 0)
                    if self.path == '/subir':
                        return self.upload(size)
                    if self.outsider() or not 0 < size < 20000:
                        return self.reply(403, b'{}')
                    body = self.rfile.read(size).decode()
                    if not remote.gate.check(self.headers.get('X-Hora'), self.headers.get('X-Uso') or '', body, self.headers.get('X-Firma')):
                        return self.reply(401, '{"error":"Vuelve a escanear el QR de Ágora"}'.encode())
                    data = json.loads(body)
                    remote.seen(self.client_address[0])
                    if self.path == '/ciudad':
                        return self.reply(200, remote.draw_city(str(data.get('hora'))), 'image/jpeg')
                    if self.path == '/bicho':
                        return self.reply(200, remote.dress(), 'image/png')
                    if self.path == '/bajar':
                        return self.reply(200, paloma.piece(data['id'], data['desde']), 'application/octet-stream')
                    answer = remote.act(str(data.get('que')), data)
                    return self.reply(200, json.dumps(answer, ensure_ascii=False).encode())
                except (ValueError, RuntimeError, KeyError, TypeError, OSError, subprocess.SubprocessError) as error:
                    return self.reply(400, json.dumps({'error': str(error)[:200] or 'No se pudo'}, ensure_ascii=False).encode())
        try:
            self.server = ThreadingHTTPServer((self.host, PORT), Handler)
        except OSError as error:
            raise RuntimeError('No pude abrir el mando: ' + str(error)[:120]) from None
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return self.url

    def stop(self):
        server, self.server = self.server, None
        if server:
            threading.Thread(target=lambda: (server.shutdown(), server.server_close()), daemon=True).start()
        self.phones.clear()
        if self._mouse:
            self._mouse.stop()

    def unlink(self):
        """Clave nueva: los móviles vinculados dejan de valer."""
        secret = key(True)
        if self.gate:
            self.gate = Gatekeeper(secret)
        self.phones.clear()

    def seen(self, ip):
        """Apunta que hay un móvil mirando: así los habitantes saben si pueden escaparse."""
        now, before = time.time(), max(self.phones.values(), default=0)
        self.phones[ip] = now
        if now - getattr(self, 'told', 0) > 4 or now - before > 15:
            self.told = now
            files._atomic(juegos.PHONE, {'at': now})

    def main(self, work):
        """Ejecuta algo en el hilo de la interfaz y espera su resultado."""
        done, box = threading.Event(), []

        def job():
            try:
                box.append((True, work()))
            except Exception as error:
                box.append((False, error))
            done.set()
        self.ask.emit(job)
        if not done.wait(8):
            raise RuntimeError('Ágora está ocupado')
        if not box[0][0]:
            raise RuntimeError(str(box[0][1])[:200])
        return box[0][1]

    def draw_city(self, hour):
        """La ciudad del escritorio a esa hora. Se pide una vez: lo que se mueve lo pinta el móvil."""
        if hour not in vidrio.HOURS:
            raise ValueError('Esa hora no existe')
        if hour not in self.pictures:
            import postal
            self.pictures = {hour: postal.backdrop(hour)}
        return self.pictures[hour]

    @staticmethod
    def dress():
        """El vecino que está de visita, dibujado con la piel que lleve puesta."""
        import habitantes_vidrio
        import nimbo_vestuario
        row = juegos.away()
        if not row:
            raise ValueError('Ya no hay nadie de visita')
        name = row['nombre']
        home = nimbo_vestuario.PEOPLE.get(name, ('', '', 'hq'))[2]
        return habitantes_vidrio.strip(row['tipo'], row['color'], nimbo_vestuario.wearing(name), home)

    def buildings(self):
        import pedidos
        return [{'id': a['id'], 'nombre': a['lugar'], 'quien': a['n'], 'hace': a['hace'], 'color': a['col'], 'x': round(a['x']), 'y': round(a['y']), 'h': round(vidrio.site('ciudad', a['id'])['h']),
                 'ideas': [e for e in pedidos.examples(a['id'])][:4]} for a in vidrio.AG]

    def context(self):
        now = time.monotonic()
        if now - self.app_at > 3:
            self.app_at = now
            try:
                from bridge import run
                self.app = str(run("const w=workspace.activeWindow;return w?String(w.resourceClass||''):'';")).casefold()
            except Exception:
                self.app = ''
        media = self.hub.state.get('media') or {}
        found = []
        for kind, title, names in CONTEXT:
            if kind == 'media' and media.get('status') in ('Playing', 'Paused') or kind == 'web' and any(b in self.app for b in ('chrom', 'firefox', 'brave', 'vivaldi')) \
                    or kind == 'app' and self.app and not found:
                found.append({'titulo': (media.get('title') or title) if kind == 'media' else title, 'botones': names, 'suena': media.get('status') == 'Playing' if kind == 'media' else None})
        return found

    def act(self, what, data):
        if what == 'estado':
            from iconos import working
            state = self.hub.state
            left = {}
            for name, source in (('codex', 'codex_limits'), ('claude', 'claude_limits')):
                left[name] = next((w['remaining'] for w in (state.get(source) or {}).get('windows', []) if w.get('minutes') == 300), None)
            asks = agente.questions()
            import ia_local
            import vitral
            hour = vitral.hour()
            return {'motor': 'claude' if str(self.hub.route).startswith('claude') else self.hub.route if self.hub.route in ('codex', 'local') else 'otro', 'queda': left, 'contexto': self.context(),
                    'hora': hour, 'oscuro': vidrio.HOURS[hour]['dark'], 'reserva': bool(self.hub.dark), 'local': bool(ia_local.motor.ready()),
                    'encendidos': {k: str(v)[:120] for k, v in self.hub.city_work(state).items() if k in vidrio.BY_ID},
                    'paquetes': [{k: r[k] for k in ('id', 'nombre', 'peso')} for r in paloma.waiting() if not r['hecho']],
                    'trabajo': [{k: r.get(k, '') for k in ('name', 'text', 'state', 'role')} for r in working(state.get('conversaciones') or [], state.get('encargos') or [], asks)][:8],
                    'preguntas': [{k: q[k] for k in ('id', 'text', 'detail', 'options')} for q in asks], 'ram': round(state.get('sample', {}).get('mem', 0)), 'cpu': round(state.get('sample', {}).get('cpu', 0)),
                    'tiempo': (state.get('weather') or {}).get('temp')}
        if what == 'responder':
            return {'ok': agente.answer_question(str(data['id']), str(data['valor']))}
        if what == 'boton':
            name = str(data['cual'])
            if name not in BUTTONS:
                raise ValueError('Ese botón no existe')
            done = subprocess.run(BUTTONS[name], capture_output=True, text=True, timeout=6)
            if done.returncode:
                raise RuntimeError('El PC no pudo hacerlo')
            return {'ok': True}
        if what == 'motor':
            if data['cual'] not in ('codex', 'claude', 'local'):
                raise ValueError('Motor no disponible')
            self.main(lambda: self.hub.windows[0].choose_brain(data['cual']))
            return {'ok': True}
        if what == 'ciudad':
            return {'edificios': self.buildings(), 'ancho': vidrio.WW, 'alto': vidrio.WH}
        if what == 'pedir':
            return self.order(str(data.get('edificio') or ''), str(data.get('texto') or ''), str(data.get('nombre') or ''))
        if what == 'lanzar':
            name = buzon.find(data['nombre']).name
            place = data.get('edificio') if data.get('edificio') in vidrio.BY_ID else building(name)
            self.main(lambda: self.hub.land(place))
            return {'ok': True, 'edificio': place, 'nombre': vidrio.BY_ID[place]['lugar']}
        if what == 'llamar':
            import nimbo_extras
            if not nimbo_extras.on('habitantes'):
                raise ValueError('Los vecinos están en casa. Enciéndelos en el PC: clic derecho en Ciudad.')
            juegos.call()
            return {'ok': True}
        if what == 'entregado':
            paloma.forget(str(data['id']))
            return {'ok': True}
        if what == 'charla':
            conv = agente.current('centro')
            rows = [r for r in agente.transcript(conv['id'], 60) if r['rol'] in ('tu', 'nimbo', 'aviso', 'cambios', 'relevo')][-14:]
            return {'titulo': conv.get('title') or 'Conversación nueva', 'filas': [{'rol': r['rol'], 'text': r['text'][:4000]} for r in rows],
                    'trabajando': next((r['last'] for r in agente.live() if r['id'] == conv['id'] and r['status'] == 'ejecutando'), ''),
                    'dice': next((r.get('dice', '') for r in agente.live() if r['id'] == conv['id'] and r['status'] == 'ejecutando'), '')}
        if what == 'mensaje':
            text = str(data['texto']).strip()
            if not 1 <= len(text) <= 4000:
                raise ValueError('Escribe algo')
            if not nimbo_routing.full_session(self.hub.route):
                raise ValueError('Elige Claude, ChatGPT o la IA local')
            self.main(lambda: self.hub.sesion('centro').send(text))
            return {'ok': True}
        if what == 'parar':
            self.main(lambda: self.hub.sesion('centro').stop())
            return {'ok': True}
        if what == 'sofa_buscar':
            url = str(data['texto']).strip()
            if sofa.video(url):
                return {'filas': [{'id': sofa.video(url), 'titulo': 'Este enlace', 'canal': 'YouTube', 'dura': ''}]}
            return {'filas': sofa.search(url)}
        if what == 'sofa_poner':
            if not sofa.video('https://youtu.be/' + str(data['id'])):
                raise ValueError('Ese vídeo no vale')
            return {'ok': sofa.play(str(data['id']), str(data.get('titulo', ''))[:140])}
        if what == 'sofa_boton':
            return {'ok': sofa.press(str(data['cual']))}
        if what == 'sofa':
            return {'ahora': sofa.status(), 'falta': sofa.missing()}
        if what == 'raton':
            if self._mouse is None:
                from nimbo_raton import Mouse
                self._mouse = Mouse()
            return {'ok': self._mouse.do(data['gestos'])}
        if what == 'fuga':
            row = juegos.away()
            if data.get('vuelve'):
                juegos.come_back()
                row = {}
            return {'quien': {k: row[k] for k in ('nombre', 'tipo', 'color')} if row else None}
        if what == 'ticket':
            import nimbo_recuerdos
            import nimbo_tickets
            if nimbo_recuerdos.missing():
                raise ValueError('Falta el lector de texto en el PC: ' + nimbo_recuerdos.missing())
            return {**nimbo_tickets.read(buzon.find(data['nombre'])), 'categorias': [*nimbo_tickets.CATS, 'Otros']}
        if what == 'ticket_guardar':
            import nimbo_tickets
            photo = buzon.find(data['nombre'])
            nimbo_tickets.add(str(data['fecha']), str(data['sitio']), str(data['importe']), str(data.get('categoria')), '', photo)
            return {'ok': True}
        if what == 'especialistas':
            from nimbo_equipo import TEAM
            return {'filas': [[slot, role.title if len(role.title) < 4 else role.title.capitalize()] for slot, role in TEAM.items() if slot != 'nuevo']}
        if what == 'enlace':
            return self.deliver(str(data['destino']), str(data.get('texto', '')), url=buzon.link(data['url']))
        if what == 'archivo':
            return self.deliver(str(data['destino']), str(data.get('texto', '')), path=buzon.find(data['nombre']))
        raise ValueError('Acción no disponible')

    def order(self, place, text, name=''):
        """Un pedido desde la ciudad del móvil: a ese edificio, o al que mejor le vaya."""
        text = text.strip()
        if not 1 <= len(text) <= 4000:
            raise ValueError('Escribe qué quieres')
        if not nimbo_routing.full_session(self.hub.route):
            raise ValueError('Elige Claude, ChatGPT o la IA local')
        found = vidrio.BY_ID.get(place) or vidrio.specialist_for(text)
        slot, files = found['id'] if found else 'centro', [buzon.find(name)] if name else []

        def go():
            self.hub.sesion(slot).send(text, files)
            if found:
                self.hub.land(slot)
        self.main(go)
        return {'ok': True, 'edificio': slot if found else '', 'nombre': found['lugar'] if found else 'Ágora'}

    def deliver(self, to, text, url='', path=None):
        """Un enlace o un archivo del buzón: a la tele, al navegador o a un especialista."""
        from nimbo_equipo import TEAM
        if to == 'tele':
            return {'ok': sofa.play(url or str(path), '' if url else path.name)}
        if to == 'abrir' and url:
            self.main(lambda: self.hub.bridge.OpenWeb(url))
            return {'ok': True}
        if to != 'centro' and to not in TEAM:
            raise ValueError('Ese destino no existe')
        if not nimbo_routing.full_session(self.hub.route):
            raise ValueError('Elige Claude, ChatGPT o la IA local')
        words = text.strip()[:3000] or 'Mira esto que te mando desde el móvil y dime qué ves útil.'
        self.main(lambda: self.hub.sesion(to).send(words + ('\n\nEnlace: ' + url if url else ''), [path] if path else []))
        return {'ok': True}
