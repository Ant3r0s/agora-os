"""Campañas: una carpeta por objetivo donde se va guardando todo lo de ese target.

Cada escaneo, cada hallazgo y cada captura del sandbox se apunta en la línea de tiempo de la
campaña activa. Luego se puede comparar dos escaneos del mismo tipo (qué cambió) y sacar un
informe en Markdown de todo lo encontrado. Es lo que a Kali/Parrot no le sobra: orden.
"""
import json
import re
import time
from pathlib import Path

import nimbo_permisos as files

BASE = Path.home() / '.local/state/nimbo/campanas'
POINTER = BASE / '.activa'


def _slug(name):
    s = re.sub(r'[^a-z0-9]+', '-', (name or '').lower()).strip('-')
    return s[:48] or 'campana'


def _dir(slug):
    return BASE / slug


def crear(nombre, objetivo=''):
    """Crea una campaña y la deja como activa. Devuelve su slug (único)."""
    slug = base = _slug(nombre)
    n = 2
    while _dir(slug).exists():
        slug = f'{base}-{n}'
        n += 1
    d = _dir(slug)
    (d / 'eventos').mkdir(parents=True, exist_ok=True)
    (d / 'capturas').mkdir(parents=True, exist_ok=True)
    files._atomic(d / 'meta.json', {'nombre': nombre.strip() or slug, 'objetivo': (objetivo or '').strip(),
                                    'creada': time.time(), 'nota': ''})
    set_activa(slug)
    return slug


def meta(slug):
    try:
        return json.loads((_dir(slug) / 'meta.json').read_text())
    except (OSError, ValueError):
        return {}


def lista():
    """Todas las campañas, la más reciente primero: [{slug, nombre, objetivo, creada, eventos, activa}]."""
    if not BASE.exists():
        return []
    act = activa()
    rows = []
    for d in BASE.iterdir():
        if not d.is_dir() or d.name.startswith('.'):
            continue
        m = meta(d.name)
        if not m:
            continue
        n = len(list((d / 'eventos').glob('*.json'))) if (d / 'eventos').exists() else 0
        rows.append({'slug': d.name, 'nombre': m.get('nombre', d.name), 'objetivo': m.get('objetivo', ''),
                     'creada': m.get('creada', 0), 'nota': m.get('nota', ''), 'eventos': n, 'activa': d.name == act})
    return sorted(rows, key=lambda r: r['creada'], reverse=True)


def activa():
    """Slug de la campaña activa, o '' si no hay (o la apuntada ya no existe)."""
    try:
        slug = POINTER.read_text().strip()
        return slug if slug and _dir(slug).exists() else ''
    except OSError:
        return ''


def set_activa(slug):
    BASE.mkdir(parents=True, exist_ok=True)
    if slug and _dir(slug).exists():
        POINTER.write_text(slug)
    elif not slug and POINTER.exists():
        POINTER.unlink()


def borrar(slug):
    import shutil
    d = _dir(slug)
    if d.exists():
        shutil.rmtree(d, ignore_errors=True)
    if activa() == slug:
        set_activa('')


def anotar(slug, tipo, titulo, detalle='', orden='', datos=None):
    """Apunta un evento en la línea de tiempo. tipo: 'escaneo'|'hallazgo'|'captura'|'nota'|'ataque'."""
    slug = slug or activa()
    if not slug or not _dir(slug).exists():
        return None
    ev = {'at': time.time(), 'tipo': tipo, 'titulo': titulo[:200], 'detalle': (detalle or '')[:4000], 'orden': orden[:400]}
    if datos is not None:
        ev['datos'] = datos
    # nanosegundos + un sufijo si aun así colisiona: dos eventos en el mismo instante no se pisan
    carpeta = _dir(slug) / 'eventos'
    base = f'{time.time_ns():020d}-{tipo}'
    name, n = base + '.json', 1
    while (carpeta / name).exists():
        name = f'{base}-{n}.json'
        n += 1
    files._atomic(carpeta / name, ev)
    return name


def guardar_escaneo(slug, rep):
    """Guarda un resultado de nimbo_seguridad.audit, extrayendo los puertos para poder comparar luego,
    y además cada hallazgo concreto que se pueda sacar de la salida (con su gravedad y su arreglo),
    para que el informe los liste uno a uno y no como un bloque de texto sin clasificar."""
    slug = slug or activa()
    if not slug:
        return None
    puertos = sorted({f'{p}/{proto}' for p, proto in re.findall(r'^(\d+)/(tcp|udp)\s+open', rep.get('salida', ''), re.M)})
    nombre = anotar(slug, 'escaneo', f'{rep.get("tipo", "escaneo")} · {rep.get("objetivo", "")}',
                    rep.get('resumen', ''), rep.get('orden', ''),
                    datos={'tipo': rep.get('tipo', ''), 'objetivo': rep.get('objetivo', ''), 'puertos': puertos})
    import nimbo_seguridad as seg
    for h in seg.hallazgos_de(rep.get('tipo', ''), rep.get('salida', '')):
        anotar(slug, 'hallazgo', h['titulo'], '', datos={'gravedad': h['gravedad'], 'solucion': h['solucion'], 'objetivo': rep.get('objetivo', '')})
    return nombre


def eventos(slug):
    """Línea de tiempo ordenada (más antiguo primero)."""
    slug = slug or activa()
    d = _dir(slug) / 'eventos'
    if not d.exists():
        return []
    out = []
    for f in sorted(d.glob('*.json')):
        try:
            out.append(json.loads(f.read_text()))
        except (OSError, ValueError):
            pass
    return out


def capturas_dir(slug):
    slug = slug or activa()
    d = _dir(slug) / 'capturas'
    d.mkdir(parents=True, exist_ok=True)
    return d


def nueva_captura(slug, etiqueta='hallazgo'):
    """Ruta para guardar un PNG del sandbox dentro de la campaña."""
    slug = slug or activa()
    if not slug:
        return None
    return capturas_dir(slug) / f'{int(time.time() * 1000):015d}-{_slug(etiqueta)}.png'


def diff_escaneos(slug, tipo=''):
    """Compara los dos escaneos más recientes del mismo tipo/objetivo: puertos nuevos y cerrados.

    Devuelve {'ok', 'motivo', 'nuevos', 'cerrados', 'antes', 'ahora'} o ok=False si no hay dos.
    """
    slug = slug or activa()
    scans = [e for e in eventos(slug) if e.get('tipo') == 'escaneo' and e.get('datos')]
    if tipo:
        scans = [e for e in scans if e['datos'].get('tipo') == tipo]
    if len(scans) < 2:
        return {'ok': False, 'motivo': 'Hacen falta al menos dos escaneos del mismo tipo para comparar.',
                'nuevos': [], 'cerrados': [], 'antes': 0, 'ahora': 0}
    antes, ahora = scans[-2], scans[-1]
    pa, pb = set(antes['datos'].get('puertos', [])), set(ahora['datos'].get('puertos', []))
    nuevos, cerrados = sorted(pb - pa), sorted(pa - pb)
    if not nuevos and not cerrados:
        motivo = 'Sin cambios: los mismos puertos abiertos que la última vez.'
    else:
        partes = []
        if nuevos:
            partes.append(f'{len(nuevos)} puerto(s) nuevo(s): {", ".join(nuevos)}')
        if cerrados:
            partes.append(f'{len(cerrados)} cerrado(s): {", ".join(cerrados)}')
        motivo = '. '.join(partes) + '.'
    return {'ok': True, 'motivo': motivo, 'nuevos': nuevos, 'cerrados': cerrados, 'antes': len(pa), 'ahora': len(pb),
            'fecha_antes': antes['at'], 'fecha_ahora': ahora['at']}


def informe(slug):
    """Genera el informe de la campaña en Markdown y lo guarda. Devuelve (ruta, texto)."""
    slug = slug or activa()
    if not slug or not _dir(slug).exists():
        raise ValueError('No hay campaña que informar')
    m = meta(slug)
    evs = eventos(slug)
    fecha = time.strftime('%Y-%m-%d %H:%M', time.localtime())
    L = [f'# Informe de campaña — {m.get("nombre", slug)}', '',
         f'- **Objetivo:** {m.get("objetivo") or "—"}',
         f'- **Creada:** {time.strftime("%Y-%m-%d %H:%M", time.localtime(m.get("creada", time.time())))}',
         f'- **Informe generado:** {fecha}',
         f'- **Eventos registrados:** {len(evs)}', '']
    if m.get('nota'):
        L += ['> ' + m['nota'], '']
    escaneos = [e for e in evs if e['tipo'] == 'escaneo']
    hallazgos = [e for e in evs if e['tipo'] in ('hallazgo', 'ataque')]
    capturas = [e for e in evs if e['tipo'] == 'captura']
    graves = sum(1 for e in hallazgos if e.get('datos', {}).get('gravedad') == 'alta')
    medias = sum(1 for e in hallazgos if e.get('datos', {}).get('gravedad') == 'media')
    L += ['## Resumen', '',
          f'- Escaneos realizados: {len(escaneos)}',
          f'- Hallazgos / ataques: {len(hallazgos)}' + (f' ({graves} de gravedad alta, {medias} media)' if graves or medias else ''),
          f'- Capturas guardadas: {len(capturas)}', '']
    puertos = sorted({p for e in escaneos for p in e.get('datos', {}).get('puertos', [])})
    if puertos:
        L += ['### Puertos abiertos vistos', '', ', '.join(puertos), '']
    if hallazgos:
        L += ['## Hallazgos', '']
        orden_gravedad = {'alta': 0, 'media': 1, 'baja': 2}
        for e in sorted(hallazgos, key=lambda e: orden_gravedad.get(e.get('datos', {}).get('gravedad', ''), 3)):
            grav = e.get('datos', {}).get('gravedad', '')
            L.append(f'### {e["titulo"]}' + (f' · gravedad {grav}' if grav else ''))
            if e.get('detalle'):
                L.append(e['detalle'])
            sol = e.get('datos', {}).get('solucion', '')
            if sol:
                L.append(f'\n**Cómo arreglarlo:** {sol}')
            if e.get('orden'):
                L.append(f'\n`{e["orden"]}`')
            L.append('')
    L += ['## Línea de tiempo', '', '| Hora | Tipo | Qué |', '|---|---|---|']
    for e in evs:
        hora = time.strftime('%H:%M:%S', time.localtime(e['at']))
        titulo = e['titulo'].replace('|', '/')
        L.append(f'| {hora} | {e["tipo"]} | {titulo} |')
    L += ['', '---', '',
          '_Generado por Ágora · Modo Legacy. Todo lo de esta campaña se hizo dentro del alcance autorizado '
          '(objetivos propios, laboratorios locales o sitios que publican que autorizan pruebas)._']
    texto = '\n'.join(L)
    ruta = _dir(slug) / f'informe-{slug}.md'
    ruta.write_text(texto, encoding='utf-8')
    return ruta, texto
