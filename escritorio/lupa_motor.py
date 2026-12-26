"""Qué es lo que has rodeado: una tabla, una cita, un error, un ticket, un código. Se lee en este PC."""
import csv
import io
import os
import re
import subprocess
import time
import unicodedata
import urllib.parse
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

DOCS = Path.home() / 'Documentos'
MONTHS = 'enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre'.split()
FAIL = re.compile(r'\b(error|errno|exception|traceback|failed|failure|fatal|denied|segfault|panic|not found|undefined|no se ha podido|no se pudo|ha fallado|fall[oó]|denegado|no encontrad[oa]|c[oó]digo de error)\b|0x8[0-9a-f]{7}', re.I)
LINK = re.compile(r'(?:https?://|www\.)[^\s<>"\'|]+[^\s<>"\'|.,;:!?)]', re.I)


def words(image):
    """[(texto, x, y, ancho, alto, línea)] con lo que se lee."""
    env = {**os.environ, 'OMP_THREAD_LIMIT': '2'}
    out = subprocess.run(['tesseract', str(image), '-', '-l', 'spa+eng', '--psm', '6', '-c', 'tessedit_create_tsv=1', 'tsv'], capture_output=True, text=True, timeout=40, env=env)
    if out.returncode:
        raise RuntimeError('No he podido leer eso.')
    rows = []
    for r in csv.DictReader(io.StringIO(out.stdout), delimiter='\t', quoting=csv.QUOTE_NONE):
        text = (r.get('text') or '').strip()
        if text and float(r['conf']) > 25 and not re.fullmatch(r'[|_\-—=~.\'"]+', text):
            rows.append((text, int(r['left']), int(r['top']), int(r['width']), int(r['height']), (int(r['block_num']), int(r['par_num']), int(r['line_num']))))
    return rows


def codes(image):
    try:
        out = subprocess.run(['zbarimg', '-q', '--raw', str(image)], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    return [x.strip() for x in out.splitlines() if x.strip()][:4]


def text(rows):
    lines = {}
    for w in rows:
        lines.setdefault(w[5], []).append(w[0])
    return '\n'.join(' '.join(v) for v in lines.values())


def blocks(rows):
    """Los párrafos tal como están en la pantalla: [(texto, x, y, ancho, alto, alto de la letra, renglones)]. Las columnas no se mezclan."""
    lines = {}
    for w in rows:
        lines.setdefault(w[5], []).append(w)
    bits = []
    for line in lines.values():
        line.sort(key=lambda w: w[1])
        high = sorted(w[4] for w in line)[len(line) // 2]
        run = [line[0]]
        for w in line[1:]:
            if w[1] - run[-1][1] - run[-1][3] > high * 1.9:
                bits.append(run)
                run = []
            run.append(w)
        bits.append(run)
    spans = []
    for run in bits:
        x, y = min(w[1] for w in run), min(w[2] for w in run)
        spans.append([' '.join(w[0] for w in run), x, y, max(w[1] + w[3] for w in run) - x, max(w[2] + w[4] for w in run) - y])
    out = []
    for t, x, y, w, h in sorted(spans, key=lambda s: s[2]):
        for b in reversed(out):
            last = b[5]
            if 0 <= y - (b[2] + b[4]) + last * .15 < last * .95 and .7 < h / last < 1.42 and abs(x - b[1]) < last * 1.6 and min(b[3], w) and not b[0].endswith((':', '.')) | (w > b[3] * 1.5 and b[6] == 1):
                right = max(b[1] + b[3], x + w)
                b[0], b[1] = b[0] + ' ' + t, min(b[1], x)
                b[3], b[4], b[6] = right - b[1], y + h - b[2], b[6] + 1
                break
        else:
            out.append([t, x, y, w, h, h, 1])
    return [tuple(b) for b in out if sum(c.isalpha() for c in b[0]) > 1][:60]


SPANISH = set('el la los las de del que y en un una por con para se no es su al lo como más pero este esta si ya o sin sobre tu mi te'.split())


def spanish(t):
    """¿Está en español? Por sus palabras más corrientes."""
    words_ = re.findall(r'[a-záéíóúüñ]+', t.casefold())
    return bool(words_) and (sum(w in SPANISH for w in words_) / len(words_) > .17 or bool(re.search('[ñ¿¡]', t)))


def numbered(text):
    """{n: texto} de lo que va contestando quien traduce."""
    return {int(m[1]): m[2].strip() for m in re.finditer(r'^\s*(\d{1,2})\s*[|]\s*(.+)$', text, re.M)}


def table(rows):
    """Las celdas, si de verdad hay columnas; si no, []."""
    if len(rows) < 6:
        return []
    high = sorted(w[4] for w in rows)[len(rows) // 2]
    lines = []
    for w in sorted(rows, key=lambda w: w[2] + w[4] / 2):
        mid = w[2] + w[4] / 2
        if lines and abs(mid - lines[-1][0]) < high * .7:
            lines[-1][1].append(w)
        else:
            lines.append([mid, [w]])
    cells = []
    for _mid, line in lines:
        out = []
        for t, x, _y, wide, _h, _l in sorted(line, key=lambda w: w[1]):
            if out and x - out[-1][2] < high * 1.15:
                out[-1] = [out[-1][0] + ' ' + t, out[-1][1], x + wide]
            else:
                out.append([t, x, x + wide])
        cells.append(out)
    body = [c for c in cells if len(c) > 1]
    if len(body) < 3 or len(body) < len(cells) * .55:
        return []
    # Las columnas son lo que queda entre los pasillos que casi ninguna fila cruza.
    right = max(c[2] for row in body for c in row)
    cross = [0] * (right + 2)
    for row in body:
        for _t, a, b in row:
            for x in range(a, b + 1):
                cross[x] += 1
    limit, edges, start = len(body) * .12, [], None
    for x, n in enumerate(cross):
        if n > limit and start is None:
            start = x
        elif n <= limit and start is not None:
            edges.append([start, x])
            start = None
    joined = []
    for a, b in edges:
        if joined and a - joined[-1][1] < high * .5:
            joined[-1][1] = b
        else:
            joined.append([a, b])
    if not 2 <= len(joined) <= 24:
        return []
    out = []
    for row in cells:
        line = [''] * len(joined)
        for t, a, b in row:
            k = min(range(len(joined)), key=lambda i: abs((joined[i][0] + joined[i][1]) / 2 - (a + b) / 2) if not joined[i][0] <= (a + b) / 2 <= joined[i][1] else -1)
            line[k] = (line[k] + ' ' + t).strip()
        out.append(line)
    full = sum(sum(bool(c) for c in line) >= 2 for line in out)
    # Un texto corrido también tiene huecos: en una tabla las celdas son cortas.
    short = sorted(len(c) for line in out for c in line if c)
    return out if full >= 3 and short[len(short) // 2] <= 28 else []


def _plain(t):
    return ''.join(c for c in unicodedata.normalize('NFKD', t.casefold()) if not unicodedata.combining(c))


def when(t, now=None):
    """(fecha y hora, ¿con hora?) de lo primero que esté por venir, o None."""
    now, t = now or datetime.now(), _plain(t)
    found = None
    for m in re.finditer(r'\b(\d{1,2})\s*(?:de\s+)?(' + '|'.join(x[:3] for x in MONTHS) + r')[a-z]*\.?(?:\s*(?:de|del|,)?\s*(20\d{2}))?|\b(\d{1,2})[/\-.](\d{1,2})(?:[/\-.](20\d{2}|\d{2}))?\b(?!\s*(?:€|eur|%))|\b(20\d{2})-(\d{2})-(\d{2})\b', t):
        g = m.groups()
        if g[1] and not re.match(MONTHS[[x[:3] for x in MONTHS].index(g[1])] + r'\b|[a-z]{3,4}\b\.?', t[m.start(2):]):
            continue
        d, mo, y = (g[0], [x[:3] for x in MONTHS].index(g[1]) + 1, g[2]) if g[1] else (g[3], g[4], g[5]) if g[3] else (g[8], g[7], g[6])
        year = int(y) + (2000 if int(y) < 100 else 0) if y else now.year
        try:
            day = datetime(year, int(mo), int(d))
            if not y and day.date() < now.date():
                day = datetime(year + 1, int(mo), int(d))
        except ValueError:
            continue
        if now.date() <= day.date() <= (now + timedelta(days=800)).date() and (y or g[1] or '/' in m[0] and re.search(r'\d{1,2}[:.h]\d{2}|\b\d{1,2}\s*h\b', t[:m.start()] + ' ' + t[m.end():])):
            found = day
            break
    if not found:
        if re.search(r'\bpasado manana\b', t):
            found = datetime(now.year, now.month, now.day) + timedelta(days=2)
        elif re.search(r'(?<!por la )(?<!de la )(?<!la )\bmanana\b', t):
            found = datetime(now.year, now.month, now.day) + timedelta(days=1)
        else:
            return None
    h = re.search(r'\b([01]?\d|2[0-3])[:.h]([0-5]\d)\b(?![/.\-]\d)', re.sub(r'\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}', ' ', t)) or re.search(r'\b([01]?\d|2[0-3])\s*(?:h|hs|horas)\b', t) or re.search(r'\ba las? (\d{1,2})\b', t)
    if not h:
        return found, False
    hour, minute = int(h[1]), int(h[2]) if h.lastindex > 1 else 0
    if hour < 12 and re.search(r'de la (tarde|noche)|\d\s*p\.?m', t):
        hour += 12
    return found.replace(hour=hour % 24, minute=minute), True


def event(rows, now=None):
    said = text(rows)
    at = when(said, now)
    if not at:
        return None
    lines = {}
    for w in rows:
        lines.setdefault(w[5], []).append(w)
    dated = re.compile(r'\d{1,2}[/:.h]\d{2}|\b\d{1,2} de |' + '|'.join(r'\b\d{1,2} ' + m[:3] for m in MONTHS))
    big = sorted((max(w[4] for w in line), -k, ' '.join(w[0] for w in line)) for k, line in enumerate(lines.values()) if sum(c.isalpha() for w in line for c in w[0]) >= 3 and not dated.search(_plain(' '.join(w[0] for w in line))))
    title = big[-1][2] if big else 'Cita'
    place = next((line for line in said.splitlines() if line != title and re.search(r'^(lugar|sala|teatro|auditorio|cine|pabellon|calle|c/|plaza|pza|avda|avenida|bar|restaurante|hotel|centro|museo|en (el|la) )', _plain(line))), '')
    return {'titulo': title[:90].strip(' .:-'), 'at': at[0], 'hora': at[1], 'sitio': re.sub(r'^(?i:lugar)\s*:?\s*', '', place)[:90]}


def kinds(rows, found=(), now=None):
    """[(clase, datos)] de lo más probable a lo menos."""
    said, out = text(rows), []
    for c in found:
        out.append(('codigo', c))
    grid = table(rows)
    import nimbo_tickets
    bill = nimbo_tickets.parse(said)
    looks = _plain(said)
    if bill['seguro'] and bill['importe'] and re.search(r'\btotal\b|a pagar|importe', looks) and re.search(r'€|\beur|iva|ticket|factura|recibo|tarjeta', looks):
        out.append(('ticket', bill))
    if FAIL.search(said):
        out.append(('error', said))
    meet = event(rows, now)
    if meet and not any(k == 'ticket' for k, _ in out):
        out.append(('cita', meet))
    if grid:
        out.insert(0 if not out or out[0][0] in ('cita', 'error') else len(out), ('tabla', grid))
    for link in list(dict.fromkeys(LINK.findall(said)))[:2]:
        out.append(('web', link if link.startswith('http') else 'https://' + link))
    if said:
        out.append(('texto', said))
    return out


# ---------- convertirlo ----------
def _spot(folder, name, end):
    folder.mkdir(parents=True, exist_ok=True)
    name = re.sub(r'[^\w \-]', '', name).strip()[:60] or 'Lupa'
    path, k = folder / (name + end), 2
    while path.exists():
        path, k = folder / f'{name} {k}{end}', k + 1
    return path


def save_table(grid):
    path = _spot(DOCS / 'Tablas', time.strftime('Tabla %Y-%m-%d %H%M'), '.csv')
    with path.open('x', encoding='utf-8-sig', newline='') as f:
        out = csv.writer(f, delimiter=';')
        for row in grid:                                 # lo que empezaría una fórmula se queda en texto
            out.writerow(["'" + c if c[:1] in '=@' or c[:1] in '+-' and not re.fullmatch(r'[+-]?[\d.,\s]+[€%]?', c) else c for c in row])
    return path


def save_event(e):
    safe = lambda t: t.replace('\\', '\\\\').replace(';', '\\;').replace(',', '\\,').replace('\n', '\\n')
    at = e['at']
    start, end = ((f'DTSTART:{at:%Y%m%dT%H%M%S}', f'DTEND:{at + timedelta(hours=2):%Y%m%dT%H%M%S}') if e['hora'] else (f'DTSTART;VALUE=DATE:{at:%Y%m%d}', f'DTEND;VALUE=DATE:{at + timedelta(days=1):%Y%m%d}'))
    path = _spot(DOCS / 'Citas', e['titulo'], '.ics')
    path.write_text('\r\n'.join(['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Agora//Lupa//ES', 'BEGIN:VEVENT', f'UID:{uuid.uuid4()}@agora', f'DTSTAMP:{datetime.now(UTC):%Y%m%dT%H%M%SZ}', start, end, 'SUMMARY:' + safe(e['titulo']), *(['LOCATION:' + safe(e['sitio'])] if e['sitio'] else []), 'END:VEVENT', 'END:VCALENDAR', '']), encoding='utf-8')
    return path


def google(e):
    at = e['at']
    span = f'{at:%Y%m%dT%H%M%S}/{at + timedelta(hours=2):%Y%m%dT%H%M%S}' if e['hora'] else f'{at:%Y%m%d}/{at + timedelta(days=1):%Y%m%d}'
    return 'https://calendar.google.com/calendar/render?' + urllib.parse.urlencode({'action': 'TEMPLATE', 'text': e['titulo'], 'dates': span, 'location': e['sitio']})


def said_day(e):
    at = e['at']
    return f"{('lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo')[at.weekday()]} {at.day} de {MONTHS[at.month - 1]}" + (f' a las {at:%H:%M}' if e['hora'] else '')
