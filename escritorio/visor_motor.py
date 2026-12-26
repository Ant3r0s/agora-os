"""Lo que el Visor hace sin ventana: saber qué es cada archivo, leer documentos y mirar dentro de los comprimidos."""
import csv
import hashlib
import html
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import archivos_motor as motor

CACHE = Path.home() / '.cache/nimbo/visor'
KINDS = {
    'foto': 'png jpg jpeg jpe gif webp bmp svg svgz tif tiff ico avif heic heif jxl ppm pgm pbm xpm tga psd qoi',
    'pdf': 'pdf',
    'video': 'mp4 mkv webm mov avi m4v mpg mpeg ogv ts m2ts wmv flv 3gp',
    'musica': 'mp3 ogg oga opus flac wav m4a aac wma aiff aif mka',
    'tabla': 'xlsx xlsm csv tsv',
    'texto': 'docx',
    'oficina': 'doc odt rtf ods xls pptx ppt odp odg',
    'zip': 'zip 7z rar tar tgz gz xz bz2 zst tbz2 txz jar cbz',
}
BY_END = {e: k for k, row in KINDS.items() for e in row.split()}
OFFICE = ('tabla', 'texto', 'oficina')


def kind(path):
    return BY_END.get(Path(path).suffix.lower().lstrip('.'), '')


def neighbours(path):
    """Los de su misma clase en la carpeta, en orden."""
    mine, folder = kind(path), Path(path).parent
    try:
        rows = [e.path for e in os.scandir(folder) if not e.name.startswith('.') and kind(e.name) == mine and e.is_file()]
    except OSError:
        rows = []
    return sorted({*rows, str(path)}, key=lambda p: motor.natural(Path(p).name))


# ---------- documentos ----------
def docx_html(path):
    """El texto de un Word, con sus títulos, listas y tablas."""
    import docx
    from docx.table import Table
    from docx.text.paragraph import Paragraph
    doc, out = docx.Document(path), []

    def runs(par):
        text = ''
        for r in par.runs:
            t = html.escape(r.text).replace('\n', '<br>')
            for flag, tag in ((r.bold, 'b'), (r.italic, 'i'), (r.underline, 'u')):
                t = f'<{tag}>{t}</{tag}>' if flag and t else t
            text += t
        return text or html.escape(par.text)
    for item in doc.element.body.iterchildren():
        if item.tag.endswith('}p'):
            par = Paragraph(item, doc)
            name = (par.style.name or '').lower() if par.style else ''
            level = re.search(r'(?:heading|título|titulo)\s*(\d)', name)
            text = runs(par)
            if level or name == 'title':
                n = min(4, int(level[1])) if level else 1
                out.append(f'<h{n}>{text}</h{n}>')
            elif 'list' in name or 'lista' in name:
                out.append(f'<p style="margin-left:22px">•&nbsp; {text}</p>')
            else:
                out.append(f'<p>{text or "&nbsp;"}</p>')
        elif item.tag.endswith('}tbl'):
            rows = ''.join('<tr>' + ''.join(f'<td>{html.escape(c.text)}</td>' for c in r.cells) + '</tr>' for r in Table(item, doc).rows)
            out.append(f'<table border="1" cellspacing="0" cellpadding="6">{rows}</table>')
        if len(out) > 6000:
            out.append('<p><i>Sigue. Ábrelo en LibreOffice para verlo entero.</i></p>')
            break
    return ''.join(out)


def _said(v):
    import datetime
    if v is None:
        return ''
    if isinstance(v, datetime.datetime):
        return v.strftime('%d/%m/%Y' if not (v.hour or v.minute) else '%d/%m/%Y %H:%M')
    return f'{v:g}' if isinstance(v, float) else str(v)


def sheets(path, most=3000, wide=60):
    """[(nombre, filas, si está entera)]"""
    path = Path(path)
    if path.suffix.lower() in ('.csv', '.tsv'):
        raw = path.read_bytes()[:12_000_000]
        for code in ('utf-8-sig', 'cp1252', 'latin-1'):
            try:
                text = raw.decode(code)
                break
            except UnicodeDecodeError:
                continue
        try:
            look = csv.Sniffer().sniff(text[:6000], ',;\t|')
        except csv.Error:
            look = csv.excel_tab if path.suffix.lower() == '.tsv' else csv.excel
        rows = []
        for row in csv.reader(text.splitlines(), look):
            rows.append(row[:wide])
            if len(rows) >= most:
                return [(path.stem, rows, False)]
        return [(path.stem, rows, True)]
    import openpyxl
    book, out = openpyxl.load_workbook(path, read_only=True, data_only=True), []
    for ws in book.worksheets[:30]:
        rows, whole = [], True
        for row in ws.iter_rows(max_col=wide, values_only=True):
            rows.append([_said(v) for v in row])
            if len(rows) >= most:
                whole = False
                break
        while rows and not any(rows[-1]):
            rows.pop()
        used = max([k + 1 for r in rows for k, v in enumerate(r) if v] or [0])
        out.append((ws.title, [r[:used] for r in rows], whole))
    book.close()
    return out


def as_pdf(path):
    """El documento como se imprimiría. LibreOffice lo convierte con un perfil aparte, sin tocar el tuyo."""
    path = Path(path)
    info = path.stat()
    mark = hashlib.sha256(f'{path}|{info.st_mtime_ns}|{info.st_size}'.encode()).hexdigest()[:24]
    done = CACHE / f'{mark}.pdf'
    if done.is_file():
        return str(done)
    CACHE.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.TemporaryDirectory(prefix='nimbo-', dir=CACHE) as box:
        subprocess.run(['soffice', f'-env:UserInstallation=file://{CACHE}/perfil', '--headless', '--norestore', '--convert-to', 'pdf', '--outdir', box, str(path)], capture_output=True, stdin=subprocess.DEVNULL, timeout=150)
        made = next(Path(box).glob('*.pdf'), None)
        if not made:
            raise ValueError('LibreOffice no ha podido prepararlo.')
        shutil.move(made, done)
    for old in sorted(CACHE.glob('*.pdf'), key=lambda p: p.stat().st_mtime)[:-20]:
        old.unlink(missing_ok=True)
    return str(done)


# ---------- comprimidos ----------
def listing(path):
    """[(ruta, tamaño, es carpeta)] de lo que hay dentro."""
    done = subprocess.run(['7z', 'l', '-slt', '-ba', '-p-', '--', str(path)], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60, errors='replace')
    rows, now = [], {}
    if done.returncode == 0 and (Path(path).suffix.lower() not in ('.tgz', '.gz', '.xz', '.bz2', '.zst', '.tbz2', '.txz')):
        for line in [*done.stdout.splitlines(), '']:
            key, sep, value = line.partition(' = ')
            if sep:
                now[key] = value
            elif not line.strip() and now.get('Path'):
                rows.append((now['Path'], int(now.get('Size') or 0), now.get('Folder') == '+' or now.get('Attributes', '').startswith('D')))
                now = {}
        return rows
    done = subprocess.run(['bsdtar', '-tvf', str(path)], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60, errors='replace')
    if done.returncode:
        if Path(path).suffix.lower() in ('.gz', '.xz', '.bz2', '.zst'):
            return [(Path(path).stem, 0, False)]         # un solo archivo comprimido, sin lista
        raise ValueError('Está dañado, tiene contraseña o no es de un tipo conocido.')
    for line in done.stdout.splitlines():
        part = line.split(None, 8)
        if len(part) == 9:
            rows.append((part[8].split(' -> ')[0].rstrip('/').removeprefix('./'), int(part[4]) if part[4].isdigit() else 0, line[0] == 'd'))
    return [r for r in rows if r[0] and r[0] != '.']


def pull(path, names, folder):
    """Saca solo eso (y lo que cuelgue de ello) a la carpeta. Pasa por una carpeta aparte: nada puede salirse."""
    path, folder = Path(path), Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    half, made = Path(tempfile.mkdtemp(prefix='.agora-', suffix='.parte', dir=folder)), []
    try:
        if path.suffix.lower() in ('.gz', '.xz', '.bz2', '.zst') and names == [path.stem]:
            subprocess.run(['7z', 'e', '-y', '-bd', f'-o{half}', '--', str(path)], capture_output=True, stdin=subprocess.DEVNULL, timeout=1800, check=False)
        else:
            tar = subprocess.run(['bsdtar', '-tf', str(path)], capture_output=True, stdin=subprocess.DEVNULL, timeout=60).returncode == 0
            order = half.with_suffix('.lista')
            try:
                if tar:                                  # los nombres van como texto, no como comodines
                    order.write_text('\n'.join(re.sub(r'([\\*?\[\]])', r'\\\1', n) for n in names) + '\n')
                    said = subprocess.run(['bsdtar', '-x', '--no-same-owner', '-f', str(path), '-C', str(half), '-T', str(order)], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=1800)
                else:
                    order.write_text('\n'.join(names) + '\n')
                    said = subprocess.run(['7z', 'x', '-y', '-p-', '-bd', '-spd', f'-o{half}', str(path), f'-i@{order}'], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=1800)
            finally:
                order.unlink(missing_ok=True)
            if said.returncode and not any(half.rglob('*')):
                low = (said.stderr + said.stdout).lower()
                raise ValueError('Tiene contraseña.' if 'password' in low or 'passphrase' in low or 'encrypt' in low else 'No se ha podido sacar.')
        for found in half.rglob('*'):
            if found.is_symlink() and not motor.inside(found.parent / os.readlink(found), half):
                found.unlink()
        for name in names if len(names) < 400 else [p.name for p in half.iterdir()]:
            source = half / name
            if source.exists() and motor.inside(source, half):
                target = motor.free_name(folder / Path(name).name)
                motor.rename(source, target)
                made.append(str(target))
        if not made:                                     # el nombre de dentro no era el que decía la lista
            for source in half.iterdir():
                target = motor.free_name(folder / source.name)
                motor.rename(source, target)
                made.append(str(target))
    finally:
        shutil.rmtree(half, ignore_errors=True)
    if not made:
        raise ValueError('No se ha podido sacar.')
    motor.write_down(f'Sacar de «{path.name}»', [['crear', '', p] for p in made])
    return made


def look_inside(path, name):
    """Un archivo de dentro, sacado a la caché solo para mirarlo."""
    CACHE.mkdir(parents=True, exist_ok=True, mode=0o700)
    for old in CACHE.glob('dentro-*'):
        if old.stat().st_mtime < __import__('time').time() - 86400:
            shutil.rmtree(old, ignore_errors=True)
    return pull(path, [name], tempfile.mkdtemp(prefix='dentro-', dir=CACHE))[0]
