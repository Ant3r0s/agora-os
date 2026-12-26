"""Llaves: contraseñas en la cartera del sistema, que las cifra y se abre al entrar en tu sesión.

Solo se ven las que guardas aquí. Las del navegador, el wifi o cualquier otro programa ni se miran. Nada sale de este equipo.
"""
import base64
import csv
import hashlib
import hmac
import json
import math
import re
import secrets
import struct
import time
import urllib.parse
import uuid

FIELDS = ('titulo', 'usuario', 'clave', 'web', 'notas', 'dos')
SOFT, HARD = 'abcdefghijkmnpqrstuvwxyz', 'ABCDEFGHJKLMNPQRSTUVWXYZ'
SYLLABLES = [a + b for a in 'bcdfglmnprstvz' for b in 'aeiou'] + [a + b for a in ('br', 'cl', 'dr', 'fl', 'gr', 'pl', 'pr', 'tr', 'ch') for b in 'aeiou']


def _box():
    import gi
    gi.require_version('Secret', '1')
    from gi.repository import Secret
    return Secret, Secret.Schema.new('org.nimbo.Llave', Secret.SchemaFlags.NONE, {'llave': Secret.SchemaAttributeType.STRING, 'de': Secret.SchemaAttributeType.STRING})


class Cartera:
    """La de verdad. En las pruebas se usa otra, en memoria."""

    def all(self):
        Secret, schema = _box()
        found = Secret.password_search_sync(schema, {'de': 'agora'}, Secret.SearchFlags.ALL | Secret.SearchFlags.UNLOCK | Secret.SearchFlags.LOAD_SECRETS, None)
        for item in found:
            value = item.retrieve_secret_sync(None)
            if value is not None:
                yield item.get_attributes().get('llave', ''), value.get_text()

    def put(self, ident, text):
        Secret, schema = _box()
        # el nombre de la entrada se guarda sin cifrar: no dice de qué es
        if not Secret.password_store_sync(schema, {'llave': ident, 'de': 'agora'}, Secret.COLLECTION_DEFAULT, 'Llave de Ágora', text, None):
            raise ValueError('La cartera del sistema no la ha guardado.')

    def get(self, ident):
        Secret, schema = _box()
        return Secret.password_lookup_sync(schema, {'llave': ident, 'de': 'agora'}, None)

    def drop(self, ident):
        Secret, schema = _box()
        Secret.password_clear_sync(schema, {'llave': ident, 'de': 'agora'}, None)


store = Cartera()


def rows():
    """Todas, sin la contraseña: lo que se enseña en la lista."""
    out = []
    for ident, text in store.all():
        try:
            r = json.loads(text)
        except ValueError:
            continue
        key = r.get('clave', '')
        out.append({'id': ident, **{k: r.get(k, '') for k in ('titulo', 'usuario', 'web', 'notas')}, 'dos': bool(r.get('dos')), 'cambiada': r.get('cambiada', 0),
                    'floja': bool(key) and strength(key)[0] < 2, '_h': hashlib.sha256(key.encode()).digest() if key else None})
    seen = {}
    for r in out:
        if r['_h']:
            seen[r['_h']] = seen.get(r['_h'], 0) + 1
    for r in out:
        r['repetida'] = seen.get(r.pop('_h'), 0) > 1
    return sorted(out, key=lambda r: r['titulo'].casefold())


def full(ident):
    text = store.get(ident)
    if text is None:
        raise ValueError('Esa llave ya no está.')
    return json.loads(text)


def save(ident='', **data):
    """Guarda y devuelve su número. Si cambia la contraseña, se recuerda la anterior."""
    old = full(ident) if ident else {}
    new = {**old, **{k: str(data[k]).strip() if k != 'clave' else str(data[k]) for k in FIELDS if k in data}}
    if not new.get('titulo'):
        new['titulo'] = site(new.get('web', '')) or new.get('usuario') or 'Sin nombre'
    if new.get('dos'):
        new['dos'] = seed(new['dos'])
    if len(json.dumps(new)) > 20000:
        raise ValueError('Es demasiado largo para guardarlo aquí.')
    if new.get('clave') != old.get('clave'):
        new['cambiada'] = time.time()
        if old.get('clave'):
            new['antes'] = [old['clave'], *old.get('antes', [])][:5]
    ident = ident or uuid.uuid4().hex
    store.put(ident, json.dumps(new, ensure_ascii=False))
    return ident


def drop(ident):
    old = full(ident)
    store.drop(ident)
    return old


def back(old):
    store.put(uuid.uuid4().hex, json.dumps(old, ensure_ascii=False))


# ---------- hacer y medir ----------
def make(size=18, signs=True, words=False):
    if words:                                            # se puede dictar y recordar
        return '-'.join(''.join(secrets.choice(SYLLABLES) for _ in range(3)) for _ in range(max(4, size // 5))) + str(secrets.randbelow(90) + 10)
    pools = [SOFT, HARD, '23456789'] + (['!#$%&*+-=?@_'] if signs else [])
    while True:
        out = ''.join(secrets.choice(''.join(pools)) for _ in range(size))
        if all(any(c in pool for c in out) for pool in pools):
            return out


def strength(key):
    """(0-4, en palabras)"""
    if not key:
        return 0, ''
    pool = sum(n for pat, n in ((r'[a-zñ]', 26), (r'[A-ZÑ]', 26), (r'\d', 10), (r'[^\w]|_', 30)) if re.search(pat, key))
    bits = len(set(key)) / len(key) ** .5 * math.log2(pool) * len(key) ** .5
    low = key.lower()
    if re.search(r'(?:password|contrase|qwerty|asdf|1234|abcd|0000|1111|admin|hola|teamo)', low) or re.fullmatch(r'[a-zñ]+\d{0,4}[!.]?', low) and len(key) < 13:
        bits = min(bits, 34)
    if re.search(r'(?:19|20)\d\d$', low):
        bits -= 8
    n = 0 if bits < 30 else 1 if bits < 46 else 2 if bits < 62 else 3 if bits < 85 else 4
    return n, ('Se adivina enseguida', 'Floja', 'Aceptable', 'Buena', 'Muy buena')[n]


# ---------- código de dos pasos ----------
def seed(text):
    """La semilla, venga sola o en una dirección otpauth://."""
    text = text.strip()
    if text.startswith('otpauth://'):
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(text).query)
        if text.startswith('otpauth://hotp') or query.get('algorithm', ['SHA1'])[0].upper() != 'SHA1' or query.get('digits', ['6'])[0] != '6' or query.get('period', ['30'])[0] != '30':
            raise ValueError('Ese código no es de los normales de 6 cifras cada 30 segundos.')
        text = query.get('secret', [''])[0]
    text = re.sub(r'[\s-]', '', text).upper().rstrip('=')
    try:
        if len(base64.b32decode(text + '=' * (-len(text) % 8))) < 5:
            raise ValueError
    except ValueError:
        raise ValueError('La clave de dos pasos no está bien copiada: son letras y números del 2 al 7.') from None
    return text


def code(secret, now=None):
    """(seis cifras, segundos que le quedan)"""
    now = time.time() if now is None else now
    raw = hmac.new(base64.b32decode(secret + '=' * (-len(secret) % 8)), struct.pack('>Q', int(now // 30)), hashlib.sha1).digest()
    at = raw[-1] & 15
    return f'{(struct.unpack(">I", raw[at:at + 4])[0] & 0x7FFFFFFF) % 1_000_000:06d}', 30 - int(now % 30)


# ---------- traer ----------
def site(web):
    host = urllib.parse.urlsplit(web if '://' in web else 'https://' + web).hostname or '' if web else ''
    return host.removeprefix('www.')


COLUMNS = {'titulo': ('name', 'title', 'nombre', 'titulo', 'título'), 'web': ('url', 'login_uri', 'website', 'web'), 'usuario': ('username', 'login_username', 'user', 'usuario'), 'clave': ('password', 'login_password', 'contraseña', 'clave'),
           'notas': ('note', 'notes', 'extra', 'notas'), 'dos': ('login_totp', 'totp', 'otpauth')}


def bring(path):
    """De un CSV de Chrome, Firefox, Bitwarden, KeePass… Devuelve (nuevas, que ya estaban)."""
    with open(path, encoding='utf-8-sig', newline='') as f:
        text = f.read(8_000_000)
    got = list(csv.DictReader(text.splitlines(keepends=True)))
    names = {k.strip().lower(): k for k in (got[0] if got else {}) if k}
    use = {field: next((names[n] for n in options if n in names), None) for field, options in COLUMNS.items()}
    if not got or not use['clave']:
        raise ValueError('Ese archivo no trae contraseñas. Tiene que ser el CSV que exporta el navegador o el otro gestor.')
    have = {(r['web'] and site(r['web']), r['usuario'], r['clave']) for _i, t in store.all() if (r := {**dict.fromkeys(FIELDS, ''), **json.loads(t)})}
    new = old = 0
    for row in got[:5000]:
        r = {field: (row.get(col) or '').strip() if field != 'clave' else row.get(col) or '' for field, col in use.items() if col}
        if not r.get('clave'):
            continue
        mark = r.get('web') and site(r['web']), r.get('usuario', ''), r['clave']
        if mark in have:
            old += 1
            continue
        have.add(mark)
        try:
            save(**r)
        except ValueError:                               # la semilla rara no estropea lo demás
            save(**{**r, 'dos': ''})
        new += 1
    return new, old
