"""La colección de fotos: solo las mira donde están. Fechas, sitios y letras que se leen se apuntan en este PC, y de aquí no sale nada."""
import contextlib
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import threading
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

HOME = Path.home()
FILE = HOME / '.local/share/nimbo-fotos/fotos.sqlite'
THUMBS = HOME / '.cache/nimbo-fotos'
STILL = ('.jpg', '.jpeg', '.png', '.webp', '.gif', '.heic', '.heif', '.avif', '.bmp', '.tif', '.tiff', '.dng', '.cr2', '.nef', '.arw')
MOVES = ('.mp4', '.mov', '.webm', '.mkv', '.m4v', '.3gp', '.avi')
MONTHS = 'enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre'.split()


def home():
    return next((p for p in (HOME / 'Imágenes', HOME / 'Pictures') if p.is_dir()), HOME / 'Imágenes')


def google_folder():
    return home() / 'Google Fotos'


def _db():
    FILE.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    db = sqlite3.connect(FILE, timeout=8)
    db.row_factory = sqlite3.Row
    db.executescript('''CREATE TABLE IF NOT EXISTS fotos(ruta TEXT PRIMARY KEY, nombre TEXT, mtime REAL, at REAL, ancho INT, alto INT, lat REAL, lon REAL, camara TEXT DEFAULT '', leido TEXT, texto TEXT DEFAULT '', album TEXT DEFAULT '', gusta INT DEFAULT 0, video INT DEFAULT 0, busca TEXT DEFAULT '');
        CREATE INDEX IF NOT EXISTS por_fecha ON fotos(at);
        CREATE TABLE IF NOT EXISTS sitios(clave TEXT PRIMARY KEY, nombre TEXT);
        CREATE TABLE IF NOT EXISTS carpetas(ruta TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS traidas(ident TEXT PRIMARY KEY, ruta TEXT);''')
    return db


def base():
    return contextlib.closing(_db())


def folders():
    with base() as db:
        return [home(), *(Path(r[0]) for r in db.execute('SELECT ruta FROM carpetas ORDER BY ruta') if Path(r[0]).is_dir())]


def add_folder(path):
    with base() as db, db:
        db.execute('INSERT OR IGNORE INTO carpetas VALUES(?)', (str(Path(path).resolve()),))


def drop_folder(path):
    with base() as db, db:
        db.execute('DELETE FROM carpetas WHERE ruta=?', (str(path),))
        if not str(path).startswith(str(home()) + '/'):
            db.execute('DELETE FROM fotos WHERE ruta LIKE ?', (str(path).rstrip('/') + '/%',))


# ---------- mirar una foto ----------
def _exif(path):
    """(fecha, ancho, alto, lat, lon, cámara) de una foto."""
    from PIL import Image
    at = lat = lon = None
    camera, w, h = '', 0, 0
    try:
        with Image.open(path) as image:
            w, h = image.size
            data = image.getexif()
            more = data.get_ifd(0x8769)
            if data.get(0x0112) in (5, 6, 7, 8):
                w, h = h, w
            camera = ' '.join(dict.fromkeys(' '.join(str(data.get(k) or '') for k in (0x010F, 0x0110)).replace('\0', '').split()))[:80]
            for raw in (more.get(0x9003), more.get(0x9004), data.get(0x0132)):
                with contextlib.suppress(ValueError, TypeError):
                    at = datetime.strptime(str(raw).strip('\0 ')[:19], '%Y:%m:%d %H:%M:%S').timestamp()
                    break
            gps = data.get_ifd(0x8825)
            with contextlib.suppress(KeyError, TypeError, ZeroDivisionError, ValueError, IndexError):
                turn = lambda v, ref, low: (float(v[0]) + float(v[1]) / 60 + float(v[2]) / 3600) * (-1 if ref == low else 1)
                lat, lon = turn(gps[2], gps[1], 'S'), turn(gps[4], gps[3], 'W')
                if not (-90 <= lat <= 90 and -180 <= lon <= 180) or lat == lon == 0:
                    lat = lon = None
    except Exception:                                    # un formato que PIL no abre: lo mide Qt, sin datos
        from PyQt6.QtGui import QImageReader
        size = QImageReader(str(path)).size()
        w, h = max(0, size.width()), max(0, size.height())
    return at, w, h, lat, lon, camera


def _movie(path):
    data = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_format', '-show_streams', '-of', 'json', str(path)], capture_output=True, text=True, timeout=15).stdout or '{}')
    s = next((s for s in data.get('streams', []) if s.get('codec_type') == 'video'), {})
    at = None
    with contextlib.suppress(ValueError):
        at = datetime.fromisoformat(str((data.get('format', {}).get('tags') or {}).get('creation_time', '')).replace('Z', '+00:00')).timestamp()
    w, h = int(s.get('width') or 0), int(s.get('height') or 0)
    turned = any(abs(int(float(x.get('rotation') or 0))) in (90, 270) for x in s.get('side_data_list') or [])
    return at if at and at > 86400 * 365 else None, *((h, w) if turned else (w, h)), None, None, ''


def named_date(name):
    """IMG_20240812_183000.jpg, 2024-08-12 18.30.00.png, WhatsApp IMG-20240812-WA0001…"""
    m = re.search(r'(?<!\d)(20\d\d|19[89]\d)[-_.]?(0[1-9]|1[0-2])[-_.]?([0-2]\d|3[01])(?:[ _T.-]+(?:a las )?([01]\d|2[0-3])[-_.:h]?([0-5]\d)[-_.:]?([0-5]\d)?)?', name)
    if m:
        with contextlib.suppress(ValueError):
            return datetime(int(m[1]), int(m[2]), int(m[3]), int(m[4] or 12), int(m[5] or 0), int(m[6] or 0)).timestamp()
    return None


def _look(path):
    path = Path(path)
    video = path.suffix.lower() in MOVES
    at, w, h, lat, lon, camera = _movie(path) if video else _exif(path)
    stat = path.stat()
    return {'ruta': str(path), 'nombre': path.name, 'mtime': stat.st_mtime, 'at': at or named_date(path.name) or stat.st_mtime, 'ancho': w, 'alto': h, 'lat': lat, 'lon': lon, 'camara': camera, 'video': int(video), 'album': '' if path.parent == home() else path.parent.name}


def _words(r):
    from pedidos import plain
    d = datetime.fromtimestamp(r['at'])
    return plain(' '.join(str(x or '') for x in (r['nombre'], r['album'], r['texto'], r['leido'], r['camara'], MONTHS[d.month - 1], d.year, 'video' if r['video'] else 'foto')))


def _index(db, path):
    r = db.execute('SELECT * FROM fotos WHERE ruta=?', (str(path),)).fetchone()
    if r:
        db.execute('UPDATE fotos SET busca=? WHERE ruta=?', (_words(r), str(path)))


def scan(tell=lambda done, all_: None, stop=lambda: False):
    """Pone al día la colección. Devuelve cuántas ha cambiado."""
    with base() as db:
        have = {r['ruta']: r['mtime'] for r in db.execute('SELECT ruta, mtime FROM fotos')}
    found, roots = {}, folders()
    for root in roots:
        for at, dirs, names in os.walk(root):
            dirs[:] = [d for d in dirs if not d.startswith('.')]
            for n in names:
                if n.lower().endswith(STILL + MOVES) and not n.startswith('.'):
                    with contextlib.suppress(OSError):
                        found[os.path.join(at, n)] = os.stat(os.path.join(at, n)).st_mtime
    fresh, changed = [p for p, at in found.items() if have.get(p) != at], 0
    for k in range(0, len(fresh), 40):
        if stop():
            return changed
        rows = []
        for p in fresh[k:k + 40]:
            with contextlib.suppress(OSError, ValueError, subprocess.SubprocessError):
                rows.append(_look(p))
        with base() as db, db:
            for r in rows:
                db.execute('''INSERT INTO fotos(ruta,nombre,mtime,at,ancho,alto,lat,lon,camara,video,album) VALUES(:ruta,:nombre,:mtime,:at,:ancho,:alto,:lat,:lon,:camara,:video,:album)
                    ON CONFLICT(ruta) DO UPDATE SET mtime=excluded.mtime, ancho=excluded.ancho, alto=excluded.alto, leido=NULL''', r)
                _index(db, r['ruta'])
        changed += len(rows)
        tell(min(len(fresh), k + 40), len(fresh))
    gone = [p for p in have if p not in found and not os.path.exists(p)]
    if gone and all(r.is_dir() for r in roots):
        with base() as db, db:
            db.executemany('DELETE FROM fotos WHERE ruta=?', [(p,) for p in gone])
    return changed + len(gone)


def read_letters(most=6):
    """Lee las letras de las capturas y las imágenes que no son de cámara, de pocas en pocas. Devuelve cuántas quedan."""
    with base() as db:
        rows = db.execute("SELECT ruta FROM fotos WHERE leido IS NULL AND video=0 AND camara='' AND ancho*alto BETWEEN 20000 AND 40000000 ORDER BY at DESC").fetchall()
    for r in rows[:most]:
        text = ''
        with contextlib.suppress(OSError, subprocess.SubprocessError):
            text = subprocess.run(['nice', '-n', '15', 'tesseract', r['ruta'], '-', '-l', 'spa+eng', '--psm', '11'], capture_output=True, text=True, timeout=40, env={**os.environ, 'OMP_THREAD_LIMIT': '1'}).stdout
        words = ' '.join(w for w in text.split() if re.search(r'\w{2}', w))[:8000]
        with base() as db, db:
            db.execute('UPDATE fotos SET leido=? WHERE ruta=?', (words, r['ruta']))
            _index(db, r['ruta'])
    return max(0, len(rows) - most)


# ---------- pedir ----------
def everything(words='', album=None, liked=False, place=None, most=60000):
    from pedidos import plain
    sql, args = 'SELECT * FROM fotos WHERE 1', []
    want = plain(words).split()
    for w in want:
        sql += ' AND busca LIKE ?'
        args.append(f'%{w}%')
    if album is not None:
        sql, args = sql + ' AND album=?', [*args, album]
    if liked:
        sql += ' AND gusta=1'
    with base() as db:
        rows = [dict(r) for r in db.execute(sql + ' ORDER BY at DESC LIMIT ?', [*args, most])]
        if want:                                         # también por el nombre que le has puesto al sitio y por quien sale
            keys = [r['clave'] for r in db.execute('SELECT * FROM sitios') if all(w in plain(r['nombre']) for w in want)]
            seen = {r['ruta'] for r in rows}
            if keys and album is None and not liked:
                rows += [dict(r) for r in db.execute('SELECT * FROM fotos WHERE lat IS NOT NULL ORDER BY at DESC') if r['ruta'] not in seen and _key(r['lat'], r['lon']) in keys]
            import contactos_motor
            import lazos
            for who in contactos_motor.everyone(words)[:5] if contactos_motor.FILE.exists() else []:
                for t in lazos.de('persona', who['id']):
                    if t['clase'] == 'foto' and t['ref'] not in seen and (r := db.execute('SELECT * FROM fotos WHERE ruta=?', (t['ref'],)).fetchone()):
                        rows.append(dict(r))
            rows = sorted({r['ruta']: r for r in rows}.values(), key=lambda r: -r['at'])
    if place is not None:
        rows = [r for r in rows if r['lat'] is not None and _key(r['lat'], r['lon']) == place]
    return rows


def search(words, most=6):
    return [{**r, 'leido': r['leido'] or r['texto'] or ''} for r in everything(words, most=most * 3)[:most]]


def one(path):
    with base() as db:
        r = db.execute('SELECT * FROM fotos WHERE ruta=?', (str(path),)).fetchone()
    return dict(r) if r else None


def like(path, on):
    with base() as db, db:
        db.execute('UPDATE fotos SET gusta=? WHERE ruta=?', (int(on), str(path)))


def describe(path, text):
    with base() as db, db:
        db.execute('UPDATE fotos SET texto=? WHERE ruta=?', (' '.join(text.split())[:2000], str(path)))
        _index(db, path)


def albums():
    with base() as db:
        return [dict(r) for r in db.execute("SELECT album, COUNT(*) n, MAX(at) at, (SELECT ruta FROM fotos g WHERE g.album=f.album ORDER BY at DESC LIMIT 1) ruta FROM fotos f WHERE album<>'' GROUP BY album ORDER BY at DESC")]


def memories(day=None):
    """Este mismo día, otros años."""
    day = day or datetime.now()
    with base() as db:
        rows = db.execute("SELECT * FROM fotos WHERE strftime('%m-%d', at, 'unixepoch', 'localtime')=? AND camara<>'' OR strftime('%m-%d', at, 'unixepoch', 'localtime')=? AND album NOT LIKE 'Capturas%' ORDER BY at DESC", (day.strftime('%m-%d'),) * 2).fetchall()
    return [dict(r) for r in rows if datetime.fromtimestamp(r['at']).year < day.year]


# ---------- sitios ----------
def _key(lat, lon):
    """Cuadros de unos veinte kilómetros."""
    return f'{round(lat * 5)}:{round(lon * 5)}'


_zones = []


def near(lat, lon):
    """El país, con la tabla de zonas del sistema. Para el sitio exacto, el nombre se lo pones tú."""
    if not _zones:
        with contextlib.suppress(OSError):
            names = dict(x.split('\t')[:2] for x in Path('/usr/share/zoneinfo/iso3166.tab').read_text().splitlines() if x and x[0] != '#')
            for line in Path('/usr/share/zoneinfo/zone1970.tab').read_text().splitlines():
                if line and line[0] != '#':
                    codes, at, zone = line.split('\t')[:3]
                    a, b = re.findall(r'[+-]\d+', at)
                    turn = lambda s, n: (int(s[1:n]) + int(s[n:n + 2]) / 60) * (-1 if s[0] == '-' else 1)
                    _zones.append((turn(a, 3), turn(b, 4), zone.split('/')[-1].replace('_', ' '), names.get(codes[:2], '')))
    if not _zones:
        return ''
    import math
    far = lambda z: math.hypot(z[0] - lat, (z[1] - lon) * math.cos(math.radians(lat)))
    z = min(_zones, key=far)
    return f'Cerca de {z[2]}' if far(z) < .4 else f'A unos {round(far(z) * 111 / 50) * 50} km de {z[2]}'


def places():
    with base() as db:
        names, out = dict(db.execute('SELECT clave, nombre FROM sitios').fetchall()), {}
        for r in db.execute('SELECT ruta, lat, lon, at FROM fotos WHERE lat IS NOT NULL ORDER BY at DESC'):
            key = _key(r['lat'], r['lon'])
            row = out.setdefault(key, {'clave': key, 'nombre': names.get(key) or '', 'n': 0, 'ruta': r['ruta'], 'lat': r['lat'], 'lon': r['lon'], 'at': r['at']})
            row['n'] += 1
    for row in out.values():
        row['puesto'] = bool(row['nombre'])
        row['nombre'] = row['nombre'] or near(row['lat'], row['lon']) or 'Sin nombre'
    return sorted(out.values(), key=lambda r: -r['n'])


def name_place(key, name):
    with base() as db, db:
        db.execute('INSERT OR REPLACE INTO sitios VALUES(?,?)', (key, ' '.join(name.split())[:80])) if name.strip() else db.execute('DELETE FROM sitios WHERE clave=?', (key,))


def place_of(r):
    if r['lat'] is None:
        return ''
    with base() as db:
        got = db.execute('SELECT nombre FROM sitios WHERE clave=?', (_key(r['lat'], r['lon']),)).fetchone()
    return got[0] if got else near(r['lat'], r['lon'])


# ---------- miniaturas ----------
def thumb(r, side=360):
    """El archivo de la miniatura, o ''."""
    THUMBS.mkdir(parents=True, exist_ok=True)
    path = THUMBS / (hashlib.sha1(f"{r['ruta']}:{r['mtime']}".encode()).hexdigest()[:28] + '.jpg')
    if path.exists():
        return str(path) if path.stat().st_size else ''
    half = path.with_suffix(f'.{os.getpid()}.{threading.get_ident()}')
    done = False
    if r['video']:
        with contextlib.suppress(OSError, subprocess.SubprocessError):
            done = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', '0.5', '-i', r['ruta'], '-frames:v', '1', '-vf', f'scale=-2:{side}', '-f', 'mjpeg', str(half)], capture_output=True, timeout=20).returncode == 0
    else:
        from PyQt6.QtCore import QSize, Qt
        from PyQt6.QtGui import QImageReader
        reader = QImageReader(r['ruta'])
        reader.setAutoTransform(True)
        size = reader.size()
        if size.isValid() and max(size.width(), size.height()) > side * 2:       # no se lee entera para hacer una pequeña
            reader.setScaledSize(size.scaled(QSize(side * 2, side * 2), Qt.AspectRatioMode.KeepAspectRatio))
        image = reader.read()
        done = not image.isNull() and image.scaledToHeight(min(side, image.height()), Qt.TransformationMode.SmoothTransformation).save(str(half), 'JPG', 82)
    if not done or not half.exists():
        half.write_bytes(b'')
    half.replace(path)
    return str(path) if done else ''


# ---------- traer de Google ----------
def _side(names, name):
    """El .json que acompaña a esa foto en un archivo de Google Takeout, con todas sus rarezas."""
    stem, ext = os.path.splitext(name)
    bare = re.sub(r'-(edited|editado|modificado|bearbeitet|modifié)$', '', stem)
    m = re.fullmatch(r'(.*)(\(\d+\))', bare)
    core, copy = (m[1], m[2]) if m else (bare, '')
    for full in (core + ext, core):
        for more in ('.json', '.supplemental-metadata.json'):
            if (hit := f'{full}{copy}{more}') in names or (hit := full + more[:-5] + copy + '.json') in names:
                return hit
        long = f'{full}.supplemental-metadata'
        if hit := next((n for n in names if n.endswith(copy + '.json') and len(n) > 30 and long.startswith(n[:-5].removesuffix(copy)) and len(n[:-5].removesuffix(copy)) >= min(len(full), 40)), None):
            return hit                                   # Google corta los nombres largos
    return None


def bring_takeout(path, tell=lambda done, all_: None, stop=lambda: False):
    """Un .zip de Google Takeout o la carpeta ya abierta. Las copia a Imágenes/Google Fotos por años. Devuelve (nuevas, repetidas)."""
    path = Path(path)
    if path.is_dir():
        files = {str(p.relative_to(path)): p.stat().st_size for p in path.rglob('*') if p.is_file()}
        opened, close = (lambda n: open(path / n, 'rb')), lambda: None
    else:
        try:
            box = zipfile.ZipFile(path)
        except (zipfile.BadZipFile, OSError):
            raise ValueError('Ese archivo no se deja abrir. ¿Terminó de descargarse?') from None
        files = {i.filename: i.file_size for i in box.infolist() if not i.is_dir()}
        opened, close = box.open, box.close
    try:
        media = [n for n in files if n.lower().endswith(STILL + MOVES)]
        if not media:
            raise ValueError('Ahí no hay fotos.')
        need = sum(files[n] for n in media)
        if shutil.disk_usage(home()).free < need + 1_000_000_000:
            raise ValueError(f'No caben: hacen falta {need / 1e9:.1f} GB libres.')
        beside = {}
        for n in files:
            beside.setdefault(os.path.dirname(n), set()).add(os.path.basename(n))
        new = again = 0
        for k, n in enumerate(media):
            if stop():
                break
            name, where = os.path.basename(n), os.path.dirname(n)
            info, side = {}, _side(beside[where], name)
            if side:
                with contextlib.suppress(ValueError, OSError, KeyError), opened(f'{where}/{side}' if where else side) as f:
                    info = json.loads(f.read(2_000_000))
            info = info if isinstance(info, dict) else {}
            stamp = 0.0
            with contextlib.suppress(KeyError, TypeError, ValueError):
                stamp = float(info['photoTakenTime']['timestamp'])
            stamp = stamp or named_date(name) or 0
            with opened(n) as f:
                fresh = _place(f, name, stamp, _album(os.path.basename(where)), info, f'takeout:{name}:{files[n]}:{int(stamp)}')
            new, again = new + fresh, again + (not fresh)
            if k % 10 == 0:
                tell(k + 1, len(media))
        return new, again
    finally:
        close()


def _album(name):
    return '' if re.fullmatch(r'(?i)(photos from|fotos de|fotos del|photos de) \d{4}|google (photos|fotos)|takeout|', name) else name[:80]


def _place(stream, name, stamp, album, info, ident):
    """Deja una foto traída en su año. False si ya estaba."""
    with base() as db:
        old = db.execute('SELECT ruta FROM traidas WHERE ident=?', (ident,)).fetchone()
    if old and os.path.exists(old[0]):
        if album:
            with base() as db, db:
                db.execute("UPDATE fotos SET album=? WHERE ruta=? AND (album='' OR album GLOB '[12][0-9][0-9][0-9]')", (album, old[0]))
                _index(db, old[0])
        return False
    year = str(datetime.fromtimestamp(stamp).year) if stamp else 'Sin fecha'
    box = google_folder() / year
    box.mkdir(parents=True, exist_ok=True)
    clean = re.sub(r'[\x00-\x1f/\\]', '_', name).lstrip('.')[-150:] or 'foto.jpg'
    path, k = box / clean, 2
    while path.exists():
        path, k = box / f'{Path(clean).stem} ({k}){Path(clean).suffix}', k + 1
    half = path.with_name(f'.{path.name}.traer')
    try:
        with open(half, 'xb') as out:
            shutil.copyfileobj(stream, out, 1 << 20)
        half.replace(path)
    finally:
        half.unlink(missing_ok=True)
    if stamp:
        os.utime(path, (stamp, stamp))
    r = _look(path)
    r['at'] = stamp or r['at']
    geo = info.get('geoData') or {}
    if r['lat'] is None and geo.get('latitude') and geo.get('longitude'):
        r['lat'], r['lon'] = float(geo['latitude']), float(geo['longitude'])
    with base() as db, db:
        db.execute('INSERT OR REPLACE INTO fotos(ruta,nombre,mtime,at,ancho,alto,lat,lon,camara,video,album,texto,gusta) VALUES(:ruta,:nombre,:mtime,:at,:ancho,:alto,:lat,:lon,:camara,:video,:album,:texto,:gusta)',
                   {**r, 'album': album or year, 'texto': ' '.join([str(info.get('description') or ''), *(str(p.get('name') or '') for p in info.get('people') or [] if isinstance(p, dict))]).strip()[:2000], 'gusta': int(bool(info.get('favorited')))})
        db.execute('INSERT OR REPLACE INTO traidas VALUES(?,?)', (ident, str(path)))
        _index(db, path)
    return True


def takeouts():
    """Los archivos de Takeout que ya estén en Descargas."""
    box = next((p for p in (HOME / 'Descargas', HOME / 'Downloads') if p.is_dir()), None)
    return sorted(p for p in box.iterdir() if re.fullmatch(r'(?i)takeout-.*\.zip', p.name)) if box else []


def when(at):
    d = datetime.fromtimestamp(at)
    return f'{d.day} de {MONTHS[d.month - 1]} de {d.year}, {d:%H:%M}'


def utc(text):
    with contextlib.suppress(ValueError):
        return datetime.fromisoformat(text.replace('Z', '+00:00')).astimezone(timezone.utc).timestamp()
    return 0.0


if __name__ == '__main__':
    t = time.time()
    print(scan(), 'cambios en', round(time.time() - t, 1), 's')
