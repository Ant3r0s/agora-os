"""Las piezas de Archivos: leer carpetas, dibujar cada cosa en vidrio, miniaturas, buscar y saber de dónde salió cada archivo."""
import contextlib
import hashlib
import json
import mimetypes
import os
import re
import stat
import subprocess
import time
import urllib.parse
from pathlib import Path

from PyQt6 import sip
from PyQt6.QtCore import QAbstractListModel, QMimeData, QModelIndex, QObject, QPointF, QRect, QRectF, QRunnable, QSize, Qt, QThreadPool, QUrl, pyqtSignal
from PyQt6.QtGui import QColor, QImage, QImageReader, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PyQt6.QtWidgets import QLineEdit, QStyle, QStyledItemDelegate

import archivos_motor as motor
import carpetas_color
import vitral
import vitral_ciudad as ciudad
from vitral_piezas import ink, soft

HOME = Path.home()
PATH, ROW = Qt.ItemDataRole.UserRole, Qt.ItemDataRole.UserRole + 1
MONTHS = 'ene feb mar abr may jun jul ago sep oct nov dic'.split()

# Cada familia de archivo tiene su vidrio.
KINDS = (('imagen', '#ee4f9b', 'Imagen', 'png jpg jpeg webp gif bmp svg tif tiff avif heic ico xcf psd kra'),
         ('video', '#9b6be0', 'Vídeo', 'mp4 mkv webm mov avi m4v mpg mpeg ogv ts'),
         ('musica', '#1fbf83', 'Audio', 'mp3 flac ogg opus wav m4a aac wma mid'),
         ('pdf', '#ee4438', 'PDF', 'pdf ps djvu'),
         ('texto', '#5a8df0', 'Documento', 'doc docx odt rtf txt md tex epub mobi'),
         ('tabla', '#7cc043', 'Hoja de cálculo', 'xls xlsx ods csv tsv'),
         ('pase', '#ff8f6b', 'Presentación', 'ppt pptx odp'),
         ('codigo', '#25c0c8', 'Código', 'py js jsx tsx html css json xml yaml yml toml sh c h cpp rs go java rb php sql ini conf lua qml ipynb'),
         ('paquete', '#f5b21d', 'Comprimido', 'zip 7z rar tar gz tgz xz bz2 zst iso jar deb rpm appimage'),
         ('programa', '#8fa7b3', 'Programa', 'exe msi desktop bin run apk'))
KIND = {ext: row[:3] for row in KINDS for ext in row[3].split()}


def kind_of(row):
    if row.folder:
        return 'carpeta', row.color or carpetas_color.USUAL, 'Carpeta'
    ext = os.path.splitext(row.name)[1][1:].lower()
    return KIND.get(ext, ('otro', '#8fa7b3', ext.upper() if 0 < len(ext) < 6 else 'Archivo'))


def moment(at, long=False):
    """Cuándo, como lo diría una persona."""
    if not at:
        return ''
    t, now = time.localtime(at), time.localtime()
    hour = time.strftime('%H:%M', t)
    if t[:3] == now[:3]:
        return 'Hoy, ' + hour
    if t[:3] == time.localtime(time.time() - 86400)[:3]:
        return 'Ayer, ' + hour
    day = f'{t.tm_mday} {MONTHS[t.tm_mon - 1]}'
    return day + (f' {t.tm_year}' if t.tm_year != now.tm_year else '') + (f', {hour}' if long or t.tm_year == now.tm_year else '')


class Fila:
    """Una cosa de la carpeta."""
    __slots__ = ('path', 'name', 'folder', 'link', 'size', 'mtime', 'note', 'old', 'state', 'real', 'color')

    def __init__(self, path, name, folder=False, link=False, size=0, mtime=0.0, note='', old=None, state='', real=None):
        self.path, self.name, self.folder, self.link, self.size, self.mtime, self.note, self.old, self.state = path, name, folder, link, size, mtime, note, old, state
        self.color = ''                                  # solo las carpetas: el que le hayas puesto
        self.real = real or path                         # de dónde se lee: en el pasado, la copia guardada

    @classmethod
    def of(cls, path, note='', name=None):
        info = os.lstat(path)
        link = stat.S_ISLNK(info.st_mode)
        if link:
            with contextlib.suppress(OSError):
                info = os.stat(path)
        row = cls(str(path), name or os.path.basename(path), stat.S_ISDIR(info.st_mode), link, info.st_size, info.st_mtime, note)
        if row.folder:
            row.color = carpetas_color.color_of(path)
        return row


def read_folder(path, hidden=False):
    rows = []
    with os.scandir(path) as found:
        for r in found:
            if not hidden and (r.name.startswith('.') or r.name.endswith('~')) or r.name.startswith('.agora-') and r.name.endswith('.parte'):
                continue
            with contextlib.suppress(OSError):
                rows.append(Fila.of(r.path))
    return rows


def read_trash():
    rows = []
    for p in motor.in_trash():
        with contextlib.suppress(OSError):
            where, when = motor.origin(p)
            row = Fila.of(p, 'Estaba en ' + short(os.path.dirname(where)) if where else '', os.path.basename(where) or None)
            row.mtime = when or row.mtime
            rows.append(row)
    return rows


def read_recent(limit=120):
    """Lo último que has abierto, según la lista común del escritorio."""
    import xml.etree.ElementTree as ET
    file = HOME / '.local/share/recently-used.xbel'
    seen = {}
    with contextlib.suppress(OSError, ET.ParseError):
        for b in ET.parse(file).getroot().iter('bookmark'):
            href = b.get('href', '')
            if href.startswith('file://'):
                path = urllib.parse.unquote(href[7:])
                seen[path] = max(seen.get(path, ''), b.get('visited') or b.get('modified') or '')
    rows = []
    for path in sorted(seen, key=seen.get, reverse=True)[:limit * 2]:
        with contextlib.suppress(OSError):
            row = Fila.of(path, 'En ' + short(os.path.dirname(path)))
            if not row.folder:
                rows.append(row)
    return rows[:limit]


def read_then(folder, when):
    """La carpeta en otro momento: lo que había, y en qué se diferencia de hoy."""
    import nimbo_marea as marea
    files, folders = marea.then(folder, when)
    rows = []
    for name, n in folders.items():
        path = os.path.join(folder, name)
        rows.append(Fila(path, name, True, size=0, mtime=0, note='1 archivo' if n == 1 else f'{n} archivos', state='' if os.path.isdir(path) else 'borrado'))
    for f in files:
        try:
            now = os.stat(f['path'])
            state = '' if (now.st_size, int(now.st_mtime)) == (f['size'], int(f['mtime'])) else 'cambiado'
        except OSError:
            state = 'borrado'
        rows.append(Fila(f['path'], os.path.basename(f['path']), size=f['size'], mtime=f['mtime'], old=f, state=state, real=f['archivo']))
    return rows


def short(path):
    try:
        parts = Path(path).relative_to(HOME).parts
        return ' › '.join(parts) if parts else 'Carpeta personal'
    except ValueError:
        return str(path)


# ---------- trabajo de fondo ----------
class Recado(QObject):
    ready = pyqtSignal(object, object, object)

    def __init__(self):
        super().__init__()
        self.ready.connect(self.hand)

    @staticmethod
    def hand(owner, done, value):
        if owner is None or not sip.isdeleted(owner):
            done(value)


class _Task(QRunnable):
    def __init__(self, post, owner, fn, done):
        super().__init__()
        self.post, self.owner, self.fn, self.done = post, owner, fn, done

    def run(self):
        try:
            value = self.fn()
        except Exception as error:                       # quien pidió decide qué contar
            value = error
        with contextlib.suppress(RuntimeError):
            self.post.ready.emit(self.owner, self.done, value)


_post, _pools = None, {}


def behind(owner, fn, done=lambda value: None, pool='leer', threads=3):
    """Hace fn sin parar la ventana y da el resultado (o el error) en la ventana."""
    global _post
    _post = _post or Recado()
    if pool not in _pools:
        _pools[pool] = QThreadPool()
        _pools[pool].setMaxThreadCount(threads)
    task = _Task(_post, owner, fn, done)
    _pools[pool].start(task)
    return task


# ---------- dibujo ----------
def _glass(color, light, alpha=255):
    c = QColor(color).lighter(light)
    c.setAlpha(alpha)
    return c


def paint_folder(p, box, color='#4f9cf5', open_=False):
    """Una carpeta de vidrio emplomado."""
    x, y, w, h = box.x(), box.y() + box.height() * .1, box.width(), box.height() * .8
    lead = QPen(QColor(6, 26, 36, 170), max(1.0, w * .022))
    lead.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(lead)
    at = lambda a, b: QPointF(x + w * a, y + h * b)
    p.setBrush(_glass(color, 78))
    p.drawPolygon(QPolygonF([at(.04, .12), at(.10, 0), at(.38, 0), at(.47, .14), at(.96, .14), at(.96, .5), at(.04, .5)]))
    top = .30 if open_ else .26
    front = [at(.0 if open_ else .04, top), at(1.0 if open_ else .96, top), at(.94, 1), at(.06, 1)]
    cuts = ((front[0], at(.36, top), at(.22, 1), front[3]), (at(.36, top), at(.70, top), at(.62, 1), at(.22, 1)), (at(.70, top), front[1], front[2], at(.62, 1)))
    for cut, light in zip(cuts, (126, 108, 142)):
        p.setBrush(_glass(color, light))
        p.drawPolygon(QPolygonF(cut))


def paint_sheet(p, box, color, text=''):
    """Una hoja de vidrio con la esquina doblada."""
    w = min(box.width(), box.height() * .8)
    x, y, h = box.x() + (box.width() - w) / 2, box.y() + box.height() * .02, box.height() * .96
    lead = QPen(QColor(6, 26, 36, 170), max(1.0, w * .026))
    lead.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(lead)
    at = lambda a, b: QPointF(x + w * a, y + h * b)
    for cut, light in (((at(0, 0), at(.70, 0), at(.52, .44), at(0, .32)), 150), ((at(.70, 0), at(1, .24), at(1, .56), at(.52, .44)), 128), ((at(0, .32), at(.52, .44), at(.40, 1), at(0, 1)), 118), ((at(.52, .44), at(1, .56), at(1, 1), at(.40, 1)), 104)):
        p.setBrush(_glass(color, light))
        p.drawPolygon(QPolygonF(cut))
    p.setBrush(QColor(255, 255, 255, 190))
    p.drawPolygon(QPolygonF([at(.70, 0), at(1, .24), at(.70, .24)]))
    if text and w > 30:
        p.setFont(ciudad.font(w * (.25 if len(text) < 4 else .20), 700))
        p.setPen(QColor(8, 30, 40, 220))
        p.drawText(QRectF(x, y + h * .56, w, h * .34), Qt.AlignmentFlag.AlignCenter, text)


_drawn = {}


def picture(row, side, ratio):
    """El dibujo de una cosa sin miniatura, guardado por tipo y tamaño."""
    kind, color, _label = kind_of(row)
    ext = '' if row.folder else os.path.splitext(row.name)[1][1:].upper()[:4]
    key = (kind, color, ext, side, ratio)
    if key not in _drawn:
        if len(_drawn) > 300:
            _drawn.clear()
        pm = QPixmap(round(side * ratio), round(side * ratio))
        pm.setDevicePixelRatio(ratio)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        box = QRectF(side * .06, side * .04, side * .88, side * .92)
        paint_folder(p, box, color) if row.folder else paint_sheet(p, box, color, ext)
        p.end()
        _drawn[key] = pm
    return _drawn[key]


# ---------- miniaturas ----------
class Minis(QObject):
    """Miniaturas en la caché común del escritorio: las que ya hizo Dolphin valen, y al revés."""
    fresh = pyqtSignal(str)
    CACHE = HOME / '.cache/thumbnails/large'
    MOST = 80_000_000

    def __init__(self):
        super().__init__()
        self.have, self.asked, self.waiting = {}, set(), []

    def get(self, row):
        key = row.real, int(row.mtime)
        if key in self.have:
            return self.have[key]
        kind = kind_of(row)[0]
        if row.folder or kind not in ('imagen', 'video', 'pdf') or row.size > (self.MOST if kind != 'video' else 1e12) or not row.size:
            return None
        if key not in self.asked:
            self.asked.add(key)
            name, old = row.name, bool(row.old)

            def done(image):
                self.have[key] = QPixmap.fromImage(image) if isinstance(image, QImage) and not image.isNull() else None
                if len(self.have) > 700:
                    for k in list(self.have)[:200]:
                        del self.have[k]
                        self.asked.discard(k)
                self.fresh.emit(row.path)
            behind(self, lambda: self.make(key[0], key[1], kind, name, old), done, 'minis', 2)
        return None

    def make(self, path, mtime, kind, name='', old=False):
        uri = QUrl.fromLocalFile(path).toString(QUrl.ComponentFormattingOption.FullyEncoded)
        file = self.CACHE / (hashlib.md5(uri.encode(), usedforsecurity=False).hexdigest() + '.png')
        if not old:
            image = QImage(str(file))
            if not image.isNull() and image.text('Thumb::MTime') == str(mtime):
                return image
        image = QImage()
        if kind == 'imagen':
            reader = QImageReader(path)
            reader.setDecideFormatFromContent(True)
            reader.setAutoTransform(True)
            full = reader.size()
            if full.isValid():
                if full.width() * full.height() > 200_000_000:
                    return image
                if max(full.width(), full.height()) > 256:
                    reader.setScaledSize(full.scaled(256, 256, Qt.AspectRatioMode.KeepAspectRatio))
            image = reader.read()
            if max(image.width(), image.height(), 1) > 256:
                image = image.scaled(256, 256, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        elif kind == 'pdf':
            image = pdf_page(path, 1, 256)
        elif kind == 'video':
            done = subprocess.run(['ffmpegthumbnailer', '-i', path, '-o', '-', '-c', 'png', '-s', '256', '-q', '8'], capture_output=True, timeout=20, stdin=subprocess.DEVNULL)
            image.loadFromData(done.stdout)
        if not image.isNull() and not old:
            with contextlib.suppress(OSError):
                self.CACHE.mkdir(mode=0o700, parents=True, exist_ok=True)
                image.setText('Thumb::URI', uri)
                image.setText('Thumb::MTime', str(mtime))
                half = file.with_name(f'.{file.name}.{os.getpid()}')
                if image.save(str(half), 'PNG'):
                    half.chmod(0o600)
                    os.replace(half, file)
        return image


def pdf_page(path, page, side):
    done = subprocess.run(['pdftoppm', '-f', str(page), '-l', str(page), '-singlefile', '-scale-to', str(side), '-png', path], capture_output=True, timeout=25, stdin=subprocess.DEVNULL)
    image = QImage()
    image.loadFromData(done.stdout)
    return image


def pdf_pages(path):
    done = subprocess.run(['pdfinfo', path], capture_output=True, text=True, timeout=10)
    found = re.search(r'^Pages:\s+(\d+)', done.stdout, re.M)
    return int(found[1]) if found else 0


# ---------- la lista ----------
class Filas(QAbstractListModel):
    renamed = pyqtSignal(str, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows, self.cut, self.frozen = [], set(), False

    def put(self, rows):
        self.beginResetModel()
        self.rows = rows
        self.endResetModel()

    def add(self, rows):
        if rows:
            self.beginInsertRows(QModelIndex(), len(self.rows), len(self.rows) + len(rows) - 1)
            self.rows += rows
            self.endInsertRows()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or index.row() >= len(self.rows):
            return None
        row = self.rows[index.row()]
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.EditRole):
            return row.name
        if role == ROW:
            return row
        if role == PATH:
            return row.path
        if role == Qt.ItemDataRole.AccessibleTextRole:
            return f'{row.name}, {kind_of(row)[2]}' + (f', {motor.size(row.size)}' if not row.folder else '')
        if role == Qt.ItemDataRole.ToolTipRole:
            return row.name + (f'\n{row.note}' if row.note else '') + ('' if row.folder else f'\n{motor.size(row.size)}, {moment(row.mtime, True)}')
        return None

    def flags(self, index):
        base = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsDragEnabled
        if not index.isValid():
            return Qt.ItemFlag.ItemIsDropEnabled
        return base if self.frozen else base | Qt.ItemFlag.ItemIsEditable | Qt.ItemFlag.ItemIsDropEnabled

    def setData(self, index, value, role=Qt.ItemDataRole.EditRole):
        if role == Qt.ItemDataRole.EditRole and index.isValid() and value and value != self.rows[index.row()].name:
            self.renamed.emit(self.rows[index.row()].path, value)
        return False

    def supportedDragActions(self):
        return Qt.DropAction.CopyAction | Qt.DropAction.MoveAction | Qt.DropAction.LinkAction

    def mimeTypes(self):
        return ['text/uri-list']

    def mimeData(self, indexes):
        return parcel([self.rows[i.row()].real for i in indexes])


def parcel(paths, cut=False):
    """Archivos para el portapapeles o para arrastrar, como los entienden Dolphin, GNOME y los navegadores."""
    data, urls = QMimeData(), [QUrl.fromLocalFile(p) for p in paths]
    data.setUrls(urls)
    data.setText('\n'.join(paths))
    listed = '\n'.join(u.toString(QUrl.ComponentFormattingOption.FullyEncoded) for u in urls)
    data.setData('x-special/gnome-copied-files', (('cut' if cut else 'copy') + '\n' + listed).encode())
    data.setData('application/x-kde-cutselection', b'1' if cut else b'0')
    return data


def opened(data):
    """(rutas, ¿cortado?) de lo que hay en el portapapeles o se suelta."""
    paths, gnome = [u.toLocalFile() for u in data.urls() if u.isLocalFile()], bytes(data.data('x-special/gnome-copied-files'))
    if not paths and gnome:                              # Qt pide las rutas al portal; si no contesta, vienen también aquí
        paths = [u.toLocalFile() for u in map(QUrl, gnome.decode('utf-8', 'replace').splitlines()[1:]) if u.isLocalFile()]
    cut = bytes(data.data('application/x-kde-cutselection')) == b'1' or gnome.startswith(b'cut')
    return paths, cut


def how(event, folder):
    """Al soltar: dentro del mismo disco se mueve; a otro, se copia. Ctrl copia y Mayús mueve."""
    keys = event.modifiers()
    paths, _ = opened(event.mimeData())
    action = Qt.DropAction.CopyAction
    if keys & Qt.KeyboardModifier.ShiftModifier:
        action = Qt.DropAction.MoveAction
    elif not keys & Qt.KeyboardModifier.ControlModifier and folder.startswith('/'):
        with contextlib.suppress(OSError):
            if paths and all(os.lstat(p).st_dev == os.stat(folder).st_dev for p in paths[:20]):
                action = Qt.DropAction.MoveAction
    event.setDropAction(action)
    event.accept()
    return action


SORTS = {'nombre': lambda r: motor.natural(r.name), 'fecha': lambda r: -r.mtime, 'tamano': lambda r: -r.size, 'tipo': lambda r: (kind_of(r)[2], motor.natural(r.name))}


def ordered(rows, key='nombre', back=False, mixed=False):
    rows = sorted(rows, key=SORTS[key], reverse=back)
    return rows if mixed else sorted(rows, key=lambda r: not r.folder)


class Pincel(QStyledItemDelegate):
    """Dibuja cada cosa, en vidrios o en lista."""

    def __init__(self, view, minis):
        super().__init__(view)
        self.view, self.minis, self.side, self.tiles, self.target = view, minis, 88, True, ''

    def sizeHint(self, _option, _index):
        return QSize(self.side + 40, self.side + 52) if self.tiles else QSize(max(200, self.view.viewport().width() - 4), 36)

    @staticmethod
    def columns(wide):
        """Lo que mide cada columna de la lista: (fecha, tamaño, tipo). Las que no caben, fuera."""
        return (132, 84, 118) if wide > 720 else (132, 84, 0) if wide > 520 else (0, 78, 0)

    def paint(self, p, option, index):
        row = index.data(ROW)
        if row is None:
            return
        p.save()
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        on, over = bool(option.state & QStyle.StateFlag.State_Selected), bool(option.state & QStyle.StateFlag.State_MouseOver)
        box, night = QRectF(option.rect).adjusted(3, 2, -3, -2), vitral.dark()
        if on or over or row.path == self.target:
            shape = QPainterPath()
            shape.addRoundedRect(box, 13 if self.tiles else 9, 13 if self.tiles else 9)
            p.fillPath(shape, QColor(255, 143, 107, 84 if night else 100) if on else QColor(255, 255, 255, 34 if night else 170))
            if row.path == self.target or on:
                p.setPen(QPen(QColor('#ff8f6b'), 2 if row.path == self.target else 1.2))
                p.drawPath(shape)
        if option.state & QStyle.StateFlag.State_HasFocus and not on:
            p.setPen(QPen(QColor('#ff8f6b'), 1, Qt.PenStyle.DotLine))
            p.drawRoundedRect(box, 10, 10)
        p.setOpacity(.45 if row.path in index.model().cut or row.name.startswith('.') else 1)
        (self.tile if self.tiles else self.line)(p, box, row)
        p.restore()

    def image(self, p, box, row):
        mini, side = self.minis.get(row), round(box.width())
        if mini is not None:
            ratio = p.device().devicePixelRatioF()
            fit = QSize(mini.size()).scaled(round(side * ratio), round(box.height() * ratio), Qt.AspectRatioMode.KeepAspectRatio)
            small = QSize(min(fit.width(), round(mini.width() * ratio)), min(fit.height(), round(mini.height() * ratio)))
            w, h = small.width() / ratio, small.height() / ratio
            at = QRectF(box.center().x() - w / 2, box.center().y() - h / 2, w, h)
            shape = QPainterPath()
            shape.addRoundedRect(at, min(7, side * .1), min(7, side * .1))
            p.save()
            p.setClipPath(shape, Qt.ClipOperation.IntersectClip)
            p.drawPixmap(at, mini, QRectF(mini.rect()))
            p.restore()
            p.setPen(QPen(QColor(6, 26, 36, 120), 1))
            p.drawPath(shape)
        else:
            p.drawPixmap(QPointF(box.x(), box.y()), picture(row, side, p.device().devicePixelRatioF()))
        if row.link:
            self.badge(p, box, '↗', '#f6faf7')
        if row.state:
            self.badge(p, box, '−' if row.state == 'borrado' else '≠', '#ff8f6b' if row.state == 'borrado' else '#f5b21d')

    @staticmethod
    def badge(p, box, text, color):
        r = max(7.0, box.width() * .13)
        at = QPointF(box.right() - r, box.bottom() - r)
        p.setPen(QPen(QColor(6, 26, 36, 200), 1.2))
        p.setBrush(QColor(color))
        p.drawEllipse(at, r, r)
        p.setFont(ciudad.font(r * 1.3, 700))
        p.drawText(QRectF(at.x() - r, at.y() - r, 2 * r, 2 * r), Qt.AlignmentFlag.AlignCenter, text)

    def tile(self, p, box, row):
        s = self.side
        self.image(p, QRectF(box.center().x() - s / 2, box.y() + 6, s, s), row)
        p.setPen(ink())
        p.setFont(ciudad.font(12.5, 550))
        m, wide = p.fontMetrics(), box.width() - 10
        lines = self.wrap(row.name, m, wide)
        for k, text in enumerate(lines):
            p.drawText(QRectF(box.x() + 5, box.y() + s + 9 + k * 16, wide, 17), Qt.AlignmentFlag.AlignCenter, text)

    @staticmethod
    def wrap(name, m, wide):
        """El nombre en dos renglones; si no cabe, se corta por el medio para que se vea el final."""
        if m.horizontalAdvance(name) <= wide:
            return [name]
        cut = len(name)
        while cut > 1 and m.horizontalAdvance(name[:cut]) > wide:
            cut -= 1
        soft_cut = max(name.rfind(c, 0, cut) + 1 for c in ' -_.')
        cut = soft_cut if soft_cut > cut * .5 else cut
        return [name[:cut].rstrip(), m.elidedText(name[cut:].lstrip(), Qt.TextElideMode.ElideMiddle, round(wide))]

    def line(self, p, box, row):
        self.image(p, QRectF(box.x() + 6, box.y() + 3, 26, 26), row)
        when, size, kind = self.columns(box.width())
        name = box.width() - 48 - when - size - kind
        p.setFont(ciudad.font(13, 550))
        p.setPen(ink())
        m = p.fontMetrics()
        own = min(name, m.horizontalAdvance(row.name) + 4)
        p.drawText(QRectF(box.x() + 40, box.y(), name, box.height()), Qt.AlignmentFlag.AlignVCenter, m.elidedText(row.name, Qt.TextElideMode.ElideMiddle, round(name)))
        p.setFont(ciudad.font(12, 450))
        p.setPen(soft())
        m = p.fontMetrics()
        if row.note and name - own > 60:
            p.drawText(QRectF(box.x() + 48 + own, box.y(), name - own - 12, box.height()), Qt.AlignmentFlag.AlignVCenter, m.elidedText(row.note, Qt.TextElideMode.ElideRight, round(name - own - 12)))
        x = box.x() + 44 + name
        for wide, text, side in ((when, moment(row.mtime), Qt.AlignmentFlag.AlignLeft), (size, '' if row.folder else motor.size(row.size), Qt.AlignmentFlag.AlignRight), (kind, kind_of(row)[2], Qt.AlignmentFlag.AlignLeft)):
            if wide:
                p.drawText(QRectF(x + 8, box.y(), wide - 12, box.height()), Qt.AlignmentFlag.AlignVCenter | side, m.elidedText(text, Qt.TextElideMode.ElideRight, wide - 12))
            x += wide

    # ----- cambiar el nombre -----
    def createEditor(self, parent, _option, _index):
        edit = QLineEdit(parent)
        edit.setObjectName('nombre')
        edit.setAccessibleName('Nombre nuevo')
        c = '#143645' if vitral.dark() else '#ffffff'
        edit.setStyleSheet(f'QLineEdit{{background:{c};border:1.5px solid #ff8f6b;border-radius:7px;padding:1px 5px;font-size:13px;}}')
        return edit

    def setEditorData(self, edit, index):
        from PyQt6.QtCore import QTimer
        name, folder = index.data(), index.data(ROW).folder
        edit.setText(name)
        stem = len(name) if folder else len(os.path.splitext(name)[0]) or len(name)
        QTimer.singleShot(0, lambda: sip.isdeleted(edit) or edit.setSelection(0, stem))

    def updateEditorGeometry(self, edit, option, _index):
        r = option.rect
        edit.setGeometry(QRect(r.x() + 4, r.y() + self.side + 8, r.width() - 8, 28) if self.tiles else QRect(r.x() + 38, r.y() + 4, max(180, min(460, r.width() - 260)), r.height() - 8))


# ---------- buscar ----------
class Busca:
    """Por nombre enseguida; después, por lo que pone dentro. Se puede parar."""
    TEXT_SKIP = ('--glob=!node_modules', '--glob=!*.min.js', '--glob=!package-lock.json')

    def __init__(self, folder, text, hidden, found):
        self.folder, self.text, self.hidden, self.found, self.stop, self.proc, self.count, self.seen = str(folder), text, hidden, found, False, None, 0, set()

    def halt(self):
        self.stop = True
        proc = self.proc
        if proc:
            with contextlib.suppress(OSError):
                proc.kill()

    def lines(self, args, seconds):
        if self.stop:
            return
        self.proc = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
        end = time.monotonic() + seconds
        import threading
        timer = threading.Timer(seconds, self.proc.kill)
        timer.start()
        try:
            rest = b''
            while not self.stop and time.monotonic() < end and (data := self.proc.stdout.read1(65536)):
                *whole, rest = (rest + data).split(b'\0')
                yield [os.fsdecode(w) for w in whole if w]
        finally:
            timer.cancel()
            self.proc.kill()
            self.proc.wait()
            self.proc.stdout.close()

    def give(self, paths, note=''):
        rows = []
        for path in paths:
            path = path.rstrip('/')
            if path in self.seen or self.count >= 600:
                continue
            self.seen.add(path)
            with contextlib.suppress(OSError):
                rows.append(Fila.of(path, note or 'En ' + short(os.path.dirname(path))))
                self.count += 1
        if rows and not self.stop:
            self.found(rows)

    def run(self):
        words = self.text.split()
        hide = ['--hidden'] if self.hidden else []
        args = ['fd', '-0', '-a', '-i', '--color=never', '--exclude', 'node_modules', '--exclude', '.git', *hide]
        for w in words[1:]:
            args += ['--and', loose(w)]
        for rows in self.lines([*args, '--', loose(words[0]), self.folder], 25):
            self.give(rows)
        if len(self.text) < 3 or self.stop:
            return self.count
        for rows in self.lines(['rg', '-0', '-l', '-i', '--max-filesize=8M', '--no-messages', '--color=never', *self.TEXT_SKIP, *hide, '--', loose(self.text), self.folder], 25):
            self.give(rows, 'Lo pone dentro')
        import nimbo_capacidades
        want, end = plainly(self.text), time.monotonic() + 25
        docs = [r for rows in self.lines(['fd', '-0', '-a', '-t', 'f', '-e', 'pdf', '-e', 'docx', '-e', 'odt', '-e', 'xlsx', '-e', 'pptx', '--color=never', '--exclude', 'node_modules', '--', '.', self.folder], 10) for r in rows]
        for path in docs:
            if self.stop or time.monotonic() > end or self.count >= 600:
                break
            if path in self.seen:
                continue
            with contextlib.suppress(Exception):          # un documento roto no para la búsqueda
                if os.path.getsize(path) > 40_000_000:
                    continue
                text = subprocess.run(['pdftotext', '-l', '80', path, '-'], capture_output=True, text=True, timeout=8, stdin=subprocess.DEVNULL).stdout if path.lower().endswith('.pdf') else str(nimbo_capacidades.office(Path(path)))
                if want in plainly(text):
                    self.give([path], 'Lo pone dentro')
        return self.count


def loose(text):
    """El texto como patrón que no mira las tildes: «telefonia» encuentra «telefonía»."""
    same = {'a': '[aáàäâ]', 'e': '[eéèëê]', 'i': '[iíìïî]', 'o': '[oóòöô]', 'u': '[uúùüû]', 'n': '[nñ]', 'c': '[cç]'}
    return ''.join(same.get(c) or re.escape(c) for c in plainly(text))


def plainly(text):
    import unicodedata
    return re.sub(r'\s+', ' ', ''.join(c for c in unicodedata.normalize('NFKD', text.casefold()) if not unicodedata.combining(c)))


# ---------- de dónde salió ----------
class Origen:
    """Quién hizo cada archivo: el pedido del que salió, o la web de la que se bajó."""
    ENGINES = {'claude': 'Claude', 'codex': 'ChatGPT', 'gpt': 'ChatGPT', 'local': 'La IA local'}

    def __init__(self):
        self.made, self.at = {}, 0.0

    def load(self):
        import pedidos
        made = {}
        for r in reversed(pedidos.collect(300)):         # el más nuevo gana
            for f in r['files']:
                made[f] = r
        self.made, self.at = made, time.monotonic()
        return len(made)

    def tell(self, path, web=False):
        """web: el hilo ya sabe de qué web vino, y con más detalle."""
        r = self.made.get(path)
        out = []
        if r:
            who = ' y '.join(dict.fromkeys(self.ENGINES.get(str(m).split(':')[0], 'Ágora') for m in r['motor'])) or 'Ágora'
            text = ' '.join(r['text'].split())
            out.append(f'Lo hizo {who} cuando pediste «{text[:90]}{"…" if len(text) > 90 else ""}», {moment(r["at"], True).lower()}.')
        with contextlib.suppress(OSError, ValueError):
            url = os.getxattr(path, 'user.xdg.origin.url').decode()
            host = urllib.parse.urlsplit(url).hostname
            if host and not web:
                out.append('Descargado de ' + host.removeprefix('www.') + '.')
        return ' '.join(out)


# ---------- discos y favoritos ----------
def drives():
    """Discos que se pueden abrir: memorias, móviles como disco y particiones con nombre."""
    try:
        done = subprocess.run(['lsblk', '-J', '-b', '-o', 'PATH,LABEL,FSTYPE,SIZE,MOUNTPOINT,RM,HOTPLUG,TYPE,PKNAME,FSAVAIL'], capture_output=True, text=True, timeout=5)
        rows = json.loads(done.stdout)['blockdevices']
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        return []
    out = []

    def visit(items):
        for d in items:
            visit(d.get('children') or [])
            fs, at = d.get('fstype') or '', d.get('mountpoint') or ''
            if not fs or fs in ('swap', 'crypto_LUKS', 'LVM2_member', 'squashfs') or at in ('/', '/boot', '/boot/efi', '/efi', '/home', '[SWAP]') or at.startswith(('/var', '/snap', '/root', '/srv', '/tmp')) or not d['path'].startswith(('/dev/sd', '/dev/nvme', '/dev/mmc', '/dev/sr', '/dev/mapper')):
                continue
            loose = bool(d.get('rm') or d.get('hotplug'))
            if not loose and not at and (d.get('size') or 0) < 2e9:
                continue                                 # particiones de arranque y recuperación
            if not at and _used_by_system(d['path']):
                continue
            out.append({'dev': d['path'], 'name': d.get('label') or f'Disco de {motor.size(d.get("size") or 0)}', 'at': at, 'loose': loose, 'free': int(d.get('fsavail') or 0), 'size': d.get('size') or 0})
    visit(rows)
    return out


def _used_by_system(dev):
    with contextlib.suppress(OSError):
        return any(line.split()[0] == dev for line in Path('/proc/mounts').read_text().splitlines())
    return False


def mount(dev, on=True):
    done = subprocess.run(['udisksctl', 'mount' if on else 'unmount', '-b', dev], capture_output=True, text=True, timeout=60)
    if done.returncode:
        text = done.stderr
        raise ValueError('Algo lo está usando. Cierra lo que tengas abierto de ese disco.' if 'busy' in text else 'No se ha podido ' + ('abrir' if on else 'sacar') + ' ese disco.')
    if on:
        found = re.search(r' at (.+?)\.?$', done.stdout.strip())
        return found[1] if found else next((d['at'] for d in drives() if d['dev'] == dev), '')
    subprocess.run(['udisksctl', 'power-off', '-b', dev], capture_output=True, timeout=30)
    return ''


def own_places():
    """Tus carpetas de siempre."""
    import nimbo_marea
    rows = [('Carpeta personal', str(HOME), '#ff8f6b')]
    for key, other, color in (('DESKTOP', 'Escritorio', '#5a8df0'), ('DOWNLOAD', 'Descargas', '#1fbf83'), ('DOCUMENTS', 'Documentos', '#4f9cf5'), ('PICTURES', 'Imágenes', '#ee4f9b'), ('VIDEOS', 'Vídeos', '#9b6be0'), ('MUSIC', 'Música', '#f5b21d')):
        path = nimbo_marea._xdg(key, other)
        if path.is_dir():
            rows.append((other, str(path), carpetas_color.color_of(path) or color))
    return rows


def dolphin_places():
    """Los favoritos que ya tenías puestos en Dolphin."""
    import xml.etree.ElementTree as ET
    rows = []
    with contextlib.suppress(OSError, ET.ParseError):
        for b in ET.parse(HOME / '.local/share/user-places.xbel').getroot().iter('bookmark'):
            href, fixed = b.get('href', ''), next((e.text for e in b.iter('isSystemItem')), '')
            if href.startswith('file://') and fixed != 'true':
                path = urllib.parse.unquote(href[7:])
                if os.path.isdir(path):
                    rows.append((b.findtext('title') or os.path.basename(path), path))
    return rows


def mime(path):
    return mimetypes.guess_type(path)[0] or 'application/octet-stream'
