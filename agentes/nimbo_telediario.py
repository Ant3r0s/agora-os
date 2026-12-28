"""El telediario: un minuto con lo que ha pasado hoy en el PC y en la ciudad. Plantillas y datos de aquí; no gasta tokens.

Escribe la frase que se está leyendo en un fichero, y un habitante hace de presentador.
"""
import os
import random
import re
import sqlite3
import time
from pathlib import Path

import nimbo_juegos as juegos
import nimbo_liga as liga
import nimbo_permisos as files

R = Path(os.environ.get('XDG_RUNTIME_DIR', f'/run/user/{os.getuid()}'))
LIVE = R / 'nimbo-telediario.json'
END = ('Y hasta aquí las noticias. Buenas noches, y guarden sus documentos.', 'Eso ha sido todo. Volvemos cuando pase algo, o cuando nos lo inventemos.', 'Les dejamos con el tiempo, que es lo único que no se puede deshacer.')
FILLER = ('En sucesos, un calcetín ha sido visto en la carpeta de Descargas. No hay detenidos.', 'La Bolsa de píxeles cierra plana. Como la pantalla.', 'Un vecino asegura haber visto un ovni sobre la barra de tareas. La policía no le da importancia.', 'Continúa la búsqueda de la pestaña que hace ruido.')


def plural(n, one, many):
    return f'{"un" if n == 1 and not one.endswith("a") else "una" if n == 1 else n} {one if n == 1 else many}'


def today(rows, start, key='at'):
    return [r for r in rows if r.get(key, 0) >= start]


def news(weather=None, now=None, rng=random, talks=None, jobs=None):
    """Las frases, en orden."""
    now = now or time.time()
    t = time.localtime(now)
    start = time.mktime((t.tm_year, t.tm_mon, t.tm_mday, 0, 0, 0, 0, 0, -1))
    if talks is None:
        import nimbo_agente
        talks = nimbo_agente.listing()
    if jobs is None:
        from nimbo_largo import list_jobs
        jobs = list_jobs()
    lines = [('Buenos días' if t.tm_hour < 13 else 'Buenas tardes' if t.tm_hour < 21 else 'Buenas noches') + '. Esto es el telediario de Ágora.']
    done, failed = [j for j in today(jobs, start) if j.get('status') == 'terminado'], [j for j in today(jobs, start) if j.get('status') in ('error', 'no conseguido')]
    chats = today(talks, start, 'last')
    if done:
        lines.append(f"Abrimos con obras: la ciudad ha terminado {plural(len(done), 'encargo', 'encargos')} hoy.")
    if failed:
        lines.append(f"En tribunales, {plural(len(failed), 'encargo', 'encargos')} no ha salido bien. Se admite recurso." if len(failed) == 1 else f'En tribunales, {len(failed)} encargos no han salido bien. Se admiten recursos.')
    if chats:
        lines.append(f"Jornada de diálogo: {plural(len(chats), 'conversación', 'conversaciones')} con los especialistas." .replace('un conversación', 'una conversación'))
    try:
        from nimbo_mapa import PATH
        if PATH.exists():
            db = sqlite3.connect(f'file:{PATH}?mode=ro', uri=True, timeout=2)
            try:
                rows = db.execute("SELECT nombre FROM nodos WHERE tipo='suceso' AND hasta>=? ORDER BY hasta DESC LIMIT 2", (start,)).fetchall()
            finally:
                db.close()
            lines += ['Última hora. ' + re.sub(r'^[\d/: ]+· ', '', r[0])[:90].rstrip('.') + '.' for r in rows]
    except sqlite3.Error:
        pass
    goals = today(liga.state()['partidos'], start)
    if goals:
        table = liga.table(liga.week(now))
        overhead = sum(sum(m.get('chilenas', {}).values()) for m in goals)
        lines.append(f"En deportes, {plural(len(goals), 'partido', 'partidos')} hoy" + (f" y {plural(overhead, 'chilena', 'chilenas')}" if overhead else '') + (f". Lidera {table[0]['nombre']} con {table[0]['puntos']} puntos." if table else '.'))
    races = today(juegos.state()['carreras'], start)
    if races:
        lines.append(f"En el Gran Premio, victoria de {races[-1]['podio'][0]}. El resto dice que resbalaba.")
    if len(lines) < 4:
        lines.append('Día tranquilo en la ciudad, y eso también es noticia.')
    lines.append(rng.choice(FILLER))
    if weather and weather.get('temp') is not None:
        lines.append(f"Y el tiempo: {round(weather['temp'])} grados ahora mismo en la calle.")
    if t.tm_mon == 12 and 24 <= t.tm_mday <= 31 or t.tm_mon == 12 and t.tm_mday == 23:
        lines.append({23: 'Mañana es Nochebuena. Vayan pelando gambas.', 24: 'Esta noche es Nochebuena. Se ha visto un trineo en los radares.', 31: 'Esta noche hay campanadas. Preparen las uvas.'}.get(t.tm_mday, 'Felices fiestas a todos.'))
    return lines + [rng.choice(END)]


def live(text, last=False):
    files._atomic(LIVE, {'frase': text, 'at': time.time(), 'fin': last})


def air(lines, say, stop=lambda: False):
    """Lo lee frase a frase, y el presentador la enseña a la vez."""
    try:
        for line in lines:
            if stop():
                break
            live(line)
            say(line)
    finally:
        live('', True)
