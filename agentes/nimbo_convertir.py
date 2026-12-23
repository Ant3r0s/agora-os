"""Convertir archivos en este PC, sin subirlos a ninguna web. El original no se toca y nada se pisa."""
import subprocess
from pathlib import Path

VIDEO, SOUND = {'.mp4', '.mkv', '.webm', '.mov', '.avi', '.m4v', '.wmv', '.flv', '.ts'}, {'.mp3', '.wav', '.ogg', '.opus', '.flac', '.m4a', '.aac', '.wma'}
PHOTO = {'.jpg', '.jpeg', '.png', '.webp', '.bmp', '.gif', '.tif', '.tiff', '.avif', '.heic', '.svg'}
JOBS = {'jpg': ('Foto JPG', PHOTO, '.jpg'), 'png': ('Foto PNG', PHOTO, '.png'), 'webp': ('Foto WebP para web', PHOTO, '.webp'), 'chica': ('Foto pequeña (1600 px)', PHOTO, '.jpg'), 'pdf': ('Un PDF con las fotos', PHOTO, '.pdf'),
        'mp4': ('Vídeo MP4 ligero', VIDEO, '.mp4'), 'movil': ('Vídeo para WhatsApp (720p)', VIDEO, '.mp4'), 'gif': ('GIF (primeros 12 s)', VIDEO, '.gif'), 'mp3': ('Solo el audio, MP3', VIDEO | SOUND, '.mp3'), 'wav': ('Audio WAV', VIDEO | SOUND, '.wav')}
ARGS = {'mp4': ['-c:v', 'libx264', '-crf', '24', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', '-vf', 'scale=trunc(iw/2)*2:trunc(ih/2)*2', '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart'],
        'movil': ['-c:v', 'libx264', '-crf', '28', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', '-vf', "scale='trunc(min(1280,iw)/2)*2':-2", '-c:a', 'aac', '-b:a', '96k', '-movflags', '+faststart'],
        'gif': ['-t', '12', '-vf', 'fps=12,scale=480:-1:flags=lanczos,split[a][b];[a]palettegen[p];[b][p]paletteuse'], 'mp3': ['-vn', '-c:a', 'libmp3lame', '-q:a', '3'], 'wav': ['-vn', '-c:a', 'pcm_s16le']}


def fits(paths):
    """Qué se puede hacer con todos esos archivos."""
    kinds = {Path(p).suffix.lower() for p in paths}
    return [k for k, (_, ok, _) in JOBS.items() if kinds and kinds <= ok]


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


def convert(paths, job):
    """Devuelve los archivos nuevos. Si uno falla, los hechos se quedan y se dice cuál."""
    if job not in fits(paths):
        raise ValueError('Eso no se puede hacer con esos archivos')
    paths, end, made = [Path(p) for p in paths], JOBS[job][2], []
    if job == 'pdf':
        target = free(paths[0].with_name((paths[0].stem if len(paths) == 1 else 'Fotos') + '.pdf'))
        make_pdf(paths, target)
        return [target]
    for path in paths:
        target = free(path.with_name(path.stem + (' pequeña' if job == 'chica' else ' ligero' if job in ('mp4', 'movil') else '') + end))
        if path.suffix.lower() in PHOTO and job in ('jpg', 'png', 'webp', 'chica'):
            image = picture(path, 1600 if job == 'chica' else 0)
            if not (image if job in ('png', 'webp') else flat(image)).save(str(target), {'png': 'PNG', 'webp': 'WEBP'}.get(job, 'JPG'), {'png': -1, 'webp': 82, 'chica': 85}.get(job, 92)):
                raise RuntimeError('No pude guardar ' + target.name)
        else:
            temporary = target.with_name('.' + target.name)
            done = subprocess.run(['nice', '-n', '10', 'ffmpeg', '-nostdin', '-loglevel', 'error', '-y', '-protocol_whitelist', 'file,pipe', '-i', 'file:' + str(path), *ARGS[job], 'file:' + str(temporary)], capture_output=True, text=True, timeout=3600)
            if done.returncode or not temporary.exists():
                temporary.unlink(missing_ok=True)
                raise RuntimeError(path.name + ': ' + (done.stderr.strip().splitlines() or ['ffmpeg no pudo'])[-1][:150])
            temporary.rename(target)
        made.append(target)
    return made
