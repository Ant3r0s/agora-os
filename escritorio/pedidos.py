"""Lo que se le pide a la ciudad: con qué empezar, dónde se guarda y todo lo pedido hasta hoy.

Aquí no hay pantalla. Los pedidos salen de las conversaciones que Ágora ya guarda y de los encargos;
lo único propio es la carpeta elegida en cada uno (~/.local/state/nimbo/pedidos.json).
"""
import json
import os
import re
import time
import unicodedata
from pathlib import Path

import nimbo_agente as agente
import nimbo_permisos as policy
from nimbo_equipo import EXAMPLES, TEAM

HOME = Path.home()
FILE = HOME / '.local/state/nimbo/pedidos.json'
KEEP = 600

MORE = {
    'research': ('Busca tres fuentes fiables sobre este tema y contrástalas', 'Hazme una ficha de una página de este documento', '¿Qué ha cambiado este mes en la IA? Con enlaces'),
    'datos': ('Saca los totales por mes de esta hoja', 'Limpia duplicados de este CSV y guarda uno nuevo', 'Calcula cuánto pagaría por una hipoteca de 150.000 € a 25 años'),
    'profe': ('Hazme un plan de dos semanas para aprender Python', 'Explícame este código línea por línea', 'Resume este tema en diez tarjetas de estudio'),
    'idiomas': ('Prepárame diez frases para un viaje a Lisboa', 'Traduce este documento y conserva el formato', '¿Cómo suena más natural este mensaje en inglés?'),
    'files': ('Encuentra archivos repetidos en Imágenes', 'Haz una lista de lo que hay en Documentos', '¿Qué archivos grandes no abro desde hace un año?'),
    'audit': ('Compara estas dos versiones y dime cuál es mejor', 'Busca contradicciones en este informe', '¿Qué preguntas me harían sobre esta propuesta?'),
    'normas': ('Escribe un aviso legal básico para mi web', '¿Puedo usar esta foto en mi web?', '¿Qué me obliga a hacer esta cláusula?'),
    'web': ('Compara vuelos a Roma para un fin de semana', 'Hazme una tabla con los precios de esta página', '¿Qué dicen las reseñas de este producto?'),
    'arquitecto': ('Dibuja el esquema de esta aplicación', '¿Cómo separarías este proyecto en partes?', 'Hazme un plan de trabajo por fases'),
    'forge': ('Haz una página web para un bar con carta y horario', 'Escribe un script que renombre fotos por fecha', 'Explícame qué hace este proyecto y qué le falta'),
    'pruebas': ('Prueba esta web en móvil y dime qué falla', 'Hazme una lista de comprobación antes de publicar', 'Mide qué parte de este programa va lenta'),
    'diseno': ('Propón una paleta de colores para una cafetería', 'Diseña una portada para mi libro', 'Haz una página de contacto sencilla y cuidada'),
    'ilustrador': ('Haz un logotipo sencillo con mis iniciales', 'Dibuja un plano de mi salón', 'Convierte esta lista en una infografía'),
    'flujos': ('Cada viernes a las 9, resume mis facturas', 'Ordena mis capturas por mes automáticamente', 'Escribe un script que junte varios PDF'),
    'seguridad': ('¿Está bien configurado el cortafuegos?', 'Revisa los permisos de mi carpeta personal', '¿Qué programas arrancan solos con el PC?'),
    'docker': ('Borra imágenes de Docker que ya no uso, preguntando antes', '¿Por qué no arranca este contenedor?', 'Prepara este proyecto para subirlo a un servidor'),
    'producto': ('Ordena estas ideas por lo que más aporta', '¿Qué debería medir en mi web?', 'Hazme un resumen de una página de este proyecto'),
    'redactor': ('Escribe la sinopsis de mi libro en 150 palabras', 'Convierte estas notas en un informe', 'Haz una carta de presentación para esta oferta'),
    'seo': ('Dame 20 palabras clave para una panadería', 'Revisa por qué mi página no sale en Google', 'Escribe la meta descripción de esta página'),
    'redes': ('Escribe tres textos para anunciar mi libro', 'Dame ideas de vídeos cortos para esta semana', 'Responde con tacto a esta reseña negativa'),
    'cuentas': ('Hazme una hoja para controlar gastos', '¿Cuánto me queda si facturo 2.000 € al mes?', 'Lee estos tiques y pásalos a una tabla'),
    'system': ('¿Qué está llenando el disco?', '¿Está sana la batería?', 'Hazme un informe del estado del PC'),
    'media': ('Corta este vídeo del minuto 1 al 3', 'Junta estas fotos en un vídeo con música', 'Quita el ruido de esta grabación'),
    'nuevo': ('Crea un especialista en recetas con lo que tenga en casa', 'Quiero a alguien que me ayude con oposiciones', 'Monta un experto en fotografía'),
}
# A qué se parece lo que entrega cada uno: decide la primera carpeta que se recomienda.
KIND = {**{k: 'proyecto' for k in ('forge', 'arquitecto', 'pruebas', 'diseno', 'docker', 'flujos')}, 'redes': 'publicar', 'seo': 'publicar', 'ilustrador': 'imagen', 'media': 'video'}


HOUSE = ('Avísame en 20 minutos de sacar la ropa', 'Resume el documento ', '¿Dónde está ', '¿Qué hice ayer?', 'Traduce al inglés: ', 'Baja el volumen', '¿Cómo va el PC?', 'Hazme una lista para la maleta y guárdala',
         'Recuerda que ', 'Abre YouTube', '25 minutos de concentración', 'Corrige este texto: ')


def examples(key):
    if key == 'local':
        return HOUSE
    return tuple(EXAMPLES.get(key, ())) + MORE.get(key, ())


def plain(text):
    return ''.join(c for c in unicodedata.normalize('NFD', str(text).lower()) if unicodedata.category(c) != 'Mn')


# ---------- dónde guardarlo ----------
def _user_dir(key, *names):
    try:
        found = re.search(rf'^XDG_{key}_DIR="([^"]+)"', (HOME / '.config/user-dirs.dirs').read_text(), re.M)
        path = Path(found[1].replace('$HOME', str(HOME))) if found else None
        if path and path.is_dir() and path != HOME:
            return path
    except OSError:
        pass
    return next((HOME / n for n in names if (HOME / n).is_dir()), HOME)


def bases():
    docs = _user_dir('DOCUMENTS', 'Documents', 'Documentos')
    first = lambda *rows: next((p for p in rows if p.is_dir()), docs)
    return {'documentos': docs, 'texto': first(docs / 'Informes'), 'publicar': first(docs / 'Publicaciones'), 'proyecto': first(docs / 'Taller/Proyectos', HOME / 'Proyectos'),
            'imagen': _user_dir('PICTURES', 'Imágenes', 'Pictures'), 'video': _user_dir('VIDEOS', 'Vídeos', 'Videos')}


SKIP = set('para como esta este esto estos estas unos unas sobre desde hasta cada todo toda todos todas quiero necesito puedes hazme haz crea prepara escribe dame dime busca hacer tengo segun donde cuando pero '
           'con sin por que los las una uno del mis tus sus este explicame explica revisa compara resume traduce analiza monta disena dibuja propon convierte saca calcula'.split())


def title_of(text, words=5):
    """Un nombre de carpeta a partir de lo pedido."""
    rows = [w for w in re.findall(r'[\w]+', str(text)) if len(w) > 2 and plain(w) not in SKIP][:words]
    name = ' '.join(rows)[:48].strip()
    return name[:1].upper() + name[1:]


def _near(text, where):
    """Carpetas tuyas que se llaman como algo de lo que pides."""
    wanted = {plain(w) for w in re.findall(r'\w+', text) if len(w) > 3 and plain(w) not in SKIP}
    rows, seen = [], set()
    for base in (where['documentos'], where['publicar'], where['texto'], where['proyecto'], where['imagen'], where['video']):
        try:
            inside = [e for e in os.scandir(base) if e.is_dir() and not e.name.startswith('.')][:300]
        except OSError:
            continue
        for e in inside:
            real = os.path.realpath(e.path)
            words = {plain(w) for w in re.findall(r'\w+', e.name) if len(w) > 2 and not w.isdigit()}
            hits = len(wanted & words)
            if hits and hits * 2 >= len(words) and real not in seen:
                seen.add(real)
                rows.append((hits, e.stat().st_mtime, Path(e.path)))
    return [r[2] for r in sorted(rows, key=lambda r: r[:2], reverse=True)[:2]]


def recommend(text='', team=(), limit=4):
    """[(carpeta, por qué)], la mejor primero. Puede proponer una que aún no existe."""
    where, team, rows = bases(), [k for k in team if k in TEAM], []
    near = _near(text, where) if text.strip() else []
    rows += [(p, 'Se llama parecido') for p in near]
    last = next((r for r in reversed(_book()) if r.get('folder') and Path(r['folder']).is_dir() and (set(r.get('team') or []) & set(team) if team else True)), None)
    kinds = list(dict.fromkeys(KIND.get(k, 'texto') for k in team)) or ['texto']
    name = title_of(text)
    if text.strip() or 'proyecto' in kinds:
        base = where['proyecto' if len(team) != 1 else kinds[0]]
        if name:
            path, n = base / name, 2
            while path.exists() and path not in near and n < 50:
                path, n = base / f'{name} {n}', n + 1
            rows.append((path, 'Carpeta nueva'))
        elif 'proyecto' in kinds:
            rows.append((base, 'Donde están tus proyectos'))
    why = {'texto': 'Para textos e informes', 'publicar': 'Para lo que vas a publicar', 'proyecto': 'Donde están tus proyectos', 'imagen': 'Para imágenes', 'video': 'Para audio y vídeo'}
    rows += [(where[k], why[k]) for k in kinds]
    if last:
        rows.insert(1 if near or len(team) > 1 else 0, (Path(last['folder']), 'La última que elegiste'))
    if len(team) == 1:
        rows.append((agente.HOME / 'Documents/Taller/Especialistas' / team[0], 'El suyo de siempre'))
    rows += [(where['texto'], why['texto']), (where['documentos'], 'Tus documentos')]
    done, out = set(), []
    for path, reason in rows:
        real = os.path.realpath(path)
        if real not in done and real != str(HOME):
            done.add(real)
            out.append((Path(path), reason))
    return out[:limit]


def short(path):
    """La ruta como la diría una persona."""
    try:
        parts = Path(path).relative_to(HOME).parts
    except ValueError:
        return str(path)
    return ' › '.join(parts) if parts else 'Carpeta personal'


def name_of(path):
    """Cómo se llama en pantalla: los talleres llevan el nombre de su edificio."""
    path = Path(path)
    return 'Taller de ' + TEAM[path.name].place if path.parent.name == 'Especialistas' and path.name in TEAM else path.name or str(path)


def orders(folder, team=False, part=''):
    """Lo que se le cuenta a la IA sobre dónde guardar."""
    if folder is None:
        return 'La persona no quiere archivos de esta petición: contesta en la conversación, sin crear ninguno.'
    where = Path(folder) / part if part else Path(folder)
    text = (f'La persona ha elegido dónde se guarda lo que salga de esta petición: «{where}». Si creas archivos, guárdalos ahí con nombres claros (crea la carpeta si falta) y no en otro sitio, salvo que te lo pida. '
            'No cambies ni borres lo que ya hubiera dentro sin que te lo pida. Al terminar di qué archivos has dejado, con su ruta. Si es solo una pregunta, contesta sin crear nada.')
    if team:
        text += (f' Vale también para los especialistas que lances: diles la ruta completa en su encargo. Si uno entrega varios archivos, que use una subcarpeta con el nombre de su edificio; el resultado final, reunido, en «{where}».')
    return text


def settle(session, folder):
    """La carpeta elegida a mano pasa a ser aquella en la que trabaja esa conversación."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    if not session.busy and str(folder) != session.conv['cwd']:
        session.configure(cwd=str(folder))


# ---------- el libro: qué carpeta se eligió en cada pedido ----------
def _book():
    rows = agente._read(FILE, [])
    return [r for r in rows if isinstance(r, dict)]


def record(conv, text, folder, team=()):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    policy._atomic(FILE, (_book() + [{'conv': conv, 'text': text.strip()[:400], 'at': time.time(), 'folder': str(folder or ''), 'team': list(team)}])[-KEEP:])


# ---------- todo lo pedido ----------
_cache = {}


def _turns(path, conv):
    """Una conversación, partida en lo que se pidió y lo que salió."""
    rows = []
    try:
        lines = path.read_text(encoding='utf-8').splitlines()
    except OSError:
        return rows
    for line in lines:
        try:
            r = json.loads(line)
        except ValueError:
            continue
        kind = r.get('rol')
        if kind == 'tu':
            rows.append({'id': f"{conv['id']}:{r['at']:.2f}", 'conv': conv['id'], 'slot': conv.get('slot', ''), 'text': str(r.get('text', '')).strip(), 'at': r['at'], 'end': r['at'], 'files': [], 'team': [], 'motor': [], 'answer': '', 'fail': '', 'folder': '', 'job': ''})
        elif rows:
            now = rows[-1]
            now['end'] = max(now['end'], r.get('at', 0))
            if kind == 'nimbo':
                now['answer'], now['fail'] = str(r.get('text', ''))[:400], ''
                if r.get('motor') and r['motor'] not in now['motor']:
                    now['motor'].append(r['motor'])
            elif kind == 'aviso':
                now['fail'] = str(r.get('text', ''))[:200]
            elif kind == 'agente' and r.get('role') and r['role'] not in now['team']:
                now['team'].append(r['role'])
            elif kind == 'cambios':
                now['files'] += [c['path'] for c in r.get('archivos', []) if c.get('tipo') != 'borrado' and c['path'] not in now['files']]
    return rows


def _made(folder, since, until):
    """Lo que apareció en la carpeta mientras trabajaba, aunque lo creara una orden de terminal."""
    found, seen = [], 0
    folder = Path(folder)
    if folder in (HOME, Path('/')) or not folder.is_dir():
        return found
    for base, dirs, names in os.walk(folder):
        deep = len(Path(base).relative_to(folder).parts)
        dirs[:] = [d for d in dirs if not d.startswith('.') and d not in ('node_modules', '__pycache__', 'venv')] if deep < 3 else []
        for name in names:
            seen += 1
            if seen > 1500:
                return found
            path = os.path.join(base, name)
            try:
                if not name.startswith('.') and since - 2 <= os.stat(path).st_mtime <= until + 5:
                    found.append(path)
            except OSError:
                pass
    return found


def stamp():
    """Cambia cuando hay algo nuevo que contar."""
    paths = [*agente.STATE.glob('c*.jsonl'), FILE, HOME / '.local/state/nimbo/cola-reserva.json', *(HOME / '.local/state/nimbo/encargos').glob('*.json')]
    total = 0.0
    for p in paths:
        try:
            total = max(total, p.stat().st_mtime)
        except OSError:
            pass
    return len(paths), total


def collect(limit=300):
    """Todos los pedidos, del último al primero. Los que se hicieron a las dos IA a la vez son uno solo."""
    rows = []
    for path in agente.STATE.glob('c*.jsonl'):
        try:
            mark = path.stat().st_mtime
        except OSError:
            continue
        if _cache.get(path, (0,))[0] != mark:
            conv = agente.load(path.stem)
            _cache[path] = (mark, _turns(path, conv) if conv and not str(conv.get('title', '')).startswith('Pleno: ') else [])
        rows += [{**r, 'files': list(r['files']), 'team': list(r['team']), 'motor': list(r['motor'])} for r in _cache[path][1]]
    rows.sort(key=lambda r: r['at'])
    for note in _book():                                 # un mensaje en cola empieza más tarde de cuando se escribió
        mine = next((r for r in rows if r['conv'] == note.get('conv') and not r['folder'] and r['at'] >= note.get('at', 0) - 3 and r['text'][:400] == note.get('text')), None)
        if mine:
            mine['folder'] = note.get('folder', '')
            mine['team'] = list(dict.fromkeys([*(note.get('team') or []), *mine['team']]))
    live = {r['id']: r for r in agente.live() if r.get('status') == 'ejecutando'}
    last = {r['conv']: r for r in rows}
    for r in rows:
        r['busy'] = r['conv'] in live and last[r['conv']] is r
        if r['busy']:
            r['team'] = list(dict.fromkeys(r['team'] + [a.get('role') for a in live[r['conv']].get('agents', {}).values() if a.get('role')]))
        if r['slot'] in TEAM and r['slot'] not in r['team']:
            r['team'].insert(0, r['slot'])
        if r['folder']:
            r['files'] += [f for f in _made(r['folder'], r['at'], time.time() if r['busy'] else r['end']) if f not in r['files']]
    joined = []
    for r in rows:
        twin = next((o for o in reversed(joined[-6:]) if o['text'] == r['text'] and o['conv'] != r['conv'] and {o['slot'], r['slot']} == {'vidrio-claude', 'vidrio-gpt'} and abs(o['at'] - r['at']) < 10), None)
        if twin:
            for key in ('files', 'team', 'motor'):
                twin[key] = list(dict.fromkeys(twin[key] + r[key]))
            twin.update(busy=twin['busy'] or r['busy'], end=max(twin['end'], r['end']), answer=twin['answer'] or r['answer'], fail=twin['fail'] and r['fail'], folder=twin['folder'] or r['folder'])
        else:
            joined.append(r)
    try:
        from nimbo_largo import list_jobs
        for j in list_jobs():
            joined.append({'id': 'e' + j['id'], 'conv': '', 'slot': 'encargo', 'text': str(j.get('goal', '')), 'at': j.get('at', 0), 'end': j.get('finished', 0), 'team': [], 'motor': [str(j.get('route', ''))],
                           'files': [str(Path(j.get('project', ''), f)) for f in j.get('files') or [] if isinstance(f, str)], 'answer': str(j.get('answer') or '')[:400], 'job': j['id'],
                           'fail': str(j.get('error') or 'No terminó')[:200] if j.get('status') not in ('terminado', 'ejecutando', 'preparando') else '', 'folder': j.get('project', ''), 'busy': j.get('status') in ('ejecutando', 'preparando')})
    except Exception as error:                            # sin encargos, la plaza sigue
        print('Ágora: encargos de la plaza', type(error).__name__, flush=True)
    try:
        import reserva
        for q in reserva.queue():                        # lo que espera a que vuelva la cuota, o a esta noche
            joined.append({'id': 'q' + q['id'], 'conv': q['conv'], 'slot': q['slot'], 'text': q['text'], 'at': q['at'], 'end': q['at'], 'files': [], 'team': [q['slot']] if q['slot'] in TEAM else [], 'motor': [], 'answer': '', 'fail': '', 'folder': '', 'job': '',
                           'busy': False, 'wait': 'En cola: ' + (reserva.moment(max(q['after'], reserva.back())) or 'en cuanto se pueda')})
    except Exception as error:
        print('Ágora: la cola en la plaza', type(error).__name__, flush=True)
    joined.sort(key=lambda r: -r['at'])
    for r in joined[:limit]:
        r['files'] = [f for f in r['files'] if os.path.isfile(f)]
    return joined[:limit]
