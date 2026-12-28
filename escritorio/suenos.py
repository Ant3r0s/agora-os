"""La ciudad sueña: una vez cada noche repasa lo que sabe de ti y propone juntar lo repetido, elegir entre lo que choca y olvidar lo pasado.

Son reglas de este PC: ni nube, ni IA, ni cuota. (Se probó con la IA pequeña de casa y veía contradicciones donde no las había.)
Nada cambia hasta que tú lo dices, y lo que quites se puede devolver hasta el sueño siguiente.
"""
import contextlib
import hashlib
import json
import re
import time
import unicodedata
from datetime import date, datetime, timedelta
from pathlib import Path

import nimbo_memoria as memoria

FILE = Path.home() / '.local/state/nimbo/suenos.json'
MOST = 6
EMPTY = set('a al ante con de del desde e el en entre es esta este esto la las le les lo los me mi mis muy ni o para pero por que se si son su sus te tu tus un una unas unos y ya como cuando donde tambien'.split())
WEAK = {'prefi', 'quier', 'gusta', 'siemp', 'pon', 'ponga', 'usa', 'uso', 'usar', 'mejor', 'encan', 'modo'}      # dicen que es un gusto, no cuál
NO = {'no', 'nunca', 'jamas', 'sin', 'tampoco'}
OPPOSITE = [p.split() for p in ('cort larg', 'clar oscur', 'forma infor', 'manan tarde', 'poc much', 'antes despu', 'breve detal', 'breve larg', 'cort detal')]
ONE = re.compile(r'^(vivo en|trabajo (?:en|de|como)|me llamo|estudio en|mi [\w ]{3,30}? (?:es|se llama|son)|uso [\w ]{2,30} como|entro a|salgo a|el [\w ]{3,30}? (?:paga|cierra|abre|vence) (?:a|en|el))\b')
MONTHS = 'enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre'.split()
SAID = re.compile(r'^(?:(?:oye|vale|ok|bueno|y|pero)[, ]+)*((?:yo )?(?:prefiero|a partir de ahora|de ahora en adelante|trabajo (?:en|de|como)|vivo en|me llamo|mi (?:jefe|jefa|empresa|web|cliente principal|horario) (?:es|se llama)|siempre (?:quiero|uso|me gusta)|nunca (?:quiero|uso|me)|no me gusta que|quiero que siempre|quiero que nunca)\b.{6,150})$', re.I)


def plain(text):
    return ''.join(c for c in unicodedata.normalize('NFD', str(text).lower()) if unicodedata.category(c) != 'Mn')


def words(text):
    """Las palabras que dicen algo, sin terminación, y los números aparte."""
    found = re.findall(r'[a-z0-9]+', plain(text))
    return {w[:5] for w in found if not w.isdigit() and w not in EMPTY and w not in NO}, {w for w in found if w.isdigit()}, bool(NO & set(found))


def alike(a, b):
    return len(a & b) / max(1, len(a | b))


def clash(one, two):
    """¿No pueden ser verdad los dos? Solo casos claros: ante la duda, no."""
    (a, na, xa), (b, nb, xb) = words(one), words(two)
    if xa != xb and alike(a - WEAK, b - WEAK) >= .5:
        return True
    if na and nb and na != nb and alike(a, b) >= .75:
        return True
    left, right = a - b, b - a
    left, right, same = left - WEAK, right - WEAK, a & b
    has = lambda side, stem: any(w.startswith(stem) for w in side)
    if same and max(len(left), len(right)) <= 2 and any(has(left, p) and has(right, q) or has(left, q) and has(right, p) for p, q in OPPOSITE):
        return True
    ma, mb = ONE.match(plain(one)), ONE.match(plain(two))
    if ma and mb:
        ka, kb = ma[1], mb[1]
        if ka.startswith('uso '):                        # «uso A como navegador», «uso B como navegador»
            ta, tb = plain(one)[ma.end():].split()[:1], plain(two)[mb.end():].split()[:1]
            return ka != kb and ta == tb != []
        (va, na, _), (vb, nb, _) = (words(plain(t)[m.end():]) for t, m in ((one, ma), (two, mb)))
        return ka == kb and (na != nb or not (va <= vb or vb <= va))      # «Me llamo Ana» y «Me llamo Ana Ruiz» caben juntas
    return False


def past(row, today):
    """Una nota con fecha que ya pasó. Sin fecha clara no se toca."""
    text, wrote = plain(row['text']), date.fromtimestamp(row.get('at') or time.time())
    end = None
    if (m := re.search(r'\b(\d{1,2}) de (' + '|'.join(MONTHS) + r')(?: (?:de|del) (\d{4}))?', text)):
        with contextlib.suppress(ValueError):
            end = date(int(m[3] or wrote.year), MONTHS.index(m[2]) + 1, int(m[1]))
            if not m[3] and end < wrote:
                end = date(wrote.year + 1, end.month, end.day)
    elif re.search(r'\b(hoy|esta noche|esta tarde)\b', text):
        end = wrote
    elif re.search(r'(?<!por la )(?<!de la )(?<!la )\bmanana\b', text):
        end = wrote + timedelta(days=1)
    elif 'esta semana' in text:
        end = wrote + timedelta(days=7 - wrote.isoweekday())
    elif 'este mes' in text:
        end = (wrote.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    if end is None or re.search(r'\b(cumple\w*|nac[ií]\w*|aniversario|cada|todos los|desde)\b', text):
        return None                                      # se repite, o cuenta algo que empezó entonces
    return end if end < today else None


def told(days=2, now=None):
    """Lo que has escrito en Ágora estos días y suena a costumbre tuya."""
    import nimbo_agente
    now, out = now or time.time(), []
    for path in nimbo_agente.STATE.glob('c*.jsonl'):
        with contextlib.suppress(OSError):
            if now - path.stat().st_mtime > days * 86400:
                continue
            for line in path.read_text(encoding='utf-8').splitlines()[-400:]:
                if '"tu"' not in line:
                    continue
                with contextlib.suppress(ValueError, AttributeError):
                    row = json.loads(line)
                    if row.get('rol') == 'tu' and now - (row.get('at') or 0) < days * 86400 and len(row.get('text') or '') < 1500:
                        for piece in re.split(r'[.\n!;]+', row['text']):
                            hit = SAID.match(' '.join(piece.split())) if '?' not in piece else None
                            if hit:
                                out.append(hit[1][0].upper() + hit[1][1:])
    return out


def _id(*parts):
    return hashlib.sha1('|'.join(parts).encode()).hexdigest()[:12]


def think(rows, said=(), skills=None, today=None):
    """Las propuestas. rows: lo que se recuerda; said: lo oído; skills: {especialista: [habilidad]}."""
    today, out, used = today or date.today(), [], set()

    def add(kind, title, why, notes, **more):
        out.append({'id': _id(kind, *sorted(n['text'] for n in notes), more.get('texto', '')), 'clase': kind, 'titulo': title, 'porque': why, 'notas': [{'id': n['id'], 'text': n['text']} for n in notes], **more})
    for k, one in enumerate(rows):
        for two in rows[k + 1:]:
            if {one['id'], two['id']} & used:
                continue
            a, b = words(one['text']), words(two['text'])
            if clash(one['text'], two['text']):
                add('choque', 'Esto no cuadra', '¿Con cuál me quedo?', [two, one])
                used |= {one['id'], two['id']}
            elif len(a[0]) >= 2 and a[1] == b[1] and (alike(a[0], b[0]) >= .75 or len(min(a[0], b[0], key=len)) >= 3 and (a[0] <= b[0] or b[0] <= a[0])):
                keep, drop = sorted((one, two), key=lambda r: -len(r['text']))
                add('repetido', 'Lo tengo dos veces', 'Me quedo con la más completa y olvido la otra.', [keep, drop])
                used |= {one['id'], two['id']}
    for row in rows:
        if row['id'] not in used and (end := past(row, today)):
            add('pasado', 'Esto ya pasó', f'Era hasta el {end.day} de {MONTHS[end.month - 1]}.', [row])
            used.add(row['id'])
    for who, mine in (skills or {}).items():
        for k, one in enumerate(mine):
            for two in mine[k + 1:]:
                if alike(words(one['nombre'] + ' ' + one['para'])[0], words(two['nombre'] + ' ' + two['para'])[0]) >= .75:
                    old, new = sorted((one, two), key=lambda r: r['at'])
                    out.append({'id': _id('habilidad', who, old['id'], new['id']), 'clase': 'habilidad', 'titulo': 'Un especialista aprendió lo mismo dos veces', 'porque': f"Me quedo con la última: «{new['nombre']}».", 'notas': [], 'quien': who, 'fuera': old['id'],
                                'texto': old['nombre']})
    known = [words(r['text'])[0] for r in rows]
    for text in dict.fromkeys(said):
        with contextlib.suppress(ValueError):
            text, mine = memoria.check(text), words(text)[0]
            if len(mine) >= 2 and not any(alike(mine, k) >= .6 for k in known):
                known.append(mine)
                add('recordar', '¿Quieres que lo recuerde?', 'Lo dijiste hace poco.', [], texto=text)
    return out


# ---------- lo guardado ----------
def load():
    try:
        got = json.loads(FILE.read_text())
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def save(**what):
    from nimbo_permisos import _atomic
    FILE.parent.mkdir(parents=True, exist_ok=True)
    got = {**load(), **what}
    _atomic(FILE, got)
    return got


def night(now):
    """Cada noche va de mediodía a mediodía."""
    return (now - timedelta(hours=12)).date().isoformat()


def due(away=False, now=None, got=None):
    now, got = now or datetime.now(), load() if got is None else got
    if got.get('activo') is False or got.get('noche') == night(now):
        return False
    if now.timestamp() - (got.get('at') or 0) > 36 * 3600:      # hace más de un día: en cuanto haya PC
        return True
    return 5 <= now.hour < 12 or away and (now.hour >= 22 or now.hour < 5)


def dream(now=None):
    """Sueña y deja las propuestas escritas."""
    import nimbo_habilidades
    from nimbo_equipo import TEAM
    now, got = now or datetime.now(), load()
    skills = {}
    for who in TEAM:
        with contextlib.suppress(OSError, ValueError):
            skills[who] = nimbo_habilidades.learned(who)
    rows = memoria.rows()
    gone = set(got.get('vistos') or [])
    found = [r for r in think(rows, told(now=now.timestamp()), skills, now.date()) if r['id'] not in gone][:MOST]
    save(noche=night(now), at=now.timestamp(), miradas=len(rows) + sum(map(len, skills.values())), filas=found, hechas=[])
    return found


def pending():
    """Lo que falta por decidir. Lo que ya no tenga sus notas, fuera."""
    have = {r['id']: r['text'] for r in memoria.rows()}
    return [r for r in load().get('filas') or [] if all(have.get(n['id']) == n['text'] for n in r['notas'])]


def settle(ident, keep=None):
    """Aplica una propuesta. keep: en un choque, la nota que se queda. Devuelve lo hecho, para poder deshacerlo."""
    got = load()
    row = next((r for r in pending() if r['id'] == ident), None)
    if row is None:
        raise ValueError('Eso ya no está pendiente')
    done = {'id': ident, 'clase': row['clase'], 'quitadas': [], 'puesta': ''}
    if row['clase'] == 'recordar':
        memoria.add(row['texto'], 'sueño')
        done['puesta'] = row['texto']
    elif row['clase'] == 'habilidad':
        import nimbo_habilidades
        nimbo_habilidades.forget(row['quien'], row['fuera'])
        done['habilidad'] = row['texto']
    else:
        if row['clase'] == 'choque' and keep not in [n['id'] for n in row['notas']]:
            raise ValueError('Elige con cuál me quedo')
        drop = [n for n in row['notas'] if n['id'] != keep] if row['clase'] == 'choque' else row['notas'][-1:]
        for n in drop:
            memoria.forget(n['id'])
            done['quitadas'].append(n['text'])
    save(filas=[r for r in got['filas'] if r['id'] != ident], vistos=[*(got.get('vistos') or []), ident][-300:], hechas=[*(got.get('hechas') or []), done])
    return done


def leave(ident):
    """Déjalo como está, y no vuelvas a preguntar por esto."""
    got = load()
    save(filas=[r for r in got.get('filas') or [] if r['id'] != ident], vistos=[*(got.get('vistos') or []), ident][-300:])


def undo(ident):
    got = load()
    done = next((r for r in got.get('hechas') or [] if r['id'] == ident), None)
    if done is None:
        raise ValueError('Eso ya no se puede deshacer')
    for text in done['quitadas']:
        memoria.add(text)
    if done['puesta']:
        for r in memoria.rows():
            if r['text'] == done['puesta']:
                memoria.forget(r['id'])
    save(hechas=[r for r in got['hechas'] if r['id'] != ident])
