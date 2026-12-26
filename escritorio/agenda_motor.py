"""La agenda por dentro: tus citas en este PC, calendarios de fuera (iCal) que se leen y se refrescan, repeticiones y avisos.

    agenda_motor.py avisa        lo que toca en los próximos minutos (nimbo-agenda.timer)
    agenda_motor.py di UID DÍA   el aviso de una cita, si sigue en pie
"""
import contextlib
import hashlib
import html
import json
import os
import re
import sqlite3
import subprocess
import sys
import time
import urllib.parse
import urllib.request
import uuid
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

FILE = Path.home() / '.local/share/nimbo-agenda/agenda.sqlite'
COLORS = ('#ff8f6b', '#25c0c8', '#f5b21d', '#5a8df0', '#9b6be0', '#2fb8a0', '#ee6fae', '#7cc043')
DAYS = ('lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo')
MONTHS = 'enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre'.split()
RULES = {'': 'No se repite', 'FREQ=DAILY': 'Cada día', 'FREQ=WEEKLY': 'Cada semana', 'FREQ=WEEKLY;INTERVAL=2': 'Cada dos semanas', 'FREQ=MONTHLY': 'Cada mes', 'FREQ=YEARLY': 'Cada año'}
WINDOWS = {'Romance Standard Time': 'Europe/Madrid', 'W. Europe Standard Time': 'Europe/Berlin', 'GMT Standard Time': 'Europe/London', 'Central Europe Standard Time': 'Europe/Budapest',
           'Eastern Standard Time': 'America/New_York', 'Pacific Standard Time': 'America/Los_Angeles', 'Central Standard Time': 'America/Chicago', 'UTC': 'UTC'}
MINE = 'mio'


def _db():
    FILE.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fresh = not FILE.exists()
    db = sqlite3.connect(FILE, timeout=6)
    if fresh:
        FILE.chmod(0o600)
    db.row_factory = sqlite3.Row
    db.executescript('''CREATE TABLE IF NOT EXISTS calendarios(id TEXT PRIMARY KEY, nombre TEXT, color TEXT, fuera INT DEFAULT 0, ver INT DEFAULT 1, visto REAL DEFAULT 0, fallo TEXT DEFAULT '');
        CREATE TABLE IF NOT EXISTS citas(uid TEXT, cal TEXT, titulo TEXT, inicio TEXT, fin TEXT, todo INT DEFAULT 0, zona TEXT DEFAULT '', sitio TEXT DEFAULT '', notas TEXT DEFAULT '',
            regla TEXT DEFAULT '', quita TEXT DEFAULT '[]', pone TEXT DEFAULT '[]', aviso INT, PRIMARY KEY(cal, uid));
        CREATE TABLE IF NOT EXISTS dichos(uid TEXT, inicio TEXT, PRIMARY KEY(uid, inicio));''')
    db.execute("INSERT OR IGNORE INTO calendarios(id, nombre, color) VALUES(?, 'Mi agenda', ?)", (MINE, COLORS[0]))
    return db


@contextlib.contextmanager
def base():
    with contextlib.closing(_db()) as db, db:
        yield db


def _safe(value):
    return datetime.fromisoformat(value)


# ---------- calendarios ----------
def calendars():
    with base() as db:
        return [dict(r) for r in db.execute("SELECT *, (SELECT COUNT(*) FROM citas WHERE cal=calendarios.id) citas FROM calendarios ORDER BY fuera, nombre COLLATE NOCASE")]


def tune(ident, **changes):
    with base() as db:
        for key in ('nombre', 'color', 'ver'):
            if key in changes:
                db.execute(f'UPDATE calendarios SET {key}=? WHERE id=?', (changes[key], ident))


def _secret():
    from gi.repository import Secret
    return Secret, Secret.Schema.new('org.nimbo.Agenda', Secret.SchemaFlags.NONE, {'calendario': Secret.SchemaAttributeType.STRING})


def keep_address(ident, url):
    """La dirección secreta de un calendario es una llave: va a la cartera del sistema."""
    Secret, schema = _secret()
    if not Secret.password_store_sync(schema, {'calendario': ident}, Secret.COLLECTION_DEFAULT, 'Calendario de Ágora', url, None):
        raise ValueError('La cartera del sistema no ha guardado la dirección.')


def address_of(ident):
    Secret, schema = _secret()
    return Secret.password_lookup_sync(schema, {'calendario': ident}, None)


def drop_address(ident):
    Secret, schema = _secret()
    Secret.password_clear_sync(schema, {'calendario': ident}, None)


def fetch(url):
    url = re.sub(r'^webcals?://', 'https://', url.strip())
    if urllib.parse.urlsplit(url).scheme != 'https':
        raise ValueError('La dirección tiene que empezar por https:// o webcal://')

    class Solo(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, new):
            if urllib.parse.urlsplit(new).scheme != 'https':
                raise ValueError('Ese calendario manda a una dirección sin cifrar.')
            return super().redirect_request(req, fp, code, msg, headers, new)
    try:
        with urllib.request.build_opener(Solo).open(urllib.request.Request(url, headers={'User-Agent': 'agenda/1.0'}), timeout=25) as r:
            raw = r.read(30_000_001)
    except urllib.error.HTTPError as error:
        raise ValueError('Esa dirección ya no vale. Cópiala otra vez del calendario.' if error.code in (401, 403, 404, 410) else f'El calendario contesta con un error ({error.code}).') from None
    except OSError:
        raise ValueError('No llego a ese calendario. ¿Hay internet?') from None
    if len(raw) > 30_000_000:
        raise ValueError('Ese calendario es demasiado grande.')
    text = raw.decode('utf-8', 'replace')
    if 'BEGIN:VCALENDAR' not in text[:2000]:
        raise ValueError('Ahí no hay un calendario. En Google es la «Dirección secreta en formato iCal».')
    return text


def subscribe(url, name='', color=''):
    text = fetch(url)
    said, rows = parse(text)
    ident = 'f' + hashlib.sha256(url.strip().encode()).hexdigest()[:14]
    keep_address(ident, url.strip())
    with base() as db:
        n = db.execute('SELECT COUNT(*) FROM calendarios').fetchone()[0]
        db.execute('INSERT INTO calendarios(id, nombre, color, fuera) VALUES(?,?,?,1) ON CONFLICT(id) DO UPDATE SET nombre=excluded.nombre', (ident, name or said or 'Calendario', color or COLORS[n % len(COLORS)]))
    fill(ident, rows)
    return ident, len(rows)


def fill(ident, rows):
    with base() as db:
        db.execute('DELETE FROM citas WHERE cal=?', (ident,))
        db.executemany('INSERT OR REPLACE INTO citas(uid,cal,titulo,inicio,fin,todo,zona,sitio,notas,regla,quita,pone,aviso) VALUES(:uid,:cal,:titulo,:inicio,:fin,:todo,:zona,:sitio,:notas,:regla,:quita,:pone,:aviso)', [{**r, 'cal': ident} for r in rows])
        db.execute("UPDATE calendarios SET visto=?, fallo='' WHERE id=?", (time.time(), ident))


def refresh(older=1500):
    """Los de fuera, si hace rato que no se miran. Uno que falle no para a los demás."""
    done = 0
    for c in calendars():
        if c['fuera'] and time.time() - c['visto'] > older:
            try:
                url = address_of(c['id'])
                if not url:
                    raise ValueError('Falta su dirección en la cartera. Quítalo y añádelo otra vez.')
                fill(c['id'], parse(fetch(url))[1])
                done += 1
            except Exception as error:
                with base() as db:
                    db.execute('UPDATE calendarios SET fallo=? WHERE id=?', (str(error)[:200] if isinstance(error, ValueError) else 'No he podido leerlo.', c['id']))
    return done


def drop_calendar(ident):
    if ident == MINE:
        raise ValueError('Tu agenda de este PC no se quita.')
    with base() as db:
        db.execute('DELETE FROM citas WHERE cal=?', (ident,))
        db.execute('DELETE FROM calendarios WHERE id=?', (ident,))
    with contextlib.suppress(Exception):
        drop_address(ident)


# ---------- iCal ----------
def _clean(value):
    return re.sub(r'\\([nN,;\\])', lambda m: '\n' if m[1] in 'nN' else m[1], value).strip()


def _zone(name):
    name = WINDOWS.get(name.strip('"'), name.strip('"'))
    try:
        ZoneInfo(name)
        return name
    except Exception:
        return ''


def _moment(params, value):
    """(texto ISO sin zona, ¿todo el día?, zona)"""
    if re.fullmatch(r'\d{8}', value):
        return f'{value[:4]}-{value[4:6]}-{value[6:]}', True, ''
    m = re.fullmatch(r'(\d{4})(\d\d)(\d\d)T(\d\d)(\d\d)(\d\d)?(Z?)', value)
    if not m:
        raise ValueError(value)
    zone = 'UTC' if m[7] else _zone(params.get('TZID', ''))
    return f'{m[1]}-{m[2]}-{m[3]}T{m[4]}:{m[5]}', False, zone


def _span(value):
    m = re.fullmatch(r'([+-]?)P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?', value)
    if not m:
        return timedelta(hours=1)
    w, d, h, mi, s = (int(x or 0) for x in m.groups()[1:])
    return timedelta(weeks=w, days=d, hours=h, minutes=mi, seconds=s) * (-1 if m[1] == '-' else 1)


def parse(text):
    """(nombre del calendario, citas). Lo que venga roto se salta."""
    lines = re.sub(r'\r?\n[ \t]', '', text).splitlines()
    name, rows, changed, now, depth = '', [], [], None, []
    for line in lines:
        m = re.match(r'([A-Za-z0-9-]+)((?:;[^:;="]+=(?:"[^"]*"|[^:;"]*))*):(.*)', line)
        if not m:
            continue
        key, params, value = m[1].upper(), {k.upper(): v for k, _, v in (p.partition('=') for p in re.findall(r';([^:;="]+=(?:"[^"]*"|[^:;"]*))', m[2]))}, m[3]
        if key == 'BEGIN':
            depth.append(value.upper())
            if value.upper() == 'VEVENT':
                now = {'quita': [], 'pone': []}
        elif key == 'END':
            if depth:
                depth.pop()
            if value.upper() == 'VEVENT' and now is not None:
                (changed if now.get('cambia') else rows).append(now)
                now = None
        elif key == 'X-WR-CALNAME' and now is None:
            name = _clean(value)
        elif now is not None and depth and depth[-1] == 'VEVENT':
            with contextlib.suppress(ValueError):
                if key in ('SUMMARY', 'LOCATION', 'DESCRIPTION', 'UID', 'STATUS', 'URL'):
                    now[key] = _clean(value)
                elif key in ('DTSTART', 'DTEND'):
                    now[key] = _moment(params, value)
                elif key == 'DURATION':
                    now[key] = _span(value)
                elif key == 'RRULE':
                    now[key] = value
                elif key in ('EXDATE', 'RDATE'):
                    now['quita' if key == 'EXDATE' else 'pone'] += [_moment(params, v) for v in value.split(',') if '/' not in v]
                elif key == 'RECURRENCE-ID':
                    now['cambia'] = _moment(params, value)
    out, by = [], {}
    for r in rows + changed:
        if 'DTSTART' not in r or r.get('STATUS') == 'CANCELLED' and not r.get('cambia'):
            continue
        start, whole, zone = r['DTSTART']
        begin = _safe(start)
        if 'DTEND' in r:
            end = _safe(to_zone(r['DTEND'], zone))
        else:
            end = begin + (r.get('DURATION') or timedelta(days=1 if whole else 0, hours=0 if whole else 1))
        uid = r.get('UID') or hashlib.sha256(f"{r.get('SUMMARY')}{start}".encode()).hexdigest()[:24]
        if r.get('cambia'):                              # una vez suelta de algo que se repite: sale de la serie y va por su cuenta
            if uid in by:
                by[uid]['quita'].append(to_zone(r['cambia'], by[uid]['zona']))
            if r.get('STATUS') == 'CANCELLED':
                continue
            uid = f"{uid}#{r['cambia'][0]}"
        row = {'uid': uid[:300], 'titulo': (r.get('SUMMARY') or 'Sin título')[:300], 'inicio': start, 'fin': end.isoformat(timespec='minutes')[:10 if whole else 16], 'todo': int(whole), 'zona': zone, 'sitio': r.get('LOCATION', '')[:300],
               'notas': '\n'.join(x for x in (r.get('DESCRIPTION', '')[:4000], r.get('URL', '')[:500]) if x), 'regla': r.get('RRULE', '')[:400], 'quita': [to_zone(x, zone) for x in r['quita']], 'pone': [to_zone(x, zone) for x in r['pone']], 'aviso': None}
        out.append(row)
        by.setdefault(uid, row)
    return name, [{**r, 'quita': json.dumps(r['quita']), 'pone': json.dumps(r['pone'])} for r in out]


def to_zone(moment, zone):
    """Ese momento, dicho en otra zona."""
    text, whole, own = moment
    if whole or own == zone:
        return text
    at = _safe(text).replace(tzinfo=ZoneInfo(own)) if own else _safe(text).astimezone()
    return (at.astimezone(ZoneInfo(zone)) if zone else at.astimezone()).strftime('%Y-%m-%dT%H:%M')


def local(at, zone):
    return at.replace(tzinfo=ZoneInfo(zone)).astimezone().replace(tzinfo=None) if zone else at


# ---------- citas ----------
def between(a, b, hidden=False):
    """Las citas que tocan [a, b), ya repetidas: [{…, 'de': datetime, 'a': datetime}]. Horas de aquí."""
    from dateutil.rrule import rrulestr
    out = []
    with base() as db:
        rows = [dict(r) for r in db.execute('SELECT c.*, k.color, k.nombre calendario, k.fuera FROM citas c JOIN calendarios k ON k.id=c.cal WHERE (k.ver=1 OR ?)' + " AND (c.regla<>'' OR c.pone<>'[]' OR (c.inicio<? AND c.fin>=?))",
                                            (hidden, (b + timedelta(days=1)).isoformat(), (a - timedelta(days=2)).isoformat()))]
    for r in rows:
        start, long = _safe(r['inicio']), _safe(r['fin']) - _safe(r['inicio'])
        gone, times = {x[:16] for x in json.loads(r['quita'])}, [start]
        if r['regla']:
            rule = re.sub(r'UNTIL=(\d{8})(T\d{6}Z?)?', lambda m: 'UNTIL=' + m[1] + ('T235959' if not m[2] or not m[2].endswith('Z') else 'T' + to_zone((f'{m[1][:4]}-{m[1][4:6]}-{m[1][6:]}T{m[2][1:3]}:{m[2][3:5]}', False, 'UTC'), r['zona'])[11:].replace(':', '') + '59'), r['regla'])
            with contextlib.suppress(Exception):
                times = rrulestr(rule, dtstart=start).between(a - long - timedelta(days=1), b + timedelta(days=1), inc=True)[:800]
        times = {*times, *(_safe(x) for x in json.loads(r['pone']))}
        for t in times:
            if (t.isoformat(timespec='minutes') if not r['todo'] else t.isoformat()[:10]) in gone or t.isoformat()[:10] in gone:
                continue
            de, to = (t, t + long) if r['todo'] else (local(t, r['zona']), local(t + long, r['zona']))
            if de < b and (to > a or de >= a):
                out.append({**r, 'de': de, 'a': to})
    out += birthdays(a, b)
    return sorted(out, key=lambda r: (r['de'].date(), not r['todo'], r['de'], r['titulo'].casefold()))


def birthdays(a, b):
    """Los cumpleaños de tus contactos."""
    out = []
    with contextlib.suppress(Exception):
        import contactos_motor
        for p in contactos_motor.born():
            for year in range(a.year, b.year + 1):
                with contextlib.suppress(ValueError):
                    day = datetime(year, *p['cumple'])
                    if a <= day < b or a < day + timedelta(days=1) <= b:
                        out.append({'uid': 'cumple-' + p['id'], 'cal': 'cumple', 'titulo': 'Cumple de ' + p['nombre'], 'inicio': '', 'fin': '', 'todo': 1, 'zona': '', 'sitio': '', 'notas': '', 'regla': '', 'aviso': None, 'color': '#ee6fae',
                                    'calendario': 'Cumpleaños', 'fuera': 1, 'de': day, 'a': day + timedelta(days=1), 'persona': p['id']})
    return out


def one(uid, cal=None):
    with base() as db:
        r = db.execute('SELECT c.*, k.color, k.nombre calendario, k.fuera FROM citas c JOIN calendarios k ON k.id=c.cal WHERE c.uid=?' + (' AND c.cal=?' if cal else ''), (uid, cal) if cal else (uid,)).fetchone()
    return dict(r) if r else None


def save(row):
    """Guarda una cita tuya. Da su uid."""
    title = ' '.join(str(row.get('titulo') or '').split())[:300]
    if not title:
        raise ValueError('Ponle un título.')
    whole = bool(row.get('todo'))
    start, end = (_safe(row[k]) if isinstance(row[k], str) else row[k] for k in ('inicio', 'fin'))
    if end < start or not whole and end == start and row.get('fin') is None:
        raise ValueError('Termina antes de empezar.')
    if row.get('regla'):
        from dateutil.rrule import rrulestr
        rrulestr(row['regla'], dtstart=start)
    uid = row.get('uid') or f'{uuid.uuid4()}@agora'
    cut = 10 if whole else 16
    with base() as db:
        db.execute('''INSERT INTO citas(uid,cal,titulo,inicio,fin,todo,zona,sitio,notas,regla,quita,pone,aviso) VALUES(?,?,?,?,?,?,'',?,?,?,?,'[]',?)
            ON CONFLICT(cal, uid) DO UPDATE SET titulo=excluded.titulo, inicio=excluded.inicio, fin=excluded.fin, todo=excluded.todo, zona='', sitio=excluded.sitio, notas=excluded.notas, regla=excluded.regla, quita=excluded.quita, aviso=excluded.aviso''',
                   (uid, MINE, title, start.isoformat(timespec='minutes')[:cut], end.isoformat(timespec='minutes')[:cut], int(whole), str(row.get('sitio') or '')[:300], str(row.get('notas') or '')[:8000], row.get('regla') or '', json.dumps(row.get('quita') or []), row.get('aviso')))
        db.execute('DELETE FROM dichos WHERE uid=?', (uid,))
    return uid


def skip(uid, day):
    """Quitar solo ese día de algo que se repite."""
    row = one(uid, MINE)
    if row:
        with base() as db:
            db.execute('UPDATE citas SET quita=? WHERE cal=? AND uid=?', (json.dumps([*json.loads(row['quita']), day.isoformat()[:10]]), MINE, uid))


def drop(uid):
    """La quita y la devuelve entera, para poder deshacer."""
    row = one(uid, MINE)
    if row:
        with base() as db:
            db.execute('DELETE FROM citas WHERE cal=? AND uid=?', (MINE, uid))
    return row


def back(row):
    with base() as db:
        db.execute('INSERT OR REPLACE INTO citas(uid,cal,titulo,inicio,fin,todo,zona,sitio,notas,regla,quita,pone,aviso) VALUES(:uid,:cal,:titulo,:inicio,:fin,:todo,:zona,:sitio,:notas,:regla,:quita,:pone,:aviso)', row)


def search(words, most=12):
    want = words.split()
    if not want:
        return []
    with base() as db:
        rows = [dict(r) for r in db.execute('SELECT c.*, k.nombre calendario, k.color FROM citas c JOIN calendarios k ON k.id=c.cal WHERE ' + ' AND '.join('(titulo LIKE ? OR sitio LIKE ? OR notas LIKE ?)' for _ in want) + ' ORDER BY ABS(julianday(inicio)-julianday(\'now\')) LIMIT ?', [*(f'%{w}%' for w in want for _ in range(3)), most])]
    return rows


# ---------- entender lo escrito ----------
def understand(text, now=None):
    """«Cena con Ana el viernes a las 21» → una cita a medio rellenar. Si no dice cuándo, mañana a las 10 y 'seguro' en False."""
    import lupa_motor
    from pedidos import plain
    now = now or datetime.now()
    low = plain(text)
    day, sure, spent = None, False, []
    m = re.search(r'\b(?:(?:el|este|proximo|para el)\s+)*(lunes|martes|miercoles|jueves|viernes|sabado|domingo)\b(\s+(?:que viene|proximo))?', low)
    dated = lupa_motor.when(text, now)
    if dated:
        day, sure = dated[0].date(), True
    elif re.search(r'\bhoy\b|\besta (?:tarde|noche)\b', low):
        day, sure = now.date(), True
    elif m:
        ahead = (('lunes', 'martes', 'miercoles', 'jueves', 'viernes', 'sabado', 'domingo').index(m[1]) - now.weekday()) % 7 or 7
        day, sure = now.date() + timedelta(days=ahead), True
    words = {'una': 1, 'dos': 2, 'tres': 3, 'cuatro': 4, 'cinco': 5, 'seis': 6, 'siete': 7, 'ocho': 8, 'nueve': 9, 'diez': 10, 'once': 11, 'doce': 12}
    h = re.search(r'\b(?:a|sobre|desde) las? (\d{1,2}|' + '|'.join(words) + r')(?:[:.h](\d{2}))?( y media| y cuarto| menos cuarto)?(?:\s*(?:de|por) la (manana|tarde|noche))?', low) or re.search(r'\b(\d{1,2})[:h](\d{2})\b()()', low)
    whole = h is None
    hour, minute = 0, 0
    if h:
        hour = int(h[1]) if h[1].isdigit() else words[h[1]]
        minute = int(h[2] or {' y media': 30, ' y cuarto': 15, ' menos cuarto': -15}.get(h[3], 0))
        if hour > 23 or minute > 59:
            whole, hour, minute = True, 0, 0
        elif hour < 12 and (h[4] in ('tarde', 'noche') or not h[4] and (re.search(r'\besta (?:tarde|noche)\b|por la (?:tarde|noche)', low) or hour < 8 and h[1] == h[1].lstrip('0'))):
            hour += 12
    base_day = day or (now + timedelta(days=0 if h and now.hour * 60 + now.minute < hour * 60 + minute else 1)).date()
    start = datetime(base_day.year, base_day.month, base_day.day) + timedelta(hours=hour, minutes=minute)
    title = text
    for bit in (r'(?i)\b(?:el |este |para el |próximo |proximo )*(?:lunes|martes|mi[eé]rcoles|jueves|viernes|s[aá]bado|domingo)\b(?: que viene| pr[oó]ximo)?', r'(?i)\b(?:pasado mañana|mañana(?! por)|hoy|esta (?:tarde|noche)|por la (?:mañana|tarde|noche))\b',
                r'(?i)\b(?:a|sobre|desde) las? (?:\d{1,2}(?:[:.h]\d{2})?|' + '|'.join(words) + r')(?: y media| y cuarto| menos cuarto)?(?:\s*(?:de|por) la (?:mañana|tarde|noche))?(?:\s*h\b)?', r'\b\d{1,2}[:h]\d{2}\b',
                r'(?i)\b(?:el |día )*\d{1,2} de (?:' + '|'.join(MONTHS) + r')(?: de(?:l)? \d{4})?', r'\b\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?\b'):
        title = re.sub(bit, ' ', title)
    title = re.sub(r'\s+([,.;])', r'\1', ' '.join(title.split())).strip(' ,.;-')
    title = re.sub(r'(?i)^(?:apunta|anota|recu[eé]rdame|ponme|pon|crea|añade)(?: (?:que tengo|una cita|una reuni[oó]n|la cita))?(?: (?:de|para|con))?\s+', '', title)
    return {'titulo': (title[:1].upper() + title[1:])[:200] or 'Cita', 'inicio': start.isoformat(timespec='minutes')[:10 if whole else 16], 'fin': (start + (timedelta(days=1) if whole else timedelta(hours=1))).isoformat(timespec='minutes')[:10 if whole else 16], 'todo': whole, 'seguro': sure or bool(h)}


_near = [0.0, []]


def near(days=14, every=30):
    """[{start, title}] de los próximos días, para quien pregunta cada segundo: se mira de verdad cada medio minuto."""
    if time.monotonic() - _near[0] > every or not _near[0]:
        day = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        rows = []
        with contextlib.suppress(Exception):
            rows = [{'start': r['de'].isoformat(timespec='minutes')[:10 if r['todo'] else 16], 'title': r['titulo']} for r in between(day, day + timedelta(days=days))]
        _near[:] = time.monotonic(), rows
    return _near[1]


# ---------- decirlo ----------
def said_day(day, now=None):
    day, now = day.date() if isinstance(day, datetime) else day, (now or datetime.now()).date()
    near = {0: 'Hoy', 1: 'Mañana', -1: 'Ayer'}.get((day - now).days)
    return near or f'{DAYS[day.weekday()].capitalize()} {day.day} de {MONTHS[day.month - 1]}' + ('' if day.year == now.year else f' de {day.year}')


def said_time(r):
    return 'Todo el día' if r['todo'] else f"{r['de']:%H:%M}" + (f"–{r['a']:%H:%M}" if r['a'] > r['de'] else '')


def ics(rows):
    safe = lambda t: str(t).replace('\\', '\\\\').replace(';', '\\;').replace(',', '\\,').replace('\n', '\\n')
    out = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Agora//Agenda//ES']
    for r in rows:
        kind = ';VALUE=DATE' if r['todo'] else f";TZID={r['zona']}" if r['zona'] not in ('', 'UTC') else ''
        form = lambda t: re.sub(r'[-:]', '', t) + ('' if r['todo'] else '00' + ('Z' if r['zona'] == 'UTC' else ''))
        out += ['BEGIN:VEVENT', 'UID:' + r['uid'], f'DTSTAMP:{datetime.now(UTC):%Y%m%dT%H%M%SZ}', f"DTSTART{kind}:{form(r['inicio'])}", f"DTEND{kind}:{form(r['fin'])}", 'SUMMARY:' + safe(r['titulo'])]
        out += [f'{k}:{safe(r[v])}' for k, v in (('LOCATION', 'sitio'), ('DESCRIPTION', 'notas')) if r[v]] + (['RRULE:' + r['regla']] if r['regla'] else [])
        out += [f'EXDATE{kind}:{form(x) if r["todo"] or len(x) > 10 else form(x + r["inicio"][10:])}' for x in json.loads(r['quita'])] + ['END:VEVENT']
    folded = []
    for line in [*out, 'END:VCALENDAR']:
        while len(line.encode()) > 74:
            cut = 74
            while len(line[:cut].encode()) > 74:
                cut -= 1
            folded.append(line[:cut])
            line = ' ' + line[cut:]
        folded.append(line)
    return '\r\n'.join(folded) + '\r\n'


def bring(text):
    """Un .ics suelto: sus citas pasan a tu agenda."""
    _name, rows = parse(text)
    with base() as db:
        for r in rows:
            db.execute('INSERT OR REPLACE INTO citas(uid,cal,titulo,inicio,fin,todo,zona,sitio,notas,regla,quita,pone,aviso) VALUES(:uid,:cal,:titulo,:inicio,:fin,:todo,:zona,:sitio,:notas,:regla,:quita,:pone,30)', {**r, 'cal': MINE})
    return [r['uid'] for r in rows]


# ---------- avisos ----------
def ringing(now=None, ahead=330):
    """[(momento del aviso, cita)] de lo que toca ya o en unos minutos y no se ha dicho."""
    now = now or datetime.now()
    out = []
    with base() as db:
        told = {tuple(r) for r in db.execute('SELECT uid, inicio FROM dichos')}
    for r in between(now - timedelta(hours=12), now + timedelta(days=8)):
        minutes = r['aviso'] if r['aviso'] is not None else (15 if r['cal'] != MINE and not r['todo'] else None)
        if minutes is None or minutes < 0:
            continue
        at = r['de'] - timedelta(minutes=minutes) + (timedelta(hours=9) if r['todo'] else timedelta())
        late = r['a'] if r['todo'] else max(r['a'], r['de'] + timedelta(minutes=10))
        if at <= now + timedelta(seconds=ahead) and now < late and (r['uid'], r['de'].isoformat()) not in told:
            out.append((at, r))
    return out


def tell(r):
    when = 'Hoy' if r['todo'] else f"A las {r['de']:%H:%M}" if r['de'].date() == datetime.now().date() else f"{said_day(r['de'])}, {r['de']:%H:%M}"
    subprocess.run(['notify-send', '-a', 'Agenda', '-i', 'org.nimbo.Agenda', '-h', 'string:desktop-entry:org.nimbo.Agenda', '--', r['titulo'][:80], html.escape(when + (f" · {r['sitio'][:80]}" if r['sitio'] else ''))], timeout=10, check=False)


def ring():
    now = datetime.now()
    for at, r in ringing(now):
        with base() as db:
            if not db.execute('INSERT OR IGNORE INTO dichos VALUES(?,?)', (r['uid'], r['de'].isoformat())).rowcount:
                continue
        wait = (at - now).total_seconds()
        if wait < 5:
            tell(r)
        else:
            subprocess.run(['systemd-run', '--user', '--quiet', '--collect', f'--on-active={int(wait)}s', '--timer-property=AccuracySec=2s', '/usr/bin/python', str(Path(__file__).resolve()), 'di', r['uid'], r['de'].isoformat()], timeout=10, check=False)
    with base() as db:
        db.execute('DELETE FROM dichos WHERE inicio<?', ((now - timedelta(days=20)).isoformat(),))


if __name__ == '__main__':
    os.umask(0o077)
    sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path.home() / '.local/share/taller')]
    if sys.argv[1:] == ['avisa']:
        refresh()
        ring()
    elif sys.argv[1:2] == ['di'] and len(sys.argv) == 4:
        at = _safe(sys.argv[3])
        hit = next((r for r in between(at - timedelta(minutes=1), at + timedelta(days=1)) if r['uid'] == sys.argv[2] and r['de'] == at), None)
        if hit:                                          # si la has movido o quitado mientras, no suena
            tell(hit)
    else:
        print(__doc__)
