"""Qué ha pasado hoy, contado para el paseo por la ciudad."""
import time

DAYS = ('lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo')
MONTHS = 'enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre'.split()


def short(text, n=58):
    text = ' '.join(str(text).split())
    return text if len(text) <= n else text[:n].rsplit(' ', 1)[0] + '…'


def date(now):
    t = time.localtime(now)
    return f'{DAYS[t.tm_wday]} {t.tm_mday} de {MONTHS[t.tm_mon - 1]}'


def state(r):
    return 'marcha' if r.get('busy') else 'espera' if r.get('wait') else 'falla' if r.get('fail') else 'hecho' if r.get('answer') or r.get('files') else 'espera'


def story(rows, places, now=None, most=6):
    """Las paradas: [{donde, titulo, lineas: [(estado, texto)]}]. places: {id: (edificio, quién)}."""
    now = now or time.time()
    midnight = time.mktime((*time.localtime(now)[:3], 0, 0, 0, 0, 0, -1))
    today = [r for r in rows if r['at'] >= midnight]
    done = [r for r in today if state(r) == 'hecho']
    left = [r for r in today if state(r) != 'hecho']
    files = sum(len(r.get('files') or []) for r in today)
    if not today:
        return [{'donde': '', 'titulo': date(now).capitalize(), 'lineas': [('', 'Hoy la ciudad ha estado tranquila')]}]
    count = lambda n, one, many: f'{n} {one if n == 1 else many}'
    out = [{'donde': '', 'titulo': 'Tu ' + date(now), 'lineas': [('', count(len(done), 'cosa terminada', 'cosas terminadas'))] + ([('', count(len(left), 'a medias', 'a medias'))] if left else []) + ([('', count(files, 'archivo nuevo', 'archivos nuevos'))] if files else [])}]
    at = {}
    for r in today:
        for who in [t for t in r.get('team') or [] if t in places][:3] or ['pedidos']:
            at.setdefault(who, []).append(r)
    for who, mine in sorted(at.items(), key=lambda kv: -len(kv[1]))[:most]:
        name = places[who][0] if who in places else 'Tus pedidos'
        mine = sorted(mine, key=lambda r: (state(r) == 'hecho', -r['at']))
        out.append({'donde': who, 'titulo': name, 'lineas': [(state(r), short(r['text'])) for r in mine[:3]] + ([('', f'y {len(mine) - 3} más')] if len(mine) > 3 else [])})
    out.append({'donde': '', 'titulo': 'Queda a medias' if left else 'Todo cerrado', 'lineas': [(state(r), short(r['text'])) for r in left[:3]] or [('', 'No dejas nada pendiente')]})
    return out
