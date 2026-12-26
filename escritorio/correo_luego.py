"""Lo que el Correo deja para luego: enviar a una hora, recordarte un correo y avisarte si no te contestan.

Lo despacha `correo_motor.py mira`, cada cinco minutos, con la ventana abierta o cerrada. Un envío se reclama antes de salir: si algo se corta
a mitad y no se sabe si llegó, no se repite solo; vuelve a borradores y se dice.
"""
import contextlib
import email
import email.policy
import fcntl
import json
import os
import re
import subprocess
import time
from datetime import datetime, timedelta

import correo_motor as motor

DATA = motor.DATA
FILE, OUT = DATA / 'luego.json', DATA / 'salida'
KINDS = ('envio', 'recuerda', 'espera')


@contextlib.contextmanager
def _book():
    """La lista, con el archivo cerrado para los demás mientras se cambia."""
    DATA.mkdir(parents=True, exist_ok=True, mode=0o700)
    with open(DATA / 'luego.cierre', 'w') as gate:
        fcntl.flock(gate, fcntl.LOCK_EX)
        rows = everything()
        before = json.dumps(rows, ensure_ascii=False)
        yield rows
        after = json.dumps(rows, ensure_ascii=False)
        if after != before:
            half = FILE.with_suffix('.tmp')
            with os.fdopen(os.open(half, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), 'w') as f:
                f.write(after)
            half.replace(FILE)


def everything(kind=''):
    try:
        rows = [r for r in json.loads(FILE.read_text()) if isinstance(r, dict) and r.get('tipo') in KINDS]
    except (OSError, ValueError):
        return []
    return sorted((r for r in rows if not kind or r['tipo'] == kind), key=lambda r: r['at'])


def send_at(address, msg, words, at, wait_days=0):
    """Deja un correo ya hecho para salir a esa hora."""
    ident = str(time.time_ns())
    OUT.mkdir(parents=True, exist_ok=True, mode=0o700)
    with os.fdopen(os.open(OUT / f'{ident}.eml', os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'wb') as f:
        f.write(msg.as_bytes())
    with _book() as rows:
        rows.append({'id': ident, 'tipo': 'envio', 'cuenta': address, 'at': at, 'titulo': words['asunto'] or words['para'], 'palabras': words, 'estado': '', 'espera': wait_days})
    return ident


def remind(address, ident, title, at):
    with _book() as rows:
        rows[:] = [r for r in rows if not (r['tipo'] == 'recuerda' and r['ident'] == ident)]
        rows.append({'id': str(time.time_ns()), 'tipo': 'recuerda', 'cuenta': address, 'ident': ident, 'titulo': title, 'at': at})


def wait_for(address, ident, to, subject, days, sent=None):
    sent = sent or time.time()
    with _book() as rows:
        rows.append({'id': str(time.time_ns()), 'tipo': 'espera', 'cuenta': address, 'ident': ident, 'para': [a.lower() for _n, a in motor.people(to)], 'titulo': subject, 'desde': sent, 'at': sent + days * 86400, 'dias': days})


def drop(ident):
    """La quita. De un envío devuelve lo escrito, para seguir con ello; si ya está saliendo, no se toca."""
    with _book() as rows:
        row = next((r for r in rows if r['id'] == ident), None)
        if row is None or row.get('estado') == 'saliendo':
            return None
        rows.remove(row)
    if row['tipo'] == 'envio':
        (OUT / f'{ident}.eml').unlink(missing_ok=True)
    return row


def bare(subject):
    return re.sub(r'^(?:\s*(?:re|rv|fwd?|aw|resp)\s*:\s*)+', '', subject or '', flags=re.I).strip().casefold()


def answered(account, row):
    """¿Ha escrito alguno de ellos después, en esa conversación o con el mismo asunto?"""
    with account.db() as db:
        found = [dict(r) for r in db.execute('SELECT hilo, de, asunto, fecha FROM mensajes WHERE fecha > ? AND lower(de) IN (%s)' % ','.join('?' * len(row['para'])), (row['desde'] + 1, *row['para']))]
        thread = db.execute('SELECT hilo FROM mensajes WHERE ident=? LIMIT 1', (row['ident'],)).fetchone()
    return any(bare(r['asunto']) == bare(row['titulo']) or thread and r['hilo'] == thread[0] for r in found)


def unanswered(accounts, days=3, back=21, most=5):
    """Lo que preguntaste hace unos días y nadie ha contestado."""
    now, out = time.time(), []
    for account in accounts:
        with contextlib.suppress(Exception):
            sent = account.role('enviados')
            for r in account.rows(sent, limit=120) if sent else []:
                if now - back * 86400 < r['fecha'] < now - days * 86400 and '?' in (r['asoma'] or '') + (r['asunto'] or ''):
                    to = [a.lower() for _n, a in motor.people(r['para'] or '') if a.lower() != account.address.lower() and not re.match(r'(no-?reply|noreply|info)@', a.lower())]
                    if to and not answered(account, {'para': to, 'desde': r['fecha'], 'ident': r['ident'], 'titulo': r['asunto']}):
                        out.append({**r, 'a': to[0], 'dias': int((now - r['fecha']) // 86400)})
    return sorted(out, key=lambda r: -r['fecha'])[:most]


def tell(title, text):
    subprocess.run(['notify-send', '-a', 'Correo', '-i', 'org.nimbo.Correo', '-h', 'string:desktop-entry:org.nimbo.Correo', '--', title[:80], text[:200].replace('&', '&amp;').replace('<', '&lt;')], timeout=10, check=False)


def run(now=None):
    """Lo que toca ya. Lo llama el vigilante del correo."""
    now = now or time.time()
    accounts = {c['correo']: c for c in motor.accounts()}
    with _book() as rows:
        due = []
        for r in rows:
            if r['tipo'] == 'envio' and r['estado'] == 'saliendo' and now - r.get('reclamado', 0) > 900:
                r['estado'] = 'duda'
                due.append(dict(r))
            elif r['tipo'] == 'envio' and not r['estado'] and r['at'] <= now:
                r['estado'], r['reclamado'] = 'saliendo', now
                due.append(dict(r))
            elif r['tipo'] == 'recuerda' and r['at'] <= now and not r.get('dicho'):
                r['dicho'] = True
                due.append(dict(r))
        waits = [dict(r) for r in rows if r['tipo'] == 'espera' and not r.get('dicho')]
    for r in due:
        if r['tipo'] == 'recuerda':
            tell('Te lo recuerdo', r['titulo'] or '(sin asunto)')
        elif r['estado'] == 'duda':
            tell('No sé si este correo llegó a salir', f"{r['titulo']}. Mira en Enviados; si no está, ábrelo desde «Para luego».")
        else:
            _send(accounts.get(r['cuenta']), r, now)
    for r in waits:
        conf = accounts.get(r['cuenta'])
        if conf is None or answered(motor.Cuenta(conf), r):
            drop(r['id'])
        elif r['at'] <= now:
            with _book() as rows:
                for x in rows:
                    if x['id'] == r['id']:
                        x['dicho'] = True
            tell(f"{', '.join(r['para'][:2])} no ha contestado", f"Han pasado {r['dias']} días: {r['titulo']}")


def _send(conf, r, now):
    path, account = OUT / f"{r['id']}.eml", motor.Cuenta(conf) if conf else None

    def back(state, why):
        with _book() as rows:
            for x in rows:
                if x['id'] == r['id']:
                    first = not x.get('fallo')
                    x['estado'], x['fallo'], x['at'] = state, why, now + 600 if not state else x['at']
                    if first or state:
                        tell('Un correo no ha podido salir', f"{r['titulo']}. {why.rstrip('. ')}." + ('' if state else ' Lo intento otra vez en diez minutos.'))
    if account is None:
        return back('parado', 'Esa cuenta ya no está.')
    try:
        msg = email.message_from_bytes(path.read_bytes(), policy=email.policy.SMTP)
        del msg['Date']
        msg['Date'] = email.utils.localtime()
        ident = str(msg['Message-ID'] or '')
        refused = account.send(msg)
    except OSError:
        return back('parado', 'No encuentro lo que había que enviar.')
    except motor.Problema as error:
        return back('' if 'contraseña' not in str(error) and 'admite' not in str(error) else 'parado', str(error))
    finally:
        account.shut()
    with _book() as rows:
        rows[:] = [x for x in rows if x['id'] != r['id']]
    path.unlink(missing_ok=True)
    if r.get('espera'):
        wait_for(r['cuenta'], ident, r['palabras']['para'], r['titulo'], r['espera'], now)
    tell('Enviado', r['titulo'] + (f". Menos a {', '.join(refused)}" if refused else ''))
    return None


# ---------- las horas ----------
def times(now=None):
    """[(cómo se dice, cuándo)] para el menú, solo las que aún no han pasado."""
    now = now or datetime.now()
    day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    rows = [('Dentro de una hora', now + timedelta(hours=1))]
    if now.hour < 17:
        rows.append(('Esta tarde, a las 18:00', day + timedelta(hours=18)))
    rows.append(('Mañana, a las 9:00', day + timedelta(days=1, hours=9)))
    monday = day + timedelta(days=(7 - now.weekday()) % 7 or 7, hours=9)
    if monday.date() != (now + timedelta(days=1)).date():
        rows.append(('El lunes, a las 9:00', monday))
    return rows


def said(at, now=None):
    import agenda_motor
    when = datetime.fromtimestamp(at)
    return f'{agenda_motor.said_day(when, now)}, {when:%H:%M}'


def understand(text, now=None):
    """«el jueves a las 10» → cuándo, o None si no se entiende o ya ha pasado."""
    import agenda_motor
    now = now or datetime.now()
    got = agenda_motor.understand(text, now)
    if not got['seguro']:
        return None
    at = datetime.fromisoformat(got['inicio']) + (timedelta(hours=9) if got['todo'] else timedelta())
    return at.timestamp() if at > now else None
