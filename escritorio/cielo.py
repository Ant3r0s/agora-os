#!/usr/bin/env python3
"""El Tiempo: qué hace ahora, si te va a mojar y cómo viene la semana. El cielo es un vitral que cambia con lo que hay fuera.

    cielo.py            la abre
"""
import math
import random
import sys

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt, QTimer
from PyQt6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PyQt6.QtWidgets import QHBoxLayout, QLineEdit, QMenu, QSizePolicy, QVBoxLayout, QWidget

import casa
import cielo_motor as motor
import vitral_ciudad as ciudad
from archivos_piezas import behind
from casa import button, label
from vitral_piezas import column, ink, plate, soft

APP = 'org.nimbo.Tiempo'
SKY = {('sol', True): ('#2f8fdc', '#ffd27a'), ('sol', False): ('#14275c', '#5a4a9c'), ('claros', True): ('#3f8fcc', '#f2c79a'), ('claros', False): ('#1b2c55', '#5c5a8c'), ('nube', True): ('#5d7f99', '#b9c6cf'), ('nube', False): ('#22323f', '#546676'),
       ('niebla', True): ('#8397a3', '#d5d9d6'), ('niebla', False): ('#2f3d47', '#6d7a80'), ('lluvia', True): ('#2f5a78', '#7fa6b5'), ('lluvia', False): ('#122a3c', '#3d6378'), ('nieve', True): ('#7ba4c4', '#eaf2f6'), ('nieve', False): ('#2a3f5c', '#8ea6bd'),
       ('rayo', True): ('#3a3560', '#8a78a8'), ('rayo', False): ('#191536', '#57468a')}
CLOUD = {'claros': '#f1f6f8', 'nube': '#cfdce3', 'niebla': '#cfd8d8', 'lluvia': '#a9c3d2', 'nieve': '#dfeaf2', 'rayo': '#9d92c4'}


def deg(n):
    return str(round(n))                                 # redondear a mano evita el «-0»


def mix(a, b, t):
    a, b = QColor(a), QColor(b)
    return QColor(*(round(x + (y - x) * t) for x, y in zip(a.getRgb()[:3], b.getRgb()[:3])))


def sign(p, box, kind, day):
    """El dibujo de cada tiempo, en vidrio."""
    p.save()
    p.translate(box.center())
    k = min(box.width(), box.height()) / 48
    p.scale(k, k)
    p.setPen(QPen(QColor(255, 255, 255, 120), .8))

    def poly(color, *pts):
        p.setBrush(QColor(color))
        p.drawPolygon(QPolygonF([QPointF(pts[i], pts[i + 1]) for i in range(0, len(pts), 2)]))
    if kind in ('sol', 'claros'):
        x, y, r = (0, 0, 13) if kind == 'sol' else (-7, -7, 10)
        for j in range(8):
            a, b = j / 8 * math.tau, (j + 1) / 8 * math.tau
            if day:
                m = (a + b) / 2
                poly('#ffc861', x + math.cos(m) * (r + 8), y + math.sin(m) * (r + 8), x + math.cos(a + .18) * (r + 2), y + math.sin(a + .18) * (r + 2), x + math.cos(b - .18) * (r + 2), y + math.sin(b - .18) * (r + 2))
            poly(QColor('#ffb43c' if day else '#cfd8f2').lighter(100 + j % 3 * 9), x, y, x + math.cos(a) * r, y + math.sin(a) * r, x + math.cos(b) * r, y + math.sin(b) * r)
    if kind != 'sol':
        shift = (5, 6) if kind == 'claros' else (0, -5)
        for j, pts in enumerate(((-18, 8, -10, -4, -2, 8), (-10, -4, 0, -13, -2, 8), (0, -13, 9, -5, -2, 8), (9, -5, 18, 8, -2, 8))):
            poly(QColor(CLOUD[kind]).darker(100 + j * 6), *(v + shift[i % 2] for i, v in enumerate(pts)))
    if kind == 'lluvia':
        for x in (-10, 0, 10):
            poly('#58b8f0', x, 7, x + 4, 15, x, 20, x - 4, 15)
    elif kind == 'nieve':
        for x, y in ((-10, 12), (0, 17), (10, 12)):
            poly('#ffffff', x, y - 5, x + 4, y, x, y + 5, x - 4, y)
    elif kind == 'rayo':
        poly('#ffd84f', 2, 3, -7, 14, -1, 14, -4, 23, 8, 10, 1, 10)
    elif kind == 'niebla':
        p.setPen(QPen(QColor('#dfe6e6'), 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for y in (9, 14, 19):
            p.drawLine(QPointF(-15 + y % 4 * 2, y), QPointF(13 + y % 3 * 2, y))
    p.restore()


class Cielo(QWidget):
    """El cielo de ahora: vidrios del color de la hora, el sol por donde va, y la lluvia o la nieve cayendo."""

    def __init__(self, window):
        super().__init__()
        self.window_, self.data, self.t, self.pix = window, None, 0.0, None
        self.setMinimumHeight(250)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        dice = random.Random(5)
        self.drops = [(dice.random(), dice.random(), .6 + dice.random() * .8) for _ in range(70)]
        self.clock = QTimer(self, interval=50)
        self.clock.timeout.connect(self.beat)

    def sizeHint(self):
        return QSize(700, 270)

    def put(self, data):
        self.data, self.pix = data, None
        moving = data and motor.said(data['codigo'])[1] in ('lluvia', 'nieve', 'rayo')
        self.clock.start() if moving else self.clock.stop()
        self.setAccessibleName(f"{deg(data['grados'])} grados, {motor.said(data['codigo'])[0]}" if data else 'Sin datos')
        self.update()

    def beat(self):
        if self.window_.isActiveWindow() and self.isVisible():       # detrás de otra ventana no gasta nada
            self.t += .05
            self.update()

    def resizeEvent(self, event):
        self.pix = None
        super().resizeEvent(event)

    def still(self):
        """Los vidrios del fondo: se pintan una vez y se guardan."""
        ratio = self.devicePixelRatioF()
        pix = QPixmap(round(self.width() * ratio), round(self.height() * ratio))
        pix.setDevicePixelRatio(ratio)
        pix.fill(Qt.GlobalColor.transparent)
        p = QPainter(pix)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h, dice = self.width(), self.height(), random.Random(11)
        shape = QPainterPath()
        shape.addRoundedRect(QRectF(0, 0, w, h), 18, 18)
        p.setClipPath(shape)
        kind = motor.said(self.data['codigo'])[1]
        top, low = SKY[kind, self.data['dia']]
        cols, rows = max(5, w // 110), 4
        net = [[QPointF(w * c / cols + (dice.uniform(-.3, .3) * w / cols if 0 < c < cols else 0), h * r / rows + (dice.uniform(-.28, .28) * h / rows if 0 < r < rows else 0)) for c in range(cols + 1)] for r in range(rows + 1)]
        p.setPen(QPen(QColor(255, 255, 255, 46), 1))
        for r in range(rows):
            for c in range(cols):
                a, b, d, e = net[r][c], net[r][c + 1], net[r + 1][c], net[r + 1][c + 1]
                for tri in ((a, b, d), (b, e, d)):
                    y = sum(q.y() for q in tri) / 3 / h
                    p.setBrush(mix(top, low, min(1, y ** 1.3)).lighter(dice.randint(92, 112)))
                    p.drawPolygon(QPolygonF(tri))
        day = self.data['dias'][0] if self.data['dias'] else None
        at = motor.sun_at(self.data['hora'], day['sale'], day['pone']) if day else None
        if at is not None and kind in ('sol', 'claros'):
            x, y = motor.arc(at)
            sign(p, QRectF(w * (.5 + .4 * x) - 42, h * (.84 - .58 * y) - 42, 84, 84), kind, True)
        elif kind in ('sol', 'claros'):
            p.setPen(Qt.PenStyle.NoPen)
            for _ in range(26):
                x, y, s = dice.random() * w, dice.random() * h * .7, dice.uniform(1, 2.6)
                p.setBrush(QColor(255, 255, 255, dice.randint(90, 220)))
                p.drawPolygon(QPolygonF([QPointF(x, y - s), QPointF(x + s, y), QPointF(x, y + s), QPointF(x - s, y)]))
            sign(p, QRectF(w * .78 - 40, h * .34 - 40, 80, 80), kind, False)
        else:
            sign(p, QRectF(w * .78 - 56, h * .36 - 56, 112, 112), kind, self.data['dia'])
        shade = QLinearGradient(0, 0, w * .62, 0)       # para que las letras se lean con cualquier cielo
        shade.setColorAt(0, QColor(6, 24, 36, 160))
        shade.setColorAt(1, QColor(6, 24, 36, 0))
        p.fillRect(QRectF(0, 0, w, h), shade)
        p.end()
        return pix

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        if not self.data:
            plate(p, QRectF(0, 0, w, h).adjusted(1, 1, -1, -1), '#25c0c8', 3)
            p.setPen(ink())
            p.setFont(ciudad.font(15, 600))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.window_.why or 'Mirando el cielo…')
            return
        self.pix = self.pix or self.still()
        p.drawPixmap(0, 0, self.pix)
        kind = motor.said(self.data['codigo'])[1]
        if kind in ('lluvia', 'rayo', 'nieve'):
            snow = kind == 'nieve'
            p.setPen(Qt.PenStyle.NoPen if snow else QPen(QColor(190, 226, 250, 150), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.setBrush(QColor(255, 255, 255, 210))
            for x, y, v in self.drops:
                at = (y + self.t * v * (.12 if snow else .9)) % 1.06
                px, py = (x * w + (math.sin(self.t * v + x * 9) * 12 if snow else -at * 26)) % w, at * h
                if snow:
                    p.drawPolygon(QPolygonF([QPointF(px, py - 3 * v), QPointF(px + 3 * v, py), QPointF(px, py + 3 * v), QPointF(px - 3 * v, py)]))
                else:
                    p.drawLine(QPointF(px, py), QPointF(px - 3, py + 12 * v))
        d = self.data
        p.setPen(QColor('#ffffff'))
        p.setFont(ciudad.font(15, 600))
        p.drawText(QRectF(26, 20, w - 52, 24), Qt.AlignmentFlag.AlignLeft, self.window_.place['nombre'])
        p.setFont(ciudad.font(74, 700))
        p.drawText(QRectF(24, 44, w - 48, 92), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, f"{deg(d['grados'])}°")
        p.setFont(ciudad.font(17, 600))
        p.drawText(QRectF(26, 140, w - 52, 26), Qt.AlignmentFlag.AlignLeft, motor.said(d['codigo'])[0])
        p.drawText(QRectF(26, 168, w - 52, 26), Qt.AlignmentFlag.AlignLeft, d['frase'])
        p.setFont(ciudad.font(13, 500))
        wind = f"Viento del {motor.rumbo(d['rumbo'])}, {d['viento']:.0f} km/h" if d['viento'] >= 1 else 'Sin viento'
        p.drawText(QRectF(26, h - 44, w - 52, 22), Qt.AlignmentFlag.AlignLeft, f"Se siente como {deg(d['siente'])}°.  {wind}.  Humedad {d['humedad']:.0f} %.")


class Horas(QWidget):
    """Las próximas 24 horas: la línea de grados y, debajo, la lluvia que se espera."""

    def __init__(self):
        super().__init__()
        self.rows = []
        self.setFixedHeight(168)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def put(self, rows):
        self.rows = rows
        self.setAccessibleName('Próximas horas: ' + ', '.join(f"{r['hora']} {deg(r['grados'])} grados" for r in rows[::3]))
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        box = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        plate(p, box, '#ff8f6b', 21, .5)
        if len(self.rows) < 2:
            return
        step = max(1, math.ceil(len(self.rows) / max(4, self.width() // 62)))
        wide = (box.width() - 50) / (len(self.rows) - 1)
        low, high = min(r['grados'] for r in self.rows), max(r['grados'] for r in self.rows)
        spots = [QPointF(box.x() + 25 + wide * k, 92 - 32 * ((r['grados'] - low) / max(1, high - low))) for k, r in enumerate(self.rows)]
        p.setPen(Qt.PenStyle.NoPen)
        for q, r in zip(spots, self.rows):              # la lluvia: columnas de vidrio desde abajo
            if r['lluvia'] >= 10:
                tall, c = 38 * r['lluvia'] / 100, QColor('#58b8f0')
                c.setAlpha(80 + int(1.5 * r['lluvia']))
                p.setBrush(c)
                p.drawRect(QRectF(q.x() - wide * .36, 140 - tall, wide * .72, tall))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor('#ff8f6b'), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawPolyline(QPolygonF(spots))
        for k in range(0, len(self.rows), step):
            r, q = self.rows[k], spots[k]
            p.setPen(ink())
            p.setFont(ciudad.font(13, 600))
            p.drawText(QRectF(q.x() - 30, q.y() - 26, 60, 18), Qt.AlignmentFlag.AlignCenter, f"{deg(r['grados'])}°")
            p.setPen(soft())
            p.setFont(ciudad.font(12, 500))
            p.drawText(QRectF(q.x() - 30, 143, 60, 18), Qt.AlignmentFlag.AlignCenter, 'Ahora' if not k else r['hora'])
        wet = max(self.rows, key=lambda r: r['lluvia'])
        if wet['lluvia'] >= 10:
            p.setPen(soft())
            p.drawText(box.adjusted(14, 8, -14, 0), Qt.AlignmentFlag.AlignRight, f"Lluvia: hasta {wet['lluvia']:.0f} % a las {wet['hora']}")


class Dias(QWidget):
    def __init__(self):
        super().__init__()
        self.rows = []
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def put(self, rows):
        self.rows = rows
        self.setFixedHeight(len(rows) * 46 + 12)
        self.setAccessibleName('Esta semana: ' + '. '.join(f"{r['dia']}, {motor.said(r['codigo'])[0]}, de {deg(r['min'])} a {deg(r['max'])}" for r in rows))
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        box = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        plate(p, box, '#5a8df0', 8, .5)
        if not self.rows:
            return
        low, high, roomy = min(r['min'] for r in self.rows), max(r['max'] for r in self.rows), self.width() > 560
        for k, r in enumerate(self.rows):
            y = box.y() + 6 + 46 * k
            p.setPen(ink())
            p.setFont(ciudad.font(14, 600))
            p.drawText(QRectF(18, y, 96, 46), Qt.AlignmentFlag.AlignVCenter, r['dia'])
            sign(p, QRectF(116, y + 6, 34, 34), motor.said(r['codigo'])[1], True)
            p.setFont(ciudad.font(12, 500))
            p.setPen(soft())
            if roomy:
                p.drawText(QRectF(162, y, 170, 46), Qt.AlignmentFlag.AlignVCenter, motor.said(r['codigo'])[0] + (f", {r['lluvia']:.0f} %" if r['lluvia'] >= 10 else ''))
            x0, x1 = (374 if roomy else 200), box.right() - 58
            p.setFont(ciudad.font(13, 600))
            p.drawText(QRectF(x0 - 46, y, 38, 46), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, f"{deg(r['min'])}°")
            p.setPen(ink())
            p.drawText(QRectF(x1 + 8, y, 44, 46), Qt.AlignmentFlag.AlignVCenter, f"{deg(r['max'])}°")
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(128, 150, 160, 60))
            p.drawRoundedRect(QRectF(x0, y + 19, x1 - x0, 8), 4, 4)
            a, b = ((v - low) / max(1, high - low) for v in (r['min'], r['max']))
            heat = QLinearGradient(x0, 0, x1, 0)
            for at, c in ((0, '#58b8f0'), (.5, '#f5c95f'), (1, '#ff7d5c')):
                heat.setColorAt(at, QColor(c))
            p.setBrush(heat)
            p.drawRoundedRect(QRectF(x0 + (x1 - x0) * a, y + 19, max(8, (x1 - x0) * (b - a)), 8), 4, 4)


class Ventana(casa.Ventana):
    least = (400, 420)

    def __init__(self, shell):
        super().__init__(shell, 'El Tiempo', (860, 760))
        self.rows, self.why, self.turn = motor.places(), '', 0
        self.place = self.rows[0]
        box = QVBoxLayout(self)
        box.setContentsMargins(18, 14, 18, 14)
        box.setSpacing(10)
        top = QHBoxLayout()
        self.b_place = button('', self.choose, 'Tus ciudades')
        top.addWidget(self.b_place)
        top.addStretch()
        self.find = QLineEdit()
        self.find.setPlaceholderText('Buscar otra ciudad')
        self.find.setAccessibleName('Buscar otra ciudad')
        self.find.setMaximumWidth(240)
        self.find.returnPressed.connect(self.search)
        top.addWidget(self.find)
        top.addWidget(button('↻', lambda: self.load(True), 'Mirar otra vez'))
        box.addLayout(top)
        area, inside = column()
        self.sky, self.hours, self.days = Cielo(self), Horas(), Dias()
        for w in (self.sky, self.hours, self.days):
            inside.addWidget(w)
        self.foot = label('', 'muted', True)
        inside.addWidget(self.foot)
        inside.addStretch()
        box.addWidget(area, 1)
        self.keys(((['Ctrl+R', 'F5'], lambda: self.load(True)), ('Ctrl+F', self.find.setFocus), ('Ctrl+W', self.close)))
        self.clock = QTimer(self, interval=1_200_000)
        self.clock.timeout.connect(self.load)
        self.clock.start()
        self.load()

    def load(self, fresh=False):
        self.turn += 1
        turn, place = self.turn, self.place
        self.b_place.setText(place['nombre'] + '  ▾')

        def work():
            try:
                return motor.look(place, fresh)
            except ValueError as error:
                return str(error)

        def done(got):
            if turn != self.turn:
                return
            self.why = got if isinstance(got, str) else ''
            data = None if self.why else got
            self.sky.put(data)
            self.hours.setVisible(bool(data))
            self.days.setVisible(bool(data))
            if data:
                self.hours.put(data['horas'])
                self.days.put(data['dias'])
                d = data['dias'][0] if data['dias'] else {'sale': '', 'pone': '', 'uv': 0}
                old = 'Sin conexión: esto es lo último que vi. ' if data.get('viejo') else ''
                self.foot.setText(f"{old}Sale el sol a las {d['sale']} y se pone a las {d['pone']}. Sol: {'flojo' if d['uv'] < 3 else 'moderado' if d['uv'] < 6 else 'fuerte'}. Datos de Open-Meteo, a quien solo se le dice la ciudad.")
        behind(self, work, done)

    def choose(self):
        rows = [(r['nombre'], lambda r=r: self.turn_to(r), r is self.place) for r in self.rows]
        if len(self.rows) > 1:
            rows += [None, (f"Quitar {self.place['nombre']}", self.drop)]
        if self.place is not self.rows[0]:
            rows.append((f"Ver {self.place['nombre']} al abrir", self.first))
        casa.under(self.b_place, rows)

    def turn_to(self, place):
        self.place = next((r for r in self.rows if motor.spot(r) == motor.spot(place)), place)
        if self.place not in self.rows:
            self.rows.append(self.place)
            motor.keep(self.rows)
        self.load()

    def drop(self):
        self.rows.remove(self.place)
        motor.keep(self.rows)
        self.turn_to(self.rows[0])

    def first(self):
        self.rows.remove(self.place)
        self.rows.insert(0, self.place)
        motor.keep(self.rows)
        self.say(f"{self.place['nombre']} es ahora la primera.")

    def search(self):
        words = self.find.text().strip()
        if len(words) < 2:
            return

        def work():
            try:
                return motor.find(words)
            except Exception:                            # noqa: BLE001 — sin red o caído: se dice
                return None

        def done(rows):
            if rows is None:
                return self.say('Sin conexión no puedo buscar ciudades.')
            if not rows:
                return self.say(f'No encuentro «{words}».')
            menu = casa.fill(QMenu(self), [(r['nombre'] + (f" ({r['sitio']})" if r['sitio'] else ''), lambda r=r: (self.find.clear(), self.turn_to(r))) for r in rows])
            return menu.exec(self.find.mapToGlobal(self.find.rect().bottomLeft()))
        behind(self, work, done)

    def state(self):
        return {'abre': [self.place['nombre']]}

    def on_view(self):
        d = self.sky.data
        return {'titulo': self.place['nombre'], 'texto': f"{deg(d['grados'])} grados, {motor.said(d['codigo'])[0]}. {d['frase']} " + '. '.join(f"{r['dia']}: {motor.said(r['codigo'])[0]}, {deg(r['min'])} a {deg(r['max'])}" for r in d['dias'])} if d else {}


class Programa(casa.Programa):
    app_id, key, name = APP, 'tiempo', 'Tiempo'

    def open(self, what=()):
        w = self.windows[0] if self.windows else self.add(Ventana(self))
        place = next((r for r in w.rows if what and r['nombre'] == what[0]), None)
        if place and place is not w.place:
            w.turn_to(place)
        w.activateWindow()
        return w


if __name__ == '__main__':
    sys.exit(casa.start(Programa))
