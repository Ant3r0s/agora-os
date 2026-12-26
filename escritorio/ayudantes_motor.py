"""Los habitantes ayudan en tus programas: qué pueden ofrecer, y cuándo callarse. Aquí no hay pantalla ni IA.

Todo sale de lo que ya hay en este PC: fechas de archivos, el correo ya bajado, tu historial y tu agenda. No gasta tokens.
Una oferta es {'tema','marca','app','texto','hace','lugar'}: 'marca' distingue de qué se habla, para no repetirlo; 'hace' es lo que pasa si dices que sí.
Lo que se guarda es la huella de lo dicho, nunca su texto.
"""
import hashlib
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(1, str(Path.home() / '.local/share/taller'))
import nimbo_orden  # noqa: E402

HOME = Path.home()
CONF, SAID = HOME / '.config/nimbo/ayudantes.json', HOME / '.local/state/nimbo/ayudantes.json'
GAP, SAME = 120, 900                                     # segundos entre ofertas, y entre dos del mismo tema
MESSY, TIRED, REST = 25, 3, 3 * 86400                    # archivos sueltos para ofrecer ordenar; veces sin caso antes de callarse, y cuánto
FILES, MAIL, WEB, DIARY = 'org.nimbo.Archivos', 'org.nimbo.Correo', 'org.nimbo.Navegador', 'org.nimbo.Agenda'
TOPICS = {'guardado': 'Lo último que guardaste', 'ordenar': 'Ordenar Descargas', 'correo': 'Correo nuevo', 'borrador': 'Correos a medias', 'web': 'La última página', 'cita': 'Lo próximo de la agenda', 'pregunta': 'Preguntas de la ciudad'}


def _read(path):
    try:
        row = json.loads(path.read_text())
        return row if isinstance(row, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(path, row):
    path.parent.mkdir(parents=True, exist_ok=True)
    new = path.with_suffix('.nuevo')
    with os.fdopen(os.open(new, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), 'w') as f:
        json.dump(row, f)
    new.replace(path)


def settings(**changes):
    now = {'activo': _read(CONF).get('activo') is not False} | changes
    if changes:
        _write(CONF, now)
        if changes.get('activo'):                        # al volver a encenderlo, borrón y cuenta nueva
            _write(SAID, {**_read(SAID), 'caso': {}, 'calla': {}})
    return now


# ---------- cuándo hablar ----------
def print_of(offer):
    return hashlib.sha256(f"{offer['tema']}|{offer['marca']}".encode()).hexdigest()[:16]


def allowed(offer, now=None):
    now, row = now or time.time(), _read(SAID)
    topic = offer['tema']
    return not (print_of(offer) in row.get('dicho', {}) or now < row.get('calla', {}).get(topic, 0) or now - row.get('ultima', 0) < GAP or now - row.get('temas', {}).get(topic, 0) < SAME)


def spoken(offer, now=None):
    """Se ha dicho. Cuenta como no hecho caso hasta que se acepte."""
    now, row = now or time.time(), _read(SAID)
    topic, seen = offer['tema'], {k: t for k, t in row.get('dicho', {}).items() if now - t < 30 * 86400}
    seen[print_of(offer)] = now
    tired = row.get('caso', {}).get(topic, 0) + 1
    quiet = dict(row.get('calla', {}))
    if tired >= TIRED:
        tired, quiet[topic] = 0, now + REST
    _write(SAID, {'dicho': seen, 'ultima': now, 'temas': {**row.get('temas', {}), topic: now}, 'caso': {**row.get('caso', {}), topic: tired}, 'calla': quiet})


def taken(topic):
    row = _read(SAID)
    _write(SAID, {**row, 'caso': {**row.get('caso', {}), topic: 0}, 'calla': {k: v for k, v in row.get('calla', {}).items() if k != topic}})


def hush(topic, days=36500):
    row = _read(SAID)
    _write(SAID, {**row, 'calla': {**row.get('calla', {}), topic: time.time() + days * 86400}})


# ---------- qué ofrecer ----------
def ago(at, now=None):
    s = max(0, (now or time.time()) - at)
    if s < 90:
        return 'ahora mismo'
    if s < 3600:
        return f'hace {round(s / 60)} min'
    if s < 86400:
        n = round(s / 3600)
        return f'hace {n} hora' + 's' * (n != 1)
    n = round(s / 86400)
    return 'ayer' if n == 1 else f'hace {n} días'


def short(text, most=46):
    text = ' '.join(str(text).split())
    return text if len(text) <= most else text[:most - 1].rstrip() + '…'


def places():
    names = ('Downloads', 'Descargas', 'Documents', 'Documentos', 'Desktop', 'Escritorio', 'Pictures', 'Imágenes')
    return [p for n in names if (p := HOME / n).is_dir() and not p.is_symlink()]


def loose(folder):
    """[(fecha, ruta)] de los archivos sueltos de una carpeta que ya están enteros."""
    out = []
    try:
        with os.scandir(folder) as rows:
            for e in rows:
                if not e.name.startswith('.') and not e.name.lower().endswith(nimbo_orden.PARTIAL) and e.is_file(follow_symlinks=False) and (s := e.stat()).st_size:
                    out.append((s.st_mtime, e.path))
    except OSError:
        pass
    return out


def last_saved(within=7 * 86400, now=None):
    """(fecha, ruta) de lo último que se guardó o se bajó, o None."""
    import nimbo_seguir
    now, rows = now or time.time(), [r for p in places() for r in loose(p)]
    for path in nimbo_seguir.documents(12):
        try:
            rows.append((os.stat(path).st_mtime, path))
        except OSError:
            continue
    rows = [r for r in rows if 0 <= now - r[0] < within]
    return max(rows, default=None)


def show_file(found, words):
    at, path = found
    return {'tema': 'guardado', 'marca': f'{path}|{int(at)}', 'app': FILES, 'texto': words, 'hace': {'metodo': 'Hacer', 'dato': {'op': 'ensenar', 'ruta': path}}}


def files():
    out = []
    found = last_saved()
    if found:
        out.append(show_file(found, f'Lo último que guardaste es «{short(os.path.basename(found[1]))}», {ago(found[0])}. ¿Te lo enseño?'))
    heap = len(loose(nimbo_orden.downloads()))
    if heap >= MESSY:
        out.append({'tema': 'ordenar', 'marca': f'{datetime.now():%G-%V}', 'app': FILES, 'texto': f'Tienes {heap} archivos sueltos en Descargas. ¿Los ordenamos? Te enseño dónde iría cada uno y tú decides.', 'hace': {'ir': 'descargas'}})
    return out


def fresh_download(now=None):
    """Algo que acaba de llegar a Descargas."""
    now = now or time.time()
    found = max((r for r in loose(nimbo_orden.downloads()) if 6 < now - r[0] < 180), default=None)
    return [show_file(found, f'Ha llegado «{short(os.path.basename(found[1]))}» a Descargas. ¿Te lo enseño?')] if found else []


def unread():
    """[(cuenta, cuántos sin leer, el último)] por fecha: primero la cuenta con lo más reciente. No se conecta."""
    import correo_motor as motor
    out = []
    for conf in motor.accounts():
        account = motor.Cuenta(conf)
        rows = [r for r in account.rows(account.role('entrada') or 'INBOX', limit=300) if r.get('nuevo')]
        if rows:
            out.append((conf, len(rows), rows[0]))
    return sorted(out, key=lambda r: -r[2]['fecha'])


def drafts():
    try:
        rows = json.loads((HOME / '.local/state/nimbo/correo-borradores.json').read_text())
    except (OSError, ValueError):
        return []
    return [r for r in rows if isinstance(r, dict) and r.get('ident') and (r.get('asunto') or r.get('texto'))]


def mail(closed=False, now=None):
    import correo_motor as motor
    now, out = now or time.time(), []
    found = unread()
    if closed:
        found = [r for r in found if now - r[2]['fecha'] < 2400]
    if found:
        conf, count, r = found[0]
        who, what = short(r['nombre'] or r['de'], 28), short(r['asunto'] or 'sin asunto', 44)
        where = f" en {short(conf.get('alias') or conf['correo'].rpartition('@')[2], 22)}" if len(motor.accounts()) > 1 else ''
        words = f'Te ha escrito {who}{where}: «{what}». ¿Te lo abro?' if closed else (f'Tienes {count} sin leer{where}. ' if count > 1 else f'Hay uno sin leer{where}. ') + f'El último, de {who}: «{what}». ¿Te lo abro?'
        out.append({'tema': 'correo', 'marca': r['ident'], 'app': MAIL, 'texto': words, 'hace': {'metodo': 'Orden', 'dato': {'abre': r['ident']}}, 'luego': 'resumir'})
    if not closed and (rows := drafts()):
        r = rows[-1]
        out.append({'tema': 'borrador', 'marca': r['ident'], 'app': MAIL, 'texto': f"Dejaste a medias un correo{' para ' + short(r['para'], 30) if r.get('para') else ''}. ¿Lo seguimos?", 'hace': {'metodo': 'Orden', 'dato': {'borrador': r['ident']}}})
    return out


def web(opened=(), now=None):
    """La última página que mirabas antes y no está abierta."""
    import contigo
    import navegador_motor as nav
    now, seen = now or time.time(), {nav.clean(u) for u in opened}
    for url, title, at in nav.past(most=40):
        if now - at < 300 or now - at > 7 * 86400 or url in seen or not nav.topic(url) or not title or len(url) > 600:
            continue
        if not re.match(r'https?://[^/\s@]+/.', url) or not contigo.may(WEB, f'{title} {url}') or re.search(r'login|signin|account|checkout|oauth|cuenta', url, re.I):
            continue
        return [{'tema': 'web', 'marca': url, 'app': WEB, 'texto': f'Lo último que mirabas era «{short(title)}», {ago(at, now)}. ¿Seguimos ahí?', 'hace': {'metodo': 'Hacer', 'dato': {'op': 'abrir', 'url': url}}}]
    return []


def diary(closed=False, now=None):
    import agenda_motor as agenda
    now = now or datetime.now()
    rows = [r for r in agenda.between(now, now + (timedelta(minutes=35) if closed else timedelta(days=2))) if not r['todo'] and r['de'] > now]
    if not rows:
        return []
    r = min(rows, key=lambda x: x['de'])
    left = round((r['de'] - now).total_seconds() / 60)
    when = f'dentro de {left} min' if left < 60 else f"{'hoy' if r['de'].date() == now.date() else 'mañana' if r['de'].date() == (now + timedelta(days=1)).date() else 'pasado mañana'} a las {r['de']:%H:%M}"
    return [{'tema': 'cita', 'marca': f"{r['uid']}|{r['de'].isoformat()}", 'app': DIARY, 'texto': f"Lo próximo es «{short(r['titulo'])}», {when}. " + ('¿Te abro la agenda?' if closed else '¿Te lo enseño?'), 'hace': {'metodo': 'Orden', 'dato': {'abre': r['uid']}}}]


def city(rows):
    """Alguien de la ciudad espera que contestes."""
    row = next((r for r in rows if time.time() - r.get('at', 0) > 25), None)
    if not row:
        return []
    return [{'tema': 'pregunta', 'marca': row['id'], 'app': '', 'texto': 'En la ciudad esperan una respuesta tuya para seguir. ¿Vamos?', 'hace': {'ciudad': row.get('slot') or 'agents'}, 'casa': row.get('slot') or ''}]


def on_open(app, opened=()):
    """La primera oferta que toca al abrir un programa, o None."""
    rows = {FILES: files, MAIL: mail, WEB: lambda: web(opened), DIARY: diary}.get(app, list)()
    return next((r for r in rows if allowed(r)), None)


def on_closed(running, asks=()):
    """Lo que hay de nuevo en programas que no están abiertos, o None."""
    for app, look in (('', lambda: city(asks)), (DIARY, lambda: diary(True)), (MAIL, lambda: mail(True)), (FILES, fresh_download)):
        if not app or app not in running:
            offer = next((r for r in look() if allowed(r)), None)
            if offer:
                return offer
    return None
