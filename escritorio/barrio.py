"""Cosas del barrio, sin interfaz y sin gastar IA: por dónde ibas, el juzgado de ventanas y el sindicato de habitantes."""
import random
import time

import nimbo_agente as agente
import nimbo_permisos as policy
import pedidos

STATE = pedidos.HOME / '.local/state/nimbo'
AWAY = 20 * 60


def _save(name, value):
    STATE.mkdir(parents=True, exist_ok=True)
    policy._atomic(STATE / name, value)


def _quote(text, size=70):
    text = ' '.join(str(text).split())
    return '«' + (text if len(text) <= size else text[:size - 1].rstrip() + '…') + '»'


# ---------- ¿por dónde iba? ----------
def where(asked, since, app='', docs=(), now=None):
    """Una frase con lo que dejaste a medias. since: cuándo te fuiste."""
    now, parts = now or time.time(), []
    ended = [r for r in asked if not r['busy'] and since <= (r['end'] or 0) <= now]
    busy = [r for r in asked if r['busy']]
    if len(ended) == 1:
        parts.append(('Se atascó ' if ended[0]['fail'] else 'Ha terminado ') + _quote(ended[0]['text']))
    elif ended:
        bad = sum(bool(r['fail']) for r in ended)
        parts.append(f'Han terminado {len(ended)} pedidos' + (f', {bad} con problemas' if bad else '') + ', el último ' + _quote(ended[0]['text'], 50))
    if busy:
        parts.append('Sigue en marcha ' + _quote(busy[0]['text']) + (f' y {len(busy) - 1} más' if len(busy) > 1 else ''))
    doc = next((d for d in docs if since - 3 * 3600 < d[1] <= since + 60), None)
    if doc:
        parts.append(f'Ibas por {_quote(doc[0], 50)}' + (f', con {app} delante' if app else ''))
    elif not parts:
        last = next((r for r in asked if since - 6 * 3600 < r['at'] <= since), None)
        if last:
            parts.append(('Se te quedó a medias ' if last['fail'] else 'Lo último que pediste fue ') + _quote(last['text']))
        elif app:
            parts.append(f'Tenías {app} delante')
    return '. '.join(parts[:2]) + '.' if parts else ''


# ---------- el juzgado ----------
DAY = 86400
CHARGES = ('ocupar mesa sin consumir', 'vagancia con agravante de icono', 'hacerse la dormida en presencia de la autoridad', 'acaparar sitio en el espacio de trabajo', 'abandono de su dueño')
DEFENCE = ('Mi clienta solo quería ser útil. Nadie se lo pidió, eso es verdad.', 'Señoría, tenía un motivo para abrirla. No lo recuerda nadie, pero lo tenía.', 'Está rehabilitada. Dice que mañana la va a usar.',
           'Alego que cerrarla da pena, y la pena también cuenta.', 'Si la cerramos hoy, la volverá a abrir en diez minutos. Lo sabemos todos.')


def docket():
    value = agente._read(STATE / 'juzgado.json', {})
    return value if isinstance(value, dict) else {}


def watch(clients, front, now=None):
    """Apunta desde cuándo está cada ventana y cuándo la miraste. Sin títulos: solo la clave y la hora."""
    now, old, new = now or time.time(), docket(), {}
    for key, m in clients.items():
        row = old.get(key) or {'desde': now, 'uso': now, 'perdon': 0}
        new[key] = {**row, 'uso': now} if key in front else row
    if new != old:
        _save('juzgado.json', new)
    return new


def ago(seconds):
    days, hours = int(seconds // DAY), int(seconds // 3600)
    return f"{days} {'día' if days == 1 else 'días'}" if days else f"{hours} {'hora' if hours == 1 else 'horas'}" if hours else f'{int(seconds // 60)} min'


def accused(clients, now=None, least=6 * 3600):
    """Las ventanas que llevas sin mirar, de la más olvidada a la menos: [(clave, sin mirar, abierta)]."""
    now, book = now or time.time(), docket()
    rows = [(k, now - r['uso'], now - r['desde']) for k, r in book.items() if k in clients and now > r.get('perdon', 0) and now - r['uso'] >= least]
    return sorted(rows, key=lambda r: -r[1])


def pardon(key, days=7, now=None):
    book = docket()
    if key in book:
        book[key]['perdon'] = (now or time.time()) + days * DAY
        _save('juzgado.json', book)


def trial(name, unseen, opened, key=''):
    """El juicio entero. La misma ventana tiene siempre el mismo juicio, hasta que pasa otro día."""
    rng = random.Random(f'{key}{int(unseen // DAY)}')
    guilty = unseen > DAY or opened > 5 * DAY
    return {'fiscal': f'{name} lleva abierta {ago(opened)} y hace {ago(unseen)} que nadie la mira. Se la acusa de {rng.choice(CHARGES)}.',
            'defensa': rng.choice(DEFENCE),
            'sentencia': 'Culpable. Se propone cerrarla.' if guilty else 'Dudosa. Decide tú.'}


# ---------- el sindicato ----------
def union():
    value = agente._read(STATE / 'sindicato.json', {})
    return {'hasta': 0, 'pausa': 0, **(value if isinstance(value, dict) else {})}


def strike(session, active, now=None):
    """¿Hay huelga? De 1 a 6, si llevas hora y media seguida y sigues dándole. session: cuándo empezaste; active: lo último que hiciste."""
    now = now or time.time()
    return 1 <= time.localtime(now).tm_hour < 6 and now - session >= 90 * 60 and now - active < 20 * 60 and now >= union()['hasta']


DEALS = {'descanso': ('Diez minutos de descanso', 10 * 60, 'Trato hecho. Levántate, bebe agua y volvemos en diez minutos.'), 'ultimo': ('Una cosa más y a dormir', 40 * 60, 'Aceptado. Tienes cuarenta minutos y ni uno más.'),
         'nada': ('Hoy no negocio', 0, 'El sindicato toma nota. Volvemos al trabajo, con cara larga.')}


def deal(kind, now=None):
    """Lo que se firma. Devuelve la respuesta del sindicato."""
    now = now or time.time()
    _title, wait, said = DEALS[kind]
    t = time.localtime(now)
    noon = time.mktime((t.tm_year, t.tm_mon, t.tm_mday, 12, 0, 0, 0, 0, -1))
    _save('sindicato.json', {'hasta': now + wait if wait else noon, 'pausa': now + wait if kind == 'descanso' else 0})
    return said


def rested(now=None):
    """True una vez, cuando se acaba el descanso pactado."""
    row = union()
    if row['pausa'] and (now or time.time()) >= row['pausa']:
        _save('sindicato.json', {**row, 'pausa': 0})
        return True
    return False
