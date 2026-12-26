"""Google Fotos por su puerta oficial (Photos Picker): eliges en la web de Google cuáles, y aquí llegan solo esas.

Google cerró en marzo de 2025 la lectura de la fototeca entera a los programas; esto y Takeout son los dos caminos que deja.
La llave del programa la creas tú en Google Cloud y se guarda en la cartera del sistema, igual que el permiso.
"""
import base64
import hashlib
import http.server
import json
import re
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request

import fotos_motor as motor

SCOPE = 'https://www.googleapis.com/auth/photospicker.mediaitems.readonly'
AUTH, TOKEN, API = 'https://accounts.google.com/o/oauth2/v2/auth', 'https://oauth2.googleapis.com/token', 'https://photospicker.googleapis.com/v1'


def _wallet():
    from gi.repository import Secret
    return Secret, Secret.Schema.new('org.nimbo.Fotos', Secret.SchemaFlags.NONE, {'que': Secret.SchemaAttributeType.STRING})


def _keep(what, value):
    Secret, schema = _wallet()
    if not Secret.password_store_sync(schema, {'que': what}, Secret.COLLECTION_DEFAULT, 'Google Fotos en Ágora', value, None):
        raise ValueError('La cartera del sistema no lo ha guardado.')


def _read(what):
    Secret, schema = _wallet()
    return Secret.password_lookup_sync(schema, {'que': what}, None)


def forget():
    """Se olvida el permiso y se le dice a Google que ya no vale."""
    Secret, schema = _wallet()
    token = _read('permiso')
    if token:
        try:
            urllib.request.urlopen(urllib.request.Request('https://oauth2.googleapis.com/revoke', urllib.parse.urlencode({'token': token}).encode()), timeout=10).close()
        except OSError:
            pass
    Secret.password_clear_sync(schema, {'que': 'permiso'}, None)


def ready():
    return 'permiso' if _read('permiso') else 'llave' if _read('llave') else ''


def take_key(path):
    """El client_secret_….json que da Google Cloud para una «App de escritorio»."""
    try:
        with open(path, encoding='utf-8') as f:
            row = json.loads(f.read(20000))['installed']
        client, secret = row['client_id'], row['client_secret']
    except (OSError, ValueError, KeyError, TypeError):
        raise ValueError('Ese archivo no es una llave de tipo «App de escritorio».') from None
    if not re.fullmatch(r'[\w.-]+\.apps\.googleusercontent\.com', client):
        raise ValueError('Esa llave no es de Google.')
    _keep('llave', json.dumps([client, secret]))


def _post(url, data, token='', as_json=False, method='POST', seconds=30):
    body = None if data is None else json.dumps(data).encode() if as_json else urllib.parse.urlencode(data).encode()
    ask = urllib.request.Request(url, body, {**({'Authorization': 'Bearer ' + token} if token else {}), **({'Content-Type': 'application/json'} if as_json else {})}, method=method)
    try:
        with urllib.request.urlopen(ask, timeout=seconds) as r:
            return json.loads(r.read(8_000_000) or b'{}')
    except urllib.error.HTTPError as error:
        try:
            row = json.loads(error.read(20000))
            why = row.get('error_description') or (row['error'].get('message') if isinstance(row.get('error'), dict) else row.get('error'))
        except (ValueError, AttributeError, KeyError):
            why = str(error.code)
        raise ValueError(f'Google dice que no: {str(why)[:200]}') from None
    except OSError:
        raise ValueError('No llego a Google. ¿Hay internet?') from None


def permit(open_url, stop=lambda: False, seconds=300):
    """Abre la página de permiso de Google en tu navegador y espera aquí la respuesta."""
    client, secret = json.loads(_read('llave') or '[null, null]')
    if not client:
        raise ValueError('Falta la llave de Google Cloud.')
    got, state, proof = {}, secrets.token_urlsafe(24), secrets.token_urlsafe(64)

    class Vuelta(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            row = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).items()}
            good = secrets.compare_digest(row.get('state', ''), state)
            if good:
                got.update(row)
            self.send_response(200 if good else 400)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.end_headers()
            self.wfile.write(('<meta charset=utf-8><body style="font:20px sans-serif;background:#10303f;color:#fff;padding:3em">' + ('Listo. Vuelve a Fotos.' if good and 'code' in row else 'No se ha dado el permiso.')).encode())

        def log_message(self, *_):
            pass
    with http.server.HTTPServer(('127.0.0.1', 0), Vuelta) as server:
        server.timeout, back = 1, f'http://127.0.0.1:{server.server_port}'
        challenge = base64.urlsafe_b64encode(hashlib.sha256(proof.encode()).digest()).rstrip(b'=').decode()
        open_url(AUTH + '?' + urllib.parse.urlencode({'client_id': client, 'redirect_uri': back, 'response_type': 'code', 'scope': SCOPE, 'state': state, 'code_challenge': challenge, 'code_challenge_method': 'S256', 'access_type': 'offline', 'prompt': 'consent'}))
        end = time.monotonic() + seconds
        while not got and time.monotonic() < end and not stop():
            server.handle_request()
    if 'code' not in got:
        raise ValueError('No ha llegado el permiso de Google.')
    row = _post(TOKEN, {'client_id': client, 'client_secret': secret, 'code': got['code'], 'code_verifier': proof, 'grant_type': 'authorization_code', 'redirect_uri': back})
    if not row.get('refresh_token'):
        raise ValueError('Google no ha dado un permiso que dure. Prueba otra vez.')
    _keep('permiso', row['refresh_token'])


def _token():
    client, secret = json.loads(_read('llave') or '[null, null]')
    try:
        return _post(TOKEN, {'client_id': client, 'client_secret': secret, 'refresh_token': _read('permiso') or '', 'grant_type': 'refresh_token'})['access_token']
    except ValueError as error:
        if 'no llego' in str(error).lower():
            raise
        Secret, schema = _wallet()
        Secret.password_clear_sync(schema, {'que': 'permiso'}, None)
        raise ValueError('El permiso de Google ha caducado. Vuelve a conectarlo.') from None


def _safe(url):
    host = urllib.parse.urlsplit(url).hostname or ''
    return url.startswith('https://') and (host.endswith('.googleusercontent.com') or host.endswith('.google.com'))


def choose(open_url, tell=lambda done, all_: None, stop=lambda: False):
    """Abre la web de Google para elegir, espera, y trae las elegidas. Devuelve (nuevas, repetidas)."""
    token, born = _token(), time.monotonic()
    row = _post(API + '/sessions', {}, token, True)
    ident = urllib.parse.quote(row['id'], safe='')
    if not _safe(row['pickerUri']):
        raise ValueError('Google ha contestado algo raro.')
    open_url(row['pickerUri'] + '/autoclose')
    end = time.monotonic() + 1500
    try:
        while not row.get('mediaItemsSet'):
            if stop() or time.monotonic() > end:
                return 0, 0
            time.sleep(max(2.0, min(15.0, float(re.sub(r'[^\d.]', '', str((row.get('pollingConfig') or {}).get('pollInterval') or '5')) or 5))))
            row = _post(f'{API}/sessions/{ident}', None, token, method='GET')
        items, page = [], ''
        while True:
            got = _post(f'{API}/mediaItems?sessionId={ident}&pageSize=100' + (f'&pageToken={urllib.parse.quote(page, safe="")}' if page else ''), None, token, method='GET')
            items += got.get('mediaItems') or []
            page = got.get('nextPageToken')
            if not page:
                break
        new = again = 0
        for k, item in enumerate(items):
            if stop():
                break
            if time.monotonic() - born > 2900:           # el pase de Google dura una hora
                token, born = _token(), time.monotonic()
            media = item['mediaFile']
            if not _safe(media['baseUrl']):
                continue
            ask = urllib.request.Request(media['baseUrl'] + ('=dv' if item.get('type') == 'VIDEO' else '=d'), headers={'Authorization': 'Bearer ' + token})
            with urllib.request.urlopen(ask, timeout=60) as stream:
                fresh = motor._place(stream, media.get('filename') or 'foto.jpg', motor.utc(str(item.get('createTime') or '')), '', {}, 'google:' + item['id'])
            new, again = new + fresh, again + (not fresh)
            tell(k + 1, len(items))
        return new, again
    except urllib.error.URLError:
        raise ValueError('Se ha cortado la descarga. Las que han llegado ya están; vuelve a elegir las que falten.') from None
    finally:
        try:
            _post(f'{API}/sessions/{ident}', None, token, method='DELETE')
        except ValueError:
            pass
