"""El tiempo que hace y el que hará. De open-meteo.com, sin cuenta; solo se le dice de qué ciudad."""
import json
import math
import time
from datetime import datetime
from pathlib import Path

HOME = Path.home()
FILE, KEEP = HOME / '.config/nimbo/cielo.json', HOME / '.cache/nimbo/cielo.json'
MADRID = {'nombre': 'Madrid', 'sitio': 'España', 'lat': 40.4168, 'lon': -3.7038}
SAID = {0: ('Despejado', 'sol'), 1: ('Casi despejado', 'sol'), 2: ('Nubes y claros', 'claros'), 3: ('Cubierto', 'nube'), 45: ('Niebla', 'niebla'), 48: ('Niebla helada', 'niebla'), 51: ('Llovizna', 'lluvia'), 53: ('Llovizna', 'lluvia'),
        55: ('Llovizna', 'lluvia'), 56: ('Llovizna helada', 'lluvia'), 57: ('Llovizna helada', 'lluvia'), 61: ('Lluvia débil', 'lluvia'), 63: ('Lluvia', 'lluvia'), 65: ('Lluvia fuerte', 'lluvia'), 66: ('Lluvia helada', 'lluvia'),
        67: ('Lluvia helada', 'lluvia'), 71: ('Nieve débil', 'nieve'), 73: ('Nieve', 'nieve'), 75: ('Nieve fuerte', 'nieve'), 77: ('Granos de nieve', 'nieve'), 80: ('Chubascos', 'lluvia'), 81: ('Chubascos', 'lluvia'), 82: ('Chubascos fuertes', 'lluvia'),
        85: ('Nevadas', 'nieve'), 86: ('Nevadas fuertes', 'nieve'), 95: ('Tormenta', 'rayo'), 96: ('Tormenta con granizo', 'rayo'), 99: ('Tormenta con granizo', 'rayo')}
DAYS = ('lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo')


def said(code):
    return SAID.get(code, ('Sin datos', 'nube'))


def places():
    try:
        rows = [r for r in json.loads(FILE.read_text())['ciudades'] if {'nombre', 'lat', 'lon'} <= set(r)]
    except (OSError, ValueError, KeyError, TypeError):
        rows = []
    return rows or [dict(MADRID)]


def keep(rows):
    from nimbo_permisos import _atomic
    FILE.parent.mkdir(parents=True, exist_ok=True)
    _atomic(FILE, {'ciudades': rows[:12]})


def ask(url, params):
    import requests
    r = requests.get(url, params=params, timeout=10)
    r.raise_for_status()
    return r.json()


def find(words):
    got = ask('https://geocoding-api.open-meteo.com/v1/search', {'name': words[:60], 'count': 8, 'language': 'es', 'format': 'json'})
    return [{'nombre': r['name'], 'sitio': ', '.join(dict.fromkeys(x for x in (r.get('admin1'), r.get('country')) if x and x != r['name'])), 'lat': round(r['latitude'], 3), 'lon': round(r['longitude'], 3)} for r in got.get('results') or []]


def spot(place):
    return f"{place['lat']:.2f},{place['lon']:.2f}"


def fetch(place):
    return ask('https://api.open-meteo.com/v1/forecast', {
        'latitude': place['lat'], 'longitude': place['lon'], 'timezone': 'auto', 'forecast_days': 8,
        'current': 'temperature_2m,relative_humidity_2m,apparent_temperature,is_day,precipitation,weather_code,wind_speed_10m,wind_direction_10m',
        'hourly': 'temperature_2m,precipitation_probability,precipitation,weather_code,is_day',
        'daily': 'weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,precipitation_sum,sunrise,sunset,uv_index_max'})


def shape(raw, now=None):
    """De lo que manda el servicio a lo que se enseña."""
    c, h, d = raw['current'], raw['hourly'], raw['daily']
    here = c['time'][:13]                                # la hora de allí, no la de aquí
    first = next((k for k, t in enumerate(h['time']) if t[:13] >= here), 0)
    hours = [{'hora': h['time'][k][11:16], 'grados': h['temperature_2m'][k], 'lluvia': h['precipitation_probability'][k] or 0, 'cae': h['precipitation'][k] or 0, 'codigo': h['weather_code'][k], 'dia': bool(h['is_day'][k])}
             for k in range(first, min(first + 24, len(h['time']))) if h['temperature_2m'][k] is not None]
    days = [{'fecha': t, 'dia': 'Hoy' if t == c['time'][:10] else DAYS[datetime.fromisoformat(t).weekday()].capitalize(), 'max': d['temperature_2m_max'][k], 'min': d['temperature_2m_min'][k], 'lluvia': d['precipitation_probability_max'][k] or 0, 'cae': d['precipitation_sum'][k] or 0,
             'codigo': d['weather_code'][k], 'sale': d['sunrise'][k][11:16], 'pone': d['sunset'][k][11:16], 'uv': d['uv_index_max'][k] or 0} for k, t in enumerate(d['time']) if d['temperature_2m_max'][k] is not None]
    return {'at': now or time.time(), 'hora': c['time'][11:16], 'grados': c['temperature_2m'], 'siente': c['apparent_temperature'], 'humedad': c['relative_humidity_2m'], 'viento': c['wind_speed_10m'], 'rumbo': c['wind_direction_10m'], 'dia': bool(c['is_day']),
            'codigo': c['weather_code'], 'horas': hours, 'dias': days, 'frase': phrase(hours, days)}


def phrase(hours, days):
    """Lo único que de verdad quieres saber."""
    wet = next((k for k, h in enumerate(hours[:18]) if h['lluvia'] >= 50), None)
    if wet is not None:
        dry = next((h for h in hours[wet:] if h['lluvia'] < 30), None)
        what = 'Nevará' if said(hours[wet]['codigo'])[1] == 'nieve' else 'Lloverá'
        if wet == 0:
            return f"Coge paraguas: puede llover hasta las {dry['hora']}." if dry else 'Coge paraguas: va para largo.'
        return f"{what} hacia las {hours[wet]['hora']}."
    if len(days) > 1:
        jump = days[1]['max'] - days[0]['max']
        if abs(jump) >= 5:
            return f"Mañana {'subirá' if jump > 0 else 'bajará'} {abs(jump):.0f} grados."
    if days and days[0]['uv'] >= 7:
        return 'El sol pega fuerte: ponte crema.'
    if days and days[0]['min'] <= 0:
        return 'Esta noche hiela.'
    return 'Sin lluvia a la vista.'


def look(place, fresh=False):
    """(datos, de cuándo) — sin red vale lo último que se vio."""
    from nimbo_permisos import _atomic
    try:
        kept = json.loads(KEEP.read_text())
    except (OSError, ValueError):
        kept = {}
    old = kept.get(spot(place))
    if old and not fresh and time.time() - old['at'] < 1200:
        return old
    try:
        got = shape(fetch(place))
    except Exception as error:                           # noqa: BLE001 — sin red, caído o con otra forma: lo de antes, y se dice
        if old:
            return {**old, 'viejo': True}
        raise ValueError('No hay conexión con el servicio del tiempo.') from error
    KEEP.parent.mkdir(parents=True, exist_ok=True)
    _atomic(KEEP, dict(list({**kept, spot(place): got}.items())[-12:]))
    return got


def rumbo(deg):
    return ('norte', 'noreste', 'este', 'sureste', 'sur', 'suroeste', 'oeste', 'noroeste')[round((deg or 0) / 45) % 8]


def sun_at(hour, rise, down):
    """Por dónde va el sol, de 0 a 1, o None si es de noche."""
    a, b, c = (int(x[:2]) * 60 + int(x[3:5]) for x in (rise, hour, down))
    return (b - a) / (c - a) if a <= b <= c and c > a else None


def arc(t):
    return .5 - .5 * math.cos(math.pi * t), math.sin(math.pi * t)
