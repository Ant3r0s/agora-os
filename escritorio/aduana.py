"""La aduana: mira un archivo antes de que lo envíes. Todo pasa en este PC y el original no se toca nunca."""
import html
import json
import re
import shutil
import subprocess
import zipfile
from pathlib import Path

PHOTO, VIDEO = ('.jpg', '.jpeg', '.png', '.webp', '.tif', '.tiff', '.heic'), ('.mp4', '.mov', '.m4v', '.mkv')
OFFICE, OPEN = ('.docx', '.xlsx', '.pptx'), ('.odt', '.ods', '.odp')
TEXT, PIECE = 2_000_000, 12_000_000
SECRETS = re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----|\bAKIA[0-9A-Z]{16}\b|\bgh[pousr]_[A-Za-z0-9]{30,}\b|\bsk-[A-Za-z0-9_-]{20,}\b|\bxox[bap]-[A-Za-z0-9-]{20,}\b|\b\d{8,10}:AA[A-Za-z0-9_-]{30,}\b'
                     r'|(?i:(?:contraseña|password|passwd|clave|secret|api[_-]?key|token)\s*[:=]\s*["\']?([^\s"\'<>]{6,}))')


def _run(*args, seconds=20):
    try:
        return subprocess.run(args, capture_output=True, text=True, errors='replace', timeout=seconds).stdout
    except (OSError, subprocess.SubprocessError):
        return ''


def mask(text):
    """Lo justo para reconocerlo sin volver a enseñarlo entero."""
    text = ' '.join(text.split())
    if '@' in text:
        who, _, where = text.partition('@')
        return who[:2] + '…@' + where
    return text[:2] + '…' + text[-2:] if len(text) > 6 else '…'


def dni(text):
    text = re.sub(r'[\s.-]', '', text.upper())
    number = {'X': '0', 'Y': '1', 'Z': '2'}.get(text[0], text[0]) + text[1:-1]
    return number.isdigit() and 'TRWAGMYFPDXBNJZSQVHLCKE'[int(number) % 23] == text[-1]


def iban(text):
    text = re.sub(r'\s', '', text.upper())
    if not 15 <= len(text) <= 34 or text.startswith('ES') and len(text) != 24:
        return False
    return int(''.join(str(int(c, 36)) for c in text[4:] + text[:4])) % 97 == 1


def card(text):
    digits = [int(c) for c in re.sub(r'\D', '', text)]
    if not 13 <= len(digits) <= 19 or len(set(digits)) < 2:
        return False
    return sum(d if k % 2 == 0 else sum(divmod(d * 2, 10)) for k, d in enumerate(reversed(digits))) % 10 == 0


KINDS = (('Contraseñas o llaves', True, SECRETS, None),
         ('Número de cuenta (IBAN)', True, re.compile(r'\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,4})?\b'), iban),
         ('Tarjeta', True, re.compile(r'(?<![\d.,])\d(?:[ -]?\d){12,18}(?!\d|[.,]\d)'), card),
         ('DNI o NIE', True, re.compile(r'\b(?:\d{1,2}\.?\d{3}\.?\d{3}|[XYZxyz][ -]?\d{7})[ -]?[A-Za-z]\b'), dni),
         ('Correos', False, re.compile(r'\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b'), None),
         ('Teléfonos', False, re.compile(r'(?<![\d.,/-])(?:\+34[ .-]?|0034[ .-]?)?[6789]\d{2}(?:[ .-]?\d{3}){2}(?!\d|[.,/-]\d)|(?<!\d)\+\d{1,3}(?:[ .-]?\d{2,4}){3,4}(?!\d)'), None))


def search(text):
    """Los datos delicados de un texto: [{'que', 'muestra', 'grave'}]."""
    found, taken = [], []
    for name, serious, pattern, check in KINDS:
        hits = []
        for m in pattern.finditer(text):
            value = m[0]
            if check and not check(value) or any(a < m.end() and m.start() < b for a, b in taken):
                continue
            taken.append(m.span())
            shown = mask(m[1] if m.lastindex and m[1] else value)
            if shown not in hits:
                hits.append(shown)
        if hits:
            found.append({'que': name, 'muestra': ', '.join(hits[:4]) + (f' y {len(hits) - 4} más' if len(hits) > 4 else ''), 'grave': serious})
    return found


def _note(what, shown, serious=False):
    return {'que': what, 'muestra': str(shown)[:200], 'grave': serious}


def photo(path):
    from PIL import Image
    rows = []
    with Image.open(path) as image:
        exif = image.getexif()
        gps = exif.get_ifd(0x8825)
        try:
            place = [round(float(d) + float(m) / 60 + float(s) / 3600, 2) * (-1 if gps.get(ref) in ('S', 'W') else 1) for (d, m, s), ref in ((gps[2], 1), (gps[4], 3))]
            rows.append(_note('Dónde se hizo la foto', f'Cerca de {place[0]}, {place[1]}. Quien la reciba puede ver el punto exacto', True))
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            if gps:
                rows.append(_note('Datos de posición', 'La foto lleva información del GPS', True))
        model = ' '.join(str(exif.get(k, '')).strip('\0 ') for k in (0x010F, 0x0110)).strip()
        when = str(exif.get_ifd(0x8769).get(0x9003) or exif.get(0x0132) or '')[:10].replace(':', '/')
        if model or when:
            rows.append(_note('Cámara y fecha', ', '.join(filter(None, (model, when)))))
        if exif.get(0x013B) or exif.get(0x8298):
            rows.append(_note('Autor', exif.get(0x013B) or exif.get(0x8298)))
        for key in ('parameters', 'prompt', 'Comment', 'Description'):
            if image.info.get(key) and image.format == 'PNG':
                rows.append(_note('Texto escondido en la imagen', str(image.info[key])[:80]))
                break
    return rows


def film(path):
    try:
        tags = {k.lower(): v for k, v in json.loads(_run('ffprobe', '-v', 'error', '-show_entries', 'format_tags', '-of', 'json', str(path)) or '{}').get('format', {}).get('tags', {}).items()}
    except ValueError:
        tags = {}
    where = next((v for k, v in tags.items() if 'location' in k), '')
    model = tags.get('com.apple.quicktime.model') or tags.get('com.android.model', '')
    return ([_note('Dónde se grabó', 'El vídeo lleva el punto exacto', True)] if where else []) + ([_note('Con qué se grabó', model)] if model else [])


def _part(pack, name):
    """Un trozo del documento, con tope: un zip pequeño puede esconder uno enorme."""
    try:
        with pack.open(name) as file:
            return file.read(PIECE).decode(errors='replace')
    except (KeyError, RuntimeError, zipfile.BadZipFile):
        return ''


def _plain(xml):
    return html.unescape(re.sub(r'<[^>]+>', '', re.sub(r'</(?:w:p|a:p|text:p|text:h|si|row|w:tc)>', '\n', xml)))


def office(path):
    rows = []
    with zipfile.ZipFile(path) as pack:
        names = pack.namelist()
        core = _part(pack, 'docProps/core.xml') + _part(pack, 'meta.xml')
        people = list(dict.fromkeys(filter(None, (html.unescape(x).strip() for x in re.findall(r'<(?:dc:creator|cp:lastModifiedBy|meta:initial-creator)[^>]*>([^<]*)<', core)))))
        if people:
            rows.append(_note('Quién lo escribió', ', '.join(people[:4])))
        body = ''.join(_part(pack, n) for n in names if n in ('word/document.xml', 'content.xml', 'xl/sharedStrings.xml') or re.fullmatch(r'ppt/slides/slide\d+\.xml', n))
        notes = [n for n in names if re.search(r'(?:^word/comments\.xml|/comments?\d*\.xml|threadedComments?/)', n)]
        count = sum(len(re.findall(r'<(?:w:comment|comment|p:cm|threadedComment)[ >]', _part(pack, n))) for n in notes) + body.count('<office:annotation ')
        if count:
            rows.append(_note('Comentarios olvidados', f"{count} {'comentario' if count == 1 else 'comentarios'} dentro del documento", True))
        edits = len(re.findall(r'<w:(?:ins|del) ', body)) + body.count('<text:changed-region')
        if edits:
            rows.append(_note('Cambios sin aceptar', 'Se puede ver lo que borraste y lo que añadiste', True))
        hidden = re.findall(r'<sheet [^>]*name="([^"]+)"[^>]*state="(?:hidden|veryHidden)"', _part(pack, 'xl/workbook.xml'))
        if hidden:
            rows.append(_note('Hojas ocultas', ', '.join(map(html.unescape, hidden[:4])), True))
        if any(re.search(r'[^\d\s]', re.sub(r'<a:fld.*?</a:fld>|<[^>]+>', '', _part(pack, n))) for n in names if re.fullmatch(r'ppt/notesSlides/notesSlide\d+\.xml', n)):
            rows.append(_note('Notas del orador', 'La presentación lleva tus notas'))
    return rows + search(_plain(body)[:TEXT])


def paper(path):
    rows, info = [], _run('pdfinfo', str(path))
    who = re.search(r'^Author:\s+(.+)$', info, re.M)
    if who:
        rows.append(_note('Quién lo escribió', who[1]))
    text = _run('pdftotext', '-l', '60', str(path), '-')[:TEXT]
    if info and not text.strip():
        rows.append(_note('Sin texto que leer', 'Es una imagen escaneada: míralo tú, la aduana no puede leerla'))
    return rows + search(text)


def inspect(path):
    """Qué lleva dentro. {'path', 'nombre', 'rows', 'limpia': si se puede hacer copia limpia, 'mirado'}."""
    path = Path(path)
    if not path.is_file():
        raise ValueError('Ese archivo ya no está')
    end, rows, seen = path.suffix.lower(), [], True
    try:
        if end in PHOTO:
            rows = photo(path)
        elif end in VIDEO:
            rows = film(path)
        elif end in OFFICE + OPEN:
            rows = office(path)
        elif end == '.pdf':
            rows = paper(path)
        else:
            with open(path, 'rb') as file:
                data = file.read(TEXT)
            seen = b'\0' not in data[:4000]
            rows = search(data.decode(errors='replace')) if seen else []
    except (OSError, ValueError, SyntaxError, zipfile.BadZipFile) as error:
        print('Ágora: aduana', type(error).__name__, flush=True)
        seen = False
    if path.name.startswith('.env') or re.match(r'id_(?:rsa|ed25519|ecdsa)$', path.name) or end in ('.pem', '.key', '.kdbx'):
        rows.insert(0, _note('Es un archivo de llaves', 'No se lo mandes a nadie', True))
    can = end in ('.jpg', '.jpeg', '.png', '.webp') + VIDEO[:3] + OFFICE and any(r['que'] in CLEANS for r in rows)
    return {'path': str(path), 'nombre': path.name, 'rows': sorted(rows, key=lambda r: not r['grave']), 'limpia': can, 'mirado': seen}


CLEANS = ('Dónde se hizo la foto', 'Datos de posición', 'Cámara y fecha', 'Autor', 'Texto escondido en la imagen', 'Dónde se grabó', 'Con qué se grabó', 'Quién lo escribió')


def clean(path):
    """Una copia sin rastro al lado del original. Quita etiquetas, no lo que pone dentro."""
    path = Path(path)
    end = path.suffix.lower()
    target, k = path.with_name(f'{path.stem} (limpia){path.suffix}'), 2
    while target.exists():
        target, k = path.with_name(f'{path.stem} (limpia {k}){path.suffix}'), k + 1
    try:
        if end in PHOTO:
            from PIL import Image, ImageOps
            with Image.open(path) as image:
                turned = image.getexif().get(0x0112, 1) != 1
                how = {'icc_profile': image.info.get('icc_profile')}
                if image.format == 'JPEG' and not turned:
                    image.info.pop('comment', None)
                    image.save(target, 'JPEG', quality='keep', exif=b'', **how)
                else:
                    kind = image.format
                    image = ImageOps.exif_transpose(image)
                    fresh = Image.frombytes(image.mode, image.size, image.tobytes())
                    if image.mode == 'P':
                        fresh.putpalette(image.getpalette())
                        if 'transparency' in image.info:
                            how['transparency'] = image.info['transparency']
                    fresh.save(target, kind, **({'quality': 95} if kind != 'PNG' else {}), **how)
        elif end in VIDEO:
            subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', str(path), '-map', '0:v', '-map', '0:a?', '-map_metadata', '-1', '-c', 'copy', str(target)], check=True, capture_output=True, timeout=300)
        elif end in OFFICE:
            with zipfile.ZipFile(path) as old, zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as new:
                for item in old.infolist():
                    if item.filename in ('docProps/core.xml', 'docProps/app.xml'):
                        text = re.sub(r'(<(dc:creator|cp:lastModifiedBy|Company|Manager)[^>]*>)[^<]*(</\2>)', r'\1\3', old.read(item).decode(errors='replace'))
                        new.writestr(item, text.encode())
                    else:
                        with old.open(item) as a, new.open(item, 'w', force_zip64=item.file_size > 2**31) as b:
                            shutil.copyfileobj(a, b)
        else:
            raise ValueError('De este tipo no sé hacer copia limpia')
    except Exception as error:
        target.unlink(missing_ok=True)
        raise ValueError(str(error) if isinstance(error, ValueError) else 'No he podido hacer la copia limpia') from None
    return str(target)
