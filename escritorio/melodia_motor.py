"""La música de Ágora: lo tuyo y seis fuentes abiertas, sin cuenta. Nada de aquí necesita Spotify.

Una canción es {fuente, id, titulo, autor, album, dura (segundos), caratula (url o archivo), url (lo que se le da a mpv), pagina, licencia}.
"""
import contextlib
import hashlib
import json
import os
import random
import re
import sqlite3
import subprocess
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HOME = Path.home()
FILE = HOME / '.local/share/nimbo-musica/musica.sqlite'
CACHE = HOME / '.cache/nimbo-musica'
AGENT = 'Mozilla/5.0 (X11; Linux x86_64) vitral/1.0'
SOUNDS = ('.mp3', '.flac', '.ogg', '.opus', '.m4a', '.aac', '.wav', '.wma', '.aiff', '.ape')
# fuente: (nombre, qué es, color)
SOURCES = {'mio': ('En este PC', 'Los archivos de tu carpeta Música', '#7cc043'), 'youtube': ('YouTube', 'Casi todo, solo el sonido y sin anuncios', '#ff5d4d'), 'audius': ('Audius', 'Artistas que publican por su cuenta', '#9b6be0'),
           'libre': ('Creative Commons', 'Música libre de Jamendo, Wikimedia y otros', '#f5b21d'), 'archivo': ('Internet Archive', 'Conciertos y discos libres', '#5a8df0'), 'radio': ('Radios', 'Emisoras de todo el mundo', '#25c0c8'), 'enlace': ('Enlaces', 'SoundCloud, Bandcamp y lo que pegues', '#ff8f6b')}
ONLINE = ('youtube', 'audius', 'libre', 'archivo', 'radio')
_lock = threading.Lock()


def _db():
    FILE.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    db = sqlite3.connect(FILE, timeout=5)
    db.row_factory = sqlite3.Row
    db.executescript('''CREATE TABLE IF NOT EXISTS canciones(ref TEXT PRIMARY KEY, datos TEXT, busca TEXT, gusta REAL DEFAULT 0, veces INT DEFAULT 0, at REAL DEFAULT 0, archivo TEXT, mtime REAL);
        CREATE TABLE IF NOT EXISTS listas(id INTEGER PRIMARY KEY, nombre TEXT);
        CREATE TABLE IF NOT EXISTS dentro(lista INT, ref TEXT, orden REAL, PRIMARY KEY(lista, ref));''')
    return db


def base():
    return contextlib.closing(_db())


def ref(song):
    return f"{song['fuente']}:{song['id']}"


def _keep(db, song):
    from pedidos import plain
    db.execute('INSERT INTO canciones(ref, datos, busca) VALUES(?,?,?) ON CONFLICT(ref) DO UPDATE SET datos=excluded.datos, busca=excluded.busca',
               (ref(song), json.dumps({k: v for k, v in song.items() if k not in ('gusta', 'veces')}, ensure_ascii=False), plain(' '.join(str(song.get(k) or '') for k in ('titulo', 'autor', 'album')))))


def _song(row):
    return {**json.loads(row['datos']), 'gusta': bool(row['gusta']), 'veces': row['veces']}


def one(ident):
    with base() as db:
        r = db.execute('SELECT * FROM canciones WHERE ref=?', (ident,)).fetchone()
    return _song(r) if r else None


def known(words='', most=60):
    """Lo tuyo: tus archivos, lo que te gusta y lo que has escuchado."""
    from pedidos import plain
    want = plain(words).split()
    with base() as db:
        return [_song(r) for r in db.execute('SELECT * FROM canciones WHERE 1' + ' AND busca LIKE ?' * len(want) + ' ORDER BY gusta DESC, veces DESC, at DESC LIMIT ?', [*(f'%{w}%' for w in want), most])]


def played(song):
    with base() as db, db:
        _keep(db, song)
        db.execute('UPDATE canciones SET veces=veces+1, at=? WHERE ref=?', (time.time(), ref(song)))


def like(song, on=None):
    with base() as db, db:
        _keep(db, song)
        now = db.execute('SELECT gusta FROM canciones WHERE ref=?', (ref(song),)).fetchone()[0]
        on = not now if on is None else on
        db.execute('UPDATE canciones SET gusta=? WHERE ref=?', (time.time() if on else 0, ref(song)))
    return on


def shelf(kind, most=400):
    """'gusta', 'ultimas', 'mio' o el número de una lista."""
    sql = {'gusta': 'SELECT * FROM canciones WHERE gusta>0 ORDER BY gusta DESC', 'ultimas': 'SELECT * FROM canciones WHERE at>0 ORDER BY at DESC', 'mio': "SELECT * FROM canciones WHERE archivo IS NOT NULL ORDER BY busca"}
    with base() as db:
        rows = db.execute(sql[kind] + ' LIMIT ?', (most,)) if kind in sql else db.execute('SELECT c.* FROM dentro d JOIN canciones c ON c.ref=d.ref WHERE d.lista=? ORDER BY d.orden LIMIT ?', (kind, most))
        return [_song(r) for r in rows]


def forget_heard():
    with base() as db, db:
        db.execute('UPDATE canciones SET at=0, veces=0')


# ---------- listas ----------
def lists():
    with base() as db:
        return [dict(r) for r in db.execute('SELECT l.id, l.nombre, COUNT(d.ref) n FROM listas l LEFT JOIN dentro d ON d.lista=l.id GROUP BY l.id ORDER BY l.nombre COLLATE NOCASE')]


def new_list(name, songs=()):
    with base() as db, db:
        ident = db.execute('INSERT INTO listas(nombre) VALUES(?)', (' '.join(name.split())[:80] or 'Lista',)).lastrowid
    add_to(ident, songs)
    return ident


def add_to(ident, songs):
    with base() as db, db:
        last = db.execute('SELECT COALESCE(MAX(orden), 0) FROM dentro WHERE lista=?', (ident,)).fetchone()[0]
        for k, s in enumerate(songs):
            _keep(db, s)
            db.execute('INSERT OR IGNORE INTO dentro VALUES(?,?,?)', (ident, ref(s), last + k + 1))


def out_of(ident, song):
    with base() as db, db:
        db.execute('DELETE FROM dentro WHERE lista=? AND ref=?', (ident, ref(song)))


def rename_list(ident, name):
    with base() as db, db:
        db.execute('UPDATE listas SET nombre=? WHERE id=?', (' '.join(name.split())[:80] or 'Lista', ident))


def drop_list(ident):
    with base() as db, db:
        db.execute('DELETE FROM dentro WHERE lista=?', (ident,))
        db.execute('DELETE FROM listas WHERE id=?', (ident,))


# ---------- lo que hay en este PC ----------
def _probe(path):
    try:
        done = subprocess.run(['ffprobe', '-v', 'error', '-show_format', '-show_streams', '-of', 'json', str(path)], capture_output=True, text=True, timeout=12)
        data = json.loads(done.stdout or '{}')
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    if not any(s.get('codec_type') == 'audio' for s in data.get('streams', [])):
        return None
    tags = {k.lower(): v for part in (*(s.get('tags') or {} for s in data['streams'] if s.get('codec_type') == 'audio'), data.get('format', {}).get('tags') or {}) for k, v in part.items()}
    has = any(s.get('codec_type') == 'video' for s in data['streams'])
    return {'fuente': 'mio', 'id': hashlib.sha1(str(path).encode()).hexdigest()[:16], 'titulo': tags.get('title') or path.stem.replace('_', ' '), 'autor': tags.get('artist') or tags.get('album_artist') or '', 'album': tags.get('album') or '',
            'dura': float(data.get('format', {}).get('duration') or 0), 'url': str(path), 'caratula': f'dentro:{path}' if has else next((str(path.parent / n) for n in ('cover.jpg', 'folder.jpg', 'cover.png', 'Cover.jpg', 'front.jpg') if (path.parent / n).exists()), '')}


def folder():
    return next((p for p in (HOME / 'Música', HOME / 'Music') if p.is_dir()), HOME / 'Música')


def scan(paths=None):
    """Pone al día la música de la carpeta. Devuelve cuántas hay nuevas."""
    with base() as db:
        have = {r['archivo']: r['mtime'] for r in db.execute('SELECT archivo, mtime FROM canciones WHERE archivo IS NOT NULL')}
    found = {}
    if paths is None:
        for root, dirs, names in os.walk(folder()):
            dirs[:] = [d for d in dirs if not d.startswith('.')]
            for n in names:
                if n.lower().endswith(SOUNDS):
                    with contextlib.suppress(OSError):
                        found[os.path.join(root, n)] = os.stat(os.path.join(root, n)).st_mtime
    else:
        found = {str(p): os.stat(p).st_mtime for p in paths}
    fresh = [Path(p) for p, at in found.items() if have.get(p) != at][:5000]
    with ThreadPoolExecutor(2) as pool:
        songs = [s for s in pool.map(_probe, fresh) if s]
    with base() as db, db:
        for s in songs:
            _keep(db, s)
            db.execute('UPDATE canciones SET archivo=?, mtime=? WHERE ref=?', (s['url'], found[s['url']], ref(s)))
        if paths is None:
            for gone in set(have) - set(found):
                if not os.path.exists(gone):
                    db.execute('DELETE FROM canciones WHERE archivo=?', (gone,))
    return songs


# ---------- fuera ----------
def _get(url, seconds=12, most=4_000_000):
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': AGENT}), timeout=seconds) as r:
        return r.read(most)


def _json(url, seconds=12):
    return json.loads(_get(url, seconds).decode('utf-8', 'replace'))


def _q(text):
    return urllib.parse.quote(text, safe='')


def _ytdlp(what, seconds=45):
    done = subprocess.run(['yt-dlp', '--ignore-config', '--flat-playlist', '--no-warnings', '-J', '--', what], capture_output=True, text=True, timeout=seconds)
    if done.returncode:
        raise ValueError('YouTube no ha contestado.' if 'youtu' in what or what.startswith('ytsearch') else 'De ahí no sé sacar música.')
    return json.loads(done.stdout)


def _yt_song(e):
    title, who = str(e.get('title') or ''), str(e.get('channel') or e.get('uploader') or '')
    who = re.sub(r'(?i)\s*-\s*topic$|vevo$', '', who).strip()
    parts = re.split(r'\s+[-–—|]\s+', title, maxsplit=1)
    if len(parts) == 2 and len(parts[0]) < 60:
        who, title = parts
    title = re.sub(r'(?i)\s*[\(\[][^)\]]*(official|oficial|video|audio|lyric|letra|visuali[sz]er|hd|4k|remaster)[^)\]]*[\)\]]', '', title).strip() or title
    return {'fuente': 'youtube', 'id': e['id'], 'titulo': title[:160], 'autor': who[:100], 'album': '', 'dura': float(e.get('duration') or 0), 'url': f"https://www.youtube.com/watch?v={e['id']}", 'pagina': f"https://www.youtube.com/watch?v={e['id']}", 'caratula': f"https://i.ytimg.com/vi/{e['id']}/hqdefault.jpg"}


def _youtube(words, most):
    return [_yt_song(e) for e in _ytdlp(f'ytsearch{most}:{words}').get('entries') or [] if re.fullmatch(r'[\w-]{11}', str(e.get('id'))) and not (e.get('live_status') == 'is_upcoming')]


TOP = 'https://www.youtube.com/playlist?list=PL4fGSI1pDJn6sMPCoD7PdSlEgyUylgxuT'      # «Top 100 Songs Spain», la lista que publica YouTube


_ready = {}


def prepare(song):
    """Averigua antes de tiempo de dónde sale el sonido de YouTube: así la siguiente empieza al momento."""
    if song['fuente'] != 'youtube' or ready(song):
        return
    done = subprocess.run(['yt-dlp', '--ignore-config', '--no-warnings', '--no-playlist', '-f', 'bestaudio/best', '--print', '%(available_at|0)s %(urls)s', '--', song['url']], capture_output=True, text=True, timeout=40)
    start, _, url = done.stdout.strip().partition(' ')
    if done.returncode == 0 and '\n' not in url and re.match(r'https://[\w.-]+\.googlevideo\.com/', url):
        end = re.search(r'[?&/]expire[=/](\d+)', url)
        start = float(start) if start.replace('.', '', 1).isdigit() else 0            # YouTube no la abre hasta unos segundos después
        _ready[song['id']] = url, max(start, time.time()) + 1.5, min(time.time() + 7200, int(end[1]) - 900 if end else 0)
        for k in list(_ready)[:-20]:
            _ready.pop(k, None)


def forget(song):
    _ready.pop(song.get('id'), None)


def ready(song):
    url, since, until = _ready.get(song.get('id'), ('', 0, 0))
    return url if song['fuente'] == 'youtube' and since < time.time() < until else ''


def popular(most=100):
    """Lo más escuchado en YouTube, para no empezar con una lista vacía."""
    try:
        rows = _ytdlp(TOP).get('entries') or []
    except (ValueError, subprocess.SubprocessError):
        rows = []
    songs = [_yt_song(e) for e in rows if re.fullmatch(r'[\w-]{11}', str(e.get('id'))) and e.get('duration')]
    return songs[:most] or _youtube(f'canciones de éxito {time.strftime("%Y")}', 24)


def _audius(words, most):
    out = []
    for t in _json(f'https://api.audius.co/v1/tracks/{"search?query=" + _q(words) + "&" if words else "trending?"}app_name=vitral').get('data') or []:
        if t.get('is_streamable') is False or t.get('is_delete'):
            continue
        art = t.get('artwork') or {}
        out.append({'fuente': 'audius', 'id': str(t['id']), 'titulo': str(t.get('title'))[:160], 'autor': str((t.get('user') or {}).get('name') or '')[:100], 'album': t.get('genre') or '', 'dura': float(t.get('duration') or 0), 'url': f"https://api.audius.co/v1/tracks/{t['id']}/stream?app_name=vitral",
                    'pagina': 'https://audius.co' + str(t.get('permalink') or ''), 'caratula': art.get('480x480') or art.get('150x150') or ''})
    return out[:most]


def _openverse(words, most):
    """Música Creative Commons de Jamendo, Wikimedia y otros, por Openverse (la de WordPress)."""
    rows = _json(f'https://api.openverse.org/v1/audio/?q={_q(words or "ambient")}&category=music&page_size={min(20, most)}')['results']
    return [{'fuente': 'libre', 'id': r['id'], 'titulo': str(r.get('title') or '')[:160], 'autor': str(r.get('creator') or '')[:100], 'album': str((r.get('audio_set') or {}).get('title') or '')[:100], 'dura': float(r.get('duration') or 0) / 1000, 'url': r['url'], 'pagina': r.get('foreign_landing_url') or '', 'caratula': r.get('thumbnail') or '',
             'licencia': f"CC {str(r.get('license') or '').upper()} {r.get('license_version') or ''}".strip()} for r in rows if str(r.get('url')).startswith('https://') and r.get('source') != 'ccmixter']


def _archive(words, most):
    q = f'({words}) AND mediatype:audio AND format:MP3 AND NOT access-restricted-item:true' if words else 'collection:etree AND format:MP3'
    q = re.sub(r'[\[\]{}^~\\/]', ' ', q)
    rows = _json(f'https://archive.org/advancedsearch.php?q={_q(q)}&fl[]=identifier&fl[]=title&fl[]=creator&fl[]=year&sort[]=downloads+desc&rows={most}&output=json')['response']['docs']
    one_of = lambda v: str(v[0] if isinstance(v, list) else v or '')
    return [{'fuente': 'archivo', 'id': r['identifier'], 'titulo': one_of(r.get('title'))[:160], 'autor': one_of(r.get('creator'))[:100], 'album': str(r.get('year') or ''), 'dura': 0, 'url': '', 'disco': True, 'pagina': f"https://archive.org/details/{r['identifier']}", 'caratula': f"https://archive.org/services/img/{r['identifier']}"} for r in rows]


def inside(song):
    """Las canciones de un disco de Internet Archive."""
    data = _json(f"https://archive.org/metadata/{_q(song['id'])}", 20)
    seconds = lambda v: (lambda p: sum(float(x or 0) * 60 ** k for k, x in enumerate(reversed(p))))(str(v or '0').split(':'))
    out = []
    for f in data.get('files') or []:
        if str(f.get('name', '')).lower().endswith('.mp3') and 'MP3' in str(f.get('format')) and (f.get('source') == 'original' or 'VBR' in f['format'] or not out or all(Path(o['nombre']).stem != Path(f['name']).stem for o in out)):
            with contextlib.suppress(ValueError):
                out.append({'nombre': f['name'], 'fuente': 'archivo', 'id': f"{song['id']}/{f['name']}", 'titulo': str(f.get('title') or Path(f['name']).stem)[:160], 'autor': str(f.get('creator') or song['autor'])[:100], 'album': song['titulo'], 'dura': seconds(f.get('length')), 'url': f"https://archive.org/download/{_q(song['id'])}/{urllib.parse.quote(f['name'])}", 'pagina': song['pagina'], 'caratula': song['caratula']})
    seen = {}
    for s in out:
        seen.setdefault(re.sub(r'_(64kb|vbr)$', '', Path(s.pop('nombre')).stem, flags=re.I), s)
    return list(seen.values())[:300]


def _radio(words, most):
    ask = f'search?name={_q(words)}&' if words else 'search?countrycode=ES&'
    rows, error = [], None
    for host in random.sample(('de1', 'de2', 'fi1'), 3):
        try:
            rows = _json(f'https://{host}.api.radio-browser.info/json/stations/{ask}hidebroken=true&order=clickcount&reverse=true&limit={most}', 7)
            if not rows and words:
                rows = _json(f'https://{host}.api.radio-browser.info/json/stations/search?tag={_q(words)}&hidebroken=true&order=clickcount&reverse=true&limit={most}', 7)
            break
        except (OSError, ValueError) as problem:
            error = problem
    else:
        raise error
    return [{'fuente': 'radio', 'id': r['stationuuid'], 'titulo': ' '.join(str(r['name']).split())[:120], 'autor': ' '.join(x for x in (r.get('country') or '', ', '.join(str(r.get('tags') or '').split(',')[:3])) if x)[:100], 'album': '', 'dura': 0, 'url': r['url_resolved'] or r['url'], 'pagina': r.get('homepage') or '', 'caratula': r.get('favicon') or '', 'vivo': True} for r in rows if str(r.get('url_resolved') or r.get('url')).startswith('http')]


def search(source, words, most=20):
    """Busca en una fuente. Sin palabras, lo que recomienda."""
    if source == 'mio':
        return [s for s in known(words, most * 4) if s['fuente'] == 'mio'][:most]
    if source == 'youtube' and not words:
        return []
    fn = {'youtube': _youtube, 'audius': _audius, 'libre': _openverse, 'archivo': _archive, 'radio': _radio}[source]
    try:
        return fn(words, most)
    except (OSError, KeyError, TypeError, subprocess.SubprocessError, json.JSONDecodeError) as error:
        raise ValueError(f'{SOURCES[source][0]} no contesta.') from error


def link(url):
    """Lo que hay en un enlace: un vídeo, una lista, un disco de Bandcamp, algo de SoundCloud…"""
    if not re.match(r'https?://[^\s]+$', url):
        raise ValueError('Eso no es un enlace.')
    if 'spotify.com' in url:
        raise ValueError('Spotify va cifrado y no se deja leer. Busca la canción por su nombre.')
    try:
        data = _ytdlp(url, 60)
    except subprocess.SubprocessError as error:
        raise ValueError('Ese enlace no contesta.') from error
    rows, name = data.get('entries') or [data], data.get('title') or 'Enlace'
    out = []
    for e in rows[:300]:
        if not e:
            continue
        if re.fullmatch(r'[\w-]{11}', str(e.get('id'))) and 'youtu' in (str(e.get('url') or '') + str(e.get('extractor_key') or e.get('ie_key') or '').lower() + url):
            out.append(_yt_song(e))
        elif page := e.get('webpage_url') or e.get('url'):
            pics = e.get('thumbnails') or []
            out.append({'fuente': 'enlace', 'id': hashlib.sha1(page.encode()).hexdigest()[:16], 'titulo': str(e.get('title') or page.rstrip('/').rsplit('/', 1)[-1].replace('-', ' '))[:160], 'autor': str(e.get('artist') or e.get('uploader') or data.get('uploader') or '')[:100], 'album': name if len(rows) > 1 else '', 'dura': float(e.get('duration') or 0),
                        'url': page, 'pagina': page, 'caratula': e.get('thumbnail') or (pics[-1].get('url') if pics else '') or ''})
    if not out:
        raise ValueError('Ahí no hay nada que suene.')
    return name, out


def similar(song, most=25):
    """Más como esta: la mezcla de YouTube a partir de ella, sin cuenta."""
    ident = song['id'] if song['fuente'] == 'youtube' else None
    if song['fuente'] == 'radio':
        tag = next((t.strip() for t in song['autor'].split(',')[1:] if t.strip()), '')
        return [s for s in search('radio', tag, most) if s['id'] != song['id']]
    if not ident:
        found = search('youtube', f"{song['autor']} {song['titulo']}".strip(), 1)
        if not found:
            return []
        ident = found[0]['id']
    rows = _ytdlp(f'https://www.youtube.com/watch?v={ident}&list=RD{ident}').get('entries') or []
    return [_yt_song(e) for e in rows if e and re.fullmatch(r'[\w-]{11}', str(e.get('id'))) and e['id'] != ident][:most]


def cover(song):
    """La carátula en un archivo, o ''."""
    where = song.get('caratula') or ''
    if not where:
        return ''
    if where.startswith('/'):
        return where if os.path.exists(where) else ''
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / (hashlib.sha1(where.encode()).hexdigest()[:24] + '.img')
    if path.exists():
        return str(path) if path.stat().st_size else ''
    data = b''
    with contextlib.suppress(OSError, ValueError, subprocess.SubprocessError):
        if where.startswith('dentro:'):
            data = subprocess.run(['ffmpeg', '-v', 'error', '-i', where[7:], '-an', '-frames:v', '1', '-vf', 'scale=480:-1', '-f', 'mjpeg', '-'], capture_output=True, timeout=15).stdout
        elif where.startswith(('http://', 'https://')):
            data = _get(where, 10, 3_000_000)
    half = path.with_suffix(f'.{os.getpid()}.{threading.get_ident()}')
    half.write_bytes(data)
    half.replace(path)
    _trim()
    return str(path) if data else ''


def _trim(most=120_000_000):
    """La caché no crece sin fin."""
    if random.random() > .02 or not _lock.acquire(blocking=False):
        return
    try:
        rows = sorted(((p.stat().st_mtime, p.stat().st_size, p) for p in CACHE.glob('*.img')), reverse=True)
        total = 0
        for _at, size, p in rows:
            total += size
            if total > most:
                p.unlink(missing_ok=True)
    finally:
        _lock.release()


def lyrics(song):
    """[(segundo, línea)] si están sincronizadas, o [(None, línea)]. De lrclib.net, abierta y sin cuenta."""
    if song['fuente'] == 'radio' or not song['titulo']:
        return []
    ask = urllib.parse.urlencode({'track_name': song['titulo'], 'artist_name': song['autor']}) if song['autor'] else urllib.parse.urlencode({'q': song['titulo']})
    try:
        rows = _json(f'https://lrclib.net/api/search?{ask}', 10)
    except (OSError, ValueError):
        return []
    rows = [r for r in rows if r.get('plainLyrics') or r.get('syncedLyrics')]
    if song['dura']:
        rows = [r for r in rows if abs((r.get('duration') or 0) - song['dura']) < 12] or rows
    if not rows:
        return []
    best = min(rows, key=lambda r: (not r.get('syncedLyrics'), abs((r.get('duration') or 0) - song['dura'])))
    if best.get('syncedLyrics') and (not song['dura'] or abs((best.get('duration') or 0) - song['dura']) < 6):
        return [(int(m[1]) * 60 + float(m[2]), m[3].strip()) for m in re.finditer(r'^\[(\d+):(\d+(?:\.\d+)?)\](.*)$', best['syncedLyrics'], re.M)]
    return [(None, line) for line in (best.get('plainLyrics') or re.sub(r'\[[\d:.]+\]', '', best['syncedLyrics'])).splitlines()]


def clock(seconds):
    s = int(seconds or 0)
    return f'{s // 3600}:{s % 3600 // 60:02}:{s % 60:02}' if s >= 3600 else f'{s // 60}:{s % 60:02}'


# ---------- m3u ----------
def m3u(songs):
    return '#EXTM3U\n' + ''.join(f"#EXTINF:{int(s['dura']) or -1},{s['autor']} - {s['titulo']}\n{s['url']}\n" for s in songs)


def from_m3u(path):
    out, title = [], ''
    for line in Path(path).read_text(errors='replace').splitlines():
        line = line.strip()
        if line.startswith('#EXTINF:'):
            title = line.partition(',')[2]
        elif line and not line.startswith('#'):
            if line.startswith(('http://', 'https://')):
                who, _, name = title.partition(' - ')
                out.append({'fuente': 'enlace', 'id': hashlib.sha1(line.encode()).hexdigest()[:16], 'titulo': name or title or line, 'autor': who if name else '', 'album': '', 'dura': 0, 'url': line, 'pagina': '', 'caratula': ''})
            elif (p := (Path(path).parent / line)).is_file():
                out += scan([p.resolve()])
            title = ''
    return out
