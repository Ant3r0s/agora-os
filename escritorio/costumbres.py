"""Costumbres: Ágora se fija en lo que repites y propone un cable. Apagado de fábrica.

Todo se queda en este PC y no se guarda ningún contenido: solo qué tipo de archivo acaba en qué carpeta,
qué aplicación se abre a qué hora y qué se pide más de una vez. Se olvida a los 60 días.
"""
import os
import re
import time
from pathlib import Path

import cables
import nimbo_agente as agente
import nimbo_permisos as policy
import pedidos

FILE = pedidos.HOME / '.local/state/nimbo/costumbres.json'
KEEP = 60 * 86400
TIMES = 3


def book():
    value = agente._read(FILE, {})
    return {'on': False, 'movidos': [], 'abiertas': [], 'no': [], 'en': {}, 'vistas': [], **(value if isinstance(value, dict) else {})}


def _save(value):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    policy._atomic(FILE, value)


def switch(on):
    value = book()
    value.update(on=bool(on), en=cables._inside(cables.downloads()) if on else {}, vistas=[])
    _save(value)


def forget():
    _save({'on': book()['on'], 'en': cables._inside(cables.downloads()) if book()['on'] else {}})


def refuse(key):
    value = book()
    value['no'] = [*value['no'], key][-200:]
    _save(value)


def _nodes():
    """{número de archivo: carpeta} de tus carpetas, sin entrar en proyectos ni en lo oculto."""
    found, down, until = {}, os.path.realpath(cables.downloads()), time.monotonic() + 6
    for base in dict.fromkeys(p for p in pedidos.bases().values() if p != pedidos.HOME):
        for here, dirs, names in os.walk(base):
            deep = len(Path(here).relative_to(base).parts)
            dirs[:] = [d for d in dirs if not d.startswith('.') and d not in ('node_modules', '__pycache__', 'venv') and os.path.realpath(os.path.join(here, d)) != down] if deep < 4 else []
            if time.monotonic() > until:
                return found
            for name in names:
                try:
                    found[str(os.stat(os.path.join(here, name)).st_ino)] = here
                except OSError:
                    pass
    return found


def turn(apps=(), now=None):
    """Una vuelta cada minuto: qué ha salido de Descargas y a dónde, y qué se acaba de abrir."""
    value, now = book(), now or time.time()
    if not value['on']:
        return
    here = cables._inside(cables.downloads())
    gone = {n: p for n, p in value['en'].items() if n not in here}
    if gone:
        mine = {r['to'] for r in cables.rows() if r['do'] == 'guardar'}      # lo que mueve un cable no es costumbre tuya
        where = _nodes()
        for node, path in gone.items():
            to = where.get(node)
            if to and not any(to.startswith(m) for m in mine):
                value['movidos'].append({'at': now, 'ext': Path(path).suffix.lower(), 'to': to, 'words': [w for w in re.findall(r'[a-z]{5,}', pedidos.plain(Path(path).stem))][:4]})
    apps = sorted(set(filter(None, apps)))
    t = time.localtime(now)
    if value['vistas'] != ['?'] and value['vistas']:
        value['abiertas'] += [{'at': now, 'app': a, 'h': t.tm_hour + t.tm_min / 60, 'd': t.tm_wday} for a in apps if a not in value['vistas']]
    old = now - KEEP
    value.update(en=here, vistas=apps or ['?'], movidos=[r for r in value['movidos'] if r['at'] > old][-400:], abiertas=[r for r in value['abiertas'] if r['at'] > old][-1500:])
    _save(value)


def _clock(h):
    m = int(h * 60 // 15 * 15)
    return f'{m // 60:02d}:{m % 60:02d}'


def ideas(asked=(), now=None):
    """[(clave, por qué, cable propuesto)]. Nunca enciende nada: lo decide la persona."""
    value, out, now = book(), [], now or time.time()
    if not value['on']:
        return out
    have = cables.rows()
    groups = {}
    for r in value['movidos']:
        groups.setdefault((r['ext'], r['to']), []).append(r)
    for (ext, to), rows in groups.items():
        if len(rows) < TIMES or not Path(to).is_dir() or any(c['do'] == 'guardar' and c['to'] == to for c in have):
            continue
        same = [w for w in rows[0]['words'] if sum(w in r['words'] for r in rows) >= max(TIMES, len(rows) * .7)]
        rivals = any(e == ext and t != to for e, t in groups)
        if rivals and not same:
            continue                                      # ese tipo de archivo va a sitios distintos: no se adivina
        has = same[0] if same else ext
        what = f"los {ext.strip('.').upper() or 'archivos'}" + (f' con «{same[0]}»' if same else '')
        out.append((f'mueve:{ext}:{to}', f'{len(rows)} veces has llevado {what} de Descargas a {pedidos.name_of(to)}. ¿Lo hago yo?', {**cables.draft('web', 'files'), 'when': 'archivo', 'folder': str(cables.downloads()), 'has': has, 'do': 'guardar', 'to': to}))
    groups = {}
    for r in value['abiertas']:
        groups.setdefault(r['app'], []).append(r)
    for app, rows in groups.items():
        for h in sorted({round(r['h'] * 2) / 2 for r in rows}):
            near = [r for r in rows if abs(r['h'] - h) <= .5]
            days = {time.strftime('%Y%m%d', time.localtime(r['at'])) for r in near}
            if len(days) >= 4 and not any(c['when'] == 'hora' and c['do'] == 'abrir' and c['text'] == app for c in have):
                at = _clock(sorted(r['h'] for r in near)[len(near) // 2])
                week = sorted({r['d'] for r in near})
                from vitral_escritorio import app_name
                out.append((f'abre:{app}', f'Sueles abrir {app_name(app)} hacia las {at}. ¿Te la abro?', {**cables.draft('flujos', 'web'), 'when': 'hora', 'hora': at, 'dias': [0, 1, 2, 3, 4] if max(week) < 5 else list(range(7)), 'do': 'abrir', 'text': app}))
                break
    groups = {}
    for r in asked:
        key = ' '.join(sorted({w for w in re.findall(r'\w{4,}', pedidos.plain(r['text'])) if w not in pedidos.SKIP})[:8])
        if key and r['at'] > now - KEEP:
            groups.setdefault(key, []).append(r)
    for key, rows in groups.items():
        days = {time.strftime('%Y%m%d', time.localtime(r['at'])) for r in rows}
        if len(days) >= TIMES and not any(c['do'] == 'ia' and c['text'] == rows[0]['text'] for c in have):
            hours = sorted(time.localtime(r['at']).tm_hour + time.localtime(r['at']).tm_min / 60 for r in rows)
            week = {time.localtime(r['at']).tm_wday for r in rows}
            who = next((k for k in rows[0]['team'] if k in agente.TEAM), 'redactor')
            out.append((f'pide:{key}', f"{len(days)} días has pedido «{rows[0]['text'][:70]}». ¿Lo encargo yo?", {**cables.draft('flujos', who), 'when': 'hora', 'hora': _clock(hours[len(hours) // 2]), 'dias': sorted(week) if len(week) < 3 else list(range(7)), 'do': 'ia', 'text': rows[0]['text']}))
    return [x for x in out if x[0] not in value['no']][:6]
