"""Una imagen que se mira, se recorta y se marca. La usan el Visor y las capturas."""
import math

from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QFontMetricsF, QImage, QPainter, QPainterPath, QPen, QPolygonF, QTransform
from PyQt6.QtWidgets import QInputDialog, QWidget

COLORS = ('#ff5d4d', '#f5b21d', '#22c08f', '#29a3e0', '#9b6be0', '#10262d', '#ffffff')
TOOLS = (('mano', 'Mover'), ('recorte', 'Recortar'), ('flecha', 'Flecha'), ('marco', 'Marco'), ('lapiz', 'Lápiz'), ('fluor', 'Resaltar'), ('texto', 'Texto'), ('numero', 'Número'), ('tapar', 'Tapar'))


def draw_mark(p, m, size):
    """Una marca, en coordenadas de la imagen."""
    kind, color, w = m['t'], QColor(m['c']), m['w']
    a, b = QPointF(*m['p'][0]), QPointF(*m['p'][-1])
    p.setBrush(Qt.BrushStyle.NoBrush)
    pen = QPen(color, w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    if kind == 'tapar':                                  # liso: lo pixelado a veces se puede adivinar
        p.fillRect(QRectF(a, b).normalized().toAlignedRect(), QColor('#10262d'))
    elif kind == 'marco':
        p.drawRoundedRect(QRectF(a, b).normalized(), w * 1.6, w * 1.6)
    elif kind in ('lapiz', 'fluor'):
        if kind == 'fluor':
            color.setAlpha(105)
            pen.setColor(color)
            pen.setWidthF(w * 5)
            pen.setCapStyle(Qt.PenCapStyle.FlatCap)
            p.setPen(pen)
        path = QPainterPath(a)
        for x, y in m['p'][1:]:
            path.lineTo(x, y)
        p.drawPath(path)
    elif kind == 'flecha':
        long = math.hypot(b.x() - a.x(), b.y() - a.y())
        if long > 2:
            ux, uy, head = (b.x() - a.x()) / long, (b.y() - a.y()) / long, min(long * .6, w * 4.6)
            neck = QPointF(b.x() - ux * head * .8, b.y() - uy * head * .8)
            p.drawLine(a, neck)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(color)
            p.drawPolygon(QPolygonF([b, QPointF(b.x() - ux * head - uy * head * .55, b.y() - uy * head + ux * head * .55), QPointF(b.x() - ux * head + uy * head * .55, b.y() - uy * head - ux * head * .55)]))
    elif kind in ('texto', 'numero'):
        font = QFont('Inter')
        font.setPixelSize(max(9, round(w * 6)))
        font.setWeight(QFont.Weight.Bold)
        p.setFont(font)
        ink = QColor('#ffffff' if color.lightness() < 165 else '#10262d')
        text, fm = m['x'], QFontMetricsF(font)
        if kind == 'numero':
            r = w * 5
            box = QRectF(a.x() - r, a.y() - r, 2 * r, 2 * r)
            radius = r
        else:
            lines = text.split('\n')
            box = QRectF(a.x(), a.y(), max(fm.horizontalAdvance(x) for x in lines) + w * 5, fm.height() * len(lines) + w * 2.4)
            radius = w * 2
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        p.drawRoundedRect(box, radius, radius)
        p.setPen(ink)
        p.drawText(box, Qt.AlignmentFlag.AlignCenter, text)


class Foto(QWidget):
    changed = pyqtSignal()
    stepped = pyqtSignal(int)                            # rueda o borde: la siguiente imagen
    done_crop = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.image, self.marks, self.past, self.ahead = QImage(), [], [], []
        self.tool, self.color, self.width_, self.zoom, self.off = 'mano', COLORS[0], 1.0, 0.0, QPointF()
        self.grip, self.live, self.crop, self.saved, self.movie = None, None, None, 0, None
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumSize(120, 90)

    # ----- qué se ve -----
    def show_image(self, image, keep=False):
        self.image, self.marks, self.past, self.ahead, self.crop, self.live, self.saved = image, [], [], [], None, None, 0
        if not keep:
            self.zoom, self.off = 0.0, QPointF()
        self.update()
        self.changed.emit()

    def dirty(self):
        return bool(self.marks) or len(self.past) != self.saved

    def fit_scale(self):
        if self.image.isNull():
            return 1.0
        r = self.devicePixelRatioF()
        return min(1 / r, (self.width() - 8) / self.image.width(), (self.height() - 8) / self.image.height())

    def scale(self):
        return self.zoom or self.fit_scale()

    def spot(self):
        """Dónde cae la imagen dentro del hueco."""
        s = self.scale()
        w, h = self.image.width() * s, self.image.height() * s
        mx, my = max(0, (w - self.width()) / 2 + 30), max(0, (h - self.height()) / 2 + 30)
        self.off = QPointF(min(mx, max(-mx, self.off.x())), min(my, max(-my, self.off.y())))
        return QRectF((self.width() - w) / 2 + self.off.x(), (self.height() - h) / 2 + self.off.y(), w, h)

    def inside(self, pos, clip=True):
        box, s = self.spot(), self.scale()
        x, y = (pos.x() - box.x()) / s, (pos.y() - box.y()) / s
        return QPointF(min(max(x, 0), self.image.width()), min(max(y, 0), self.image.height())) if clip else QPointF(x, y)

    def line(self):
        """El grueso va con el tamaño de la imagen, para que se vea igual en todas."""
        return max(1.5, max(self.image.width(), self.image.height()) / 330) * self.width_

    def set_zoom(self, value, at=None):
        at = at or QPointF(self.width() / 2, self.height() / 2)
        here = self.inside(at, False)
        least = min(self.fit_scale(), 1 / self.devicePixelRatioF())
        self.zoom = 0.0 if value <= least * 1.01 else min(16.0, value)
        now = self.spot()
        s = self.scale()
        self.off += QPointF(at.x() - (now.x() + here.x() * s), at.y() - (now.y() + here.y() * s))
        self.update()
        self.changed.emit()

    # ----- cambios -----
    def keep(self):
        self.past.append((self.image, [dict(m) for m in self.marks]))
        self.past = self.past[-30:]
        self.ahead = []

    def _swap(self, a, b):
        if a:
            b.append((self.image, self.marks))
            self.image, self.marks = a.pop()
            self.crop = None
            self.update()
            self.changed.emit()

    def undo(self):
        self._swap(self.past, self.ahead)

    def redo(self):
        self._swap(self.ahead, self.past)

    def flat(self):
        """La imagen con todo pintado encima."""
        if not self.marks:
            return self.image
        out = self.image.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
        out.setDevicePixelRatio(1)
        p = QPainter(out)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for m in self.marks:
            draw_mark(p, m, out.size())
        p.end()
        return out

    def turn(self, degrees=0, mirror=False):
        if self.image.isNull():
            return
        flat = self.flat()
        self.keep()
        self.marks = []
        self.image = flat.mirrored(True, False) if mirror else flat.transformed(QTransform().rotate(degrees))
        self.zoom, self.crop = 0.0, None
        self.update()
        self.changed.emit()

    def cut(self):
        """Recorta por el marco."""
        if self.crop is None:
            return False
        box = self.crop.normalized().toAlignedRect().intersected(self.image.rect())
        if box.width() < 4 or box.height() < 4:
            return False
        flat = self.flat()
        self.keep()
        self.image, self.marks, self.crop, self.zoom = flat.copy(box), [], None, 0.0
        self.update()
        self.changed.emit()
        self.done_crop.emit()
        return True

    def set_tool(self, tool):
        self.tool, self.crop, self.live = tool, None, None
        self.setCursor({'mano': Qt.CursorShape.OpenHandCursor, 'texto': Qt.CursorShape.IBeamCursor}.get(tool, Qt.CursorShape.CrossCursor))
        self.update()
        self.changed.emit()

    # ----- ratón -----
    def wheelEvent(self, event):
        step = event.angleDelta().y()
        if step:
            self.set_zoom(self.scale() * (1.18 if step > 0 else 1 / 1.18), event.position())
        event.accept()

    def mousePressEvent(self, event):
        if self.image.isNull() or event.button() != Qt.MouseButton.LeftButton:
            return
        pos = event.position()
        if self.tool == 'mano':
            self.grip = (pos, QPointF(self.off))
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            return
        at = self.inside(pos)
        if self.tool == 'recorte':
            self.grip, self.crop = (at, None), QRectF(at, at)
        elif self.tool in ('texto', 'numero'):
            text = str(1 + sum(m['t'] == 'numero' for m in self.marks))
            if self.tool == 'texto':
                text, ok = QInputDialog.getMultiLineText(self, 'Texto', 'Qué pone:')
                if not ok or not text.strip():
                    return
            self.add({'t': self.tool, 'c': self.color, 'w': self.line(), 'p': [(at.x(), at.y())], 'x': text.strip()[:600]})
        else:
            self.live = {'t': self.tool, 'c': self.color, 'w': self.line(), 'p': [(at.x(), at.y())] * 2}

    def add(self, mark):
        self.keep()
        self.marks = [*self.marks, mark]
        self.update()
        self.changed.emit()

    def mouseMoveEvent(self, event):
        pos = event.position()
        if self.tool == 'mano' and self.grip:
            self.off = self.grip[1] + pos - self.grip[0]
        elif self.tool == 'recorte' and self.grip:
            self.crop = QRectF(self.grip[0], self.inside(pos))
        elif self.live:
            at = self.inside(pos)
            if self.live['t'] in ('lapiz', 'fluor'):
                self.live['p'].append((at.x(), at.y()))
            else:
                self.live['p'][-1] = (at.x(), at.y())
        else:
            return
        self.update()

    def mouseReleaseEvent(self, _event):
        if self.tool == 'mano':
            self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.grip = None
        if self.live:
            mark, self.live = self.live, None
            xs, ys = [q[0] for q in mark['p']], [q[1] for q in mark['p']]
            if max(xs) - min(xs) + max(ys) - min(ys) > 3:
                self.add(mark)
        self.update()
        self.changed.emit()

    def mouseDoubleClickEvent(self, _event):
        if self.tool == 'mano':
            self.set_zoom(1 / self.devicePixelRatioF() if not self.zoom else 0.0)
        elif self.tool == 'recorte':
            self.cut()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        if self.image.isNull():
            return
        box, s = self.spot(), self.scale()
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, s < 3)
        if self.image.hasAlphaChannel():                 # el damero de lo transparente
            p.save()
            p.setClipRect(box.intersected(QRectF(self.rect())))
            p.fillRect(box, QColor('#dfe6e6'))
            for x in range(int(max(0, box.x()) // 14), int(min(self.width(), box.right()) // 14) + 1):
                for y in range(int(max(0, box.y()) // 14), int(min(self.height(), box.bottom()) // 14) + 1):
                    if (x + y) % 2:
                        p.fillRect(x * 14, y * 14, 14, 14, QColor('#c6d1d1'))
            p.restore()
        frame = self.movie.currentImage() if self.movie is not None and not self.past and not self.marks else self.image
        p.drawImage(box, frame)
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setClipRect(box)
        p.translate(box.topLeft())
        p.scale(s, s)
        for m in [*self.marks, *([self.live] if self.live else [])]:
            draw_mark(p, m, self.image.size())
        p.restore()
        if self.crop is not None:
            c = self.crop.normalized()
            r = QRectF(box.x() + c.x() * s, box.y() + c.y() * s, c.width() * s, c.height() * s)
            shade = QPainterPath()
            shade.addRect(box)
            hole = QPainterPath()
            hole.addRect(r)
            p.fillPath(shade.subtracted(hole), QColor(6, 24, 34, 150))
            p.setPen(QPen(QColor('#ff8f6b'), 2))
            p.drawRect(r)
            p.setPen(QColor('#ffffff'))
            p.drawText(QPointF(r.x() + 6, max(14, r.y() - 6)), f'{round(c.width())} × {round(c.height())}')
