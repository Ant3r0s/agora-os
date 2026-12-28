"""El mapa de todo lo que Ágora sabe, aprende y ha pasado. Se hace en este PC, sin tokens, a partir de lo que ya está guardado.

Guarda nombres, fechas y relaciones; nunca el texto de las conversaciones ni nada de la memoria visual.
"""
import collections
import contextlib
import re
import sqlite3
import time
import unicodedata
import urllib.parse
from pathlib import Path

import nimbo_memoria

PATH = Path.home() / '.local/state/nimbo/mapa.db'
KINDS = {'tu': ('Tú', '#ffffff'), 'nota': ('Lo que recuerdo', '#ffd34d'), 'tema': ('Temas', '#8fd3ff'), 'proyecto': ('Proyectos', '#ff9f6e'), 'especialista': ('Especialistas', '#c49bff'), 'habilidad': ('Habilidades', '#7fe0b0'),
         'charla': ('Conversaciones', '#7ea8ff'), 'trabajo': ('Trabajos', '#ffbf47'), 'archivo': ('Archivos', '#a9b9cc'), 'reunion': ('Reuniones', '#ff8fb3'), 'web': ('Webs', '#5fd0d6'), 'suceso': ('Sucesos', '#ff7d7d'), 'tarea': ('Tareas programadas', '#b8e06a'), 'idea': ('Ideas unidas por la IA', '#f2a6ff')}
# Cosas que, si desaparecen de su sitio, desaparecen también de aquí.
LIVE = ('nota', 'habilidad', 'tarea', 'charla', 'reunion')
STOP = set('''para pero como cuando donde desde hasta sobre entre porque aunque tambien ademas esto esta este estos estas aquello aquel ese esa esos esas algo alguien nada nadie todo toda todos todas otro otra otros otras mismo misma cada cual cuales quien
segunda tercera tercero que qué los las una uno unos unas del con sin por más mas muy menos bien mal solo ahora luego antes despues siempre nunca hoy ayer mañana manana aqui ahi alli asi vale venga vamos hola gracias favor ok jaja jajaja bro oye mira espera sigue
hacer hace haz hazme hazlo hecho haya hacen haciendo quiero quieres quiere puedo puedes puede pueden podrias podemos poder tengo tienes tiene tienen tener estoy estas estan estar estaba soy eres son ser era fue sido voy vas van dame dime dimelo ponme pon poner puesto mete meter saca sacar busca buscar encuentra revisa revisar mira mirar
averigua propon explica explicame cuenta dices decir digo crear crea creame necesito necesita usa usar uso utiliza prueba probar cambia cambiar arregla arreglar arreglo abre abrir cierra cerrar borra borrar añade anade añadir manda mandar envia enviar guarda guardar lee leer escribe escribir resume resumen
cosa cosas parte partes tipo forma manera ejemplo ejemplos nuevo nueva nuevos nuevas mejor peor grande pequeño primero primera segundo ultimo ultima varios varias muchas muchos mucho mucha poco poca pocos veces tiempo momento dia dias hora horas minuto minutos semana año
archivo archivos carpeta carpetas texto mensaje pregunta respuesta tarea tareas trabajo trabajos nimbo codex claude david enlace adjuntos seria sera deberia haria gusta gustaria creo saber sabe sabes quizas entonces mientras segun tras dentro fuera encima debajo hacia contra durante mediante cualquier ningun ninguna alguna algunas algunos algun
this that with from have what when where your will would could should about into them they there here then than been does done make made need want please the and for are you can not but all any out how why who has had was were its our also just like more some such only over very
http https www com html'''.split())


def fold(text):
    return ''.join(c for c in unicodedata.normalize('NFKD', str(text).casefold()) if not unicodedata.combining(c))


STOP |= {fold(w) for w in STOP}


def words(text):
    """Palabras que pueden ser un tema: {raíz: cómo se escribió}."""
    out = {}
    text = re.sub(r'https?://\S+|[\w.+-]+@[\w.-]+|/[\w./-]+', ' ', str(text))
    for m in re.finditer(r"[^\W\d_][\w-]{2,}", text):
        word = m[0].strip('-')
        key = fold(word)
        acronym = word.isupper() and 2 < len(word) < 7
        if key in STOP or len(key) < 4 and not acronym or len(key) > 24 or re.search(r'\d{3}', key):
            continue
        root = key[:-2] if key.endswith('es') and len(key) > 6 else key[:-1] if key.endswith('s') and len(key) > 5 and not acronym else key
        out.setdefault(root, word if acronym or word[1:].lower() != word[1:] else word.lower())
    return out


@contextlib.contextmanager
def connect():
    PATH.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(PATH, timeout=8)
    PATH.chmod(0o600)
    db.execute('pragma secure_delete=ON')
    db.executescript('create table if not exists nodos(id text primary key, tipo text, nombre text, detalle text, desde real, hasta real, peso real, abrir text);'
                     'create table if not exists lazos(a text, b text, tipo text, peso real, at real, primary key(a, b, tipo));'
                     'create table if not exists ocultos(id text primary key);')
    try:
        with db:
            yield db
    finally:
        db.close()


class Draft:
    """Lo que se ve en una pasada, antes de guardarlo."""

    def __init__(self):
        self.nodes, self.links = {}, {}

    def node(self, kind, key, name, at=0.0, detail='', open_='', weight=1.0):
        ident, name = f'{kind}:{key}', ' '.join(str(name).split())[:90]
        if not name or nimbo_memoria.SECRET.search(name):
            return ''
        row = self.nodes.setdefault(ident, dict(id=ident, tipo=kind, nombre=name, detalle='', desde=at or time.time(), hasta=at, peso=0.0, abrir=open_))
        row['peso'] += weight
        if at:
            row['desde'], row['hasta'] = min(row['desde'], at), max(row['hasta'], at)
        if detail and not nimbo_memoria.SECRET.search(detail):
            row['detalle'] = str(detail)[:400]
        return ident

    def link(self, a, b, kind='', weight=1.0, at=0.0):
        if a and b and a != b:
            key = (*sorted((a, b)), kind)
            old = self.links.get(key, (0, 0))
            self.links[key] = (old[0] + weight, max(old[1], at))


def project_of(path):
    """Carpeta de proyecto de un archivo o de un directorio de trabajo; None si es la carpeta personal o algo interno."""
    path, home = Path(path), Path.home()
    try:
        parts = path.relative_to(home).parts
    except ValueError:
        return None
    if not parts or any(p.startswith('.') for p in parts[:-1]):
        inner = ('.local', 'share')
        return home.joinpath(*parts[:3]) if parts[:2] == inner and len(parts) > 2 and parts[2] in ('taller', 'nimbo-centro', 'taller-agentes') else None
    general = {'documents', 'documentos', 'desktop', 'escritorio', 'downloads', 'descargas', 'projects', 'proyectos', 'taller', 'codex', 'especialistas'}
    i = 0
    while i < len(parts) and fold(parts[i]) in general:
        i += 1
    return home.joinpath(*parts[:i + 1]) if i < len(parts) and (i + 1 < len(parts) or not Path(parts[i]).suffix) else None


def sources():
    """Todo lo que Ágora tiene guardado, con forma común. Aparte, para poder probarlo."""
    import nimbo_acta
    import nimbo_agente
    import nimbo_duelo
    import nimbo_habilidades
    import nimbo_juegos
    import nimbo_programadas
    import nimbo_vigia
    from nimbo_equipo import TEAM
    from nimbo_largo import list_jobs
    talks = []
    for path in nimbo_agente.STATE.glob('c*.json'):
        conv = nimbo_agente.load(path.stem)
        if conv.get('title'):
            talks.append({**conv, 'rows': nimbo_agente.transcript(conv['id'], 1200)})
    return {'talks': talks, 'notes': nimbo_memoria.rows(), 'team': {k: (r.title, r.detail) for k, r in TEAM.items()}, 'skills': [(k, s) for k in ('centro', *TEAM) for s in nimbo_habilidades.learned(k)], 'jobs': list_jobs(),
            'duels': nimbo_duelo.listing(), 'meetings': [{**m, 'cuerpo': Path(m['texto']).read_text(errors='replace')[:60000]} for m in nimbo_acta.listing()], 'timed': nimbo_programadas.rows(), 'watch': nimbo_vigia.load(), 'games': nimbo_juegos.state()}


def draw(src, topics=70):
    """Del material a nodos y lazos."""
    d, texts, me = Draft(), [], None
    me = d.node('tu', 'yo', 'Tú', detail='Todo empieza aquí.', weight=6)
    title = lambda t: t if len(t) < 4 else t.capitalize()                    # noqa: E731

    def role(key, at=0.0, weight=.4):
        return d.node('especialista', key, title(src['team'][key][0]), at, src['team'][key][1], 'edificio:' + key, weight) if key in src['team'] else ''

    def folder(path, at):
        place = project_of(path) if path else None
        return d.node('proyecto', str(place), place.name, at, str(place), 'carpeta:' + str(place)) if place else ''
    for n in src['notes']:
        node = d.node('nota', n['id'], n['text'], n.get('at', 0), n['text'], 'memoria', 2)
        d.link(me, node, 'recuerda', 2)
        texts.append((node, n['text'], n.get('at', 0), 3))
    for key, s in src['skills']:
        node = d.node('habilidad', f"{key}/{s['id']}", s['nombre'], s.get('at', 0), s.get('para', ''), 'edificio:' + key, 1.5)
        d.link(node, role(key, s.get('at', 0)) or me, 'aprendida', 2)
        texts.append((node, s['nombre'] + ' ' + s.get('para', ''), s.get('at', 0), 2))
    for c in src['talks']:
        last = c.get('last', c['at'])
        node = d.node('charla', c['id'], c['title'], c['at'], f"{sum(r['rol'] == 'tu' for r in c['rows'])} mensajes tuyos", f"charla:{c['slot']}:{c['id']}", .6 + min(3, len(c['rows']) / 40))
        if not node:
            continue
        d.nodes[node]['hasta'] = last
        d.link(node, role(c['slot'], last) or me, 'con', 1, last)
        work = folder(c.get('cwd'), last)
        d.link(node, work, 'en', 2, last)
        said = c['title']
        for r in c['rows']:
            if r['rol'] == 'tu':
                said += ' ' + r['text'][:1500]
            if r['rol'] in ('tu', 'nimbo'):
                for url in re.findall(r'https?://[^\s)\]>"\']+', r['text'])[:12]:
                    host = (urllib.parse.urlsplit(url).hostname or '').removeprefix('www.')
                    if '.' in host and not re.fullmatch(r'[\d.]+', host):
                        d.link(node, d.node('web', host, host, r.get('at', last), 'Citada en tus conversaciones', 'web:https://' + host, .25), 'cita', .4, last)
            for f in (r.get('archivos') or []) if r['rol'] == 'cambios' else []:
                path = f.get('path') if isinstance(f, dict) else None
                if path:
                    file = d.node('archivo', path, Path(path).name, r.get('at', last), path, 'archivo:' + path, .5)
                    d.link(node, file, 'cambió', 1, r.get('at', last))
                    d.link(file, folder(path, r.get('at', last)), 'de', 1)
        texts.append((node, said, last, 1))
    for j in src['jobs']:
        at = j.get('finished') or j.get('at', 0)
        node = d.node('trabajo', j['id'], j.get('goal') or 'Encargo', at, 'Encargo ' + str(j.get('status', '')), 'taller:museo', 1.2)
        d.link(node, me, 'encargo', 1, at)
        d.link(node, folder(j.get('project'), at), 'en', 2, at)
        for a in (j.get('agents') or {}).values():
            d.link(node, role(a.get('role'), at), 'hizo', 1, at)
        texts.append((node, j.get('goal', ''), at, 1))
    for u in src['duels']:
        node = d.node('trabajo', u['id'], 'Duelo: ' + u['tarea'], u['at'], 'Ganó ' + u['elegido'].capitalize() if u.get('elegido') else 'Duelo entre Codex y Claude', 'taller:duelo', 1.2)
        d.link(node, folder(u['proyecto'], u['at']) or me, 'en', 2, u['at'])
        texts.append((node, u['tarea'], u['at'], 1))
    for m in src['meetings']:
        try:
            at = time.mktime(time.strptime(m['cuando'][:16], '%Y-%m-%d %H.%M'))
        except ValueError:
            at = 0
        node = d.node('reunion', m['texto'], m['titulo'], at, f"{m['palabras']} palabras", 'archivo:' + m['texto'], 2)
        d.link(node, me, 'estuviste', 1, at)
        texts.append((node, m['titulo'] + ' ' + m.get('cuerpo', ''), at, 1))
    for t in src['timed']:
        node = d.node('tarea', t['id'], t['texto'], t.get('creada', 0), 'En pausa' if not t.get('activa', True) else 'Activa', 'memoria', 1)
        d.link(node, role(t.get('slot')) or me, 'programada', 1)
        texts.append((node, t['texto'], t.get('creada', 0), 1))
    for v in src['watch']:
        host = (urllib.parse.urlsplit(v['url']).hostname or '').removeprefix('www.')
        node = d.node('web', v['url'], v['titulo'], v['at'], v.get('aviso') or 'En vigilancia', 'web:' + v['url'], 1)
        d.link(node, me, 'vigilas', 1, v['at'])
        texts.append((node, v['titulo'], v['at'], 1))
        if v.get('aviso'):
            d.link(d.node('suceso', 'v' + v['id'] + v['aviso'][:11], v['aviso'], v['at'], v['titulo'], 'web:' + v['url']), node, 'pasó', 1, v['at'])
    races = src['games'].get('carreras') or []
    if races:
        champ = collections.Counter(r['podio'][0] for r in races).most_common(1)[0]
        d.link(d.node('suceso', 'premio', 'Gran Premio de Ágora', races[-1]['at'], f"{len(races)} carreras. Manda {champ[0]}, con {champ[1]}", 'juegos:premio', 1), me, 'pasó', 1)
    # Temas: palabras que unen al menos dos cosas distintas, sin las que salen en todas partes.
    seen, names, total = collections.defaultdict(dict), collections.defaultdict(collections.Counter), max(1, len(texts))
    for node, said, at, weight in texts:
        if node:
            for root, form in words(said).items():
                seen[root][node] = (weight, at)
                names[root][form] += 1
    good = [(sum(w for w, _ in who.values()) * (1 + .5 * any(c.isupper() for c in names[root].most_common(1)[0][0])), root) for root, who in seen.items() if len(who) >= 2 and (len(who) < 8 or len(who) / total < .45)]
    for score, root in sorted(good, reverse=True)[:topics]:
        who = seen[root]
        at = max(a for _, a in who.values())
        node = d.node('tema', root, names[root].most_common(1)[0][0], at, f'Aparece en {len(who)} sitios', '', .8 + min(5, score * .3))
        if node:
            d.nodes[node]['desde'] = min((a for _, a in who.values() if a), default=at)
            for other, (weight, when) in who.items():
                d.link(node, other, 'trata', weight * .7, when)
    return d


def update(src=None):
    """Refresca el mapa. Los sucesos y trabajos antiguos se conservan aunque ya no estén en su sitio."""
    d = draw(src or sources())
    with connect() as db:
        hidden = {r[0] for r in db.execute('select id from ocultos')}
        fixed = [r[0] for r in db.execute("select id from nodos where tipo in ('idea', 'suceso')")]
        kept = {k: v for k, v in d.nodes.items() if k not in hidden}
        for kind in (*LIVE, 'tema'):
            for (ident,) in db.execute('select id from nodos where tipo=?', (kind,)).fetchall():
                if ident not in kept:
                    db.execute('delete from nodos where id=?', (ident,))
        for r in kept.values():
            db.execute('insert into nodos values(:id,:tipo,:nombre,:detalle,:desde,:hasta,:peso,:abrir) on conflict(id) do update set nombre=excluded.nombre, detalle=excluded.detalle, desde=min(desde, excluded.desde), hasta=max(hasta, excluded.hasta), '
                       'peso=excluded.peso, abrir=excluded.abrir', r)
        db.execute("delete from lazos where tipo='trata'")
        for (a, b, kind), (weight, at) in d.links.items():
            if a not in hidden and b not in hidden:
                db.execute('insert into lazos values(?,?,?,?,?) on conflict(a, b, tipo) do update set peso=excluded.peso, at=max(at, excluded.at)', (a, b, kind, weight, at))
        db.execute('delete from lazos where a not in (select id from nodos) or b not in (select id from nodos)')
        for ident in fixed:                          # una idea sin nadie al lado se queda junto a ti
            if not db.execute('select 1 from lazos where a=? or b=?', (ident, ident)).fetchone():
                db.execute('insert or ignore into lazos values(?,?,?,?,?)', (*sorted((ident, 'tu:yo')), '', .5, 0))
        return db.execute('select count(*) from nodos').fetchone()[0]


def event(text, detail='', about=(), open_=''):
    """Apunta algo que acaba de pasar. about: identificadores o nombres de cosas del mapa."""
    d, now = Draft(), time.time()
    node = d.node('suceso', f'{int(now)}-{abs(hash(text)) % 9999}', text, now, detail, open_, 1)
    if not node:
        return ''
    with connect() as db:
        db.execute('insert or replace into nodos values(:id,:tipo,:nombre,:detalle,:desde,:hasta,:peso,:abrir)', d.nodes[node])
        for other in [find(db, a) for a in about] or ['tu:yo']:
            if other:
                db.execute('insert or ignore into lazos values(?,?,?,?,?)', (*sorted((node, other)), 'pasó', 1, now))
    return node


def find(db, name):
    if db.execute('select 1 from nodos where id=?', (str(name),)).fetchone():
        return str(name)
    key = fold(name)
    rows = db.execute('select id, nombre, peso from nodos').fetchall()
    hits = [r for r in rows if fold(r[1]) == key] or [r for r in rows if len(key) > 3 and key in fold(r[1])]
    return max(hits, key=lambda r: r[2])[0] if hits else ''


def join(a, b, relation, who='IA'):
    """Une dos cosas con una frase corta. Las que no existen se crean como ideas."""
    relation = nimbo_memoria.check(relation)[:60]
    with connect() as db:
        ends = []
        for name in (a, b):
            name = nimbo_memoria.check(name)[:80]
            ident = find(db, name)
            if not ident:
                ident = 'idea:' + fold(name)
                db.execute('delete from ocultos where id=?', (ident,))
                db.execute('insert or ignore into nodos values(?,?,?,?,?,?,?,?)', (ident, 'idea', name, 'Lo apuntó ' + who, time.time(), time.time(), 1.2, ''))
            ends.append(ident)
        if ends[0] == ends[1]:
            raise ValueError('Son la misma cosa')
        db.execute('insert or replace into lazos values(?,?,?,?,?)', (*sorted(ends), relation, 2, time.time()))
    return 'Unido en el mapa.'


def forget(ident):
    """Lo quita del mapa y no vuelve a salir. Lo original sigue en su sitio, salvo las notas, que se olvidan de verdad."""
    if ident == 'tu:yo':
        raise ValueError('A ti no te puedo quitar')
    if ident.startswith('nota:'):
        nimbo_memoria.forget(ident[5:])
    with connect() as db:
        db.execute('insert or ignore into ocultos values(?)', (ident,))
        db.execute('delete from nodos where id=?', (ident,))
        db.execute('delete from lazos where a=? or b=?', (ident, ident))


def read(limit=260):
    """Lo más importante del mapa: {'nodos': [...], 'lazos': [(a, b, tipo, peso)], 'total': n}. Nada queda suelto."""
    with connect() as db:
        db.row_factory = sqlite3.Row
        nodes = [dict(r) for r in db.execute('select * from nodos')]
        links = [tuple(r) for r in db.execute('select a, b, tipo, peso from lazos')]
    degree = collections.Counter()
    for a, b, _, w in links:
        degree[a] += min(2, w)
        degree[b] += min(2, w)
    now = time.time()
    rank = lambda n: n['peso'] + degree[n['id']] * .35 + (1.5 if now - (n['hasta'] or 0) < 7 * 86400 else 0) + 99 * (n['tipo'] == 'tu') - 1.2 * (n['tipo'] in ('archivo', 'web'))          # noqa: E731
    best = sorted(nodes, key=lambda n: -rank(n))[:limit]
    ids = {n['id'] for n in best}
    links = [x for x in links if x[0] in ids and x[1] in ids]
    joined = {i for x in links for i in x[:2]}
    links += [(n['id'], 'tu:yo', '', .3) for n in best if n['id'] not in joined and n['tipo'] != 'tu' and 'tu:yo' in ids]
    return {'nodos': [{**n, 'grado': degree[n['id']]} for n in best], 'lazos': links, 'total': len(nodes)}


def ask(text, count=8):
    """Para Codex y Claude: qué se sabe de algo y con qué se relaciona."""
    keys = list(words(text)) or [fold(text)]
    with connect() as db:
        rows = [r for r in db.execute('select id, tipo, nombre, detalle, hasta, peso from nodos').fetchall()]
        names = {r[0]: (r[1], r[2]) for r in rows}
        hits = sorted((r for r in rows if any(k in fold(r[2] + ' ' + (r[3] or '')) for k in keys)), key=lambda r: (-sum(k in fold(r[2]) for k in keys), -r[5]))[:count]
        out = []
        for ident, kind, name, detail, at, _ in hits:
            near = db.execute('select a, b, tipo from lazos where a=? or b=? order by peso desc limit 8', (ident, ident)).fetchall()
            out.append({'que': name, 'tipo': KINDS[kind][0], 'detalle': detail, 'cuando': time.strftime('%d/%m/%Y', time.localtime(at)) if at else '',
                        'relacionado': [f"{t + ': ' if t else ''}{names[b if a == ident else a][1]}" for a, b, t in near if (b if a == ident else a) in names]})
    return out or 'No hay nada de eso en el mapa.'


__all__ = ['KINDS', 'ask', 'draw', 'event', 'forget', 'join', 'read', 'update']
