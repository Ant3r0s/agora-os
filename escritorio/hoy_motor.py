"""Buenos días: qué hay hoy, qué quedó a medias y quién espera. Todo sale de tus programas, dentro de este PC.

    hoy_motor.py alba      lo llama nimbo-hoy.timer; la primera vez de cada día que hay alguien delante, abre la ventana
"""
import contextlib
import json
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

HOME = Path.home()
STATE = HOME / '.local/state/nimbo/hoy.json'
ROBOT = re.compile(r'(no-?_?\.?reply|noreply|notif|newsletter|marketing|mailer|info@|news|alert|billing|promo)', re.I)
DAWN = 5                                                 # antes de las cinco aún es «ayer»


def load():
    try:
        got = json.loads(STATE.read_text())
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def save(**what):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    half = STATE.with_suffix('.tmp')
    half.write_text(json.dumps({**load(), **what}))
    half.replace(STATE)


def greeting(now=None):
    hour = (now or datetime.now()).hour
    return 'Buenos días' if DAWN <= hour < 14 else 'Buenas tardes' if 14 <= hour < 21 else 'Buenas noches'


def events(now=None):
    import agenda_motor
    now = now or datetime.now()
    day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    rows = agenda_motor.between(day, day + timedelta(days=1))
    out = [{'clase': 'persona' if r['uid'].startswith('cumple-') else 'cita', 'ref': r.get('persona') or r['uid'], 'titulo': r['titulo'], 'detalle': ' · '.join(x for x in (agenda_motor.said_time(r), r['sitio']) if x), 'de': r['de'],
            'pasada': not r['todo'] and r['a'] < now, 'todo': bool(r['todo'])} for r in rows]
    if not [r for r in out if not r['pasada']]:          # hoy ya no queda nada: lo primero que venga
        ahead = [r for r in agenda_motor.between(day + timedelta(days=1), day + timedelta(days=8)) if not r['uid'].startswith('cumple-')][:1]
        out += [{'clase': 'cita', 'ref': r['uid'], 'titulo': r['titulo'], 'detalle': f'{agenda_motor.said_day(r["de"], now)} · {agenda_motor.said_time(r)}', 'de': r['de'], 'pasada': False, 'todo': bool(r['todo']), 'luego': True} for r in ahead]
    return out


def mails(most=5):
    """Sin leer de los tres últimos días. Primero, quien conoces o a quien has escrito; los envíos automáticos no salen."""
    import contactos_motor
    import correo_motor
    out, since = [], time.time() - 3 * 86400
    for conf in correo_motor.accounts():
        account = correo_motor.Cuenta(conf)
        with contextlib.suppress(Exception):
            sent, wrote = account.role('enviados'), set()
            if sent:
                with account.db() as db:
                    for (to,) in db.execute('SELECT para FROM mensajes WHERE carpeta=? ORDER BY fecha DESC LIMIT 500', (sent,)):
                        wrote |= {a.lower() for _n, a in correo_motor.people(to or '')}
            for r in account.rows(account.role('entrada') or 'INBOX', limit=150):
                if r.get('nuevo') and r['fecha'] > since:
                    who = contactos_motor.by_mail(r['de'])
                    rank = 3 if who else 2 if r['de'].lower() in wrote else 1 if r.get('estrella') else 0
                    if rank or not ROBOT.search(r['de']):
                        out.append({'clase': 'correo', 'ref': r['ident'], 'titulo': (who or {}).get('nombre') or r['nombre'] or r['de'], 'detalle': r['asunto'] or '(sin asunto)', 'at': r['fecha'], 'peso': rank})
    return sorted(out, key=lambda r: (-r['peso'], -r['at']))[:most]


def loose(most=6):
    """Lo que quedó a medias: borradores, preguntas sin contestar, recordatorios y casillas sin marcar."""
    out = []
    with contextlib.suppress(Exception):
        drafts = json.loads((HOME / '.local/state/nimbo/correo-borradores.json').read_text())
        out += [{'clase': 'borrador', 'ref': r.get('ident', ''), 'titulo': r.get('asunto') or 'Correo sin asunto', 'detalle': 'Un correo a medio escribir' + (f" para {r['para'].split(',')[0]}" if r.get('para') else ''), 'fila': r} for r in drafts[-2:]]
    with contextlib.suppress(Exception):
        import correo_luego
        import correo_motor
        end = time.time() + 86400
        out += [{'clase': 'correo', 'ref': r['ident'], 'titulo': r['titulo'] or 'Un correo', 'detalle': 'Me pediste que te lo recordara'} for r in correo_luego.everything('recuerda') if r['at'] < end][:2]
        out += [{'clase': 'correo', 'ref': r['ident'], 'titulo': r['asunto'] or 'Un correo', 'detalle': f"{r['a']} no te ha contestado en {r['dias']} días"} for r in correo_luego.unanswered([correo_motor.Cuenta(c) for c in correo_motor.accounts()], most=2)]
    with contextlib.suppress(Exception):
        import notas_motor
        out += [{'clase': 'nota', 'ref': r['nota'], 'titulo': r['texto'], 'detalle': f"Sin marcar en «{r['titulo']}»"} for r in notas_motor.pending(most)]
    return out[:most]


def photos(most=6):
    import fotos_motor
    return [{**r, 'clase': 'foto', 'ref': r['ruta'], 'titulo': f"Hace {n} año{'s' * (n > 1)}"} for r in fotos_motor.memories()[:most] for n in [datetime.now().year - datetime.fromtimestamp(r['at']).year]]


def song():
    """Lo último que sonaba, si quieres seguir."""
    got = json.loads((HOME / '.local/share/nimbo-musica/cola.json').read_text())
    rows = got.get('cola') or []
    return rows[min(max(0, int(got.get('k') or 0)), len(rows) - 1)] if rows else None


def everything():
    out = {}
    for name, fn, base in (('citas', events, []), ('correos', mails, []), ('medias', loose, []), ('fotos', photos, []), ('cancion', song, None)):
        try:
            out[name] = fn()
        except Exception as error:                       # sin un programa, los demás siguen
            if not isinstance(error, FileNotFoundError):
                print('hoy', name, type(error).__name__, error)
            out[name] = base
    return out


def sentence(got, now=None):
    """El día en una o dos frases."""
    now, said = now or datetime.now(), []
    ahead = [r for r in got['citas'] if not r['pasada'] and not r.get('luego') and r['clase'] == 'cita']
    timed = [r for r in ahead if not r['todo']]
    if timed:
        r = timed[0]
        said.append((f"Hoy tienes {len(ahead)} cosas; la primera, {r['titulo']} a las {r['de']:%H:%M}." if len(ahead) > 1 else f"Hoy tienes {r['titulo']} a las {r['de']:%H:%M}."))
    elif ahead:
        said.append('Hoy: ' + ', '.join(r['titulo'] for r in ahead[:3]) + '.')
    else:
        said.append('Hoy no tienes nada en la agenda.')
    born = [r['titulo'].removeprefix('Cumple de ') for r in got['citas'] if r['clase'] == 'persona']
    if born:
        said.append(f"Es el cumpleaños de {' y '.join(born[:2])}.")
    known = sum(r['peso'] > 1 for r in got['correos'])
    if known:
        said.append(f'Te ha{"n" * (known > 1)} escrito {known} persona{"s" * (known > 1)} que conoces.')
    return ' '.join(said)


def day_of(now):
    return (now - timedelta(hours=DAWN)).date().isoformat()


def due(now=None, state=None):
    now, state = now or datetime.now(), load() if state is None else state
    return state.get('cada_dia', True) and state.get('dia') != day_of(now)


def busy():
    """Bloqueado, o algo a pantalla completa: no es el momento."""
    with contextlib.suppress(OSError, subprocess.SubprocessError):
        if subprocess.run(['qdbus6', 'org.freedesktop.ScreenSaver', '/ScreenSaver', 'org.freedesktop.ScreenSaver.GetActive'], capture_output=True, text=True, timeout=4).stdout.strip() == 'true':
            return True
        got = subprocess.run(['gdbus', 'call', '--session', '--dest', 'org.nimbo.Isla', '--object-path', '/Isla', '--method', 'org.nimbo.Isla.Donde'], capture_output=True, text=True, timeout=4).stdout
        return got.strip().endswith('true)')
    return False


if __name__ == '__main__' and sys.argv[1:] == ['alba']:
    if due() and not busy():
        save(dia=day_of(datetime.now()))                 # en su propio servicio: el de este aviso acaba ya y se llevaría la ventana
        subprocess.run(['systemd-run', '--user', '--collect', '--quiet', '/usr/bin/python', str(Path(__file__).with_name('hoy.py')), '--orden', '{"alba": true}'], timeout=15, check=False)
