"""Alarmas y temporizadores. Los guarda, y deja a systemd el encargo de despertarnos: suenan aunque el Reloj esté cerrado.

    reloj_motor.py suena     lo llama nimbo-reloj.timer a la hora de cada uno
"""
import contextlib
import fcntl
import json
import math
import os
import re
import struct
import subprocess
import sys
import time
import unicodedata
import uuid
import wave
from datetime import datetime, timedelta
from pathlib import Path

HOME = Path.home()
FILE = HOME / '.config/nimbo/reloj.json'
UNIT = HOME / '.config/systemd/user/nimbo-reloj.timer'
SOUND = HOME / '.cache/nimbo/campana.wav'
DAYS = ('lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo')
LATE = 20 * 60                                           # si el equipo estaba dormido, hasta veinte minutos después aún se avisa
CITIES = (('Londres', 'Europe/London'), ('Nueva York', 'America/New_York'), ('Ciudad de México', 'America/Mexico_City'), ('Buenos Aires', 'America/Argentina/Buenos_Aires'), ('Bogotá', 'America/Bogota'), ('Lima', 'America/Lima'),
          ('Santiago de Chile', 'America/Santiago'), ('Los Ángeles', 'America/Los_Angeles'), ('São Paulo', 'America/Sao_Paulo'), ('Canarias', 'Atlantic/Canary'), ('Marrakech', 'Africa/Casablanca'), ('París', 'Europe/Paris'),
          ('Atenas', 'Europe/Athens'), ('Estambul', 'Europe/Istanbul'), ('El Cairo', 'Africa/Cairo'), ('Dubái', 'Asia/Dubai'), ('Nueva Delhi', 'Asia/Kolkata'), ('Bangkok', 'Asia/Bangkok'), ('Pekín', 'Asia/Shanghai'), ('Tokio', 'Asia/Tokyo'),
          ('Sídney', 'Australia/Sydney'), ('Auckland', 'Pacific/Auckland'), ('Honolulu', 'Pacific/Honolulu'))
BASE = {'alarmas': [], 'cuentas': [], 'crono': {'desde': 0, 'antes': 0, 'vueltas': []}, 'mundo': ['America/New_York', 'Asia/Tokyo']}


@contextlib.contextmanager
def book():
    """Leer, cambiar y guardar sin pisar a otro proceso."""
    FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(FILE.with_suffix('.lock'), 'a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        data = load()
        yield data
        new = FILE.with_suffix('.nuevo')
        new.write_text(json.dumps(data, ensure_ascii=False))
        new.replace(FILE)


def load():
    try:
        data = json.loads(FILE.read_text())
        return {k: data[k] if isinstance(data.get(k), type(v)) else json.loads(json.dumps(v)) for k, v in BASE.items()}
    except (OSError, ValueError, AttributeError):
        return json.loads(json.dumps(BASE))


def next_ring(a, now=None):
    """La próxima vez de una alarma, en segundos de época. None si está apagada."""
    if not a.get('on'):
        return None
    if a.get('luego', 0) > (now or time.time()) - LATE:   # «otros 9 minutos»
        return a['luego']
    start = datetime.fromtimestamp(now or time.time())
    hour, minute = map(int, a['hora'].split(':'))
    first = a.get('dia') or ''                            # «mañana», «el lunes»: ese día y no antes
    if first > f'{start:%Y-%m-%d}':
        return datetime.fromisoformat(first).replace(hour=hour, minute=minute).timestamp()
    for k in range(8):
        day = start + timedelta(days=k)
        at = day.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if at > start and (not a['dias'] or at.weekday() in a['dias']):
            return at.timestamp()
    return None


def coming(data=None, now=None):
    """[(cuándo, 'alarma'|'cuenta', fila)] por orden."""
    data = data or load()
    rows = [(at, 'alarma', a) for a in data['alarmas'] if (at := next_ring(a, now))]
    rows += [(c['fin'], 'cuenta', c) for c in data['cuentas'] if c.get('fin') and not c.get('dicho')]
    return sorted(rows, key=lambda r: r[0])


def arm(data=None):
    """Escribe a qué horas hay que despertar. Sin nada pendiente, el temporizador se apaga."""
    data = data or load()
    rows = coming(data)
    if not rows:
        subprocess.run(['systemctl', '--user', 'disable', '--now', 'nimbo-reloj.timer'], capture_output=True, timeout=20, check=False)
        UNIT.unlink(missing_ok=True)
        return []
    lines = []
    for at, kind, r in rows[:40]:
        stamp = datetime.fromtimestamp(math.ceil(max(at, time.time() + 2)))      # lo que cae ya, dentro de un suspiro: systemd no mira atrás
        weekly = kind == 'alarma' and r['dias'] and at != r.get('luego')
        names = ','.join(('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun')[d] for d in r['dias']) if weekly else ''
        lines.append(f'OnCalendar={names} *-*-* {stamp:%H:%M:%S}' if weekly else f'OnCalendar={stamp:%Y-%m-%d %H:%M:%S}')
    UNIT.parent.mkdir(parents=True, exist_ok=True)
    UNIT.write_text('[Unit]\nDescription=Ágora · alarmas y temporizadores\n[Timer]\n' + '\n'.join(dict.fromkeys(lines)) + '\nAccuracySec=1s\nPersistent=true\n[Install]\nWantedBy=timers.target\n')
    subprocess.run(['systemctl', '--user', 'daemon-reload'], capture_output=True, timeout=20, check=False)
    subprocess.run(['systemctl', '--user', 'enable', 'nimbo-reloj.timer'], capture_output=True, timeout=20, check=False)
    subprocess.run(['systemctl', '--user', 'restart', 'nimbo-reloj.timer'], capture_output=True, timeout=20, check=False)
    return lines


# ---------- con palabras ----------
WORDS = {'un': 1, 'una': 1, 'dos': 2, 'tres': 3, 'cuatro': 4, 'cinco': 5, 'seis': 6, 'siete': 7, 'ocho': 8, 'nueve': 9, 'diez': 10, 'once': 11, 'doce': 12, 'quince': 15, 'veinte': 20, 'veinticinco': 25, 'treinta': 30, 'cuarenta': 40, 'cuarenta y cinco': 45, 'cincuenta': 50, 'sesenta': 60, 'noventa': 90}
NUM = r'(\d+(?:[.,]\d+)?|' + '|'.join(sorted(WORDS, key=len, reverse=True)) + ')'
PLAIN = ('lunes', 'martes', 'miercoles', 'jueves', 'viernes', 'sabado', 'domingo')


def _num(word):
    return float(WORDS.get(word) or word.replace(',', '.'))


def understand(text, now=None):
    """«temporizador de 10 minutos para la pasta», «alarma a las 7 de lunes a viernes» → la orden para el Reloj, o None."""
    low = ''.join(c for c in unicodedata.normalize('NFKD', ' '.join(text.lower().split())) if not unicodedata.combining(c)).strip(' .!¡¿?')
    name = re.search(r'\b(?:para|llamad[ao]|de nombre) ((?:el |la |los |las |mi )?(?!las? \d|manana|hoy|dentro)[a-zñ][\w ñ]{1,40})$', low)
    name = name[1] if name and not re.search(r'\b(?:' + '|'.join(PLAIN) + r'|minutos?|horas?)\b', name[1]) else ''
    timer = re.search(r'\b(?:temporizador|cuenta atras|cronometra)\b|^(?:avisame|despiertame|llamame|alarma|pon(?:me)? una alarma) (?:en|dentro de) ', low)
    if timer:
        total = 0
        for n, unit in re.findall(r'\b' + NUM + r' ?(h|horas?|m|min|minutos?|s|seg|segundos?)\b', low):
            total += _num(n) * {'h': 3600, 'm': 60, 's': 1}[unit[0]]
        if re.search(r'\bmedia hora\b', low):
            total += 1800
        elif re.search(r'\bhoras? y media\b', low):
            total += 1800
        elif re.search(r'\bminutos? y medio\b', low):
            total += 30
        elif re.search(r'\b(?:un )?cuarto de hora\b', low):
            total += 900
        elif re.search(r'\btres cuartos de hora\b', low):
            total = 2700
        return {'cuenta': round(total), 'nombre': name} if 1 <= total <= 86400 else None
    if not re.search(r'\b(?:alarma|despertador|despiertame)\b', low):
        return None
    got = re.search(r'\ba? ?las? ' + NUM + r'(?:[:.](\d\d))?(?: y (media|cuarto|\d{1,2})| menos (cuarto|\d{1,2}))?\b', low) or re.search(r'\b(\d{1,2})[:.](\d\d)()()\b', low)
    if not got or _num(got[1]) != int(_num(got[1])):
        return None
    hour, minute = int(_num(got[1])), int(got[2] or 0)
    if got[3]:
        minute = {'media': 30, 'cuarto': 15}.get(got[3]) or int(got[3])
    if got[4]:
        hour, minute = hour - 1, 60 - (15 if got[4] == 'cuarto' else int(got[4]))
    if re.search(r'\bde la (?:tarde|noche)\b|\bpm\b', low) and hour < 12:
        hour += 12
    elif re.search(r'\b(?:doce|12)\b.*de la noche', low):
        hour = 0
    if not (0 <= hour < 24 and 0 <= minute < 60):
        return None
    span = re.search(r'\bde (' + '|'.join(PLAIN) + r') a (' + '|'.join(PLAIN) + r')\b', low)
    if span:
        a, b = PLAIN.index(span[1]), PLAIN.index(span[2])
        days = [(a + k) % 7 for k in range((b - a) % 7 + 1)]
    elif re.search(r'\b(?:cada dia|todos los dias|a diario)\b', low):
        days = list(range(7))
    elif re.search(r'\b(?:entre semana|laborables?)\b', low):
        days = list(range(5))
    elif re.search(r'\b(?:fin de semana|fines de semana)\b', low):
        days = [5, 6]
    else:
        days = [k for k, d in enumerate(PLAIN) if re.search(r'\b' + d + r's?\b', low)]
    out = {'alarma': f'{hour:02d}:{minute:02d}', 'dias': sorted(days), 'nombre': name}
    today, ahead = datetime.fromtimestamp(now or time.time()), 0
    if len(days) == 1 and not span and re.search(r'\b(?:el|este|proximo) (?:proximo )?' + PLAIN[days[0]] + r'\b', low):
        ahead = (days[0] - today.weekday()) % 7          # «el lunes» es una vez; «los lunes», todos
        ahead = 7 if not ahead and (hour, minute) <= (today.hour, today.minute) else ahead
        out.update(dias=[], dia=f'{today + timedelta(days=ahead):%Y-%m-%d}')
    elif not days and (far := re.search(r'\bpasado manana\b', low) or re.search(r'(?<!de la )\bmanana\b', low)):
        out['dia'] = f"{today + timedelta(days=2 if 'pasado' in far[0] else 1):%Y-%m-%d}"
    return out


def told(order):
    """Lo que se va a poner, para leerlo antes o después."""
    if order.get('cuenta'):
        return f"Temporizador de {said(order['cuenta'])}" + (f" · {order['nombre']}" if order.get('nombre') else '')
    day = f" · el {DAYS[datetime.fromisoformat(order['dia']).weekday()]} {int(order['dia'][8:])}" if order.get('dia') else ''
    return f"Alarma a las {order['alarma']}" + day + (f" · {days_said(order['dias'])}" if order['dias'] else '') + (f" · {order['nombre']}" if order.get('nombre') else '')


# ---------- cambiar ----------
def alarm(hour, minute, days=(), name='', ident='', day=''):
    with book() as data:
        row = next((a for a in data['alarmas'] if a['id'] == ident), None)
        if row is None:
            row = {'id': uuid.uuid4().hex[:10]}
            data['alarmas'].append(row)
        row.update(hora=f'{hour:02d}:{minute:02d}', dias=sorted(days), nombre=name.strip()[:80], on=True, luego=0, desde=time.time(), dia='' if days else day[:10])
        data['alarmas'].sort(key=lambda a: a['hora'])
    arm()
    return row['id']


def alarm_on(ident, on):
    with book() as data:
        for a in data['alarmas']:
            if a['id'] == ident:
                a.update(on=on, luego=0, desde=time.time())
    arm()


def alarm_drop(ident):
    with book() as data:
        data['alarmas'] = [a for a in data['alarmas'] if a['id'] != ident]
    arm()


def count(seconds, name=''):
    """Una cuenta atrás. Hasta un día."""
    seconds = max(1, min(86400, int(seconds)))
    row = {'id': uuid.uuid4().hex[:10], 'nombre': name.strip()[:80], 'dura': seconds, 'fin': time.time() + seconds, 'queda': 0}
    with book() as data:
        data['cuentas'] = [*data['cuentas'], row][-12:]
    arm()
    return row['id']


def count_hold(ident):
    """Parar o seguir."""
    with book() as data:
        for c in data['cuentas']:
            if c['id'] == ident:
                if c['fin']:
                    c.update(queda=max(0, c['fin'] - time.time()), fin=0)
                else:
                    c.update(fin=time.time() + (c['queda'] or c['dura']), queda=0, dicho=False)
    arm()


def count_drop(ident):
    with book() as data:
        data['cuentas'] = [c for c in data['cuentas'] if c['id'] != ident]
    arm()


def snooze(kind, ident, minutes=9):
    if kind == 'cuenta':
        with book() as data:
            for c in data['cuentas']:
                if c['id'] == ident:
                    c.update(fin=time.time() + minutes * 60, dura=minutes * 60, dicho=False, queda=0)
    else:
        with book() as data:
            for a in data['alarmas']:
                if a['id'] == ident:
                    a.update(luego=time.time() + minutes * 60, on=True, desde=time.time())
    arm()


def due(now=None):
    """Lo que tiene que sonar ahora. Lo apunta como dicho: cada cosa suena una vez."""
    now, out = now or time.time(), []
    with book() as data:
        for c in data['cuentas']:
            if c['fin'] and not c.get('dicho') and c['fin'] <= now + 1:
                c['dicho'] = True
                if now - c['fin'] < LATE:
                    out.append(('cuenta', c['id'], c['nombre'] or 'Se acabó el tiempo', said(c['dura'])))
        for a in data['alarmas']:
            if not a['on']:
                continue
            last = a.get('desde', 0)
            at = next_ring({**a, 'luego': 0}, max(last, now - LATE) - 1) if not a.get('luego') else a['luego']
            if at and last < at <= now + 1:
                a['desde'], a['luego'] = now + 1, 0
                if not a['dias']:
                    a['on'] = False                      # las de una vez se apagan solas
                if now - at < LATE:
                    out.append(('alarma', a['id'], a['nombre'] or 'Alarma', a['hora']))
    return out


# ---------- decirlo ----------
def said(seconds):
    seconds = round(seconds)
    h, m, s = seconds // 3600, seconds % 3600 // 60, seconds % 60
    return ' '.join(x for x in (f'{h} h' if h else '', f'{m} min' if m else '', f'{s} s' if s or not seconds else '') if x)


def face(seconds):
    seconds = max(0, math.ceil(seconds))
    return f'{seconds // 3600}:{seconds % 3600 // 60:02d}:{seconds % 60:02d}' if seconds >= 3600 else f'{seconds // 60:02d}:{seconds % 60:02d}'


def days_said(days):
    days = sorted(days)
    if not days:
        return 'Una vez'
    if days == list(range(7)):
        return 'Todos los días'
    if days == list(range(5)):
        return 'De lunes a viernes'
    if days == [5, 6]:
        return 'Fines de semana'
    names = [DAYS[d] for d in days]
    return 'Los ' + ((', '.join(names[:-1]) + ' y ') if len(names) > 1 else '') + names[-1]


def until(at, now=None):
    left = at - (now or time.time())
    h, m = int(left // 3600), math.ceil(left % 3600 / 60)
    h, m = (h + 1, 0) if m == 60 else (h, m)
    if h >= 24:
        return f"Suena dentro de {h // 24} {'día' if h // 24 == 1 else 'días'}"
    return 'Suena dentro de ' + (' y '.join(x for x in (f'{h} h' if h else '', f'{m} min' if m else '') if x) or 'nada')


def bell():
    """Una campana de cristal hecha aquí, sin bajar nada: tres notas que se apagan, y un silencio."""
    if SOUND.is_file():
        return str(SOUND)
    rate, total = 32000, 4.0
    notes = ((0, 659.26), (.28, 830.61), (.56, 987.77), (1.5, 659.26), (1.78, 987.77), (2.06, 1318.5))
    parts = ((1, .5), (2.01, .22), (2.98, .12), (4.2, .06))
    out = [0.0] * int(rate * total)
    for start, freq in notes:
        first = int(start * rate)
        for k in range(min(len(out) - first, int(rate * 1.7))):
            t = k / rate
            out[first + k] += min(1, t * 220) * math.exp(-3.4 * t) * sum(g * math.sin(math.tau * freq * r * t) * math.exp(-r * t) for r, g in parts)
    top = max(map(abs, out))
    SOUND.parent.mkdir(parents=True, exist_ok=True)
    new = SOUND.with_suffix('.nuevo')
    with wave.open(str(new), 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(struct.pack(f'<{len(out)}h', *(int(v / top * 24000) for v in out)))
    new.replace(SOUND)
    return str(SOUND)


if __name__ == '__main__':
    os.umask(0o077)
    if sys.argv[1:] == ['suena']:
        rows = due()
        if rows:
            subprocess.run(['systemd-run', '--user', '--collect', '--quiet', '/usr/bin/python', str(Path(__file__).with_name('reloj.py')), '--orden', json.dumps({'suena': rows})], timeout=15, check=False)
        arm()
    else:
        print(__doc__)
