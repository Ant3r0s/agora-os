"""Buscar en todo a la vez: correos, notas, citas, personas, fotos, música, webs, conversaciones y archivos. Todo dentro de este PC."""
import contextlib
import re
import time
from datetime import datetime


def _day(at):
    then, now = datetime.fromtimestamp(at), datetime.now()
    return then.strftime('%H:%M') if then.date() == now.date() else f"{then.day} {'ene feb mar abr may jun jul ago sep oct nov dic'.split()[then.month - 1]}" + ('' if then.year == now.year else f' {then.year}')


def mails(words, most):
    import correo_motor
    out = []
    want = words.split()
    for conf in correo_motor.accounts():
        box = correo_motor.Cuenta(conf)
        with contextlib.suppress(Exception), box.db() as db:
            rows = db.execute("SELECT ident, asunto, fecha, de, nombre, asoma FROM mensajes WHERE carpeta NOT IN (SELECT nombre FROM carpetas WHERE papel IN ('basura','papelera'))" + ''.join(' AND (asunto LIKE ? OR de LIKE ? OR nombre LIKE ? OR asoma LIKE ?)' for _ in want)
                              + ' ORDER BY fecha DESC LIMIT ?', [*(f'%{w}%' for w in want for _ in range(4)), most * 2]).fetchall()
            out += [{'clase': 'correo', 'ref': r['ident'], 'titulo': r['asunto'] or '(sin asunto)', 'detalle': f"{r['nombre'] or r['de']} · {r['asoma'] or ''}", 'at': r['fecha']} for r in rows]
    return list({r['ref']: r for r in sorted(out, key=lambda r: r['at'])}.values())[::-1][:most]


def notes(words, most):
    import notas_motor
    return [{'clase': 'nota', 'ref': n['id'] or n['ruta'], 'titulo': n['titulo'], 'detalle': ' '.join(n['texto'].split())[:160], 'at': n['at']} for n in notas_motor.everything(words)[:most]]


def dates(words, most):
    import agenda_motor
    return [{'clase': 'cita', 'ref': r['uid'], 'titulo': r['titulo'], 'detalle': ' · '.join(x for x in (agenda_motor.said_day(datetime.fromisoformat(r['inicio'])), r['inicio'][11:], r['sitio'], r['calendario']) if x), 'at': datetime.fromisoformat(r['inicio']).timestamp()}
            for r in agenda_motor.search(words, most)]


def people(words, most):
    import contactos_motor
    return [{'clase': 'persona', 'ref': r['id'], 'titulo': r['nombre'], 'detalle': ' · '.join([*r['correos'][:2], *r['telefonos'][:1], r['empresa']]).strip(' ·'), 'at': 0} for r in contactos_motor.everyone(words)[:most]]


def photos(words, most):
    import fotos_motor
    return [{'clase': 'foto', 'ref': r['ruta'], 'titulo': r['nombre'], 'detalle': r['leido'][:160] or _day(r['at']), 'at': r['at']} for r in fotos_motor.search(words, most)]


def songs(words, most):
    import melodia_motor
    return [{'clase': 'cancion', 'ref': melodia_motor.ref(r), 'titulo': r['titulo'], 'detalle': ' · '.join(x for x in (r.get('autor', ''), melodia_motor.SOURCES[r['fuente']][0]) if x), 'at': 0} for r in melodia_motor.known(words, most)]


def webs(words, most):
    import navegador_motor
    out = []
    for r in navegador_motor.past(words, most):
        r = dict(r) if not isinstance(r, (tuple, list)) else dict(zip(('url', 'titulo', 'at'), r))
        out.append({'clase': 'web', 'ref': r['url'], 'titulo': r.get('titulo') or navegador_motor.host(r['url']), 'detalle': navegador_motor.host(r['url']), 'at': r.get('at') or 0})
    return out


def talks(words, most):
    import nimbo_agente
    from pedidos import plain
    want, out, until = plain(words).split(), [], time.monotonic() + 3
    for c in nimbo_agente.listing()[:250]:
        if time.monotonic() > until or len(out) >= most:
            break
        name = c.get('title') or ''
        rows = [name] + [str(r.get('text') or '') for r in nimbo_agente.transcript(c['id'], 200)]
        hit = next((r for r in rows if all(w in plain(r) for w in want)), None)
        if hit is not None:
            at = re.search('|'.join(map(re.escape, words.split())), hit, re.I)
            out.append({'clase': 'charla', 'ref': c['id'], 'titulo': name or 'Conversación', 'detalle': ' '.join(hit[max(0, (at.start() if at else 0) - 40):][:160].split()), 'at': float(c.get('last') or c.get('at') or 0)})
    return out


def files(words, most):
    import os
    import reserva
    out = []
    for p in reserva.find_files(words.split(), most):
        with contextlib.suppress(OSError):
            out.append({'clase': 'archivo', 'ref': p, 'titulo': os.path.basename(p), 'detalle': os.path.dirname(p).replace(os.path.expanduser('~'), '~', 1), 'at': os.stat(p).st_mtime})
    return out


SOURCES = {'persona': people, 'cita': dates, 'nota': notes, 'correo': mails, 'foto': photos, 'cancion': songs, 'archivo': files, 'web': webs, 'charla': talks}


def search(kind, words, most=6):
    words = ' '.join(re.sub(r'[%_]', ' ', words).split())
    if len(words) < 2:
        return []
    try:
        return SOURCES[kind](words, most)
    except Exception as error:                           # una fuente rota no deja a las demás sin buscar
        print('buscar', kind, type(error).__name__, error)
        return []


def all_(words, most=6, kinds=None):
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(4) as pool:
        return [r for rows in pool.map(lambda k: search(k, words, most), kinds or SOURCES) for r in rows]


if __name__ == '__main__':
    import sys
    for row in all_(' '.join(sys.argv[1:])):
        print(row['clase'], '·', row['titulo'][:60])
