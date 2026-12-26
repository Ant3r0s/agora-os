#!/usr/bin/python
"""El correo sin ventana: cuentas, servidores, copia local, leer y enviar.

    correo_motor.py mira      mira si ha llegado algo y avisa (lo llama nimbo-correo.timer)

Las contraseñas van al llavero del sistema, nunca a un archivo ni al registro.
"""
import base64
import contextlib
import email
import email.policy
import email.utils
import html
import imaplib
import json
import os
import re
import smtplib
import sqlite3
import ssl
import subprocess
import sys
import threading
import time
import zlib
from email.message import EmailMessage
from pathlib import Path

HOME = Path.home()
CONF, DATA, STATE = HOME / '.config/nimbo/correo.json', HOME / '.local/share/nimbo-correo', HOME / '.local/state/nimbo/correo.json'
FIRST, WINDOW = 250, 400                                 # cuántos se bajan al empezar, y cuántos se repasan cada vez
imaplib._MAXLINE = 20_000_000
KNOWN = {
    'gmail.com': ('imap.gmail.com', 993, 'smtp.gmail.com', 465, 'google'), 'googlemail.com': ('imap.gmail.com', 993, 'smtp.gmail.com', 465, 'google'),
    'yahoo.com': ('imap.mail.yahoo.com', 993, 'smtp.mail.yahoo.com', 465, 'aplicacion'), 'yahoo.es': ('imap.mail.yahoo.com', 993, 'smtp.mail.yahoo.com', 465, 'aplicacion'),
    'icloud.com': ('imap.mail.me.com', 993, 'smtp.mail.me.com', 587, 'aplicacion'), 'me.com': ('imap.mail.me.com', 993, 'smtp.mail.me.com', 587, 'aplicacion'),
    'gmx.es': ('imap.gmx.net', 993, 'mail.gmx.net', 465, ''), 'gmx.com': ('imap.gmx.com', 993, 'mail.gmx.com', 465, ''),
    'outlook.com': ('outlook.office365.com', 993, 'smtp-mail.outlook.com', 587, 'microsoft'), 'hotmail.com': ('outlook.office365.com', 993, 'smtp-mail.outlook.com', 587, 'microsoft'),
    'outlook.es': ('outlook.office365.com', 993, 'smtp-mail.outlook.com', 587, 'microsoft'), 'hotmail.es': ('outlook.office365.com', 993, 'smtp-mail.outlook.com', 587, 'microsoft'),
}
HELP = {
    'google': 'Google no admite aquí tu contraseña normal. Pide una «contraseña de aplicación»: 16 letras que creas en tu cuenta y puedes retirar cuando quieras. Hace falta tener la verificación en dos pasos.',
    'aplicacion': 'Este servicio pide una «contraseña de aplicación», que se crea en los ajustes de seguridad de tu cuenta.',
    'microsoft': 'Microsoft ha quitado la entrada con contraseña a los programas de correo. Lo más seguro es que esta cuenta no se pueda añadir aquí; en el navegador sí funciona.'}


class Problema(Exception):
    """Con palabras para quien lo lee."""


# ---------- cuentas ----------
def accounts():
    try:
        rows = json.loads(CONF.read_text())
        return [r for r in rows if isinstance(r, dict) and r.get('correo')]
    except (OSError, ValueError):
        return []


def save_accounts(rows):
    CONF.parent.mkdir(parents=True, exist_ok=True)
    half = CONF.with_suffix('.tmp')
    fd = os.open(half, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w') as f:
        json.dump(rows, f, ensure_ascii=False, indent=1)
    half.replace(CONF)


def guess(address):
    domain = address.rpartition('@')[2].lower()
    return KNOWN.get(domain) or (f'imap.{domain}', 993, f'smtp.{domain}', 465, '')


def _schema():
    import gi
    gi.require_version('Secret', '1')
    from gi.repository import Secret
    return Secret, Secret.Schema.new('org.nimbo.Correo', Secret.SchemaFlags.NONE, {'cuenta': Secret.SchemaAttributeType.STRING})


def keep_key(address, key):
    Secret, schema = _schema()
    if not Secret.password_store_sync(schema, {'cuenta': address}, Secret.COLLECTION_DEFAULT, f'Correo de Ágora ({address})', key, None):
        raise Problema('El llavero del sistema no ha guardado la contraseña.')


def key_of(address):
    Secret, schema = _schema()
    return Secret.password_lookup_sync(schema, {'cuenta': address}, None)


def drop_key(address):
    Secret, schema = _schema()
    Secret.password_clear_sync(schema, {'cuenta': address}, None)


# ---------- nombres de carpeta (UTF-7 a la manera de IMAP) ----------
def name_in(raw):
    def back(m):
        return base64.b64decode(m[1].replace(',', '/') + '===').decode('utf-16-be', 'replace') if m[1] else '&'
    return re.sub(r'&([^-]*)-', back, raw)


def name_out(name):
    return re.sub(r'([^\x20-\x7e]+)', lambda m: '&' + base64.b64encode(m[1].encode('utf-16-be')).decode().rstrip('=').replace('/', ',') + '-', name.replace('&', '&-'))


def quoted(name):
    return '"' + name_out(name).replace('\\', '\\\\').replace('"', '\\"') + '"'


ROLES = {'\\inbox': 'entrada', '\\sent': 'enviados', '\\trash': 'papelera', '\\junk': 'basura', '\\drafts': 'borradores', '\\all': 'todos', '\\archive': 'archivo', '\\flagged': 'destacados'}
WORDS = (('enviados', ('sent', 'enviad')), ('papelera', ('trash', 'papelera', 'deleted', 'eliminad')), ('basura', ('junk', 'spam', 'no deseado')), ('borradores', ('draft', 'borrador')), ('archivo', ('archive', 'archivo')))


# ---------- leer un mensaje ----------
def parse(raw):
    return email.message_from_bytes(raw, policy=email.policy.default)


def head(msg, name):
    try:
        return ' '.join(str(msg.get(name) or '').split())
    except Exception:                                    # cabeceras rotas: el correo de verdad trae de todo
        return ''


def people(text):
    return [(n.strip(), a) for n, a in email.utils.getaddresses([text]) if a]


def join(name, address):
    """Nombre <dirección>, legible: codificarlo es cosa del envío."""
    name = ' '.join(name.replace('"', '').split())
    return f'"{name}" <{address}>' if re.search(r'[^\w\s]', name) else f'{name} <{address}>' if name else address


def _text(part):
    raw = part.get_payload(decode=True) or b''
    for code in (part.get_content_charset(), 'utf-8', 'cp1252', 'latin-1'):
        with contextlib.suppress(LookupError, UnicodeDecodeError, TypeError):
            return raw.decode(code)
    return raw.decode('latin-1')


def pieces(msg):
    """(texto, html, [adjuntos], {cid: (tipo, datos)})"""
    text, page, files, inside = '', '', [], {}
    for k, part in enumerate(msg.walk()):
        if part.is_multipart() and part.get_content_type() != 'message/rfc822':
            continue
        kind, name, cid = part.get_content_type(), None, str(part.get('Content-ID') or '').strip('<> ')
        with contextlib.suppress(Exception):
            name = part.get_filename()
        held = str(part.get('Content-Disposition') or '').lower().startswith('attachment')
        if kind == 'text/plain' and not held and not name:
            text += _text(part)
        elif kind == 'text/html' and not held and not name:
            page = page or _text(part)
        elif kind == 'message/rfc822':
            body = part.get_payload()
            files.append((k, (name or 'mensaje') + ('' if (name or '').endswith('.eml') else '.eml'), kind, (body[0] if isinstance(body, list) else body).as_bytes()))
        elif k or name:
            data = part.get_payload(decode=True) or b''
            if cid and kind.startswith('image/'):
                inside[cid] = (kind, data)
                if not held and f'cid:{cid}' in page:
                    continue
            if data and (name or held or not cid):
                files.append((k, clean_name(name or 'adjunto'), kind, data))
    return text, page, files, inside


def clean_name(name):
    name = re.sub(r'[\x00-\x1f\x7f/\\\u202a-\u202e\u2066-\u2069]', '_', str(name)).strip(' .') or 'adjunto'
    return name[:150]


def plain(page):
    """El texto de un correo en HTML."""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(page, 'lxml')
    for bad in soup(['script', 'style', 'head', 'title']):
        bad.decompose()
    for br in soup.find_all(['br', 'p', 'div', 'tr', 'li', 'h1', 'h2', 'h3']):
        br.append('\n')
    text = re.sub(r'[ \t\xa0\u200b\u200c\u034f\u00ad]+', ' ', soup.get_text())
    return re.sub(r'\n\s*\n\s*\n+', '\n\n', '\n'.join(x.strip() for x in text.split('\n'))).strip()


def safe_page(page, images):
    """HTML para enseñar: sin programas, sin formularios, y sin avisar a nadie de que lo has abierto."""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(page, 'lxml')
    for bad in soup(['script', 'iframe', 'object', 'embed', 'form', 'input', 'button', 'base', 'link', 'meta', 'applet', 'frame', 'frameset', 'svg', 'math', 'video', 'audio', 'template']):
        bad.unwrap() if bad.name == 'form' else bad.decompose()
    far = 0
    for tag in soup.find_all(True):
        for key in list(tag.attrs):
            value = ' '.join(tag[key]) if isinstance(tag[key], list) else str(tag[key])
            low = re.sub(r'[\s\x00-\x20]+', '', value).lower()
            if key.lower().startswith('on') or low.startswith(('javascript:', 'vbscript:', 'data:text')):
                del tag[key]
            elif key.lower() == 'src' and low.startswith('cid:'):
                tag[key] = 'correo://dentro/' + value.strip()[4:]
            elif key.lower() in ('src', 'background', 'srcset') and low.startswith(('http', '//')) or key.lower() == 'style' and 'url(' in low and 'http' in low:
                far += 1
    body, styles = soup.body or soup, ''.join(str(s) for s in soup.find_all('style'))
    for s in body.find_all('style'):
        s.decompose()
    allow = 'https: http: ' if images else ''
    return ('<!DOCTYPE html><html><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; img-src correo: data: ' + allow + '; style-src \'unsafe-inline\'">'
            '<style>html{background:#fff;color:#10262d;font:15px/1.5 Inter,sans-serif}body{margin:18px;overflow-wrap:anywhere}img{max-width:100%;height:auto}</style>'
            + ('' if images else '<style>img:not([src^="correo:"]):not([src^="data:"]){visibility:hidden}</style>') +
            f'{styles}</head><body>{body.decode_contents()}</body></html>'), far


def as_page(text, dark):
    """Un correo de texto, con sus enlaces y lo citado más apagado."""
    ink, soft, link, back = ('#f6f4ee', '#9fb4b8', '#ffb59d', '#143645') if dark else ('#10262d', '#5d767c', '#b8441f', '#f6faf7')
    rows = []
    for line in text.split('\n')[:8000]:
        safe = re.sub(r'(https?://[^\s<>&"]+(?:&amp;[^\s<>&"]+)*)', r'<a href="\1">\1</a>', html.escape(line, quote=False))
        rows.append(f'<div class="q">{safe}</div>' if line.startswith('>') else f'<div>{safe or "&nbsp;"}</div>')
    return ('<!DOCTYPE html><html><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'">'
            f'<style>html{{background:{back};color:{ink};font:15px/1.55 Inter,sans-serif}}body{{margin:20px;max-width:76ch;overflow-wrap:anywhere;white-space:pre-wrap}}.q{{color:{soft}}}a{{color:{link}}}</style></head><body>{"".join(rows)}</body></html>')


def doubts(msg, page):
    """Lo que no cuadra en un correo. Vacío si no se ve nada raro."""
    out, name, sender = [], *(people(head(msg, 'From')) or [('', '')])[0]
    said = str((msg.get_all('Authentication-Results') or [''])[0]).lower()
    if 'dmarc=fail' in said:
        out.append(f'No se ha podido comprobar que venga de {sender.rpartition("@")[2]}.')
    inside = re.search(r'[\w.+-]+@([\w-]+\.[\w.-]+)', name)
    if inside and inside[1].lower() != sender.rpartition('@')[2].lower():
        out.append(f'Dice ser {inside[0]}, pero lo envía {sender}.')
    back = people(head(msg, 'Reply-To'))
    if back and sender and base_domain(back[0][1]) != base_domain(sender) and 'list-id' not in {k.lower() for k in msg.keys()} and 'dmarc=fail' in said:
        out.append(f'La respuesta iría a otra dirección: {back[0][1]}.')
    if page:
        from bs4 import BeautifulSoup
        for a in BeautifulSoup(page, 'lxml').find_all('a', href=True)[:300]:
            shown = re.search(r'(?:https?://|www\.)([\w.-]+\.\w{2,})', a.get_text())
            real = re.match(r'https?://([^/:?#]+)', a['href'].strip(), re.I)
            if shown and real and base_domain('@' + shown[1]) != base_domain('@' + real[1]):
                out.append(f'Un enlace dice {shown[1]} y lleva a {real[1]}.')
                break
    return out


def base_domain(address):
    parts = address.rpartition('@')[2].lower().strip('.').split('.')
    return '.'.join(parts[-3:] if len(parts) > 2 and parts[-2] in ('com', 'co', 'org', 'gob', 'edu', 'net') and len(parts[-1]) == 2 else parts[-2:])


# ---------- una cuenta ----------
class Cuenta:
    def __init__(self, conf):
        self.conf, self.address = conf, conf['correo']
        self.lock, self.link, self.where, self.key = threading.RLock(), None, '', None
        DATA.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.file = DATA / (re.sub(r'[^\w.@-]', '_', self.address) + '.sqlite')
        fresh = not self.file.exists()
        with self.db() as db:
            db.executescript('''CREATE TABLE IF NOT EXISTS carpetas(nombre TEXT PRIMARY KEY, papel TEXT, validez INT, sin_leer INT DEFAULT 0, orden INT);
              CREATE TABLE IF NOT EXISTS mensajes(carpeta TEXT, uid INT, ident TEXT, hilo TEXT, de TEXT, nombre TEXT, para TEXT, asunto TEXT, fecha REAL, marcas TEXT, peso INT, asoma TEXT DEFAULT '', crudo BLOB, PRIMARY KEY(carpeta, uid));
              CREATE INDEX IF NOT EXISTS por_hilo ON mensajes(hilo); CREATE INDEX IF NOT EXISTS por_fecha ON mensajes(carpeta, fecha);''')
        if fresh:
            self.file.chmod(0o600)

    @contextlib.contextmanager
    def db(self):
        db = sqlite3.connect(self.file, timeout=20)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    # ----- servidor -----
    def _local(self, host):
        return host in ('localhost', '127.0.0.1') and self.conf.get('sin_cifrar')

    def connect(self, key=None):
        key = key or self.key or key_of(self.address)
        if not key:
            raise Problema(f'Falta la contraseña de {self.address}. Vuelve a escribirla en Cuentas.')
        host, port = self.conf['imap'], int(self.conf.get('imap_puerto') or 993)
        try:
            link = imaplib.IMAP4(host, port, timeout=25) if self._local(host) else imaplib.IMAP4_SSL(host, port, ssl_context=ssl.create_default_context(), timeout=25)
        except ssl.SSLError as error:
            raise Problema(f'La conexión con {host} no es segura, así que no se ha enviado nada. ({getattr(error, "verify_message", "") or "certificado"})') from None
        except (OSError, imaplib.IMAP4.error):
            raise Problema(f'No se llega a {host}. ¿Hay internet? ¿Está bien escrito?') from None
        try:
            link.login(self.conf.get('usuario') or self.address, key)
        except imaplib.IMAP4.error:
            with contextlib.suppress(Exception):
                link.logout()
            raise Problema('El servidor no acepta esa contraseña. ' + HELP.get(guess(self.address)[4], '')) from None
        with contextlib.suppress(imaplib.IMAP4.error):
            link.capability()
        self.key, self.link, self.where = key, link, ''
        return link

    @contextlib.contextmanager
    def box(self, folder=None):
        """La conexión, con la carpeta elegida. Si se había cortado, se rehace una vez."""
        with self.lock:
            for turn in (0, 1):
                try:
                    link = self.link or self.connect()
                    if folder and (self.where != folder or turn):
                        self.pick(link, folder)
                    else:
                        link.noop()
                    break
                except (OSError, imaplib.IMAP4.abort):
                    self.shut()
                    if turn:
                        raise Problema('Se ha cortado la conexión con el servidor.') from None
            try:
                yield link
            except (OSError, imaplib.IMAP4.abort):
                self.shut()
                raise Problema('Se ha cortado la conexión con el servidor.') from None
            except imaplib.IMAP4.error as error:
                raise Problema(f'El servidor no ha podido hacerlo: {str(error)[:140]}') from None

    def pick(self, link, folder):
        ok, _ = link.select(quoted(folder))
        if ok != 'OK':
            self.where = ''
            raise Problema(f'La carpeta «{folder}» ya no está en el servidor.')
        self.where = folder
        now = int((link.response('UIDVALIDITY')[1] or [b'0'])[0] or 0)
        with self.db() as db:
            row = db.execute('SELECT validez FROM carpetas WHERE nombre=?', (folder,)).fetchone()
            if row and row['validez'] not in (None, now):
                db.execute('DELETE FROM mensajes WHERE carpeta=?', (folder,))      # el servidor ha vuelto a numerar
            db.execute('UPDATE carpetas SET validez=? WHERE nombre=?', (now, folder))

    def shut(self):
        with self.lock:
            link, self.link, self.where = self.link, None, ''
            if link:
                with contextlib.suppress(Exception):
                    link.logout()

    # ----- carpetas -----
    def folders(self, ask=False):
        if ask:
            with self.box() as link:
                _ok, rows = link.list()
            found, used = [], set()
            for row in rows or []:
                row = b''.join(row) if isinstance(row, tuple) else row or b''
                m = re.match(rb'\((.*?)\) (?:"(.*?)"|NIL) (.*)$', re.sub(rb'\{\d+\}', b'', row), re.S)
                if not m or b'\\noselect' in m[1].lower() or b'\\nonexistent' in m[1].lower():
                    continue
                raw = m[3].strip().decode('ascii', 'replace')
                name = name_in(raw[1:-1].replace('\\"', '"').replace('\\\\', '\\') if raw.startswith('"') else raw)
                role = 'entrada' if name.upper() == 'INBOX' else next((ROLES[f.lower()] for f in m[1].decode().split() if f.lower() in ROLES), '')
                found.append([name, role])
                used.add(role)
            for row in found:                            # servidores que no dicen para qué es cada una
                last = re.split(r'[/.]', row[0])[-1].lower()
                role = '' if row[1] else next((r for r, words in WORDS if r not in used and any(w in last for w in words)), '')
                if role:
                    row[1] = role
                    used.add(role)
            order = ['entrada', 'destacados', 'enviados', 'borradores', 'archivo', 'todos', 'basura', 'papelera', '']
            found.sort(key=lambda r: (order.index(r[1]), r[0].lower()))
            with self.db() as db:
                old = {r['nombre'] for r in db.execute('SELECT nombre FROM carpetas')}
                for k, (name, role) in enumerate(found):
                    db.execute('INSERT INTO carpetas(nombre,papel,orden) VALUES(?,?,?) ON CONFLICT(nombre) DO UPDATE SET papel=excluded.papel, orden=excluded.orden', (name, role, k))
                for name in old - {f[0] for f in found}:
                    db.execute('DELETE FROM carpetas WHERE nombre=?', (name,))
                    db.execute('DELETE FROM mensajes WHERE carpeta=?', (name,))
        with self.db() as db:
            return [dict(r) for r in db.execute('SELECT nombre, papel, sin_leer FROM carpetas ORDER BY orden')]

    def role(self, *roles):
        rows = self.folders()
        return next((r['nombre'] for want in roles for r in rows if r['papel'] == want), None)

    @property
    def google(self):
        return 'gmail' in self.conf['imap'] or 'google' in self.conf['imap']

    # ----- traer -----
    @staticmethod
    def _rows(data):
        """[(texto de la respuesta, datos)] de un FETCH, junte como junte el servidor los trozos."""
        out, now = [], None
        for item in data or []:
            if isinstance(item, tuple):
                if now and re.match(rb'\d+ \(', item[0]):
                    out.append(now)
                    now = None
                now = (now[0] + item[0], now[1] or item[1]) if now else (item[0], item[1])
            elif item:
                if now:
                    out.append((now[0] + item, now[1]))
                    now = None
                elif re.match(rb'\d+ \(', item):
                    out.append((item, b''))
        return out + ([now] if now else [])

    @staticmethod
    def _uid(said):
        m = re.search(rb'UID (\d+)', said)
        return int(m[1]) if m else 0

    @staticmethod
    def _flags(said):
        m = re.search(rb'FLAGS \((.*?)\)', said)
        return m[1].decode('ascii', 'replace') if m else ''

    def _headers(self, link, folder, uids):
        for at in range(0, len(uids), 100):
            part = ','.join(map(str, uids[at:at + 100]))
            _ok, data = link.uid('FETCH', part, '(UID FLAGS RFC822.SIZE INTERNALDATE BODY.PEEK[HEADER.FIELDS (FROM TO CC SUBJECT DATE MESSAGE-ID REFERENCES IN-REPLY-TO)])')
            rows = []
            for said, raw in self._rows(data):
                uid = self._uid(said)
                if not uid:
                    continue
                msg = parse(raw or b'')
                who = (people(head(msg, 'From')) or [('', '')])[0]
                ident = head(msg, 'Message-ID') or f'<{uid}.{folder}@sin>'
                refs = re.findall(r'<[^<>\s]+>', head(msg, 'References') + ' ' + head(msg, 'In-Reply-To'))
                size = re.search(rb'RFC822\.SIZE (\d+)', said)
                rows.append((folder, uid, ident, refs[0] if refs else ident, who[1], who[0], ', '.join(x for x in (head(msg, 'To'), head(msg, 'Cc')) if x), head(msg, 'Subject'), self._when(msg, said), self._flags(said), int(size[1]) if size else 0))
            with self.db() as db:
                db.executemany('INSERT OR REPLACE INTO mensajes(carpeta,uid,ident,hilo,de,nombre,para,asunto,fecha,marcas,peso) VALUES(?,?,?,?,?,?,?,?,?,?,?)', rows)
                for r in rows:                           # si contesta a algo que ya está, va en su conversación
                    known = db.execute('SELECT hilo FROM mensajes WHERE ident=? AND hilo<>?', (r[3], r[3])).fetchone()
                    if known:
                        db.execute('UPDATE mensajes SET hilo=? WHERE carpeta=? AND uid=?', (known['hilo'], r[0], r[1]))

    @staticmethod
    def _when(msg, said):
        m = re.search(rb'INTERNALDATE "(.*?)"', said)    # la fecha de llegada: la del mensaje la pone quien lo envía
        with contextlib.suppress(Exception):
            if m:
                return email.utils.parsedate_to_datetime(re.sub(r'^\s*(\d+)-(\w+)-(\d+)', r'\1 \2 \3', m[1].decode())).timestamp()
        with contextlib.suppress(Exception):
            return email.utils.parsedate_to_datetime(head(msg, 'Date')).timestamp()
        return time.time()

    def sync(self, folder, older=False, bodies=30):
        """Trae lo nuevo. Devuelve los uid que no estaban."""
        with self.box(folder) as link:
            self.pick(link, folder)
            _ok, data = link.uid('SEARCH', None, 'ALL')
            there = sorted(int(x) for x in (data[0] or b'').split())
            with self.db() as db:
                have = {r['uid'] for r in db.execute('SELECT uid FROM mensajes WHERE carpeta=?', (folder,))}
            low = min(have) if have else 0
            if older:
                want = [u for u in there if u < low][-FIRST:]
            elif have:
                want = [u for u in there if u not in have and u > low]
            else:
                want = there[-FIRST:]
            gone = have - set(there)
            if want:
                self._headers(link, folder, want)
            fresh = [u for u in there if u in have][-WINDOW:]
            changes = []
            if fresh:
                _ok, data = link.uid('FETCH', f'{fresh[0]}:{fresh[-1]}', '(UID FLAGS)')
                changes = [(self._flags(said), folder, self._uid(said)) for said, _ in self._rows(data)]
            _ok, data = link.uid('SEARCH', None, 'UNSEEN')
            unread = len((data[0] or b'').split())
            with self.db() as db:
                db.executemany('UPDATE mensajes SET marcas=? WHERE carpeta=? AND uid=?', changes)
                db.executemany('DELETE FROM mensajes WHERE carpeta=? AND uid=?', [(folder, u) for u in gone])
                db.execute('UPDATE carpetas SET sin_leer=? WHERE nombre=?', (unread, folder))
                near = [r['uid'] for r in db.execute('SELECT uid FROM mensajes WHERE carpeta=? AND crudo IS NULL AND peso<200000 ORDER BY fecha DESC LIMIT ?', (folder, bodies))] if bodies else []
            for uid in near:                             # los últimos, enteros: se leen y se buscan sin internet
                self._body(link, folder, uid)
        with self.db() as db:
            db.execute('UPDATE mensajes SET crudo=NULL WHERE carpeta=? AND crudo IS NOT NULL AND uid NOT IN (SELECT uid FROM mensajes WHERE carpeta=? AND crudo IS NOT NULL ORDER BY fecha DESC LIMIT 400)', (folder, folder))
        return want

    def _body(self, link, folder, uid):
        _ok, data = link.uid('FETCH', str(uid), '(UID BODY.PEEK[])')
        raw = next((r for said, r in self._rows(data) if self._uid(said) == uid and r), b'')
        if raw:
            text, page, _f, _i = pieces(parse(raw))
            peep = ' '.join((text or plain(page))[:900].split())[:240]
            with self.db() as db:
                db.execute('UPDATE mensajes SET crudo=?, asoma=? WHERE carpeta=? AND uid=?', (zlib.compress(raw), peep, folder, uid))
        return raw

    def body(self, folder, uid):
        with self.db() as db:
            row = db.execute('SELECT crudo FROM mensajes WHERE carpeta=? AND uid=?', (folder, uid)).fetchone()
        if row and row['crudo']:
            return zlib.decompress(row['crudo'])
        with self.box(folder) as link:
            raw = self._body(link, folder, uid)
        if not raw:
            raise Problema('Ese correo ya no está en el servidor.')
        return raw

    # ----- lista -----
    def rows(self, folder, words='', limit=600):
        """Las conversaciones de una carpeta, la más reciente primero."""
        order, args = '', [folder]
        if words:
            order = ''.join(' AND (asunto LIKE ? OR de LIKE ? OR nombre LIKE ? OR para LIKE ? OR asoma LIKE ?)' for _ in words.split())
            args += [f'%{w}%' for w in words.split() for _ in range(5)]
        with self.db() as db:
            found = [dict(r) for r in db.execute(f'SELECT carpeta,uid,ident,hilo,de,nombre,para,asunto,fecha,marcas,asoma,peso FROM mensajes WHERE carpeta=?{order} ORDER BY fecha DESC LIMIT 4000', args)]
        out, seen = [], {}
        for r in found:
            top = seen.get(r['hilo'])
            if top is None:
                top = seen[r['hilo']] = {**r, 'cuenta': self.address, 'todos': []}
                out.append(top)
            top['todos'].append((r['carpeta'], r['uid']))
            if '\\Seen' not in r['marcas']:
                top['nuevo'] = True
            if '\\Flagged' in r['marcas']:
                top['estrella'] = True
        return out[:limit]

    def talk(self, thread):
        """Toda la conversación, también lo que contestaste tú, por orden."""
        with self.db() as db:
            rows = [dict(r) for r in db.execute('SELECT carpeta,uid,ident,de,nombre,para,asunto,fecha,marcas,asoma FROM mensajes WHERE hilo=? ORDER BY fecha', (thread,))]
        out, seen = [], set()
        for r in rows:
            if r['ident'] not in seen:
                seen.add(r['ident'])
                out.append({**r, 'cuenta': self.address})
        return out

    def find(self, ident):
        with self.db() as db:
            r = db.execute('SELECT carpeta, uid FROM mensajes WHERE ident=? ORDER BY fecha DESC LIMIT 1', (ident,)).fetchone()
        return next((x for x in self.rows(r[0], limit=100000) if (r[0], r[1]) in x['todos']), None) if r else None

    def search(self, folder, words):
        """Busca en el servidor, también en lo que no se ha bajado."""
        with self.box(folder) as link:
            if self.google:
                link.literal = words.encode()
                _ok, data = link.uid('SEARCH', 'CHARSET', 'UTF-8', 'X-GM-RAW')
            else:
                link.literal = words.encode()
                _ok, data = link.uid('SEARCH', 'CHARSET', 'UTF-8', 'TEXT')
            hits = sorted(int(x) for x in (data[0] or b'').split())[-150:]
            with self.db() as db:
                have = {r['uid'] for r in db.execute('SELECT uid FROM mensajes WHERE carpeta=?', (folder,))}
            missing = [u for u in hits if u not in have]
            if missing:
                self._headers(link, folder, missing)
        wanted = set(hits)
        return [r for r in self.rows(folder, limit=4000) if any(u in wanted for _f, u in r['todos'])]

    def contacts(self):
        with self.db() as db:
            rows = db.execute("SELECT de, nombre, COUNT(*) n FROM mensajes WHERE de<>'' AND de NOT LIKE '%reply%' GROUP BY de ORDER BY n DESC LIMIT 1500").fetchall()
            sent = self.role('enviados')
            mine = db.execute('SELECT para FROM mensajes WHERE carpeta=? ORDER BY fecha DESC LIMIT 400', (sent,)).fetchall() if sent else []
        out = {}
        for row in mine:
            for name, address in people(row['para']):
                out.setdefault(address.lower(), join(name, address))
        for r in rows:
            out.setdefault(r['de'].lower(), join(r['nombre'], r['de']))
        return list(out.values())

    # ----- cambiar -----
    def flag(self, items, flag, on=True):
        for folder, uids in self._by_folder(items):
            with self.box(folder) as link:
                link.uid('STORE', ','.join(map(str, uids)), ('+' if on else '-') + 'FLAGS.SILENT', f'({flag})')
            with self.db() as db:
                for uid in uids:
                    row = db.execute('SELECT marcas FROM mensajes WHERE carpeta=? AND uid=?', (folder, uid)).fetchone()
                    if row:
                        flags = set(row['marcas'].split()) - {flag} | ({flag} if on else set())
                        db.execute('UPDATE mensajes SET marcas=? WHERE carpeta=? AND uid=?', (' '.join(sorted(flags)), folder, uid))
                if flag == '\\Seen':
                    db.execute('UPDATE carpetas SET sin_leer=MAX(0, sin_leer+?) WHERE nombre=?', (-len(uids) if on else len(uids), folder))

    @staticmethod
    def _by_folder(items):
        out = {}
        for folder, uid in items:
            out.setdefault(folder, []).append(uid)
        return out.items()

    def move(self, items, target):
        """A otra carpeta. Devuelve los Message-ID, para poder traerlos de vuelta."""
        idents = []
        for folder, uids in self._by_folder(items):
            if folder == target:
                continue
            with self.db() as db:
                marks = ','.join('?' * len(uids))
                idents += [r['ident'] for r in db.execute(f'SELECT ident FROM mensajes WHERE carpeta=? AND uid IN ({marks})', (folder, *uids))]
            with self.box(folder) as link:
                part = ','.join(map(str, uids))
                if 'MOVE' in link.capabilities:
                    ok, said = link.uid('MOVE', part, quoted(target))
                    if ok != 'OK':
                        raise Problema(f'No se ha podido mover: {said[0]!r:.80}')
                else:
                    ok, _ = link.uid('COPY', part, quoted(target))
                    if ok != 'OK':
                        raise Problema('El servidor no ha podido copiarlo a esa carpeta. No se ha borrado nada.')
                    link.uid('STORE', part, '+FLAGS.SILENT', '(\\Deleted)')
                    if 'UIDPLUS' in link.capabilities:   # sin esto se irían también otros que estuvieran marcados
                        link.uid('EXPUNGE', part)
            with self.db() as db:
                db.executemany('DELETE FROM mensajes WHERE carpeta=? AND uid=?', [(folder, u) for u in uids])
        return idents

    def bring(self, idents, source, target):
        """Deshace un movimiento buscando por identificador."""
        with self.box(source) as link:
            self.pick(link, source)
            uids = []
            for ident in idents[:50]:
                _ok, data = link.uid('SEARCH', None, 'HEADER', 'Message-ID', '"' + ident.replace('\\', '').replace('"', '') + '"')
                uids += [int(x) for x in (data[0] or b'').split()]
        if not uids:
            raise Problema('No lo encuentro para devolverlo. Mira en la carpeta a la que fue.')
        self.move([(source, u) for u in uids], target)
        self.sync(target)

    # ----- enviar -----
    def send(self, msg):
        key = self.key or key_of(self.address)
        if not key:
            raise Problema(f'Falta la contraseña de {self.address}.')
        host, port = self.conf['smtp'], int(self.conf.get('smtp_puerto') or 465)
        to = [a for name in ('To', 'Cc', 'Bcc') for _n, a in people(str(msg.get(name) or ''))]
        if not to:
            raise Problema('Falta a quién enviarlo.')
        del msg['Bcc']
        try:
            if self._local(host):
                link = smtplib.SMTP(host, port, timeout=40)
            elif port == 465:
                link = smtplib.SMTP_SSL(host, port, timeout=40, context=ssl.create_default_context())
            else:
                link = smtplib.SMTP(host, port, timeout=40)
                link.starttls(context=ssl.create_default_context())      # si no hay cifrado, falla aquí y no se envía
            with link:
                link.login(self.conf.get('usuario') or self.address, key)
                refused = link.send_message(msg, self.address, to)
        except smtplib.SMTPAuthenticationError:
            raise Problema('El servidor de envío no acepta la contraseña.') from None
        except smtplib.SMTPRecipientsRefused:
            raise Problema('El servidor no admite ninguna de esas direcciones.') from None
        except (OSError, smtplib.SMTPException) as error:
            raise Problema(f'No se ha enviado: {str(error)[:140]}') from None
        sent = self.role('enviados')
        if sent and not self.google:                     # Google ya lo guarda solo
            with contextlib.suppress(Problema), self.box() as link:
                link.append(quoted(sent), '(\\Seen)', imaplib.Time2Internaldate(time.time()), msg.as_bytes(policy=email.policy.SMTP))
        return list(refused)


def compose(conf, to, cc, bcc, subject, text, files=(), answer=None):
    msg = EmailMessage(policy=email.policy.SMTP)

    def tidy(rows):
        return ', '.join(join(*p) for p in people(rows))
    msg['From'] = join(conf.get('nombre') or '', conf['correo'])
    for name, rows in (('To', to), ('Cc', cc), ('Bcc', bcc)):
        if tidy(rows):
            msg[name] = tidy(rows)
    msg['Subject'] = ' '.join(subject.split())
    msg['Date'] = email.utils.localtime()
    msg['Message-ID'] = email.utils.make_msgid(domain=conf['correo'].rpartition('@')[2])
    if answer:
        msg['In-Reply-To'] = answer[0]
        msg['References'] = ' '.join(dict.fromkeys([*answer[1].split(), answer[0]]))
    msg.set_content(text)
    import mimetypes
    for path in files:
        kind = (mimetypes.guess_type(path)[0] or 'application/octet-stream').split('/')
        msg.add_attachment(Path(path).read_bytes(), maintype=kind[0], subtype=kind[1], filename=Path(path).name)
    return msg


# ---------- mirar si hay algo nuevo, sin ventana ----------
def look():
    try:
        known = json.loads(STATE.read_text())
    except (OSError, ValueError):
        known = {}
    total = 0
    for conf in accounts():
        account = Cuenta(conf)
        try:
            inbox = account.role('entrada') or 'INBOX'
            if not account.folders():
                account.folders(True)
            first = not known.get(account.address)
            account.sync(inbox, bodies=15)
            rows = account.rows(inbox, limit=300)
            last = known.get(account.address) or 0
            new = [r for r in rows if r.get('nuevo') and r['uid'] > last]
            top = max([u for r in rows for _f, u in r['todos']] or [last])
            known[account.address] = max(last, top)
            total += sum(bool(r.get('nuevo')) for r in rows)
            if new and not first:
                tell(new)
        except Problema as error:
            print(account.address.rpartition('@')[2], '·', error)
        except Exception as error:
            print('fallo', type(error).__name__)
        finally:
            account.shut()
    known['sin_leer'] = total
    STATE.parent.mkdir(parents=True, exist_ok=True)
    half = STATE.with_suffix('.tmp')
    half.write_text(json.dumps(known))
    half.chmod(0o600)
    half.replace(STATE)


def tell(rows):
    """Un aviso, no uno por correo."""
    r = rows[0]
    title = r['nombre'] or r['de'] if len(rows) == 1 else f'{len(rows)} correos nuevos'
    text = r['asunto'] or '(sin asunto)' if len(rows) == 1 else ', '.join(dict.fromkeys(x['nombre'] or x['de'] for x in rows[:6]))
    subprocess.run(['notify-send', '-a', 'Correo', '-i', 'org.nimbo.Correo', '-h', 'string:desktop-entry:org.nimbo.Correo', '--', title[:80], html.escape(text[:160])], timeout=10, check=False)


if __name__ == '__main__':
    os.umask(0o077)
    if sys.argv[1:] == ['mira']:
        if accounts():
            look()
            import correo_luego
            correo_luego.run()
    else:
        print(__doc__)
