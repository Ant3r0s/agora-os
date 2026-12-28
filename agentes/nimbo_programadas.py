"""Tareas programadas. Solo existen las que la persona ha aprobado; cada ejecución gasta cuota del motor."""
import datetime as dt
import fcntl
import json
import subprocess
import time
import uuid
from pathlib import Path

import nimbo_permisos as files
from nimbo_equipo import TEAM

PATH = Path.home() / '.config/nimbo/programadas.json'
DAYS = ('lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo')
LATE = 6 * 3600            # si el PC estaba apagado, se recupera hasta seis horas después


def rows():
    try:
        return [r for r in json.loads(PATH.read_text()) if r.get('id')]
    except (OSError, ValueError, TypeError, AttributeError):
        return []


def _change(fn):
    PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(PATH.with_suffix('.lock'), 'a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        data = rows()
        result = fn(data)
        files._atomic(PATH, data)
        return result


def make(texto, hora='', dias=(), fecha='', especialista='centro', avisar='pc'):
    """Valida y prepara. No guarda."""
    row = {'id': uuid.uuid4().hex[:8], 'texto': ' '.join(str(texto).split()), 'slot': especialista or 'centro', 'avisar': avisar, 'activa': True, 'creada': time.time(), 'ultima': 0, 'estado': ''}
    if not 5 <= len(row['texto']) <= 2000:
        raise ValueError('Describe la tarea')
    if row['slot'] not in TEAM and row['slot'] != 'centro':
        raise ValueError('Ese especialista no existe')
    if avisar not in ('pc', 'telegram'):
        raise ValueError('Avisa en «pc» o en «telegram»')
    if fecha:
        moment = dt.datetime.fromisoformat(fecha)
        if moment.timestamp() < time.time():
            raise ValueError('Esa fecha ya ha pasado')
        row['fecha'] = moment.strftime('%Y-%m-%dT%H:%M')
    else:
        hour = dt.time.fromisoformat(hora if len(hora) != 4 else '0' + hora)
        days = sorted({int(d) for d in (dias or range(7))})
        if not days or days[0] < 0 or days[-1] > 6:
            raise ValueError('Los días van de 0 (lunes) a 6 (domingo)')
        row.update(hora=hour.strftime('%H:%M'), dias=days)
    return row


def add(row):
    def work(data):
        if len(data) >= 40:
            raise ValueError('Hay demasiadas tareas programadas')
        data.append(row)
    _change(work)
    return row


def when(row):
    if row.get('fecha'):
        return dt.datetime.fromisoformat(row['fecha']).strftime('el %d/%m/%Y a las %H:%M')
    days = row['dias']
    text = 'cada día' if len(days) == 7 else 'de lunes a viernes' if days == [0, 1, 2, 3, 4] else 'cada ' + ', '.join(DAYS[d] for d in days)
    return f"{text} a las {row['hora']}"


def last_due(row, now=None):
    """Último momento en que tocaba, o None."""
    now = dt.datetime.fromtimestamp(now or time.time())
    if row.get('fecha'):
        moment = dt.datetime.fromisoformat(row['fecha'])
        return moment.timestamp() if moment <= now else None
    hour = dt.time.fromisoformat(row['hora'])
    for back in range(8):
        day = now.date() - dt.timedelta(days=back)
        moment = dt.datetime.combine(day, hour)
        if day.weekday() in row['dias'] and moment <= now:
            return moment.timestamp()
    return None


def next_up(now=None):
    """La próxima que toca, en una línea para Centro."""
    now, best = dt.datetime.fromtimestamp(now or time.time()), None
    for row in rows():
        if not row.get('activa'):
            continue
        if row.get('fecha'):
            moments = [dt.datetime.fromisoformat(row['fecha'])]
        else:
            moments = [dt.datetime.combine(now.date() + dt.timedelta(days=d), dt.time.fromisoformat(row['hora'])) for d in range(8)]
            moments = [m for m in moments if m.weekday() in row['dias']]
        moment = next((m for m in moments if m > now), None)
        if moment and (best is None or moment < best[0]):
            best = moment, row
    if not best:
        return ''
    days = (best[0].date() - now.date()).days
    return ('Hoy' if days == 0 else 'Mañana' if days == 1 else DAYS[best[0].weekday()].capitalize() if days < 7 else best[0].strftime('%d/%m')) + best[0].strftime(' %H:%M · ') + best[1]['texto']


def take(now=None):
    """Las que toca lanzar ahora, ya marcadas para que nadie las repita."""
    now, found = now or time.time(), []
    if not any(r.get('activa') for r in rows()):
        return found

    def work(data):
        for row in data:
            due = last_due(row, now) if row.get('activa') else None
            if not due or due <= max(row['ultima'], row['creada']):
                continue
            row['ultima'] = now
            if row.get('fecha'):
                row['activa'] = False
            if now - due <= LATE:
                row['estado'] = 'en marcha'
                found.append(dict(row))
            else:
                row['estado'] = 'omitida: el PC estaba apagado'
    _change(work)
    return found


def mark(ident, **changes):
    def work(data):
        for row in data:
            if row['id'] == ident:
                row.update(changes)
    _change(work)


def remove(ident):
    def work(data):
        size = len(data)
        data[:] = [r for r in data if r['id'] != ident]
        return size != len(data)
    return _change(work)


def run(row, manual=False):
    """Ejecuta una en su propia conversación, que queda en el historial de su especialista."""
    import nimbo_agente as agente
    conv = agente.create(row['slot'], actual=False)
    agente.configure(conv['id'], title='⏰ ' + row['texto'][:60])
    context = ('Tarea programada por David. Nadie está mirando: si algo necesita permiso y no llega respuesta, deja hecho lo demás y dilo al final. '
               'Termina con un resumen breve del resultado.')
    try:
        import nimbo_llaves
        answer = nimbo_llaves.guard(agente.Turn(agente.load(conv['id']), row['texto'], context=context)).run()
        state = 'hecha'
    except Exception as error:
        answer, state = str(error)[:400], 'falló'
    mark(row['id'], estado=state + time.strftime(' el %d/%m a las %H:%M'), conv=conv['id'], **({'ultima': time.time()} if manual else {}))
    tell(row, answer, state)
    return answer


def tell(row, answer, state):
    title = ('Tarea hecha: ' if state == 'hecha' else 'Tarea con problemas: ') + row['texto'][:60]
    if row.get('avisar') == 'telegram':
        try:
            import nimbo_telegram as tg
            config, token = tg.load(tg.CONFIG), tg.wallet('lookup')
            if config.get('enabled') is True and token:
                tg.Bot(token).send(config, '⏰ ' + title + '\n\n' + answer)
                return
        except Exception as error:
            print('programadas: telegram:', type(error).__name__, flush=True)
    try:
        subprocess.run(['notify-send', '-a', 'Ágora', title, answer[:300]], timeout=5, capture_output=True)
    except (OSError, subprocess.SubprocessError):
        pass
