"""Tus contactos: los que apuntas, los que traes de un .vcf y, para sugerir, la gente que te escribe. En este PC."""
import base64
import contextlib
import json
import quopri
import re
import sqlite3
import uuid
from pathlib import Path

FILE = Path.home() / '.local/share/nimbo-contactos/contactos.sqlite'
FIELDS = ('nombre', 'correos', 'telefonos', 'empresa', 'direccion', 'cumple', 'notas', 'cara')


def _db():
    FILE.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fresh = not FILE.exists()
    db = sqlite3.connect(FILE, timeout=4)
    if fresh:
        FILE.chmod(0o600)
    db.row_factory = sqlite3.Row
    db.execute("CREATE TABLE IF NOT EXISTS gente(id TEXT PRIMARY KEY, nombre TEXT, correos TEXT DEFAULT '[]', telefonos TEXT DEFAULT '[]', empresa TEXT DEFAULT '', direccion TEXT DEFAULT '', cumple TEXT DEFAULT '', notas TEXT DEFAULT '', cara BLOB)")
    return db


def _row(r):
    return {**dict(r), 'correos': json.loads(r['correos']), 'telefonos': json.loads(r['telefonos'])}


def everyone(words=''):
    with contextlib.closing(_db()) as db:
        rows = [_row(r) for r in db.execute('SELECT * FROM gente ORDER BY nombre COLLATE NOCASE')]
    from pedidos import plain
    want = plain(words).split()
    return [r for r in rows if all(w in plain(' '.join((r['nombre'], *r['correos'], *r['telefonos'], r['empresa'], r['notas']))) for w in want)]


def one(ident):
    with contextlib.closing(_db()) as db:
        r = db.execute('SELECT * FROM gente WHERE id=?', (ident,)).fetchone()
    return _row(r) if r else None


def by_mail(address):
    return next((r for r in everyone() if address.lower() in (c.lower() for c in r['correos'])), None)


def birth(text):
    """«1990-05-12», «12/5/1990» o «12/5» → «1990-05-12» o «--05-12»."""
    text = str(text or '').strip()
    if not text:
        return ''
    m = re.fullmatch(r'(\d{4})-?(\d{2})-?(\d{2})(?:T.*)?', text)
    y, mo, d = (m[1], m[2], m[3]) if m else (None, None, None)
    if not m and (m := re.fullmatch(r'--(\d{2})-?(\d{2})', text)):
        y, mo, d = '', m[1], m[2]
    if not m and (m := re.fullmatch(r'(\d{1,2})[/.-](\d{1,2})(?:[/.-](\d{4}))?', text)):
        y, mo, d = m[3] or '', m[2], m[1]
    if not m or not (1 <= int(mo) <= 12 and 1 <= int(d) <= 31):
        raise ValueError('El cumpleaños, así: 12/5/1990 o 12/5.')
    return f"{y or '-'}-{int(mo):02}-{int(d):02}"


def said_birth(text):
    m = re.fullmatch(r'(\d{4}|-)-(\d\d)-(\d\d)', text or '')
    return f"{int(m[3])}/{int(m[2])}" + (f'/{m[1]}' if m[1] != '-' else '') if m else ''


def born():
    out = []
    for r in everyone():
        m = re.fullmatch(r'(?:\d{4}|-)-(\d\d)-(\d\d)', r['cumple'] or '')
        if m:
            out.append({'id': r['id'], 'nombre': r['nombre'], 'cumple': (int(m[1]), int(m[2]))})
    return out


def _many(value):
    rows = value if isinstance(value, list) else re.split(r'[,;\n]+', str(value or ''))
    return list(dict.fromkeys(' '.join(str(x).split())[:200] for x in rows if str(x).strip()))[:12]


def save(row):
    mails = _many(row.get('correos'))
    name = ' '.join(str(row.get('nombre') or '').split())[:160] or (mails[0].split('@')[0] if mails else '')
    if not name:
        raise ValueError('Ponle un nombre.')
    if bad := next((m for m in mails if not re.fullmatch(r'[^@\s]+@[^@\s]+', m)), None):
        raise ValueError(f'Este correo no parece bueno: {bad}')
    ident = row.get('id') or uuid.uuid4().hex[:16]
    values = (ident, name, json.dumps(mails, ensure_ascii=False), json.dumps(_many(row.get('telefonos')), ensure_ascii=False), str(row.get('empresa') or '')[:160], str(row.get('direccion') or '')[:300], birth(row.get('cumple')), str(row.get('notas') or '')[:6000], row.get('cara'))
    with contextlib.closing(_db()) as db, db:
        db.execute('INSERT OR REPLACE INTO gente VALUES(?,?,?,?,?,?,?,?,?)', values)
    return ident


def drop(ident):
    row = one(ident)
    with contextlib.closing(_db()) as db, db:
        db.execute('DELETE FROM gente WHERE id=?', (ident,))
    return row


# ---------- vCard ----------
def cards(text):
    out, now = [], None
    text = re.sub(r'=\r?\n(?=[^\r\n]*)', '=\n', text)
    text = re.sub(r'=\n', '', text) if 'QUOTED-PRINTABLE' in text.upper() else text
    for line in re.sub(r'\r?\n[ \t]', '', text).splitlines():
        head, _, value = line.partition(':')
        key, *params = head.split(';')
        key, flags = key.split('.')[-1].upper(), ' '.join(params).upper()
        if key == 'BEGIN' and value.upper() == 'VCARD':
            now = {'correos': [], 'telefonos': []}
        elif key == 'END' and now is not None:
            if now.get('nombre') or now['correos']:
                out.append(now)
            now = None
        elif now is not None:
            if 'QUOTED-PRINTABLE' in flags:
                value = quopri.decodestring(value.encode()).decode('utf-8', 'replace')
            if key == 'PHOTO':
                with contextlib.suppress(ValueError):
                    raw = base64.b64decode(value.split('base64,')[-1], validate=False)
                    if 100 < len(raw) < 900_000 and raw[:3] in (b'\xff\xd8\xff', b'\x89PN'):
                        now['cara'] = raw
                continue
            clean = re.sub(r'\\([nN,;\\])', lambda m: '\n' if m[1] in 'nN' else m[1], value).strip()
            if key == 'FN':
                now['nombre'] = clean
            elif key == 'N' and not now.get('nombre'):
                parts = [p.strip() for p in value.split(';')]
                now['nombre'] = ' '.join(x for x in (parts[1] if len(parts) > 1 else '', parts[0]) if x)
            elif key == 'EMAIL':
                now['correos'].append(clean)
            elif key == 'TEL':
                now['telefonos'].append(clean.removeprefix('tel:'))
            elif key == 'ORG':
                now['empresa'] = ' '.join(x for x in value.replace('\\,', ',').split(';') if x)
            elif key == 'ADR':
                now['direccion'] = ', '.join(x for x in clean.split(';') if x.strip())
            elif key == 'NOTE':
                now['notas'] = clean
            elif key == 'BDAY':
                with contextlib.suppress(ValueError):
                    now['cumple'] = birth(clean)
    return out


def bring(text):
    """Los de un .vcf. Si ya hay alguien con ese correo, o con ese nombre y teléfono, se completa en vez de repetirse."""
    new = more = 0
    for card in cards(text):
        card['correos'] = [m for m in card['correos'] if re.fullmatch(r'[^@\s]+@[^@\s]+', m)]
        digits = lambda t: re.sub(r'\D', '', t)[-9:]
        same = next((r for r in everyone() if {c.lower() for c in r['correos']} & {c.lower() for c in card['correos']}
                     or r['nombre'].casefold() == (card.get('nombre') or '').casefold() and (not card['correos'] or not r['correos'] or {digits(t) for t in r['telefonos']} & {digits(t) for t in card['telefonos']})), None)
        if same:
            save({**same, **{k: same.get(k) or card.get(k) for k in ('empresa', 'direccion', 'cumple', 'notas', 'cara')}, 'correos': same['correos'] + [c for c in card['correos'] if c.lower() not in map(str.lower, same['correos'])], 'telefonos': same['telefonos'] + [t for t in card['telefonos'] if digits(t) not in map(digits, same['telefonos'])]})
            more += 1
        else:
            save(card)
            new += 1
    return new, more


def vcard(rows):
    safe = lambda t: str(t).replace('\\', '\\\\').replace(';', '\\;').replace(',', '\\,').replace('\n', '\\n')
    out = []
    for r in rows:
        out += ['BEGIN:VCARD', 'VERSION:3.0', 'FN:' + safe(r['nombre']), 'N:;' + safe(r['nombre']) + ';;;'] + ['EMAIL:' + safe(m) for m in r['correos']] + ['TEL:' + safe(t) for t in r['telefonos']]
        out += [f'{k}:{safe(r[v])}' for k, v in (('ORG', 'empresa'), ('NOTE', 'notas')) if r[v]] + ([f"ADR:;;{safe(r['direccion'])};;;;"] if r['direccion'] else [])
        out += ([f"BDAY:{r['cumple'].replace('--', '--', 1) if r['cumple'][0] != '-' else '-' + r['cumple']}"] if r['cumple'] else []) + ['END:VCARD']
    return '\r\n'.join(out) + '\r\n'


# ---------- la gente que te escribe ----------
def mails_with(addresses, most=12):
    """Los últimos correos con esa persona, de todas tus cuentas, sin conectarse."""
    import correo_motor
    out, want = [], [a.lower() for a in addresses]
    if not want:
        return []
    for conf in correo_motor.accounts():
        with contextlib.suppress(Exception):
            box = correo_motor.Cuenta(conf)
            with box.db() as db:
                rows = db.execute('SELECT ident, asunto, fecha, de, nombre FROM mensajes WHERE ' + ' OR '.join('LOWER(de)=? OR LOWER(para) LIKE ?' for _ in want) + ' ORDER BY fecha DESC LIMIT ?', [*(x for a in want for x in (a, f'%{a}%')), most * 2]).fetchall()
            out += [dict(r) for r in rows]
    seen = {r['ident']: r for r in sorted(out, key=lambda r: r['fecha'])}
    return sorted(seen.values(), key=lambda r: -r['fecha'])[:most]


def suggested(most=30):
    """Con quien más te escribes y aún no está apuntado."""
    import correo_motor
    known, count = {c.lower() for r in everyone() for c in r['correos']}, {}
    mine = {c['correo'].lower() for c in correo_motor.accounts()}
    for conf in correo_motor.accounts():
        with contextlib.suppress(Exception), correo_motor.Cuenta(conf).db() as db:
            sent = ' '.join(r[0] or '' for r in db.execute("SELECT para FROM mensajes WHERE carpeta IN (SELECT nombre FROM carpetas WHERE papel='enviados') LIMIT 3000")).lower()
            for r in db.execute("SELECT de, MAX(nombre) nombre, COUNT(*) n FROM mensajes WHERE de<>'' GROUP BY LOWER(de) ORDER BY n DESC LIMIT 800"):
                who = r['de'].lower()
                if who in known or who in mine or re.search(r'no.?reply|noreply|newsletter|notific|mailer|info@|news@|marketing|bounce|do.?not', who):
                    continue
                at = count.setdefault(who, [r['nombre'] or r['de'].split('@')[0], 0])
                at[1] += r['n'] + (40 if who in sent else 0)      # a quien contestas es alguien; un boletín, no
    return [{'nombre': n, 'correos': [w], 'veces': k} for w, (n, k) in sorted(count.items(), key=lambda x: -x[1][1])[:most]]
