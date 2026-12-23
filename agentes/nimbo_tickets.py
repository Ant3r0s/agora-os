"""Tickets: foto → fecha, sitio e importe en una hoja de gastos. Se lee en este PC y tú confirmas antes de guardar."""
import csv
import re
import time
import uuid
from pathlib import Path

import nimbo_recuerdos

FOLDER = Path.home() / 'Documents/Taller/Gastos'
FIELDS = ('id', 'fecha', 'sitio', 'importe', 'categoria', 'nota', 'foto')
CATS = {'Comida': 'mercadona carrefour lidl aldi dia eroski alcampo consum supermercado bar restaurante cafeteria burger pizz panaderia', 'Transporte': 'renfe repsol cepsa bp galp gasolin taxi cabify uber metro emt parking autobus alsa',
        'Casa': 'ikea leroy ferreteria bricomart zara home', 'Salud': 'farmacia clinica dental optica', 'Tecnología': 'mediamarkt pccomponentes fnac apple xiaomi', 'Ropa': 'zara primark decathlon pull bershka mango'}
NUM = r'(\d{1,3}(?:[.\s]\d{3})*[.,]\d{2}|\d+[.,]\d{2})(?!\d)'
MONTHS = 'ene feb mar abr may jun jul ago sep oct nov dic'.split()


def number(text):
    text = re.sub(r'\s', '', text)
    head, tail = re.sub(r'[.,]', '', text[:-3]), text[-2:]
    return round(int(head or 0) + int(tail) / 100, 2)


def day(text, today=None):
    today = today or time.localtime()
    for m in re.finditer(r'\b(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{4}|\d{2})\b|\b(\d{4})-(\d{2})-(\d{2})\b|\b(\d{1,2})\s*(?:de\s+)?(' + '|'.join(MONTHS) + r')[a-z]*\.?\s*(?:de\s+)?(\d{4})\b', text.casefold()):
        g = m.groups()
        d, mo, y = (g[0], g[1], g[2]) if g[0] else (g[5], g[4], g[3]) if g[3] else (g[6], MONTHS.index(g[7]) + 1, g[8])
        d, mo, y = int(d), int(mo), int(y) + (2000 if int(y) < 100 else 0)
        try:
            time.strptime(f'{y}-{mo}-{d}', '%Y-%m-%d')
        except ValueError:
            continue
        if 2015 <= y <= today.tm_year and (y, mo, d) <= tuple(today)[:3]:
            return f'{y}-{mo:02}-{d:02}'
    return ''


def parse(text, today=None):
    """Lo que se entiende del ticket. Lo dudoso se deja vacío para que lo ponga la persona."""
    lines = [' '.join(x.split()) for x in text.splitlines() if x.strip()]
    amount, sure = 0.0, False
    for pattern in (r'total\s*(?:a\s+pagar|compra|eur|€|\(|:)', r'\btotal\b', r'importe|a pagar|tarjeta'):
        for i, line in enumerate(lines):
            low = line.casefold()
            if re.search(pattern, low) and not re.search(r'sub\s*-?\s*total|total\s*(?:iva|base|art|dto|desc|unid)|entregado|cambio', low):
                found = re.findall(NUM, line) or (re.findall(NUM, lines[i + 1]) if i + 1 < len(lines) and re.fullmatch(r'[\s\d.,€eurEUR]+', lines[i + 1]) else [])
                if found:
                    amount, sure = number(found[-1]), True
                    break
        if sure:
            break
    if not sure:
        every = [number(n) for line in lines if not re.search(r'entregado|efectivo|cambio', line.casefold()) for n in re.findall(NUM, line)]
        amount = max(every, default=0.0)
    place = next((x for x in lines[:7] if sum(c.isalpha() for c in x) >= 4 and not re.search(r'factura|ticket|simplificada|c\.?i\.?f|n\.?i\.?f|tel|www|calle|c/|avda|fecha', x.casefold())), '')
    known = nimbo_recuerdos.fold(place + ' ' + ' '.join(lines[:8]))
    cat = next((k for k, words in CATS.items() if any(re.search(r'\b' + w, known) for w in words.split())), 'Otros')
    return {'fecha': day(text, today), 'sitio': place[:60].title() if place.isupper() else place[:60], 'importe': amount, 'categoria': cat, 'seguro': sure}


def read(photo):
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QImage, QImageReader
    reader = QImageReader(str(photo))
    reader.setAutoTransform(True)
    image = reader.read()
    if image.isNull():
        raise ValueError('No puedo abrir esa foto. Prueba en JPG.')
    image = image.convertToFormat(QImage.Format.Format_Grayscale8)
    wide = min(1800, max(1200, image.width()))
    small = Path(photo).with_suffix('.lector.png')
    try:
        image.scaledToWidth(wide, Qt.TransformationMode.SmoothTransformation).save(str(small))
        return parse(nimbo_recuerdos.read_text(small))
    finally:
        small.unlink(missing_ok=True)


def rows():
    try:
        with (FOLDER / 'gastos.csv').open(encoding='utf-8-sig', newline='') as f:
            return [{**r, 'importe': float(r['importe'].replace(',', '.'))} for r in csv.DictReader(f, delimiter=';')]
    except (OSError, ValueError, KeyError):
        return []


def store(data):
    FOLDER.mkdir(mode=0o700, parents=True, exist_ok=True)
    temp = FOLDER / '.gastos.tmp'
    with temp.open('w', encoding='utf-8-sig', newline='') as f:
        out = csv.DictWriter(f, FIELDS, delimiter=';', extrasaction='ignore')
        out.writeheader()
        for r in sorted(data, key=lambda r: r['fecha'], reverse=True):
            safe = {k: ("'" + str(r.get(k, '')) if str(r.get(k, ''))[:1] in '=+-@' and r.get(k) else r.get(k, '')) for k in FIELDS}
            out.writerow({**safe, 'importe': f"{float(r['importe']):.2f}".replace('.', ',')})
    temp.replace(FOLDER / 'gastos.csv')


def add(fecha, sitio, importe, categoria='Otros', nota='', foto=''):
    try:
        time.strptime(str(fecha), '%Y-%m-%d')
        value = round(float(str(importe).replace(',', '.')), 2)
    except ValueError:
        raise ValueError('Revisa la fecha y el importe') from None
    if not 0 < value < 1_000_000 or not str(sitio).strip():
        raise ValueError('Falta el sitio o el importe')
    row = {'id': uuid.uuid4().hex[:8], 'fecha': fecha, 'sitio': ' '.join(str(sitio).split())[:60], 'importe': value, 'categoria': categoria if categoria in (*CATS, 'Otros') else 'Otros', 'nota': ' '.join(str(nota).split())[:120], 'foto': str(foto)}
    store(rows() + [row])
    return row


def remove(ident):
    store([r for r in rows() if r['id'] != ident])


def months():
    """{'2026-12': {'Comida': 12.3, …}} del más reciente al más antiguo."""
    out = {}
    for r in rows():
        month = out.setdefault(r['fecha'][:7], {})
        month[r['categoria']] = round(month.get(r['categoria'], 0) + r['importe'], 2)
    return dict(sorted(out.items(), reverse=True))
