"""PDF: verlo seguido, buscar, elegir texto, marcar, firmar y mover páginas. Lo que guarda es siempre un archivo nuevo.

Las marcas van en puntos de la página, con el origen arriba a la izquierda y la página sin girar.
"""
import subprocess
import tempfile
import threading
from collections import OrderedDict
from pathlib import Path

import cairo
import gi
from PyQt6 import sip
from PyQt6.QtCore import QPointF, QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QIcon, QImage, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import QAbstractItemView, QAbstractScrollArea, QDialog, QHBoxLayout, QInputDialog, QListWidget, QListWidgetItem, QVBoxLayout, QWidget

gi.require_version('Poppler', '0.18')
from gi.repository import GLib, Poppler  # noqa: E402

import vitral  # noqa: E402
from archivos_piezas import behind  # noqa: E402
from casa import STATE, button, label  # noqa: E402

SIGN = STATE / 'firma.png'
_turn = threading.Lock()                                 # poppler no admite dos a la vez en un mismo documento


class Clave(Exception):
    """Pide contraseña."""


def load(path, password=None):
    try:
        return Poppler.Document.new_from_file(Path(path).resolve().as_uri(), password)
    except GLib.Error as error:
        if error.matches(Poppler.error_quark(), Poppler.Error.ENCRYPTED):
            raise Clave from None
        raise ValueError('No es un PDF que se pueda leer, o está dañado.') from None


def rgb(color):
    c = QColor(color)
    return c.redF(), c.greenF(), c.blueF()


def paint_marks(c, marks):
    """Las marcas sobre un contexto de cairo que ya está en puntos de la página."""
    for m in marks:
        c.save()
        if m['t'] == 'marca':
            c.set_operator(cairo.OPERATOR_MULTIPLY)
            c.set_source_rgb(*rgb(m['c']))
            for x, y, w, h in m['r']:
                c.rectangle(x, y, w, h)
            c.fill()
        elif m['t'] == 'tinta':
            c.set_source_rgb(*rgb(m['c']))
            c.set_line_width(m['w'])
            c.set_line_cap(cairo.LINE_CAP_ROUND)
            c.set_line_join(cairo.LINE_JOIN_ROUND)
            c.move_to(*m['p'][0])
            for q in m['p'][1:]:
                c.line_to(*q)
            c.stroke()
        elif m['t'] == 'texto':
            c.set_source_rgb(*rgb(m['c']))
            c.select_font_face('Noto Sans')
            c.set_font_size(m['w'])
            for k, line in enumerate(m['x'].split('\n')):
                c.move_to(m['p'][0][0], m['p'][0][1] + m['w'] * (1 + 1.25 * k))
                c.show_text(line)
        elif m['t'] == 'tapar':
            c.set_source_rgb(.06, .15, .18)
            for x, y, w, h in m['r']:
                c.rectangle(x, y, w, h)
            c.fill()
        elif m['t'] == 'firma':
            x, y, w, h = m['r'][0]
            pic = cairo.ImageSurface.create_from_png(m['f'])
            c.translate(x, y)
            c.scale(w / pic.get_width(), h / pic.get_height())
            c.set_source_surface(pic, 0, 0)
            c.paint()
        c.restore()


def turned(c, w, h, rot):
    """Gira el papel. Devuelve el tamaño con el giro."""
    if rot == 90:
        c.translate(h, 0)
    elif rot == 180:
        c.translate(w, h)
    elif rot == 270:
        c.translate(0, w)
    c.rotate(rot * 3.141592653589793 / 180)


def write(rows, target):
    """rows: [(documento, archivo, página, giro, marcas)]. Sin marcas ni giros se copian las páginas tal cual, sin rehacerlas."""
    target = str(target)
    if not any(r[3] or r[4] for r in rows) and all(r[1] for r in rows):
        with tempfile.TemporaryDirectory(prefix='nimbo-') as box:
            parts = []
            for k, (_d, file, page, _r, _m) in enumerate(rows):
                part = f'{box}/{k:05d}.pdf'
                if subprocess.run(['pdfseparate', '-f', str(page + 1), '-l', str(page + 1), file, part], capture_output=True, timeout=60).returncode:
                    break
                parts.append(part)
            if len(parts) == len(rows):
                done = subprocess.run(['cp', parts[0], target] if len(parts) == 1 else ['pdfunite', *parts, target], capture_output=True, timeout=240)
                if done.returncode == 0:
                    return target
    first = rows[0][0].get_page(rows[0][2]).get_size()
    surface = cairo.PDFSurface(target, *first)
    c = cairo.Context(surface)
    with _turn:
        for doc, _file, n, rot, marks in rows:
            page = doc.get_page(n)
            w, h = page.get_size()
            surface.set_size(*((h, w) if rot in (90, 270) else (w, h)))
            c.save()
            turned(c, w, h, rot)
            if any(m['t'] == 'tapar' for m in marks):    # lo tapado tiene que desaparecer, no solo quedar debajo: esa página pasa a imagen
                k = 200 / 72
                flat = cairo.ImageSurface(cairo.FORMAT_RGB24, round(w * k), round(h * k))
                f = cairo.Context(flat)
                f.set_source_rgb(1, 1, 1)
                f.paint()
                f.scale(k, k)
                page.render_for_printing(f)
                paint_marks(f, marks)
                c.scale(1 / k, 1 / k)
                c.set_source_surface(flat, 0, 0)
                c.paint()
            else:
                page.render_for_printing(c)
                paint_marks(c, marks)
            c.restore()
            c.show_page()
    surface.finish()
    return target


def picture(doc, n, rot, scale):
    """La página como imagen."""
    with _turn:
        page = doc.get_page(n)
        w, h = page.get_size()
        tw, th = (h, w) if rot in (90, 270) else (w, h)
        pw, ph = max(1, round(tw * scale)), max(1, round(th * scale))
        stride = cairo.ImageSurface.format_stride_for_width(cairo.FORMAT_RGB24, pw)
        data = bytearray(stride * ph)
        s = cairo.ImageSurface.create_for_data(data, cairo.FORMAT_RGB24, pw, ph, stride)
        c = cairo.Context(s)
        c.set_source_rgb(1, 1, 1)
        c.paint()
        c.scale(scale, scale)
        turned(c, w, h, rot)
        page.render(c)
        s.flush()
        return QImage(bytes(data), pw, ph, stride, QImage.Format.Format_RGB32).copy()


class Hoja:
    """Una página en su sitio: puede venir de otro PDF y estar girada."""

    def __init__(self, doc, file, n, rot=0):
        self.doc, self.file, self.n, self.rot, self.marks = doc, file, n, rot, []
        self.size = doc.get_page(n).get_size()

    def shape(self):
        return self.size[::-1] if self.rot in (90, 270) else self.size


class Papel(QAbstractScrollArea):
    """Las páginas, una detrás de otra."""
    moved = pyqtSignal()
    changed = pyqtSignal()
    chosen = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.sheets, self.pics, self.asked, self.zoom, self.fitted = [], OrderedDict(), set(), 1.0, True
        self.tool, self.color, self.grip, self.sel, self.live, self.hits, self.hit, self.past = 'elegir', '#f5b21d', None, None, None, [], -1, []
        self.setFrameShape(QAbstractScrollArea.Shape.NoFrame)
        self.viewport().setMouseTracking(True)
        self.verticalScrollBar().valueChanged.connect(lambda _: (self.viewport().update(), self.moved.emit()))
        self.horizontalScrollBar().valueChanged.connect(lambda _: self.viewport().update())
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def show_sheets(self, sheets):
        self.sheets, self.sel, self.hits, self.hit = sheets, None, [], -1
        self.pics.clear()
        self.asked.clear()
        self.lay()

    # ----- medidas -----
    def lay(self):
        if self.fitted and self.sheets:
            self.zoom = max(.15, min(2.6, (self.viewport().width() - 36) / max(s.shape()[0] for s in self.sheets)))
        y, self.spots = 14.0, []
        wide = max([s.shape()[0] * self.zoom for s in self.sheets] or [0])
        room = max(self.viewport().width(), wide + 28)
        for s in self.sheets:
            w, h = (v * self.zoom for v in s.shape())
            self.spots.append(QRectF((room - w) / 2, y, w, h))
            y += h + 14
        self.verticalScrollBar().setRange(0, max(0, round(y - self.viewport().height())))
        self.verticalScrollBar().setPageStep(self.viewport().height())
        self.verticalScrollBar().setSingleStep(46)
        self.horizontalScrollBar().setRange(0, max(0, round(room - self.viewport().width())))
        self.viewport().update()
        self.moved.emit()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        at, total = self.verticalScrollBar().value(), max(1, self.verticalScrollBar().maximum())
        self.lay()
        self.verticalScrollBar().setValue(round(at / total * self.verticalScrollBar().maximum()))

    def set_zoom(self, value):
        at, total = self.verticalScrollBar().value(), max(1, self.verticalScrollBar().maximum())
        self.fitted = value == 0
        self.zoom = max(.15, min(6.0, value)) if value else self.zoom
        self.lay()
        self.verticalScrollBar().setValue(round(at / total * self.verticalScrollBar().maximum()))

    def page(self):
        middle = self.verticalScrollBar().value() + self.viewport().height() * .35
        return next((k for k, r in enumerate(self.spots) if r.bottom() >= middle), max(0, len(self.sheets) - 1)) if self.sheets else 0

    def go(self, k):
        if 0 <= k < len(self.sheets):
            self.verticalScrollBar().setValue(round(self.spots[k].y() - 12))

    def at(self, pos):
        """(página, x, y) en puntos de la página sin girar."""
        x, y = pos.x() + self.horizontalScrollBar().value(), pos.y() + self.verticalScrollBar().value()
        if not self.sheets:
            return None
        k = min(range(len(self.spots)), key=lambda k: max(self.spots[k].y() - y, y - self.spots[k].bottom(), 0))
        r, s = self.spots[k], self.sheets[k]
        u, v = min(max((x - r.x()) / self.zoom, 0), s.shape()[0]), min(max((y - r.y()) / self.zoom, 0), s.shape()[1])
        w, h = s.size
        return (k, *{0: (u, v), 90: (v, h - u), 180: (w - u, h - v), 270: (w - v, u)}[s.rot])

    # ----- pintar -----
    def paintEvent(self, _event):
        p = QPainter(self.viewport())
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        dx, dy = self.horizontalScrollBar().value(), self.verticalScrollBar().value()
        view = QRectF(dx, dy, self.viewport().width(), self.viewport().height())
        for k, r in enumerate(getattr(self, 'spots', [])):
            if not r.intersects(view):
                continue
            s, at = self.sheets[k], r.translated(-dx, -dy)
            p.fillRect(at, QColor('#ffffff'))
            pic = self.pic(s)
            if pic is not None:
                p.drawImage(at, pic)
            p.save()
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setClipRect(at)
            p.translate(at.topLeft())
            p.scale(self.zoom, self.zoom)
            w, h = s.size
            if s.rot:
                p.translate(*{90: (h, 0), 180: (w, h), 270: (0, w)}[s.rot])
                p.rotate(s.rot)
            self.paint_over(p, k, s)
            p.restore()

    def paint_over(self, p, k, s):
        for m in s.marks + ([self.live[1]] if self.live and self.live[0] == k else []):
            color = QColor(m['c']) if 'c' in m else QColor('#10262d')
            if m['t'] == 'marca':
                p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Multiply)
                for r in m['r']:
                    p.fillRect(QRectF(*r), color)
                p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
            elif m['t'] == 'tapar':
                for r in m['r']:
                    p.fillRect(QRectF(*r), QColor('#10262d'))
            elif m['t'] == 'tinta':
                path = QPainterPath(QPointF(*m['p'][0]))
                for q in m['p'][1:]:
                    path.lineTo(*q)
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(color, m['w'], Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                p.drawPath(path)
            elif m['t'] == 'texto':
                f = p.font()
                f.setFamily('Noto Sans')
                f.setPointSizeF(max(1, m['w']))
                f.setPixelSize(max(1, round(m['w'])))
                p.setFont(f)
                p.setPen(color)
                for i, line in enumerate(m['x'].split('\n')):
                    p.drawText(QPointF(m['p'][0][0], m['p'][0][1] + m['w'] * (1 + 1.25 * i)), line)
            elif m['t'] == 'firma':
                p.drawImage(QRectF(*m['r'][0]), QImage(m['f']))
        if self.sel and self.sel[0] == k:
            for r in self.sel[2]:
                p.fillRect(QRectF(*r), QColor(41, 163, 224, 80))
        for i, (n, r) in enumerate(self.hits):
            if n == k:
                p.fillRect(QRectF(*r), QColor(255, 143, 107, 150 if i == self.hit else 70))

    def pic(self, s):
        ratio = self.devicePixelRatioF()
        scale = round(min(self.zoom * ratio, 4000 / max(s.size)), 2)
        key = (id(s.doc), s.n, s.rot, scale)
        if key in self.pics:
            self.pics.move_to_end(key)
            return self.pics[key]
        if key not in self.asked:
            self.asked.add(key)

            def got(image):
                self.asked.discard(key)
                if isinstance(image, QImage) and not sip.isdeleted(self):
                    self.pics[key] = image
                    while len(self.pics) > 14:
                        self.pics.popitem(last=False)
                    self.viewport().update()
            behind(self, lambda: picture(s.doc, s.n, s.rot, scale), got, 'pdf', 1)
        return next((v for k, v in reversed(self.pics.items()) if k[:3] == key[:3]), None)

    # ----- texto -----
    def rect_of(self, a, b):
        r = Poppler.Rectangle()
        r.x1, r.y1, r.x2, r.y2 = a[0], a[1], b[0], b[1]
        return r

    def pick(self, k, a, b):
        s = self.sheets[k]
        with _turn:
            page = s.doc.get_page(s.n)
            if a[1] > b[1]:
                a, b = b, a
            rect = self.rect_of(a, b)
            text = page.get_selected_text(Poppler.SelectionStyle.GLYPH, rect) or ''
            zone = page.get_selected_region(1.0, Poppler.SelectionStyle.GLYPH, rect)
            rows = [zone.get_rectangle(i) for i in range(zone.num_rectangles())] if text.strip() else []
        return text, [(r.x, r.y, r.width, r.height) for r in rows]

    def search(self, text):
        self.hits, self.hit = [], -1
        if len(text) > 1:
            with _turn:
                for k, s in enumerate(self.sheets):
                    page = s.doc.get_page(s.n)
                    for r in page.find_text(text):
                        self.hits.append((k, (r.x1, s.size[1] - r.y2, r.x2 - r.x1, r.y2 - r.y1)))
                    if len(self.hits) > 800:
                        break
        self.next_hit(1)
        return len(self.hits)

    def next_hit(self, step):
        if self.hits:
            self.hit = (self.hit + step) % len(self.hits)
            k, r = self.hits[self.hit]
            s = self.sheets[k]
            y = {0: r[1], 90: r[0], 180: s.size[1] - r[1], 270: s.size[0] - r[0]}[s.rot]
            self.verticalScrollBar().setValue(round(self.spots[k].y() + y * self.zoom - self.viewport().height() * .35))
        self.viewport().update()

    # ----- marcas -----
    def add(self, k, mark):
        self.past.append((self.sheets[k], len(self.sheets[k].marks)))
        self.sheets[k].marks.append(mark)
        self.viewport().update()
        self.changed.emit()

    def undo(self):
        while self.past:
            s, n = self.past.pop()
            if len(s.marks) > n:
                del s.marks[n:]
                self.viewport().update()
                self.changed.emit()
                return

    def mousePressEvent(self, event):
        spot = self.at(event.position())
        if spot is None or event.button() != Qt.MouseButton.LeftButton:
            return
        k, x, y = spot
        self.sel = None
        if self.tool in ('elegir', 'marca'):
            self.grip = spot
        elif self.tool == 'tinta':
            self.live = (k, {'t': 'tinta', 'c': self.color, 'w': 1.8, 'p': [(x, y), (x, y)]})
        elif self.tool == 'tapar':
            self.grip, self.live = spot, (k, {'t': 'tapar', 'r': [(x, y, 0, 0)]})
        elif self.tool == 'texto':
            text, ok = QInputDialog.getMultiLineText(self, 'Texto', 'Qué pone:')
            if ok and text.strip():
                self.add(k, {'t': 'texto', 'c': '#10262d', 'w': 12, 'p': [(x, y - 7)], 'x': text.strip()[:1500]})
        elif self.tool == 'firma' and SIGN.is_file():
            pic = QImage(str(SIGN))
            w = min(170, self.sheets[k].size[0] * .34)
            h = w * pic.height() / max(1, pic.width())
            self.add(k, {'t': 'firma', 'f': str(SIGN), 'r': [(x - w / 2, y - h / 2, w, h)]})
        self.viewport().update()

    def mouseMoveEvent(self, event):
        spot = self.at(event.position())
        if spot is None:
            return
        k, x, y = spot
        if self.live and k == self.live[0]:
            m = self.live[1]
            if m['t'] == 'tinta':
                m['p'].append((x, y))
            else:
                a, b = self.grip[1], self.grip[2]
                m['r'] = [(min(a, x), min(b, y), abs(x - a), abs(y - b))]
        elif self.grip and not self.live and k == self.grip[0]:
            self.sel = (k, *self.pick(k, self.grip[1:], (x, y)))
        else:
            self.viewport().setCursor(Qt.CursorShape.IBeamCursor if self.tool in ('elegir', 'marca') else Qt.CursorShape.CrossCursor)
            return
        self.viewport().update()

    def mouseReleaseEvent(self, _event):
        if self.live:
            (k, m), self.live = self.live, None
            if m['t'] == 'tinta' and len(m['p']) > 3 or m['t'] == 'tapar' and m['r'][0][2] > 2 and m['r'][0][3] > 2:
                self.add(k, m)
        elif self.sel and self.sel[2] and self.tool == 'marca':
            k, _text, rows = self.sel
            self.sel = None
            self.add(k, {'t': 'marca', 'c': self.color, 'r': rows})
        elif self.sel and self.sel[1].strip():
            self.chosen.emit(self.sel[1])
        self.grip = None
        self.viewport().update()

    def wheelEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.set_zoom(self.zoom * (1.12 if event.angleDelta().y() > 0 else 1 / 1.12))
            return event.accept()
        return super().wheelEvent(event)


class Paginas(QListWidget):
    """Las páginas en pequeño: se arrastran para cambiarlas de orden."""
    ordered = pyqtSignal(list)
    menu = pyqtSignal(object)

    def __init__(self):
        super().__init__()
        self.setIconSize(QSize(96, 126))
        self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setFixedWidth(150)
        self.setAccessibleName('Páginas')
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(lambda at: self.menu.emit(self.viewport().mapToGlobal(at)))

    def fill(self, sheets):
        self.clear()
        for k, s in enumerate(sheets):
            item = QListWidgetItem(str(k + 1))
            item.setData(Qt.ItemDataRole.UserRole, k)
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            blank = QPixmap(96, 126)
            blank.fill(QColor(255, 255, 255, 40))
            item.setIcon(QIcon(blank))
            self.addItem(item)

            def got(image, item=item, count=len(sheets)):
                if isinstance(image, QImage) and not sip.isdeleted(self) and self.count() == count:
                    with_ = self.row(item) if not sip.isdeleted(item) else -1
                    if with_ >= 0:
                        item.setIcon(QIcon(QPixmap.fromImage(image)))
            if k < 300:
                behind(self, lambda s=s: picture(s.doc, s.n, s.rot, 126 / max(s.shape())), got, 'pdf', 1)

    def dropEvent(self, event):
        super().dropEvent(event)
        self.ordered.emit([self.item(k).data(Qt.ItemDataRole.UserRole) for k in range(self.count())])

    def picked(self):
        return sorted(self.row(i) for i in self.selectedItems())


class Firma(QDialog):
    """Tu firma, dibujada con el ratón o con el dedo. Se guarda en el PC y solo la lees tú."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle('Tu firma')
        self.setStyleSheet(vitral.sheet() + 'QDialog{background:%s;}' % ('#143645' if vitral.dark() else '#f6faf7'))
        box = QVBoxLayout(self)
        box.addWidget(label('Firma aquí', 'laminaTitulo'))
        self.lines, self.pad = [], QWidget()
        self.pad.setFixedSize(560, 210)
        self.pad.paintEvent = self.paint_pad
        self.pad.mousePressEvent = lambda e: self.lines.append([e.position()])
        self.pad.mouseMoveEvent = lambda e: (self.lines and self.lines[-1].append(e.position()), self.pad.update())
        box.addWidget(self.pad)
        box.addWidget(label('Es el dibujo de tu firma, no un certificado digital. Para trámites oficiales suele hacer falta el certificado.', 'muted', True))
        row = QHBoxLayout()
        row.addWidget(button('Borrar', lambda: (self.lines.clear(), self.pad.update())))
        row.addStretch()
        row.addWidget(button('Cancelar', self.reject))
        row.addWidget(button('Guardar firma', self.keep, '', 'primary'))
        box.addLayout(row)

    def draw(self, p):
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor('#12305a'), 3.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        for line in self.lines:
            path = QPainterPath(line[0])
            for a, b in zip(line, line[1:]):
                path.quadTo(a, (a + b) / 2)
            p.drawPath(path)

    def paint_pad(self, _event):
        p = QPainter(self.pad)
        p.fillRect(self.pad.rect(), QColor('#ffffff'))
        p.setPen(QPen(QColor('#c6d1d1'), 1))
        p.drawLine(40, 165, 520, 165)
        self.draw(p)

    def keep(self):
        if not any(len(x) > 3 for x in self.lines):
            return
        big = QImage(1120, 420, QImage.Format.Format_ARGB32_Premultiplied)
        big.fill(0)
        p = QPainter(big)
        p.scale(2, 2)
        self.draw(p)
        p.end()
        xs, ys = [q.x() * 2 for x in self.lines for q in x], [q.y() * 2 for x in self.lines for q in x]
        big = big.copy(round(min(xs)) - 10, round(min(ys)) - 10, round(max(xs) - min(xs)) + 20, round(max(ys) - min(ys)) + 20)
        STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
        big.save(str(SIGN))
        SIGN.chmod(0o600)
        self.accept()
