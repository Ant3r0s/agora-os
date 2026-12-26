#!/usr/bin/python
"""El Monitor de Ágora: cada programa es un edificio, más alto cuanta más memoria gasta y con más luces cuanto más trabaja."""
import math
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path.home() / '.local/share/taller')]
from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer, QVariantAnimation, pyqtSignal  # noqa: E402
from PyQt6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF  # noqa: E402
from PyQt6.QtWidgets import QAbstractItemView, QFrame, QHBoxLayout, QHeaderView, QStackedWidget, QTableWidget, QTableWidgetItem, QToolTip, QVBoxLayout, QWidget  # noqa: E402

import casa  # noqa: E402
import monitor_motor as motor  # noqa: E402
import vitral  # noqa: E402
from archivos_motor import size  # noqa: E402
from archivos_piezas import behind  # noqa: E402
from casa import ask, button, label  # noqa: E402
from vitral_iconos import app_icon  # noqa: E402
from vitral_piezas import ink, soft  # noqa: E402

APP = 'org.nimbo.Monitor'
SHADES = ('#ff8f6b', '#25c0c8', '#f5b21d', '#5a8df0', '#9b6be0', '#2fb8a0', '#ee6fae', '#7cc043', '#d6457c', '#29a3e0')


def percent(n):
    return f'{n:.1f} %'.replace('.', ',')


def shade(g):
    return '#7f989e' if g['base'] else SHADES[sum(map(ord, g['clave'])) % len(SHADES)]


class Barrio(QWidget):
    """Los edificios. Los más altos, detrás."""
    chosen = pyqtSignal(object)

    def __init__(self):
        super().__init__()
        self.rows, self.highs, self.spots, self.over, self.pick = [], {}, [], None, None
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName('Programas en marcha')
        self.grow = QVariantAnimation(self, duration=700, startValue=0.0, endValue=1.0)
        self.grow.valueChanged.connect(self.step)
        self.old, self.new = {}, {}

    def put(self, rows):
        self.rows = [g for g in rows if g['memoria'] > 12_000_000][:24]
        top = max([g['memoria'] for g in self.rows] or [1])
        self.old, self.new = dict(self.highs), {g['clave']: math.sqrt(g['memoria'] / top) for g in self.rows}
        if self.pick and not any(g['clave'] == self.pick for g in self.rows):
            self.pick = None
        if vitral.unwatched(self) and self.highs:
            self.highs = dict(self.new)                  # nadie mira: sin movimiento
            self.update()
        else:
            self.grow.stop()
            self.grow.start()

    def step(self, t):
        e = 1 - (1 - t) ** 3
        self.highs = {k: self.old.get(k, 0) + (v - self.old.get(k, 0)) * e for k, v in self.new.items()}
        self.update()

    def lay(self):
        """Filas en zigzag: detrás los altos. Devuelve [(grupo, centro x, suelo y, medio ancho, alto)]."""
        n = len(self.rows)
        if not n:
            return []
        across = max(3, min(8, self.width() // 132))
        lines = [self.rows[k:k + across] for k in range(0, n, across)]
        wide = self.width() / across
        half = min(44, wide * .34)
        tops = [max(self.new.get(g['clave'], 0) for g in line) for line in lines]
        feet = half + 42                                 # el pie del edificio y sus dos letreros
        tall = max(24, (self.height() - half * .5 - feet * len(lines)) / max(.1, sum(tops)))
        out, floor = [], half * .5
        for line, top in zip(lines, tops):
            floor += top * tall
            order = sorted(range(len(line)), key=lambda k: abs(k - (len(line) - 1) / 2) - k * .001)      # el mayor en medio
            left = (self.width() - wide * len(line)) / 2
            for g, k in zip(line, order):
                out.append((g, left + wide * (k + .5), floor, half, max(7, self.highs.get(g['clave'], 0) * tall)))
            floor += feet
        return out

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        night, self.spots = vitral.dark(), []
        for g, x, y, w, h in self.lay():
            color, lit = QColor(shade(g)), g['clave'] in (self.over, self.pick)
            hh = w * .5
            up = QPointF(0, -h)
            A, B, C, D = QPointF(x - w, y), QPointF(x, y + hh), QPointF(x + w, y), QPointF(x, y - hh)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 12, 18, 60 if night else 26))
            p.drawPolygon(QPolygonF([A + QPointF(8, 6), B + QPointF(12, 8), C + QPointF(26, 4), D + QPointF(14, 0)]))
            floors = max(1, round(h / 17))
            on = min(1.0, g['cpu'] / 25)                 # cuántas ventanas encendidas
            line = QPen(QColor(255, 255, 255, 190 if lit else 90), 1.6 if lit else .9)
            for a, b, dim, side in ((A, B, 100, 0), (B, C, 128, 1)):
                for f in range(floors):
                    for c in range(3):
                        u0, u1, v0, v1 = c / 3, (c + 1) / 3, f / floors, (f + 1) / floors
                        q = [a + (b - a) * u0 + up * v0, a + (b - a) * u1 + up * v0, a + (b - a) * u1 + up * v1, a + (b - a) * u0 + up * v1]
                        seed = (f * 7 + c * 13 + side * 5 + len(g['clave'])) % 17 / 17
                        tone = QColor('#ffe7a8') if seed < on else color.darker(dim + int(seed * 26)) if night or side else color.lighter(104 + int(seed * 14))
                        tone.setAlpha(235 if seed < on else 215)
                        p.setPen(QPen(QColor(255, 255, 255, 60), .7))
                        p.setBrush(tone)
                        p.drawPolygon(QPolygonF(q))
                p.setPen(line)
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPolygon(QPolygonF([a, b, b + up, a + up]))
            roof = QColor(*(round(c + (255 - c) * .38) for c in (color.red(), color.green(), color.blue())))
            p.setPen(line)
            p.setBrush(roof)
            p.drawPolygon(QPolygonF([A + up, B + up, C + up, D + up]))
            icon = app_icon(g['icono'] or g['nombre'])
            if icon is not None and not icon.isNull() and w > 26:
                s = 26
                icon.paint(p, round(x - s / 2), round(y - h - s * .72), s, s)
            font = QFont(self.font())
            font.setPixelSize(12)
            font.setWeight(QFont.Weight.DemiBold)
            p.setFont(font)
            p.setPen(ink())
            wide = w * 2 + 34
            p.drawText(QRectF(x - wide / 2, y + hh + 3, wide, 16), Qt.AlignmentFlag.AlignCenter, p.fontMetrics().elidedText(g['nombre'], Qt.TextElideMode.ElideRight, int(wide)))
            p.setPen(soft())
            font.setWeight(QFont.Weight.Normal)
            p.setFont(font)
            p.drawText(QRectF(x - wide / 2, y + hh + 18, wide, 16), Qt.AlignmentFlag.AlignCenter, size(g['memoria']))
            self.spots.append((QRectF(x - w, y - h - hh, 2 * w, h + 2 * hh + 34), g))

    def at(self, pos):
        return next((g for r, g in reversed(self.spots) if r.contains(pos)), None)

    def mouseMoveEvent(self, event):
        g = self.at(event.position())
        key = g['clave'] if g else None
        if key != self.over:
            self.over = key
            self.setCursor(Qt.CursorShape.PointingHandCursor if g else Qt.CursorShape.ArrowCursor)
            QToolTip.showText(event.globalPosition().toPoint(), f'{g["nombre"]}: {size(g["memoria"])}, procesador {g["cpu"]:.0f} %' if g else '', self)
            self.update()

    def leaveEvent(self, _event):
        self.over = None
        self.update()

    def mousePressEvent(self, event):
        g = self.at(event.position())
        self.pick = g['clave'] if g else None
        self.chosen.emit(g)
        self.update()

    def keyPressEvent(self, event):
        step = {Qt.Key.Key_Right: 1, Qt.Key.Key_Left: -1, Qt.Key.Key_Down: 4, Qt.Key.Key_Up: -4}.get(event.key())
        if step and self.rows:
            keys = [g['clave'] for g in self.rows]
            k = max(0, min(len(keys) - 1, (keys.index(self.pick) if self.pick in keys else -step) + step))
            self.pick = keys[k]
            self.chosen.emit(self.rows[k])
            self.update()
        else:
            super().keyPressEvent(event)


class Medida(QFrame):
    """Una medida del equipo, con su barra de vidrio."""

    def __init__(self, name):
        super().__init__()
        self.name, self.part, self.text = name, 0.0, ''
        self.setMinimumSize(110, 52)

    def put(self, part, text):
        self.part, self.text = max(0.0, min(1.0, part)), text
        self.setAccessibleName(f'{self.name}: {text}')
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        font = QFont(self.font())
        font.setPixelSize(12)
        p.setFont(font)
        p.setPen(soft())
        p.drawText(QRectF(2, 0, self.width(), 16), Qt.AlignmentFlag.AlignLeft, self.name)
        font.setWeight(QFont.Weight.Bold)
        font.setPixelSize(14)
        p.setFont(font)
        p.setPen(ink())
        p.drawText(QRectF(2, 15, self.width() - 4, 19), Qt.AlignmentFlag.AlignLeft, self.text)
        n = max(6, self.width() // 13)
        w = (self.width() - 4) / n
        color = QColor('#ff5d4d' if self.part > .9 else '#f5b21d' if self.part > .75 else '#2fb8a0')
        for k in range(n):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(color.lighter((100, 118, 92)[k % 3]) if k < round(self.part * n) else QColor(255, 255, 255, 34) if vitral.dark() else QColor(16, 60, 70, 28))
            p.drawPolygon(QPolygonF([QPointF(2 + k * w, 48), QPointF(4 + k * w, 38), QPointF(k * w + w, 38), QPointF(k * w + w - 2, 48)]))


class Ventana(casa.Ventana):
    least = (460, 400)

    def __init__(self, shell):
        super().__init__(shell, 'Monitor', (980, 700))
        self.now, self.last, self.busy = None, None, False
        box = QVBoxLayout(self)
        box.setContentsMargins(16, 12, 16, 12)
        box.setSpacing(8)
        top = QHBoxLayout()
        top.setSpacing(16)
        self.gauges = {}
        for key, name in (('ram', 'Memoria'), ('cpu', 'Procesador'), ('grafica', 'Gráfica'), ('disco', 'Disco'), ('cambio', 'Memoria en disco')):
            self.gauges[key] = Medida(name)
            top.addWidget(self.gauges[key], 1)
        self.b_list = button('Lista', self.flip, 'Verlo en lista', 'mini', True)
        top.addWidget(self.b_list)
        box.addLayout(top)
        self.pile = QStackedWidget()
        self.town, self.table = Barrio(), QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(['Programa', 'Memoria', 'Procesador', 'Procesos'])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.itemSelectionChanged.connect(self.from_table)
        self.pile.addWidget(self.town)
        self.pile.addWidget(self.table)
        box.addWidget(self.pile, 1)
        self.card = QFrame()
        self.card.setObjectName('card')
        row = QHBoxLayout(self.card)
        row.setContentsMargins(16, 9, 10, 9)
        self.fact = label('', '', True)
        row.addWidget(self.fact, 1)
        self.b_force = button('Forzar el cierre', lambda: self.end(True), 'Se pierde lo que no esté guardado', 'danger')
        self.b_end = button('Cerrar', self.end, 'Le pide que se cierre, como con su botón', 'primary')
        row.addWidget(self.b_force)
        row.addWidget(self.b_end)
        box.addWidget(self.card)
        self.hint = label('Toca un edificio para ver qué gasta o cerrarlo. Cuantas más luces, más trabaja.', 'muted', True)
        box.addWidget(self.hint)
        self.town.chosen.connect(self.choose)
        self.choose(None)
        self.timer = QTimer(self, interval=2500)
        self.timer.timeout.connect(self.look)
        self.timer.start()
        self.keys([('Ctrl+W', self.close), ('Delete', self.end)])
        self.look()

    def look(self):
        if self.busy or self.isMinimized() or not self.isVisible() and self.last:
            return                                       # sin nadie mirando, no gasta
        self.busy = True

        def got(value):
            self.busy = False
            if isinstance(value, dict):
                self.show_it(value)
        behind(self, motor.look, got, 'monitor', 1)

    def show_it(self, value):
        self.last, t = value, value['total']
        g = self.gauges
        g['ram'].put(t['usada'] / t['ram'], f'{size(t["usada"])} de {size(t["ram"])}')
        g['cpu'].put(t['cpu'] / 100, f'{t["cpu"]:.0f} %' + (f', {t["calor"]:.0f} °C' if t['calor'] else ''))
        g['disco'].put(t['disco'].percent / 100, f'{size(t["disco"].free)} libres')
        g['cambio'].put(t['cambio'] / t['cambio_total'] if t['cambio_total'] else 0, size(t['cambio']))
        g['grafica'].setVisible(bool(t['grafica']))
        if t['grafica']:
            used, whole, busy = t['grafica']
            g['grafica'].put(used / max(1, whole), f'{size(used)}' + (f', {busy} %' if busy is not None else ''))
        self.town.put(value['grupos'])
        self.fill()
        if self.now:
            self.now = next((x for x in value['grupos'] if x['clave'] == self.now['clave']), None)
            self.tell()

    def fill(self):
        rows, key = self.last['grupos'], self.now and self.now['clave']
        self.table.blockSignals(True)
        self.table.setRowCount(len(rows))
        for y, g in enumerate(rows):
            for x, text in enumerate((g['nombre'], size(g['memoria']), percent(g['cpu']), str(len(g['pids'])))):
                item = QTableWidgetItem(text)
                item.setData(Qt.ItemDataRole.UserRole, g['clave'])
                if x:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.table.setItem(y, x, item)
            if g['clave'] == key:
                self.table.selectRow(y)
        self.table.blockSignals(False)

    def from_table(self):
        item = self.table.currentItem()
        key = item and item.data(Qt.ItemDataRole.UserRole)
        self.town.pick = key
        self.choose(next((g for g in self.last['grupos'] if g['clave'] == key), None))

    def flip(self):
        self.pile.setCurrentIndex(int(self.b_list.isChecked()))

    def choose(self, g):
        self.now = g
        self.b_force.hide()
        self.tell()

    def tell(self):
        g = self.now
        self.card.setVisible(bool(g))
        self.hint.setVisible(not g)
        if g:
            n = len(g['pids'])
            self.fact.setText(f'{g["nombre"]}: {size(g["memoria"])} de memoria, {percent(g["cpu"])} del procesador, {n} proceso{"s" * (n != 1)}.' + (' Es parte del sistema y no se cierra desde aquí.' if g['base'] else ''))
            self.b_end.setVisible(not g['base'])

    def end(self, force=False):
        g = self.now
        if not g or g['base']:
            return
        what = 'Se cierra de golpe y se pierde lo que no esté guardado.' if force else 'Se le pide que se cierre. Si tiene algo sin guardar, guárdalo antes.'
        if ask(self, f'¿Cerrar {g["nombre"]}?', what, (), (('no', 'No', ''), ('si', 'Forzar el cierre' if force else 'Cerrar', 'danger' if force else 'primary'))) != 'si':
            return
        if g['clave'] == 'monitor':
            self.close()
            return
        try:
            motor.end(g, force)
        except (ValueError, OSError) as error:
            self.say(str(error))
            return
        self.say(f'Cerrando {g["nombre"]}…')
        QTimer.singleShot(3500, lambda: self.check(g))

    def check(self, g):
        if not casa.alive(self):
            return
        if motor.left(g):
            self.say(f'{g["nombre"]} sigue abierto. Puede estar preguntándote algo.')
            if self.now and self.now['clave'] == g['clave']:
                self.b_force.show()
        else:
            self.say(f'{g["nombre"]} se ha cerrado. Libera {size(g["memoria"])}.')
        self.look()

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self.look)

    def state(self):
        return {'titulo': 'Monitor', 'abre': []}


class Programa(casa.Programa):
    app_id, key, name = APP, 'monitor', 'Monitor'

    def open(self, _what):
        w = self.windows[0] if self.windows else self.add(Ventana(self))
        w.showNormal() if w.isMinimized() else None
        w.activateWindow()
        return w


if __name__ == '__main__':
    sys.exit(casa.start(Programa))
