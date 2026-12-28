"""Convertir archivos en este PC, sin subirlos a ninguna web. El original no se toca y nada se pisa."""
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

VIDEO, SOUND = {'.mp4', '.mkv', '.webm', '.mov', '.avi', '.m4v', '.wmv', '.flv', '.ts'}, {'.mp3', '.wav', '.ogg', '.opus', '.flac', '.m4a', '.aac', '.wma'}
PHOTO = {'.jpg', '.jpeg', '.png', '.webp', '.bmp', '.gif', '.tif', '.tiff', '.avif', '.heic', '.svg'}
PAPER = {'.doc', '.docx', '.odt', '.rtf', '.txt', '.xls', '.xlsx', '.ods', '.csv', '.ppt', '.pptx', '.odp'}
JOBS = {'jpg': ('Foto JPG', PHOTO, '.jpg'), 'png': ('Foto PNG', PHOTO, '.png'), 'webp': ('Foto WebP para web', PHOTO, '.webp'), 'chica': ('Foto pequeña (1600 px)', PHOTO, '.jpg'), 'pdf': ('Un PDF con las fotos', PHOTO, '.pdf'),
        'mp4': ('Vídeo MP4 ligero', VIDEO, '.mp4'), 'movil': ('Vídeo para WhatsApp (720p)', VIDEO, '.mp4'), 'gif': ('GIF (primeros 12 s)', VIDEO, '.gif'), 'mp3': ('Solo el audio, MP3', VIDEO | SOUND, '.mp3'), 'wav': ('Audio WAV', VIDEO | SOUND, '.wav'),
        'papel': ('Documento a PDF', PAPER, '.pdf'), 'paginas': ('Las páginas en fotos', {'.pdf'}, ''), 'texto': ('El texto de un PDF', {'.pdf'}, '.txt')}
SHORT = {'jpg': 'JPG', 'png': 'PNG', 'webp': 'WebP, para webs', 'chica': 'JPG pequeño, para mandar', 'pdf': 'PDF', 'mp4': 'MP4 ligero', 'movil': 'MP4 para WhatsApp', 'gif': 'GIF, los primeros 12 segundos',
         'mp3': 'MP3, solo el sonido', 'wav': 'WAV', 'papel': 'PDF', 'paginas': 'Fotos, una por página', 'texto': 'Texto'}
ARGS = {'mp4': ['-c:v', 'libx264', '-crf', '24', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', '-vf', 'scale=trunc(iw/2)*2:trunc(ih/2)*2', '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart'],
        'movil': ['-c:v', 'libx264', '-crf', '28', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', '-vf', "scale='trunc(min(1280,iw)/2)*2':-2", '-c:a', 'aac', '-b:a', '96k', '-movflags', '+faststart'],
        'gif': ['-t', '12', '-vf', 'fps=12,scale=480:-1:flags=lanczos,split[a][b];[a]palettegen[p];[b][p]paletteuse'], 'mp3': ['-vn', '-c:a', 'libmp3lame', '-q:a', '3'], 'wav': ['-vn', '-c:a', 'pcm_s16le']}


def fits(paths):
    """Qué se puede hacer con todos esos archivos."""
    kinds = {Path(p).suffix.lower() for p in paths}
    return [k for k, (_, ok, _) in JOBS.items() if kinds and kinds <= ok]


def offers(paths):
    """[(clave, a qué)] para un menú: lo que se puede y sirve de algo. Un MP3 no se ofrece pasar a MP3."""
    ends = {{'.jpeg': '.jpg'}.get(s, s) for s in (Path(p).suffix.lower() for p in paths)}
    need = {'papel': 'soffice', 'paginas': 'pdftoppm', 'texto': 'pdftotext'}
    rows = [k for k in fits(paths) if not (k in ('jpg', 'png', 'webp', 'mp3', 'wav') and ends == {JOBS[k][2]}) and shutil.which(need.get(k, 'ffmpeg' if JOBS[k][1] & (VIDEO | SOUND) else 'true'))]
    return [(k, 'Un PDF con todas' if k == 'pdf' and len(paths) > 1 else SHORT[k]) for k in rows]


def free(path):
    """El primer nombre libre."""
    for n in range(1, 1000):
        out = path if n == 1 else path.with_name(f'{path.stem} {n}{path.suffix}')
        if not out.exists():
            return out
    raise RuntimeError('Demasiadas copias con ese nombre')


def picture(path, most=0):
    from PyQt6.QtCore import QSize, Qt
    from PyQt6.QtGui import QImageReader
    QImageReader.setAllocationLimit(512)
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)
    if Path(path).suffix.lower() == '.svg' and reader.size().isValid():
        reader.setScaledSize(reader.size().scaled(QSize(2000, 2000), Qt.AspectRatioMode.KeepAspectRatio))
    image = reader.read()
    if image.isNull():
        raise RuntimeError('No sé leer ' + Path(path).name)
    if most and max(image.width(), image.height()) > most:
        image = image.scaled(most, most, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    return image


def flat(image):
    """Sobre blanco: el JPG no tiene transparencia y saldría negra."""
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QImage, QPainter
    page = QImage(image.size(), QImage.Format.Format_RGB32)
    page.fill(Qt.GlobalColor.white)
    p = QPainter(page)
    p.drawImage(0, 0, image)
    p.end()
    return page


def make_pdf(paths, target):
    from PyQt6.QtCore import QMarginsF, QRect
    from PyQt6.QtGui import QPageSize, QPainter, QPdfWriter
    writer = QPdfWriter(str(target))
    writer.setResolution(200)
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setPageMargins(QMarginsF(8, 8, 8, 8))
    p = None
    for path in paths:
        image = flat(picture(path, 2400))
        if p is None:
            p = QPainter(writer)
        else:
            writer.newPage()
        w, h = writer.width(), writer.height()
        k = min(w / image.width(), h / image.height())
        wide, high = round(image.width() * k), round(image.height() * k)
        p.drawImage(QRect((w - wide) // 2, (h - high) // 2, wide, high), image)
    p.end()


def run(argv, paso, wait=3600, heard=None):
    """Un programa con menos prisa que los tuyos. paso.halt lo para. Devuelve (código, lo que se quejó)."""
    with tempfile.TemporaryFile('w+') as said, tempfile.TemporaryFile('w+') as sad:
        job, began = subprocess.Popen(['nice', '-n', '10', *argv], stdin=subprocess.DEVNULL, stdout=said, stderr=sad), time.monotonic()
        try:
            while job.poll() is None:
                time.sleep(.1)
                if paso:
                    paso.check()
                    paso.say(paso)                       # aunque no se sepa cuánto falta, que se vea que sigue
                if heard:
                    with open(f'/proc/self/fd/{said.fileno()}') as news:
                        heard(news.read()[-600:])
                if time.monotonic() - began > wait:
                    raise RuntimeError('Tardaba demasiado y lo he parado')
        finally:
            if job.poll() is None:
                job.kill()
                job.wait()
        sad.seek(0)
        return job.returncode, sad.read()


def movie(path, job, target, paso):
    """ffmpeg, contando por dónde va."""
    size, told = path.stat().st_size, 0
    try:
        long = float(subprocess.run(['ffprobe', '-v', 'error', '-protocol_whitelist', 'file,pipe', '-show_entries', 'format=duration', '-of', 'csv=p=0', 'file:' + str(path)], capture_output=True, text=True, timeout=20).stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        long = 0
    long = min(long, 12) if job == 'gif' else long

    def heard(text):
        nonlocal told
        at = [r[12:] for r in text.splitlines() if r.startswith('out_time_us=')]
        if paso and long and at and at[-1].isdigit():
            now = min(size, round(size * int(at[-1]) / 1e6 / long))
            if now > told:
                paso.add(now - told, path.name)
                told = now
    temporary = target.with_name('.' + target.name)
    try:
        code, sad = run(['ffmpeg', '-nostdin', '-loglevel', 'error', '-progress', 'pipe:1', '-y', '-protocol_whitelist', 'file,pipe', '-i', 'file:' + str(path), *ARGS[job], 'file:' + str(temporary)], paso, heard=heard)
        if code or not temporary.exists():
            raise RuntimeError(path.name + ': ' + (sad.strip().splitlines() or ['ffmpeg no pudo'])[-1][:150])
        temporary.rename(target)
    finally:
        temporary.unlink(missing_ok=True)
    if paso:
        paso.add(size - told, path.name)


def plain_text(path, place):
    """Un texto suelto no dice con qué letras está escrito y las tildes salían rotas: (el archivo que se lee, cómo)."""
    kind = path.suffix.lower()
    if kind not in ('.txt', '.csv') or path.stat().st_size > 50e6:
        return path, []
    raw = path.read_bytes()
    try:
        text = raw.decode('utf-16' if raw[:2] in (b'\xff\xfe', b'\xfe\xff') else 'utf-8-sig')
    except UnicodeDecodeError:
        text = raw.decode('cp1252', 'replace')
    copy = place / path.name
    copy.write_text(text, 'utf-8-sig')
    first = text.split('\n', 1)[0]
    return copy, [f"--infilter=CSV:{ord(max(';,\t', key=first.count))},34,76,1"] if kind == '.csv' else []


def paper(path, job, target, paso):
    """Documentos y PDF. Todo se hace en una carpeta aparte y solo se saca lo que ha salido bien."""
    with tempfile.TemporaryDirectory(prefix='agora-convertir-') as place:
        place = Path(place)
        if job == 'papel':                                      # con un perfil vacío: vale aunque LibreOffice esté abierto y no corre macros
            source, how = plain_text(path, place)
            code, sad = run(['soffice', f'-env:UserInstallation=file://{place}/perfil', '--headless', '--norestore', *how, '--convert-to', 'pdf', '--outdir', str(place / 'sale'), str(source)], paso, 300)
            made = next((place / 'sale').glob('*.pdf'), None) if (place / 'sale').is_dir() else None
        elif job == 'texto':
            code, sad = run(['pdftotext', '-layout', str(path), str(place / 'sale.txt')], paso, 300)
            made = place / 'sale.txt'
            if not code and not made.read_text(errors='replace').strip():
                raise RuntimeError(f'«{path.name}» son fotos de páginas: no lleva texto dentro')
        else:
            made = place / 'sale'
            made.mkdir()
            code, sad = run(['pdftoppm', '-jpeg', '-r', '150', str(path), str(made / 'página')], paso, 900)
        if code or not made or not made.exists() or (made.is_dir() and not any(made.iterdir())):
            raise RuntimeError(f'No he podido con «{path.name}»' + (': tiene contraseña' if 'password' in sad.lower() else ''))
        shutil.move(made, target)
    if paso:
        paso.add(path.stat().st_size, path.name)


def convert(paths, job, paso=None, made=None):
    """Devuelve los archivos nuevos. Si uno falla, los hechos se quedan (en made) y se dice cuál. paso: cómo va, y para pararlo."""
    if job not in fits(paths):
        raise ValueError('Eso no se puede hacer con esos archivos')
    paths, end, made = [Path(p) for p in paths], JOBS[job][2], [] if made is None else made
    if paso and job not in ('pdf', 'papel', 'paginas', 'texto'):
        paso.total = sum(p.stat().st_size for p in paths)
    if job == 'pdf':
        target = free(paths[0].with_name((paths[0].stem if len(paths) == 1 else 'Fotos') + '.pdf'))
        make_pdf(paths, target)
        made.append(target)
        return made
    for path in paths:
        if paso:
            paso.check()
        target = free(path.with_name(path.stem + (' pequeña' if job == 'chica' else ' ligero' if job in ('mp4', 'movil') else ' en fotos' if job == 'paginas' else '') + end))
        if path.suffix.lower() in PHOTO and job in ('jpg', 'png', 'webp', 'chica'):
            image = picture(path, 1600 if job == 'chica' else 0)
            if not (image if job in ('png', 'webp') else flat(image)).save(str(target), {'png': 'PNG', 'webp': 'WEBP'}.get(job, 'JPG'), {'png': -1, 'webp': 82, 'chica': 85}.get(job, 92)):
                raise RuntimeError('No pude guardar ' + target.name)
            if paso:
                paso.add(path.stat().st_size, path.name)
        elif job in ('papel', 'paginas', 'texto'):
            paper(path, job, target, paso)
        else:
            movie(path, job, target, paso)
        made.append(target)
    return made
