"""Tu año con Nimbo: cuentas hechas en este PC con lo que ya está guardado."""
import collections
import json
import time

DAYS = ('lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo')
MONTHS = ('enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre')


def season(now=None):
    """El resumen se ofrece del 26 de diciembre al 6 de enero, del año que acaba."""
    t = now or time.localtime()
    return t.tm_year if (t.tm_mon, t.tm_mday) >= (12, 26) else t.tm_year - 1 if (t.tm_mon, t.tm_mday) <= (1, 6) else 0


def talks():
    import nimbo_agente
    rows = []
    for path in nimbo_agente.STATE.glob('c*.jsonl'):
        try:
            slot = json.loads(path.with_suffix('.json').read_text()).get('slot', 'centro')
            rows += [{**json.loads(line), 'slot': slot} for line in path.read_text().splitlines() if line.strip()]
        except (OSError, ValueError):
            pass
    return rows


def gather(year, rows=None, jobs=None):
    import nimbo_juegos
    from nimbo_equipo import TEAM
    if jobs is None:
        from nimbo_largo import list_jobs
        jobs = list_jobs()
    mine = lambda at: bool(at) and time.localtime(at).tm_year == year          # noqa: E731
    rows = [r for r in (talks() if rows is None else rows) if mine(r.get('at'))]
    asked = [r for r in rows if r['rol'] == 'tu']
    days, hours, slots, engines = (collections.Counter() for _ in range(4))
    for r in asked:
        t = time.localtime(r['at'])
        days[(t.tm_mon, t.tm_mday, t.tm_wday)] += 1
        hours[t.tm_hour] += 1
        if r['slot'] in TEAM:
            slots[r['slot']] += 1
    for r in rows:
        if r['rol'] == 'nimbo' and r.get('motor'):
            engines[r['motor']] += 1
    files = {f.get('path') for r in rows if r['rol'] == 'cambios' for f in r.get('archivos', []) if isinstance(f, dict)}
    game = nimbo_juegos.state()
    races = [r for r in game['carreras'] if mine(r['at'])]
    top = lambda c: c.most_common(1)[0] if c else None                             # noqa: E731
    out = [('Mensajes', len(asked), 'cosas le has pedido a Nimbo'), ('Archivos', len(files), 'archivos cambiados por ti y tu equipo'), ('Encargos', sum(j.get('status') == 'terminado' and mine(j.get('at')) for j in jobs), 'encargos largos terminados')]
    if day := top(days):
        (mo, d, wd), n = day
        out.append(('El día más loco', f'{d} de {MONTHS[mo - 1]}', f'{DAYS[wd]}, con {n} peticiones'))
    if hour := top(hours):
        out.append(('Tu hora', f'{hour[0]}:00', 'cuando más le pides'))
    if slot := top(slots):
        out.append(('Tu especialista', TEAM[slot[0]].title if len(TEAM[slot[0]].title) < 4 else TEAM[slot[0]].title.capitalize(), f'{slot[1]} conversaciones contigo'))
    if engines:
        a, b = engines.get('claude', 0), engines.get('codex', 0)
        out.append(('Codex y Claude', f'{b} a {a}', 'respuestas de cada uno'))
    if game['caidas']:
        who, n = max(game['caidas'].items(), key=lambda x: x[1])
        out.append(('La caída más tonta', who, f"{n} porrazo{'s' if n != 1 else ''} desde tus ventanas"))
    if races:
        out.append(('Gran Premio', collections.Counter(r['podio'][0] for r in races).most_common(1)[0][0], f'campeón en {len(races)} carreras' if len(races) != 1 else 'campeón de la única carrera'))
    if game['peces']:
        best = min(game['peces'], key=lambda k: nimbo_juegos.FISH.get(k, ('', '', 99))[2])
        name, icon, *_ = nimbo_juegos.FISH[best]
        out.append(('La mejor captura', icon + ' ' + name, f"de {sum(p['n'] for p in game['peces'].values())} en total"))
    if game['bichos']:
        out.append(('Bichos derrotados', game['bichos'], 'problemas del PC resueltos'))
    return [r for r in out if r[1]]


__all__ = ['gather', 'season', 'talks']
