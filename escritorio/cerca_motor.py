"""Compartir cerca: archivos entre equipos de la misma red, sin nube ni cuentas. Habla el protocolo de LocalSend 2, que es libre.

Solo escucha mientras la ventana está abierta, solo atiende a la red de casa y no guarda nada que no hayas aceptado.
"""
import contextlib
import hashlib
import http.client
import ipaddress
import json
import mimetypes
import os
import re
import secrets
import shutil
import socket
import ssl
import subprocess
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

HOME = Path.home()
CONF = HOME / '.config/nimbo/cerca'
PORT, GROUP, API = 53317, '224.0.0.167', '/api/localsend/v2/'
MOST_FILES, MOST_ASK, PIECE = 2000, 2 << 20, 256 << 10
KINDS = {'mobile': 'Móvil', 'desktop': 'Ordenador', 'web': 'Navegador', 'headless': 'Equipo', 'server': 'Servidor'}


class Problema(ValueError):
    """Algo que se le puede decir a la persona tal cual."""


def size(n):
    for unit in ('B', 'KB', 'MB', 'GB'):
        if n < 1000 or unit == 'GB':
            return (f'{n:.0f}' if unit in ('B', 'KB') or n >= 100 else f'{n:.1f}'.replace('.', ',')) + ' ' + unit
        n /= 1000
    return ''


# ---------- quién soy ----------
def alias(new=None):
    """El nombre con el que te ven. No se usa el tuyo ni el del equipo salvo que lo escribas."""
    path = CONF / 'nombre'
    if new is not None:
        CONF.mkdir(parents=True, exist_ok=True)
        path.write_text(' '.join(new.split())[:40] or 'Ágora')
    try:
        return path.read_text().strip() or 'Ágora'
    except OSError:
        return 'Ágora'


def identity():
    """(certificado, llave, huella). Se hacen una vez, aquí; la llave no sale."""
    cert, key = CONF / 'cert.pem', CONF / 'llave.pem'
    if not cert.exists() or not key.exists():
        from datetime import UTC, datetime, timedelta

        from cryptography import x509
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import rsa
        CONF.mkdir(parents=True, exist_ok=True)
        CONF.chmod(0o700)
        k, name = rsa.generate_private_key(public_exponent=65537, key_size=2048), x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, 'LocalSend User')])
        now = datetime.now(UTC)
        c = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(k.public_key()).serial_number(x509.random_serial_number())
             .not_valid_before(now - timedelta(days=1)).not_valid_after(now + timedelta(days=3650)).sign(k, hashes.SHA256()))
        with open(os.open(key, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), 'wb') as f:
            f.write(k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
        cert.write_bytes(c.public_bytes(serialization.Encoding.PEM))
    return str(cert), str(key), hashlib.sha256(ssl.PEM_cert_to_DER_cert(cert.read_text())).hexdigest().upper()


def network():
    """(mi dirección, la red) por la que se sale, o None. No manda nada: solo pregunta a la tabla de rutas."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect((GROUP, PORT))
            mine = s.getsockname()[0]
        rows = json.loads(subprocess.run(['ip', '-j', '-4', 'addr'], capture_output=True, text=True, timeout=4).stdout)
        bits = next(a['prefixlen'] for r in rows for a in r.get('addr_info', []) if a.get('local') == mine)
    except (OSError, ValueError, StopIteration, subprocess.SubprocessError):
        return None
    net = ipaddress.ip_network(f'{mine}/{bits}', strict=False)
    return (mine, net) if net.is_private and not net.is_loopback else None


def near(address):
    """¿Es de una red de casa? A nadie de internet se le contesta."""
    try:
        ip = ipaddress.ip_address(address.removeprefix('::ffff:'))
    except ValueError:
        return False
    return ip.is_private and not ip.is_unspecified


def wall():
    """La orden que abre el puerto solo a tu red, si hay un cortafuegos puesto que lo cierre; si no, ''."""
    try:
        if not re.search(r'^ENABLED=yes', Path('/etc/ufw/ufw.conf').read_text(), re.M):
            return ''
    except OSError:
        return ''
    net = network()
    return f'sudo ufw allow from {net[1] if net else "192.168.0.0/16"} to any port {PORT}' if not (CONF / 'abierto').exists() else ''


def opened():
    """Alguien ha entrado: el cortafuegos deja pasar."""
    with contextlib.suppress(OSError):
        CONF.mkdir(parents=True, exist_ok=True)
        (CONF / 'abierto').touch()


def tidy_info(row, ip):
    """Lo que cuenta otro equipo de sí mismo, recortado y sin sorpresas."""
    if not isinstance(row, dict):
        raise ValueError
    port = int(row.get('port') or PORT)
    clean = lambda t, n: ' '.join(''.join(c if c.isprintable() else ' ' for c in str(t or '')).split())[:n]
    return {'nombre': clean(row.get('alias'), 40) or 'Sin nombre', 'modelo': clean(row.get('deviceModel'), 40), 'clase': KINDS.get(row.get('deviceType'), 'Equipo'), 'huella': re.sub(r'[^\w-]', '', str(row.get('fingerprint') or ''))[:128],
            'ip': ip, 'puerto': port if 0 < port < 65536 else PORT, 'https': row.get('protocol', 'https') != 'http', 'at': time.time()}


# ---------- guardar ----------
def safe_path(name):
    """La ruta que propone el otro, dentro de tu carpeta y de ningún otro sitio."""
    parts = []
    for part in re.split(r'[\\/]+', str(name)):
        part = ''.join(c for c in part if c.isprintable()).strip().strip('.' if set(part) <= {'.'} else '')
        if part and part not in ('.', '..'):
            stem, dot, end = part.rpartition('.')
            while len(part.encode()) > 200:
                stem = stem[:-1] if dot else ''
                part = stem + dot + end if stem else part[:len(part) - 1]
            parts.append(part)
    return Path(*parts[-6:]) if parts else Path('archivo')


def free_name(path):
    k, new = 2, path
    while new.exists() or new.with_name(new.name + '.llega').exists():
        new, k = path.with_name(f'{path.stem} ({k}){path.suffix}'), k + 1
    return new


def folder():
    with contextlib.suppress(OSError, subprocess.SubprocessError):
        at = Path(subprocess.run(['xdg-user-dir', 'DOWNLOAD'], capture_output=True, text=True, timeout=3).stdout.strip())
        if at.is_dir() and at != HOME:
            return at
    return HOME / 'Descargas'


def tidy_files(rows):
    """{id: {nombre, tamano, tipo, texto, sha}} de lo que quieren mandar."""
    if not isinstance(rows, dict) or not rows or len(rows) > MOST_FILES:
        raise ValueError
    out = {}
    for ident, r in rows.items():
        big = int(r['size'])
        if big < 0:
            raise ValueError
        out[str(ident)[:200]] = {'nombre': str(safe_path(r.get('fileName') or 'archivo')), 'tamano': big, 'tipo': str(r.get('fileType') or '')[:100], 'texto': str(r.get('preview') or '')[:20000], 'sha': str(r.get('sha256') or '').lower()}
    return out


# ---------- recibir ----------
class Taller(BaseHTTPRequestHandler):
    protocol_version, server_version, sys_version, timeout = 'HTTP/1.1', 'Agora', '', 30

    def log_message(self, *_):
        pass

    def answer(self, code, body=None):
        data = json.dumps(body).encode() if body is not None else b''
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        if code >= 300:
            self.send_header('Connection', 'close')
            self.close_connection = True
        self.end_headers()
        self.wfile.write(data)
        if code >= 300:                                  # lo que aún venga de camino se recoge: si no, el otro ve un corte y no la respuesta
            with contextlib.suppress(OSError, ValueError):
                self.wfile.flush()
                self.connection.settimeout(.4)
                for _ in range(16):
                    if not self.rfile.read1(65536):
                        break

    def ip(self):
        return self.client_address[0].removeprefix('::ffff:')

    def body(self):
        n = int(self.headers.get('Content-Length') or 0)
        if not 0 <= n <= MOST_ASK:
            raise ValueError
        return json.loads(self.rfile.read(n) or b'{}')

    def do_GET(self):
        if urlsplit(self.path).path in (API + 'info', '/api/localsend/v1/info'):
            return self.answer(200, self.server.post.about())
        return self.answer(404, {'message': 'No'})

    def do_POST(self):
        path, post = urlsplit(self.path), self.server.post
        asked = {k: v[0] for k, v in parse_qs(path.query).items()}
        try:
            if path.path == API + 'register':
                post.met(self.body(), self.ip(), True)
                return self.answer(200, post.about())
            if path.path == API + 'prepare-upload':
                return self.answer(*post.asked(self.body(), self.ip()))
            if path.path == API + 'upload':
                return self.answer(*post.take(asked, self.ip(), self.rfile, self.headers))
            if path.path == API + 'cancel':
                return self.answer(*post.dropped(asked.get('sessionId', ''), self.ip()))
        except (ValueError, KeyError, TypeError, AttributeError):
            return self.answer(400, {'message': 'No lo entiendo'})
        return self.answer(404, {'message': 'No'})


class Servidor(ThreadingHTTPServer):
    daemon_threads, allow_reuse_address, request_queue_size = True, True, 32

    def __init__(self, post, port, context):
        self.post, self.context, self.busy = post, context, threading.BoundedSemaphore(24)
        super().__init__(('0.0.0.0', port), Taller)

    def verify_request(self, _request, client):
        return near(client[0])

    def process_request(self, request, client):
        if not self.busy.acquire(blocking=False):
            return self.shutdown_request(request)
        return super().process_request(request, client)

    def process_request_thread(self, request, client):
        try:
            request.settimeout(12)                       # el saludo cifrado va en el hilo de cada uno: quien no salude no para a los demás
            with self.context.wrap_socket(request, server_side=True) as safe:
                request = safe
                safe.settimeout(30)
                self.finish_request(safe, client)
        except (OSError, ssl.SSLError, ValueError):
            pass
        finally:
            with contextlib.suppress(OSError):
                request.close()
            self.busy.release()

    def handle_error(self, *_):
        pass


class Puesto:
    """Este equipo en la red. say(qué, datos) se llama desde otros hilos: 'equipos', 'pide', 'texto', 'avance', 'llegado', 'parado'."""

    def __init__(self, say=lambda what, data: None, port=PORT, where=None):
        self.say, self.port, self.where = say, port, where
        self.cert, self.key, self.print_ = identity()
        self.people, self.lock, self.ask, self.now, self.web, self.air, self.alive = {}, threading.Lock(), None, None, None, None, False

    def about(self, announce=None):
        row = {'alias': alias(), 'version': '2.1', 'deviceModel': 'Linux', 'deviceType': 'desktop', 'fingerprint': self.print_, 'port': self.port, 'protocol': 'https', 'download': False}
        return row if announce is None else {**row, 'announce': announce}

    # ----- abrir y cerrar -----
    def open(self):
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        context.load_cert_chain(self.cert, self.key)
        try:
            self.web = Servidor(self, self.port, context)
        except OSError as error:
            raise Problema('Otro programa está usando ya el sitio de compartir. ¿Tienes LocalSend abierto?') from error
        self.alive = True
        threading.Thread(target=self.web.serve_forever, kwargs={'poll_interval': .4}, daemon=True).start()
        threading.Thread(target=self.listen, daemon=True).start()

    def close(self):
        self.alive = False
        if self.ask:
            self.ask['dicho'] = False
            self.ask['listo'].set()
        if self.now:
            self.now['parado'] = True
        if self.web:
            self.web.shutdown()
            self.web.server_close()
            self.web = None
        if self.air:
            self.air.close()

    # ----- verse -----
    def listen(self):
        """Los que se anuncian en la red."""
        net = network()
        try:
            self.air = s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind(('', PORT))
            s.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, socket.inet_aton(GROUP) + socket.inet_aton(net[0] if net else '0.0.0.0'))
        except OSError:
            return
        while self.alive:
            try:
                data, client = s.recvfrom(4096)
                row = json.loads(data)
                if near(client[0]) and self.met(row, client[0], True) and (row.get('announce') or row.get('announcement')):
                    threading.Thread(target=self.greet, args=(client[0], row), daemon=True).start()
            except OSError:
                return
            except (ValueError, TypeError, AttributeError):
                continue

    def met(self, row, ip, came=False):
        """Apunta a otro equipo. Devuelve si no soy yo."""
        who = tidy_info(row, ip)
        if not who['huella'] or who['huella'].upper() == self.print_:
            return False
        if came:
            opened()
        with self.lock:
            if len(self.people) > 60 and who['huella'] not in self.people:
                return False
            fresh = who['huella'] not in self.people
            self.people[who['huella']] = who
        if fresh:
            self.say('equipos', self.seen())
        return True

    def seen(self):
        with self.lock:
            return sorted(self.people.values(), key=lambda p: p['nombre'].casefold())

    def greet(self, ip, row):
        with contextlib.suppress(OSError, ValueError, TypeError, http.client.HTTPException):
            self.call(tidy_info(row, ip), 'register', self.about(), timeout=3)

    def shout(self):
        net = network()
        if not net:
            return
        with contextlib.suppress(OSError), socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)
            s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(net[0]))
            s.sendto(json.dumps(self.about(True)).encode(), (GROUP, PORT))

    def look(self):
        """Busca: se anuncia y, por si el cortafuegos tapa las respuestas, saluda uno a uno a los de tu red. Tarda unos segundos."""
        self.shout()
        net = network()
        if not net:
            raise Problema('No estás en ninguna red. Conéctate a la misma wifi que el otro equipo.')
        room = net[1] if net[1].num_addresses <= 256 else ipaddress.ip_network(f'{net[0]}/24', strict=False)

        def knock(ip):
            if not self.alive:
                return
            with contextlib.suppress(OSError):
                socket.create_connection((ip, PORT), .7).close()
                for safe in (True, False):
                    with contextlib.suppress(OSError, ValueError, TypeError, http.client.HTTPException):
                        said, print_ = self.call({'ip': ip, 'puerto': PORT, 'https': safe, 'huella': ''}, 'register', self.about(), timeout=3)
                        if safe and str(said.get('fingerprint', '')).upper() != print_:
                            return                       # dice ser quien no es
                        self.met({**said, 'port': PORT, 'protocol': 'https' if safe else 'http'}, ip)
                        return
        with ThreadPoolExecutor(48) as pool:
            list(pool.map(knock, [str(ip) for ip in room.hosts() if str(ip) != net[0]]))
        return self.seen()

    # ----- hablar con otro -----
    @staticmethod
    def link(who, timeout):
        """La conexión con ese equipo. Con https, comprueba que su certificado es el de su huella."""
        if not near(who['ip']):
            raise Problema('Ese equipo no está en tu red.')
        if not who['https']:
            return http.client.HTTPConnection(who['ip'], who['puerto'], timeout=timeout), ''
        context = ssl.create_default_context()
        context.check_hostname, context.verify_mode = False, ssl.CERT_NONE      # son certificados propios: lo que vale es la huella
        c = http.client.HTTPSConnection(who['ip'], who['puerto'], timeout=timeout, context=context)
        c.connect()
        print_ = hashlib.sha256(c.sock.getpeercert(True)).hexdigest().upper()
        if who['huella'] and who['huella'].upper() != print_:
            c.close()
            raise Problema('Ese equipo no es el que dice ser. No le he mandado nada.')
        return c, print_

    def call(self, who, what, body, timeout=8):
        c, print_ = self.link(who, timeout)
        try:
            c.request('POST', API + what, json.dumps(body).encode(), {'Content-Type': 'application/json'})
            r = c.getresponse()
            data = r.read(MOST_ASK)
            if r.status != 200:
                raise ValueError(r.status)
            return json.loads(data or b'{}'), print_
        finally:
            c.close()

    # ----- lo que llega -----
    def asked(self, row, ip):
        who, files = tidy_info(row['info'], ip), tidy_files(row['files'])
        opened()
        with self.lock:
            if self.ask or self.now:
                return 409, {'message': 'Ocupado'}
            total = sum(f['tamano'] for f in files.values())
            only = next(iter(files.values())) if len(files) == 1 else None
            text = only['texto'] if only and only['tipo'].startswith('text/') and only['texto'] and only['tamano'] <= 20000 else ''
            ask = self.ask = {'quien': who, 'archivos': files, 'total': total, 'texto': text, 'dicho': False, 'listo': threading.Event()}
        self.say('pide', ask)
        ask['listo'].wait(90)
        with self.lock:
            self.ask = None
            if not ask['dicho'] or not self.alive:
                late = not ask['listo'].is_set()
            elif text:
                return 204, None
            else:
                where = self.where or folder()
                self.now = {'id': uuid.uuid4().hex, 'ip': ip, 'quien': who, 'archivos': {k: {**f, 'vale': secrets.token_urlsafe(24), 'hecho': None} for k, f in files.items()}, 'total': total, 'van': 0, 'parado': False, 'donde': where, 'at': time.monotonic(), 'puestos': []}
                now = self.now
                threading.Thread(target=self.watch, args=(now,), daemon=True).start()
                return 200, {'sessionId': now['id'], 'files': {k: f['vale'] for k, f in now['archivos'].items()}}
        if late:
            self.say('tarde', ask)
        return 403, {'message': 'No'}

    def reply(self, yes):
        """Lo que ha dicho la persona."""
        ask = self.ask
        if ask:
            ask['dicho'] = bool(yes)
            ask['listo'].set()

    def watch(self, now):
        """Si el otro se calla dos minutos, se deja de esperar."""
        while self.now is now and time.monotonic() - now['at'] < 120:
            time.sleep(2)
        if self.now is now:
            self.end(now, 'El otro equipo ha dejado de contestar.')

    def end(self, now, why=''):
        with self.lock:
            if self.now is not now:
                return
            self.now, now['parado'] = None, True
        self.say('parado' if why else 'llegado', {'quien': now['quien'], 'puestos': now['puestos'], 'por': why})

    def stop(self):
        if self.now:
            self.end(self.now, 'Lo has parado.')

    def dropped(self, ident, ip):
        now = self.now
        if now and ip == now['ip'] and secrets.compare_digest(ident, now['id']):
            self.end(now, 'El otro equipo lo ha cancelado.')
        elif self.ask and self.ask['quien']['ip'] == ip:
            self.ask['listo'].set()
            self.say('tarde', self.ask)
        return 200, {}

    def take(self, asked, ip, source, headers):
        now = self.now
        if not now or ip != now['ip'] or not secrets.compare_digest(asked.get('sessionId', ''), now['id']):
            return 403, {'message': 'No'}
        f = now['archivos'].get(asked.get('fileId', ''))
        if not f or f['hecho'] is not None or not secrets.compare_digest(asked.get('token', ''), f['vale']):
            return 403, {'message': 'No'}
        f['hecho'], left = False, f['tamano']
        chunked, told = 'chunked' in headers.get('Transfer-Encoding', '').lower(), headers.get('Content-Length')
        if not chunked and int(told or 0) != left:
            f['hecho'] = None
            return 400, {'message': 'No es lo que dijiste'}
        half = None
        try:
            with self.lock:
                path = free_name(now['donde'] / f['nombre'])
                path.parent.mkdir(parents=True, exist_ok=True)
                half = path.with_name(path.name + '.llega')
                out = open(os.open(half, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600), 'wb')      # noqa: SIM115
            sum_ = hashlib.sha256() if f['sha'] else None
            with out:
                for piece in (chunks(source) if chunked else plain(source, left)):
                    if now['parado']:
                        raise ConnectionError
                    left -= len(piece)
                    if left < 0:
                        raise ValueError                 # más de lo que dijo
                    out.write(piece)
                    if sum_:
                        sum_.update(piece)
                    now['van'], now['at'] = now['van'] + len(piece), time.monotonic()
                    self.say('avance', now)
            if left or sum_ and sum_.hexdigest() != f['sha']:
                raise ValueError
            half.chmod(0o644)
            half.replace(path)
        except (OSError, ValueError) as error:
            if half:
                half.unlink(missing_ok=True)
            full = getattr(error, 'errno', 0) == 28
            self.end(now, 'No queda sitio en el disco.' if full else f"«{Path(f['nombre']).name}» no ha llegado entero.")
            return 500, {'message': 'No ha llegado bien'}
        f['hecho'] = True
        now['puestos'].append(str(path))
        if all(x['hecho'] for x in now['archivos'].values()):
            self.end(now)
        return 200, None

    # ----- lo que se manda -----
    def send(self, who, paths, text='', pin='', stop=lambda: False, step=lambda gone, total, name: None):
        """Manda archivos, carpetas o un texto. Espera a que el otro acepte. Devuelve cuántos han llegado."""
        files = {uuid.uuid4().hex: r for r in gather(paths)}
        if text:
            data = text.encode()
            files = {uuid.uuid4().hex: ('mensaje.txt', len(data), None, data)}
        if not files:
            raise Problema('No hay nada que mandar.')
        rows = {k: {'id': k, 'fileName': r[0], 'size': r[1], 'fileType': 'text/plain' if text else mimetypes.guess_type(r[0])[0] or 'application/octet-stream', **({'preview': text} if text else {})} for k, r in files.items()}
        total, gone, done = sum(r[1] for r in files.values()), 0, 0
        tail = '?' + urlencode({'pin': pin}) if pin else ''
        try:
            c, _ = self.link(who, 100)
            c.request('POST', API + 'prepare-upload' + tail, json.dumps({'info': self.about(), 'files': rows}).encode(), {'Content-Type': 'application/json'})
            r = c.getresponse()
            data, code = r.read(MOST_ASK), r.status
            c.close()
            if code == 204:
                return len(files)
            if code != 200:
                raise Problema({401: 'PIN', 403: f"{who['nombre']} ha dicho que no.", 409: f"{who['nombre']} está ocupado con otro envío.", 429: 'Demasiados intentos. Espera un poco.'}.get(code, f"{who['nombre']} no lo ha aceptado."))
            said = json.loads(data)
            ident, wanted = said['sessionId'], said['files']
            total = sum(files[k][1] for k in wanted if k in files)
            for k, token in wanted.items():
                if k not in files:
                    continue
                name, big, path, data = files[k]

                def body(path=path, big=big, name=name, data=data):
                    nonlocal gone
                    if data is not None:
                        yield data
                        return
                    left = big
                    with open(path, 'rb') as f:
                        while left and (piece := f.read(min(PIECE, left))):
                            if stop():
                                raise InterruptedError
                            yield piece
                            left -= len(piece)
                            gone += len(piece)
                            step(gone, total, name)
                    if left:
                        raise Problema(f'«{name}» ha cambiado mientras se mandaba.')
                c, _ = self.link(who, 60)
                try:
                    c.request('POST', API + 'upload?' + urlencode({'sessionId': ident, 'fileId': k, 'token': token}), body(), {'Content-Type': 'application/octet-stream', 'Content-Length': str(big)})
                    r = c.getresponse()
                    r.read(4096)
                    if r.status != 200:
                        raise Problema(f"{who['nombre']} no ha podido guardar «{name}».")
                    done += 1
                except InterruptedError:
                    c.close()
                    with contextlib.suppress(OSError, http.client.HTTPException):
                        c, _ = self.link(who, 5)
                        c.request('POST', API + 'cancel?' + urlencode({'sessionId': ident}))
                        c.getresponse().read(100)
                    raise Problema('Envío parado.') from None
                finally:
                    c.close()
        except TimeoutError as error:
            raise Problema(f"{who['nombre']} no contesta.") from error
        except (OSError, http.client.HTTPException) as error:
            raise Problema(f"Se ha cortado la conexión con {who['nombre']}.") from error
        except (KeyError, TypeError, AttributeError, json.JSONDecodeError) as error:
            raise Problema(f"No he entendido a {who['nombre']}.") from error
        return done


def plain(source, left):
    while left:
        piece = source.read(min(PIECE, left))
        if not piece:
            raise ConnectionError
        left -= len(piece)
        yield piece


def chunks(source):
    """El cuerpo cuando llega a trozos, sin tamaño por delante."""
    while True:
        n = int(source.readline(64).split(b';')[0].strip() or b'x', 16)
        if n < 0 or n > 1 << 30:
            raise ValueError
        if not n:
            source.readline(64)
            return
        yield from plain(source, n)
        source.readline(8)


def gather(paths):
    """[(nombre, tamaño, ruta, None)]: las carpetas van enteras, con su nombre delante. Los enlaces no se siguen."""
    out = []
    for p in (Path(p) for p in paths):
        if p.is_file():
            out.append((p.name, p.stat().st_size, p, None))
        elif p.is_dir():
            for root, folders, names in os.walk(p):
                folders[:] = sorted(f for f in folders if not (Path(root) / f).is_symlink())
                for n in sorted(names):
                    f = Path(root) / n
                    if f.is_file() and not f.is_symlink():
                        out.append((str(f.relative_to(p.parent)), f.stat().st_size, f, None))
                    if len(out) > MOST_FILES:
                        raise Problema('Son demasiados archivos. Comprime la carpeta y manda el paquete.')
    return out


def room(where):
    while not where.exists():
        where = where.parent
    return shutil.disk_usage(where).free
