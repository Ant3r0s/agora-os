"""Horas por proyecto: le das a empezar y a parar, y te dice cuánto llevas y cuánto facturar. Pensado para un autónomo."""
import csv
import json
import time
import uuid
from pathlib import Path

import nimbo_permisos as files

PATH = Path.home() / '.local/state/nimbo/horas.json'
FOLDER = Path.home() / 'Documents/Taller/Horas'


def load():
    try:
        data = json.loads(PATH.read_text())
        return {'tramos': data.get('tramos', []), 'precios': data.get('precios', {}), 'ahora': data.get('ahora') or {}}
    except (OSError, ValueError, AttributeError):
        return {'tramos': [], 'precios': {}, 'ahora': {}}


def start(name, now=None):
    name = ' '.join(name.split())[:60]
    if not name:
        raise ValueError('Escribe el cliente o el proyecto')
    data = load()
    if data['ahora']:
        if data['ahora']['proyecto'] == name:
            return data
        data = stop(now)
    data['ahora'] = {'proyecto': name, 'desde': now or time.time()}
    files._atomic(PATH, data)
    return data


def stop(now=None, until=None):
    """Para el reloj. until recorta: si te fuiste a comer, cuenta hasta entonces."""
    data, now = load(), now or time.time()
    if data['ahora']:
        row, end = data['ahora'], min(now, until or now)
        if end - row['desde'] >= 60:
            data['tramos'].append({'id': uuid.uuid4().hex[:8], 'proyecto': row['proyecto'], 'desde': row['desde'], 'hasta': end})
        data['ahora'] = {}
        files._atomic(PATH, data)
    return data


def price(name, euros):
    data = load()
    data['precios'][name] = max(0.0, min(1000.0, float(str(euros).replace(',', '.').replace('€', '').strip() or 0)))
    files._atomic(PATH, data)


def remove(ident):
    data = load()
    data['tramos'] = [t for t in data['tramos'] if t['id'] != ident]
    files._atomic(PATH, data)


def month(key=None, data=None, now=None):
    """Por proyecto en ese mes (AAAA-MM): [(proyecto, segundos, precio, importe)]."""
    data, now = data or load(), now or time.time()
    key, sums = key or time.strftime('%Y-%m', time.localtime(now)), {}
    rows = data['tramos'] + ([{**data['ahora'], 'hasta': now}] if data['ahora'] else [])
    for t in rows:
        if time.strftime('%Y-%m', time.localtime(t['desde'])) == key:
            sums[t['proyecto']] = sums.get(t['proyecto'], 0) + t['hasta'] - t['desde']
    return [(p, s, data['precios'].get(p, 0), round(round(s / 60) / 60 * data['precios'].get(p, 0), 2)) for p, s in sorted(sums.items(), key=lambda x: -x[1])]


def clock(seconds):
    minutes = round(seconds / 60)
    return f'{minutes // 60} h {minutes % 60:02d} min' if minutes >= 60 else f'{minutes} min'


def safe(text):
    """Una hoja de cálculo no debe ejecutar un nombre que empiece por =."""
    return "'" + text if text[:1] in '=+-@\t' else text


def export(key=None):
    data, key = load(), key or time.strftime('%Y-%m')
    FOLDER.mkdir(parents=True, exist_ok=True)
    path = FOLDER / f'horas {key}.csv'
    with open(path, 'w', newline='', encoding='utf-8-sig') as f:
        out = csv.writer(f, delimiter=';')
        out.writerow(['Fecha', 'Proyecto', 'Desde', 'Hasta', 'Horas', 'Precio/hora', 'Importe'])
        for t in sorted(data['tramos'], key=lambda t: t['desde']):
            if time.strftime('%Y-%m', time.localtime(t['desde'])) == key:
                a, b, cost = time.localtime(t['desde']), time.localtime(t['hasta']), data['precios'].get(t['proyecto'], 0)
                hours = round((t['hasta'] - t['desde']) / 60) / 60
                out.writerow([time.strftime('%d/%m/%Y', a), safe(t['proyecto']), time.strftime('%H:%M', a), time.strftime('%H:%M', b), f'{hours:.2f}'.replace('.', ','), f'{cost:.2f}'.replace('.', ','), f'{hours * cost:.2f}'.replace('.', ',')])
    return path
