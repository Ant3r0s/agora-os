"""El ecualizador de Música: diez columnas de cristales que se suben y se bajan, y se encienden con lo que suena."""
from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF
from PyQt6.QtWidgets import QHBoxLayout, QSizePolicy, QWidget

import casa
import vitral
from casa import button, label
from vitral_piezas import ink

BANDS = (31, 62, 125, 250, 500, 1000, 2000, 4000, 8000, 16000)
TOP, STEP = 12, 2                                        # de -12 a 12 decibelios, un cristal cada dos
TONES = ('#ee4438', '#ff8f6b', '#f5b21d', '#c9c83a', '#7cc043', '#25c0c8', '#4f9fe6', '#5a6df0', '#9b6be0', '#ee4f9b')
WAYS = (('Plano', (0,) * 10), ('Más graves', (8, 7, 5, 2, 0, 0, 0, 0, 1, 1)), ('Voz clara', (-6, -4, -2, 0, 2, 5, 6, 4, 1, 0)), ('Fiesta', (7, 6, 2, 0, -2, -1, 1, 3, 6, 7)),
        ('Acústica', (3, 3, 2, 1, 1, 0, 2, 3, 3, 2)), ('De noche', (-8, -6, -3, 0, 2, 3, 3, 1, -2, -4)))


def tidy(rows):
    """Diez números de verdad, dentro de los topes."""
    try:
        rows = [max(-TOP, min(TOP, int(v))) for v in rows]
    except (TypeError, ValueError):
        rows = []
    return rows if len(rows) == len(BANDS) else [0] * len(BANDS)


def chain(rows):
    """El filtro para mpv. Antes de subir nada se baja el conjunto lo mismo: así no se rompe el sonido. Vacío si está plano."""
    if not any(rows):
        return ''
    parts = [f'volume@pre=volume={-max(0, *rows)}dB', *(f'equalizer@b{k}=f={f}:t=o:w=1:g={g}' for k, (f, g) in enumerate(zip(BANDS, rows)))]
    return '@eq:lavfi=[' + ','.join(parts) + ']'


class Columnas(QWidget):
    def __init__(self, shell, moved):
        super().__init__()
        self.shell, self.moved, self.at, self.levels = shell, moved, 0, [0.0] * 16
        self.setMinimumSize(560, 290)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName('Ecualizador: flechas para elegir y mover')
        self.clock = QTimer(self, interval=50)
        self.clock.timeout.connect(self.beat)

    def showEvent(self, event):
        super().showEvent(event)
        self.clock.start()

    def hideEvent(self, event):
        super().hideEvent(event)
        self.clock.stop()

    def beat(self):
        from musica import LISTENER
        if self.shell.song and not self.shell.sound.paused:
            self.levels = [max(a, b * .85) for a, b in zip(LISTENER.want().levels, self.levels)]
        elif max(self.levels) > .01:
            self.levels = [v * .8 for v in self.levels]
        else:
            return
        self.update()

    def cell(self):
        return self.width() / len(BANDS), (self.height() - 44) / (2 * TOP / STEP + 1)

    def put(self, k, value):
        rows = list(self.shell.eq)
        value = max(-TOP, min(TOP, value))
        if rows[k] != value:
            rows[k] = value
            self.moved(rows)
        self.update()

    def drag(self, at):
        w, h = self.cell()
        self.at = max(0, min(len(BANDS) - 1, int(at.x() / w)))
        self.put(self.at, TOP - STEP * int(max(0, at.y() - 20) / h))

    def mousePressEvent(self, event):
        self.drag(event.position())

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.MouseButton.LeftButton:
            self.drag(event.position())

    def mouseDoubleClickEvent(self, event):
        self.put(self.at, 0)

    def wheelEvent(self, event):
        self.at = max(0, min(len(BANDS) - 1, int(event.position().x() / self.cell()[0])))
        self.put(self.at, self.shell.eq[self.at] + (STEP if event.angleDelta().y() > 0 else -STEP))

    def keyPressEvent(self, event):
        way = {Qt.Key.Key_Left: (-1, 0), Qt.Key.Key_Right: (1, 0), Qt.Key.Key_Up: (0, STEP), Qt.Key.Key_Down: (0, -STEP)}.get(event.key())
        if way is None:
            return super().keyPressEvent(event)
        self.at = (self.at + way[0]) % len(BANDS)
        self.put(self.at, self.shell.eq[self.at] + way[1])
        return None

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.cell()
        small, dark, steps = QFont(self.font()), vitral.dark(), 2 * TOP // STEP + 1
        small.setPixelSize(11)
        small.setWeight(QFont.Weight.DemiBold)
        p.setFont(small)
        for k, gain in enumerate(self.shell.eq):
            level = max(self.levels[int(k * 1.6)], self.levels[min(15, int(k * 1.6) + 1)])
            x, wide = k * w + 5, w - 10
            for n in range(steps):
                here = TOP - STEP * n
                lit, y = here <= gain, 20 + n * h
                color = QColor(TONES[k])
                if lit:                                  # los encendidos laten con su banda, de abajo arriba
                    reach = (steps - n) / steps <= .12 + level * .95
                    color = color.lighter(100 + 6 * (n % 3) + (32 if reach else 0))
                    color.setAlpha(245 if reach else 190)
                else:
                    color = QColor(255, 255, 255, 26 if dark else 120)
                skew = h * .22 * (1 if (n + k) % 2 else -1)
                a, b = y + 1.3, y + h - 1.3
                shape = QPolygonF([QPointF(x, a + max(0, skew)), QPointF(x + wide, a + max(0, -skew)), QPointF(x + wide, b), QPointF(x, b)])
                p.setPen(QPen(QColor(6, 26, 36, 150) if dark else QColor(255, 255, 255, 235), 1.2))
                p.setBrush(color)
                p.drawPolygon(shape)
                if here == gain - gain % STEP:           # el de arriba, el que se coge
                    p.setPen(QPen(QColor('white') if dark else QColor('#10262d'), 1.8))
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawPolygon(shape)
            p.setPen(QColor(ink()) if not (k == self.at and self.hasFocus()) else QColor(TONES[k]))
            p.drawText(QRectF(x - 5, 0, w, 18), Qt.AlignmentFlag.AlignCenter, f'{gain:+d}' if gain else '0')
            f = BANDS[k]
            p.drawText(QRectF(x - 5, self.height() - 20, w, 18), Qt.AlignmentFlag.AlignCenter, f'{f // 1000}k' if f >= 1000 else str(f))


class Ecualizador(casa.Ask):
    """Se queda abierto mientras escuchas."""

    def __init__(self, window):
        super().__init__(window, 'Ecualizador', 'Graves a la izquierda, agudos a la derecha. Sube o baja cada columna; dos clics la dejan en cero.', buttons=(('cero', 'Dejarlo plano', ''), ('no', 'Cerrar', 'primary')))
        self.shell = window.shell
        self.board = Columnas(self.shell, self.shell.set_eq)
        self.layout().insertWidget(2, self.board, 1)
        row = QHBoxLayout()
        row.setSpacing(6)
        for name, gains in WAYS[1:]:
            row.addWidget(button(name, lambda g=gains: (self.shell.set_eq(g), self.board.update())))
        row.addStretch()
        self.layout().insertLayout(3, row)
        self.layout().insertWidget(4, label('Solo cambia lo que suena en Música.', 'muted'))
        self.setModal(False)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)

    def answer(self, key):
        if key == 'cero':
            self.shell.set_eq([0] * len(BANDS))
            return self.board.update()
        return self.close()
