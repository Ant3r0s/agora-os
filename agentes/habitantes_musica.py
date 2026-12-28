"""De qué hablan los habitantes cuando suena música, y cómo la bailan. Pura lógica: ni dibujo ni reproductores."""
import re

BROWSERS = ('chrom', 'firefox', 'brave', 'edge', 'vivaldi', 'opera', 'plasma-browser', 'agora_navegador', 'kdeconnect')
# Por el nombre se saca el estilo. Lo que no se conoce es «normal»: se baila igual.
STYLES = (
    ('navidad', r'navidad|christmas|villancico|jingle|xmas'),
    ('rock', r'rammstein|metallica|ac/?dc|iron maiden|black sabbath|nirvana|queen|slipknot|linkin park|foo fighters|guns n|marea|extremoduro|heroes del silencio|barricada|led zeppelin|system of a down|green day|rolling stones|muse|korn|megadeth|motorhead|pantera|\brock\b|\bmetal\b|\bpunk\b'),
    ('electro', r'daft punk|avicii|david guetta|calvin harris|tiesto|skrillex|deadmau5|prodigy|chemical brothers|kraftwerk|\btechno\b|\bhouse\b|\btrance\b|\bedm\b|\bdance\b|remix|\bdj\b|electro'),
    ('latino', r'bad bunny|karol g|shakira|daddy yankee|j balvin|rosalia|maluma|ozuna|quevedo|rauw|feid|anuel|romeo santos|juan luis guerra|marc anthony|celia cruz|manuel turizo|\bsalsa\b|\bbachata\b|reggaeton|\bcumbia\b|merengue|latin'),
    ('flamenco', r'camaron|paco de lucia|estrella morente|ketama|estopa|camela|\brumba\b|flamenco|bulerias'),
    ('rap', r'eminem|kendrick|drake|snoop|2pac|50 cent|wu-tang|kase\.?o|violadores del verso|nach\b|sfdk|mala rodriguez|\brap\b|hip.?hop|\btrap\b'),
    ('suave', r'mozart|beethoven|\bbach\b|chopin|vivaldi|debussy|satie|einaudi|ludovico|norah jones|enya|clasica|classic fm|classical|\bpiano\b|\bjazz\b|\bblues\b|lo-?fi|chill|ambient|relax|acoustic|acustic|sleep|\bsoul\b|miles davis|coltrane|bill evans'))
SAY = {
    'cancion': (('¿Qué es esto que suena?', '«{t}».', 'Pues me gusta.'), ('«{t}»…', '¡Esta me la sé!', 'Eso dices siempre.'), ('¿Subimos el volumen?', 'Pídeselo, que tiene la mano en el ratón.'),
                ('¿Notas los colores?', 'Son los de «{t}».', 'Qué fantasía.'), ('Todo el escritorio va a juego con la canción.', 'Yo ya venía conjuntado.'), ('«{t}», otra vez no…', 'Otra vez sí.')),
    'autor': (('¿Quién suena?', '{a}.', 'Buen gusto tiene.'), ('Yo a {a} los vi en directo.', '¿Dónde?', 'Desde esta misma ventana.'), ('¿{a} nos conocerá?', 'Todavía no.'),
              ('Pon otra de {a}.', 'Déjala acabar, ansias.')),
    'rock': (('¡Que tiemblen los cristales!', 'Somos de cristal.', 'Pues eso.'), ('He roto una cuerda.', 'Si tocas la guitarra de aire.', 'Era de las buenas.'), ('¿Pogo?', 'Somos tres.', 'Pogo íntimo.')),
    'electro': (('¿Cuándo entra el bajo?', 'Ahora… ahora… ¡AHORA!'), ('Me late un píxel.', 'Es el bombo.')),
    'latino': (('Mueve la cadera.', 'No tengo cadera.', 'Pues mueve la base.'), ('¿Bailas?', 'Contigo hasta el borde.')),
    'flamenco': (('¡Olé!', '¡Y olé!'), ('¿Tocas palmas?', 'A compás, no prometo nada.')),
    'rap': (('Yo también rimo.', 'A ver.', 'Ventana con… persiana.'), ('Yo, yo, yo.', '¿Tú, tú, tú?')),
    'suave': (('Qué paz.', 'Chsss… que viene lo bonito.'), ('Con esto me pongo a pensar.', '¿En qué?', 'En nada. De eso va.'), ('¿Lloras?', 'Se me ha metido un píxel.')),
    'navidad': (('¿Ya estamos con los villancicos?', 'Y lo que queda.'),),
    'radio': (('¿Es la radio?', '{a}. En directo.', '¡Que nos oyen!'), ('Llama y pide una canción.', 'No tengo teléfono.', 'Ni manos.'))}
ALONE = {
    'siempre': ('♪ ♫ ♪', '¡Temazo!', 'Esta me gusta.', 'Tarareo, que no me sé la letra.', '¡Que no la quite!', '«{t}»… me la apunto.'),
    'rock': ('¡CAÑA!', '🤘', '¡Más guitarra!'), 'electro': ('¡Pum, pum, pum!', '¡Que entre el bajo!'), 'latino': ('¡Wepa!', '¡Dale!'), 'flamenco': ('¡Olé!', '¡Ese compás!'), 'rap': ('Yo, yo.', '¡Fuego!'),
    'suave': ('Qué bonito…', 'Mmm… ♪', 'Se me cierran los ojos.'), 'navidad': ('¡Ding, dong!', '🎄 ♪'), 'radio': ('¡Que suba la radio!', '¿Darán las noticias?')}
START = ('¡Anda, «{t}»!', '¡Ponen «{t}»! ¡A bailar!', '«{t}». Buena elección.', '¡Uh, «{t}»! ¡Esta sí!')
CALM = ('«{t}»… chsss, a escuchar.', 'Mmm, «{t}». Me siento un rato.')
STOP = ('¿Eh? ¿Y la música?', 'Bueno, se acabó la fiesta.', '¡Con lo bien que iba!', 'Pues nada, a lo de antes.', 'Qué silencio de repente.')
TEMPO = {'rock': 9.2, 'electro': 8.0, 'latino': 6.8, 'flamenco': 7.4, 'rap': 5.4, 'suave': 2.8}      # radianes por segundo del balanceo


def plain(text):
    return text.lower().translate(str.maketrans('áéíóúüñöä', 'aeiouunoa'))


def tidy(title, artist=''):
    """El título sin la coletilla de los vídeos ni el autor repetido delante."""
    title = re.sub(r'\s*[\(\[][^\)\]]*(official|oficial|video|audio|lyric|letra|visuali[sz]er|remaster|hd|4k|feat|ft\.)[^\)\]]*[\)\]]', '', title, flags=re.I)
    title = re.sub(r'\s*\|.*$', '', title)
    if artist and plain(title).startswith(plain(artist) + ' - '):
        title = title[len(artist) + 3:]
    title = ' '.join(title.split())
    return title if len(title) <= 36 else title[:35].rstrip() + '…'


def singer(artist):
    artist = re.sub(r'(\s*-\s*topic|\s*vevo)$', '', artist.split(',')[0].strip(), flags=re.I)
    return artist if len(artist) <= 28 else artist[:27].rstrip() + '…'


def style(title, artist):
    text = plain(title + ' · ' + artist)
    return next((name for name, words in STYLES if re.search(words, text)), 'normal')


def song(title, artist='', radio=False):
    """Lo que hay que saber de una canción, o {} si no se sabe cuál es."""
    name = tidy(title or '', artist or '')
    if not name:
        return {}
    return {'t': name, 'a': singer(artist or ''), 'estilo': style(title, artist or ''), 'radio': bool(radio)}


def heard(text):
    """De lo que cuenta playerctl: si suena algo y qué. Lo que se ve en un navegador no se comenta: puede ser cualquier cosa."""
    rows = [line.split('\t') for line in text.splitlines()]
    rows = [r for r in rows if len(r) == 4 and r[0] == 'Playing']
    known = next((r for r in rows if not any(b in r[1].lower() for b in BROWSERS)), None)
    return bool(rows), song(known[2], known[3]) if known else {}


def fill(lines, now):
    return tuple(line.format(t=now['t'], a=now['a']) for line in lines)


def chats(now):
    """Charlas que vienen a cuento de esta canción."""
    groups = ['cancion', now['estilo'], *(['radio'] if now['radio'] else ['autor'] if now['a'] else [])]
    return [fill(chat, now) for g in groups for chat in SAY.get(g, ())]


def alone(now, rng):
    pool = ALONE['siempre'] + 2 * ALONE.get(now['estilo'], ()) + (ALONE['radio'] if now['radio'] else ())
    return fill((rng.choice(pool),), now)[0]


def opening(now, rng):
    return fill((rng.choice(CALM if now['estilo'] == 'suave' else START),), now)[0]


def poses(kind):
    """Qué hacen mientras suena: con lo tranquilo, unos se sientan y otros se mecen."""
    return ('sienta', 'baila', 'escucha') if kind == 'suave' else ('baila',)
