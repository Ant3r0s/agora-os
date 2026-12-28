"""Iconos propios de Ágora, el cielo de tu ciudad en movimiento y la tarjeta de trabajo sincronizada con la ciudad."""
import math
import random
import time

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF, QRadialGradient
from PyQt6.QtWidgets import QPushButton, QSizePolicy, QWidget

from nimbo_equipo import TEAM

TILES = {'apps': ('#7c8cf8', '#4a5bd6'), 'files': ('#ffc75a', '#f08c2e'), 'settings': ('#8fa3b5', '#4d6377'), 'spaces': ('#5fd0c5', '#2492a0'), 'terminal': ('#3c4a63', '#161f33'),
         'jobs': ('#c58bf2', '#7d4fc4'), 'chat': ('#6cc4f7', '#2b83d6'), 'exit': ('#ff8f8f', '#d9476a')}


def tile(p, name, box, t=0.0, hot=0.0):
    """Dibuja un icono en box. hot va de 0 a 1 al pasar el ratón; t es el reloj de su animación."""
    top, low = TILES[name]
    s = box.width() / 64
    p.save()
    p.translate(box.center())
    p.scale(s * (1 + .06 * hot), s * (1 + .06 * hot))
    p.setPen(Qt.PenStyle.NoPen)
    shade = QColor(low)
    shade.setAlpha(60)
    p.setBrush(shade)
    p.drawRoundedRect(QRectF(-28, -24, 56, 56), 17, 17)
    face = QLinearGradient(0, -30, 0, 28)
    face.setColorAt(0, QColor(top))
    face.setColorAt(1, QColor(low))
    p.setBrush(face)
    p.drawRoundedRect(QRectF(-29, -30, 58, 58), 17, 17)
    p.setBrush(QColor(255, 255, 255, 46))
    p.drawRoundedRect(QRectF(-24, -27, 48, 20), 12, 12)
    p.translate(0, -1)
    white, wave = QColor('#ffffff'), math.sin(t * 5) * hot
    p.setBrush(white)
    if name == 'apps':
        for i, (x, y) in enumerate(((-9, -9), (9, -9), (-9, 9), (9, 9))):
            grow = 7 + 1.6 * hot * math.sin(t * 6 + i * 1.6)
            p.setBrush(QColor('#ffe08a') if i == 3 else white)
            p.drawRoundedRect(QRectF(x - grow, y - grow, 2 * grow, 2 * grow), 4.5, 4.5)
    elif name == 'files':
        p.setBrush(QColor('#fff1cf'))
        p.drawRoundedRect(QRectF(-18, -15, 16, 10), 3, 3)
        p.setBrush(white)
        p.drawRoundedRect(QRectF(-12, -13 - 5 * hot, 24, 20), 2, 2)
        p.setBrush(QColor('#fff6e0'))
        p.drawPolygon(QPolygonF([QPointF(-19, 16), QPointF(-19 + 2 * hot, -8 + 4 * hot), QPointF(19 + 2 * hot, -8 + 4 * hot), QPointF(19, 16)]))
        p.setBrush(QColor(low))
        p.drawRoundedRect(QRectF(-6, 3, 12, 3.4), 1.7, 1.7)
    elif name == 'settings':
        p.rotate(t * 60 * hot)
        for i in range(8):
            p.save()
            p.rotate(i * 45)
            p.drawRoundedRect(QRectF(-4, -20, 8, 11), 2.5, 2.5)
            p.restore()
        p.drawEllipse(QPointF(0, 0), 14, 14)
        p.setBrush(QColor(low))
        p.drawEllipse(QPointF(0, 0), 5.6, 5.6)
    elif name == 'spaces':
        p.setBrush(QColor(255, 255, 255, 120))
        p.drawRoundedRect(QRectF(-20 - 3 * hot, -14, 24, 18), 4, 4)
        p.setBrush(white)
        p.drawRoundedRect(QRectF(-6 + 3 * hot, -5, 26, 20), 4, 4)
        p.setBrush(QColor(low))
        p.drawRoundedRect(QRectF(-3 + 3 * hot, -2, 20, 3.4), 1.7, 1.7)
    elif name == 'terminal':
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor('#6df2b0'), 4.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawPolyline(QPolygonF([QPointF(-15, -9), QPointF(-6, 0), QPointF(-15, 9)]))
        if not hot or math.sin(t * 8) > -.2:
            p.setPen(QPen(white, 4.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(1, 10), QPointF(14, 10))
    elif name == 'jobs':                 # un robot de la ciudad
        p.drawRoundedRect(QRectF(-14, -10, 28, 22), 8, 8)
        p.drawRoundedRect(QRectF(-1.5, -18, 3, 8), 1, 1)
        p.setBrush(QColor('#ffe08a'))
        p.drawEllipse(QPointF(0, -19), 3.6 + hot * .8 * math.sin(t * 8), 3.6)
        p.setBrush(QColor(low))
        for x in (-6, 6):
            p.drawEllipse(QPointF(x + wave * 2, 0), 3, 3.8)
        p.setPen(QPen(white, 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(-18, 1), QPointF(-18, 6 - 5 * wave))
        p.drawLine(QPointF(18, 1), QPointF(18, 6 + 5 * wave))
    elif name == 'chat':                 # bocadillo con tres puntos, no el logotipo de nadie
        body = QPainterPath()
        body.addRoundedRect(QRectF(-19, -15, 38, 25), 11, 11)
        tail = QPainterPath(QPointF(-10, 7))
        tail.lineTo(-13, 18)
        tail.lineTo(1, 9)
        tail.closeSubpath()
        p.drawPath(body.united(tail))
        p.setBrush(QColor(low))
        for i in range(3):
            p.drawEllipse(QPointF(-9 + 9 * i, -2.5 - 3 * hot * max(0, math.sin(t * 8 - i))), 2.9, 2.9)
    elif name == 'exit':
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(white, 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(QRectF(-14, -12, 28, 28), 128 * 16, int((284 + 40 * wave) * 16))
        p.drawLine(QPointF(0, -17), QPointF(0, -1))
    p.restore()


class Shortcut(QPushButton):
    """Botón de «Tu PC»: su dibujo cobra vida al pasar el ratón."""

    def __init__(self, title, name, action, compact=False):
        super().__init__(title)
        self.name, self.hot, self.clock, self.compact = name, 0.0, 0.0, compact
        self.setAccessibleName(title)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clicked.connect(lambda _=False: action())
        self.setMinimumHeight(34 if compact else 48)
        self.setStyleSheet('QPushButton{text-align:left;padding:%s;}' % ('4px 4px 4px 34px' if compact else '6px 4px 6px 46px'))
        self.timer = QTimer(self)
        self.timer.setInterval(33)
        self.timer.timeout.connect(self.tick)

    def tick(self):
        inside = self.underMouse() and self.isVisible()
        self.clock += .033
        self.hot = min(1, self.hot + .16) if inside else max(0, self.hot - .12)
        if not inside and self.hot == 0:
            self.timer.stop()
            self.clock = 0
        self.update()

    def enterEvent(self, event):
        super().enterEvent(event)
        self.timer.start()

    def hideEvent(self, event):
        super().hideEvent(event)
        self.timer.stop()
        self.hot = 0

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        side = 24 if self.compact else 32
        tile(p, self.name, QRectF(6 if self.compact else 8, (self.height() - side) / 2, side, side), self.clock, self.hot)
        p.end()


def icon(name, size=64):
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    p = QPainter(pixmap)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    tile(p, name, QRectF(2, 2, size - 4, size - 4))
    p.end()
    return QIcon(pixmap)


# ---------- el tiempo ----------
def kind_of(code):
    """Código WMO → escena."""
    if code in (95, 96, 99):
        return 'tormenta'
    if code in (71, 73, 75, 77, 85, 86):
        return 'nieve'
    if code in (51, 53, 55, 56, 57):
        return 'llovizna'
    if code in (61, 63, 65, 66, 67, 80, 81, 82):
        return 'lluvia'
    if code in (45, 48):
        return 'niebla'
    return {0: 'despejado', 1: 'casi', 2: 'nubes'}.get(code, 'cubierto')


class Sky(QWidget):
    """El cielo de ahora mismo: hora real, nubes, lluvia, nieve, niebla, rayos y viento."""

    def __init__(self, compact=False):
        super().__init__()
        self.data, self.clock, self.saving, self.rng = {}, 0.0, False, random.Random(7)
        self.setFixedHeight(62 if compact else 88)
        self.setMinimumWidth(150)
        self.setAccessibleName('Tiempo en tu ciudad')
        self.drops = [(self.rng.random(), self.rng.random(), .75 + self.rng.random() * .5) for _ in range(70)]
        self.stars = [(self.rng.random(), self.rng.random() * .75, self.rng.random() * 6) for _ in range(26)]
        self.puffs = [(self.rng.random(), .12 + self.rng.random() * .4, .55 + self.rng.random() * .5, .6 + self.rng.random() * .8) for _ in range(6)]
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)

    def set_data(self, data):
        if data and data != self.data:
            self.data = dict(data)
            wind = f" · viento {data['wind']:.0f} km/h" if data.get('wind') is not None else ''
            self.setToolTip(f"{data.get('label', '')}{wind}\nActualizado a las {time.strftime('%H:%M', time.localtime(data.get('at', time.time())))}")
            self.pace()
            self.update()

    def pace(self):
        busy = kind_of(self.data.get('code', 3)) in ('lluvia', 'llovizna', 'nieve', 'tormenta')
        self.timer.setInterval(40 if busy else 80)
        if self.isVisible() and not self.saving and self.data:
            self.timer.start()
        else:
            self.timer.stop()

    def tick(self):
        import vitral
        if vitral.unwatched(self):
            return
        self.clock += self.timer.interval() / 1000
        self.update()

    def showEvent(self, event):
        super().showEvent(event)
        self.pace()

    def hideEvent(self, event):
        super().hideEvent(event)
        self.timer.stop()

    def moment(self):
        """noche, alba, dia u ocaso, con el sol real si se conoce."""
        now, rise, down = time.time(), self.data.get('sunrise'), self.data.get('sunset')
        if rise and down:
            if abs(now - rise) < 2400:
                return 'alba'
            if abs(now - down) < 2400:
                return 'ocaso'
            return 'dia' if rise < now < down else 'noche'
        return 'dia' if self.data.get('is_day', 1) else 'noche'

    def cloud(self, p, x, y, s, color):
        path = QPainterPath()
        path.setFillRule(Qt.FillRule.WindingFill)
        for dx, dy, r in ((-22, 4, 12), (-8, -5, 16), (11, -2, 14), (25, 5, 10)):
            path.addEllipse(QPointF(x + dx * s, y + dy * s), r * s, r * s)
        path.addRoundedRect(QRectF(x - 32 * s, y + 2 * s, 66 * s, 14 * s), 7 * s, 7 * s)
        p.setBrush(color)
        p.drawPath(path)

    def paintEvent(self, _):
        p, w, h, t = QPainter(self), self.width(), self.height(), self.clock
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(0, 0, w, h), 12, 12)
        p.setClipPath(clip)
        scene, when = kind_of(self.data.get('code', 3)) if self.data else 'cubierto', self.moment()
        heavy = scene in ('lluvia', 'tormenta', 'cubierto', 'niebla', 'nieve', 'llovizna')
        night = when == 'noche'
        colors = {'noche': ('#0d1b3a', '#2f4a7c'), 'dia': ('#4aa8ea', '#bfe4fb'), 'alba': ('#6f8fd0', '#ffc9a3'), 'ocaso': ('#5f5fa8', '#ff9f73')}[when]
        if heavy:
            colors = ('#1b2436', '#3d4c63') if night else ('#4a5568', '#8593a6') if scene == 'tormenta' else ('#7d92a8', '#c3d0dc')
        sky = QLinearGradient(0, 0, 0, h)
        sky.setColorAt(0, QColor(colors[0]))
        sky.setColorAt(1, QColor(colors[1]))
        p.fillRect(self.rect(), sky)
        p.setPen(Qt.PenStyle.NoPen)
        u, cx, cy = h / 104, w * .8, h * .4
        if night and not heavy:
            for x, y, phase in self.stars:
                p.setBrush(QColor(255, 255, 255, int(120 + 110 * math.sin(t * 1.6 + phase))))
                p.drawEllipse(QPointF(x * w, y * h), 1.2, 1.2)
            step = t % 11
            if step < .7 and scene == 'despejado':      # una fugaz de vez en cuando
                x, y = w * (.1 + step * .55), h * (.1 + step * .4)
                p.setPen(QPen(QColor(255, 255, 255, 190), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawLine(QPointF(x - 16, y - 7), QPointF(x, y))
                p.setPen(Qt.PenStyle.NoPen)
        if not heavy:
            if night:
                glow = QRadialGradient(cx, cy, 44 * u)
                glow.setColorAt(0, QColor(255, 244, 205, 90))
                glow.setColorAt(1, QColor(255, 244, 205, 0))
                p.setBrush(glow)
                p.drawEllipse(QPointF(cx, cy), 44 * u, 44 * u)
                moon = QPainterPath()
                moon.addEllipse(QPointF(cx, cy), 19 * u, 19 * u)
                bite = QPainterPath()
                bite.addEllipse(QPointF(cx + 9 * u, cy - 5 * u), 16 * u, 16 * u)
                p.setBrush(QColor('#fff3cf'))
                p.drawPath(moon.subtracted(bite))
            else:
                low = when in ('alba', 'ocaso')
                sy = h * .68 if low else cy
                glow = QRadialGradient(cx, sy, 58 * u)
                glow.setColorAt(0, QColor(255, 230, 140, 170))
                glow.setColorAt(1, QColor(255, 230, 140, 0))
                p.setBrush(glow)
                p.drawEllipse(QPointF(cx, sy), 58 * u, 58 * u)
                p.save()
                p.translate(cx, sy)
                p.rotate(t * 14)
                p.setPen(QPen(QColor('#ffd75e'), 3.4 * u, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                for i in range(10):
                    p.rotate(36)
                    p.drawLine(QPointF(0, -25 * u), QPointF(0, -(31 + 2.6 * math.sin(t * 3 + i)) * u))
                p.setPen(Qt.PenStyle.NoPen)
                p.restore()
                p.setBrush(QColor('#ff9d4d' if low else '#ffc93c'))
                p.drawEllipse(QPointF(cx, sy), 19 * u, 19 * u)
                p.setBrush(QColor(255, 255, 255, 70))
                p.drawEllipse(QPointF(cx - 5 * u, sy - 6 * u), 8 * u, 7 * u)
        wind = min(60, float(self.data.get('wind') or 8))
        count = {'despejado': 0, 'casi': 1, 'nubes': 3}.get(scene, 6)
        for i, (x, y, size, speed) in enumerate(self.puffs[:count]):
            span = w + 110 * u
            at = (x * span + t * (2 + wind * .32) * speed) % span - 55 * u
            tone = QColor('#31405a' if night else '#5b6779' if scene == 'tormenta' else '#a5b4c4' if scene in ('lluvia', 'llovizna') else '#ffffff' if not heavy else '#dce4ec')
            tone.setAlpha(215 if heavy else 235)
            self.cloud(p, at, h * (y * (.75 if heavy else 1) + .08), size * u * 1.25, tone)
        if scene in ('lluvia', 'llovizna', 'tormenta'):
            amount, lean = (26 if scene == 'llovizna' else 70), wind * .16
            p.setPen(QPen(QColor(205, 230, 255, 190), 1.1 if scene == 'llovizna' else 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            long = (5 if scene == 'llovizna' else 10) * max(.7, u)
            for x, y, speed in self.drops[:amount]:
                fall = (y + t * speed * (.9 if scene == 'llovizna' else 1.7)) % 1.1
                px, py = (x * (w + 30) + fall * lean * 4) % (w + 30) - 10, fall * h
                p.drawLine(QPointF(px, py), QPointF(px + lean * .8, py + long))
                if fall > 1.0 and scene != 'llovizna':
                    p.drawArc(QRectF(px - 4, h - 5, 8, 4), 0, 180 * 16)
            p.setPen(Qt.PenStyle.NoPen)
        if scene == 'nieve':
            p.setBrush(QColor(255, 255, 255, 235))
            for x, y, speed in self.drops[:46]:
                fall = (y + t * speed * .22) % 1.05
                p.drawEllipse(QPointF((x * w + math.sin(t * 1.3 + y * 20) * 7) % w, fall * h), 1.3 + speed, 1.3 + speed)
            p.drawRoundedRect(QRectF(-4, h - 6, w + 8, 12), 6, 6)
        if scene == 'niebla':
            for i in range(5):
                p.setBrush(QColor(240, 245, 250, 92))
                p.drawRoundedRect(QRectF(-30 + 22 * math.sin(t * .35 + i * 1.7), h * (.2 + i * .16), w + 60, h * .11), 9, 9)
        if scene == 'tormenta':
            step = t % 5.2
            if step < .34 and int(step * 24) % 3 != 1:
                p.fillRect(self.rect(), QColor(255, 255, 255, 60))
                x = w * (.35 + .4 * ((int(t / 5.2) * .37) % 1))
                p.setBrush(QColor('#fff2a8'))
                p.drawPolygon(QPolygonF([QPointF(x, h * .3), QPointF(x - 11 * u, h * .62), QPointF(x - 1 * u, h * .6), QPointF(x - 8 * u, h * .95), QPointF(x + 12 * u, h * .52), QPointF(x + 2 * u, h * .54), QPointF(x + 9 * u, h * .3)]))
        # temperatura sobre una sombra suave: se lee en cualquier cielo
        temp = f"{self.data['temp']:.0f}°" if self.data.get('temp') is not None else '…'
        veil = QLinearGradient(0, 0, w * .62, 0)
        veil.setColorAt(0, QColor(15, 30, 55, 120))
        veil.setColorAt(1, QColor(15, 30, 55, 0))
        p.fillRect(QRectF(0, 0, w * .62, h), veil)
        font = QFont('Noto Sans', max(16, int(27 * u)))
        font.setBold(True)
        p.setFont(font)
        p.setPen(QColor('#ffffff'))
        p.drawText(QRectF(14, h * .06, w * .6, h * .52), Qt.AlignmentFlag.AlignVCenter, temp)
        font = QFont('Noto Sans', max(8, int(9.5 * u)))
        font.setBold(True)
        p.setFont(font)
        p.drawText(QRectF(15, h * .58, w - 24, h * .32), Qt.AlignmentFlag.AlignVCenter, self.data.get('label', 'Consultando…'))
        p.end()


# ---------- trabajo en curso ----------
def working(talks, jobs, asks, engine='', outside=()):
    """La misma lectura que hace la ciudad, en una lista: [{role, name, text, state, conv, agent, slot}]."""
    rows = []
    for ask in asks:
        rows.append(dict(role=ask['slot'] if ask['slot'] in TEAM else 'hq', name='Necesita tu permiso', text=ask['text'], state='permiso', ask=ask['id']))
    waiting = {a['conv'] for a in asks}
    for talk in talks:
        if talk.get('status') != 'ejecutando':
            continue
        if talk['id'] not in waiting:
            role = talk['slot'] if talk.get('slot') in TEAM else 'hq'
            rows.append(dict(role=role, name=TEAM[role].title.capitalize() if role != 'hq' else 'Claude' if talk.get('route') == 'claude' else 'Codex', text=talk.get('last', ''), state='trabajando',
                             conv=talk['id'], slot=talk.get('slot', 'centro')))
        rows += helpers(talk)
    for job in jobs:
        if job.get('status') not in ('preparando', 'ejecutando'):
            continue
        ask = job.get('ask')
        rows.append(dict(role='hq', name=f"Encargo {job.get('task') or ''}".strip(), text='Pide permiso para ' + ask['text'] if ask else str(job.get('last') or 'Trabajando…').split(' · ', 1)[-1],
                         state='permiso' if ask else 'trabajando', job=job['id']))
        rows += helpers(job)
    for r in outside:
        if r['estado'] != 'acabado':
            rows.append(dict(role='hq', name={'claude': 'Claude', 'codex': 'ChatGPT'}[r['motor']] + ', fuera', text=f"{r['dice']} · {r['proyecto']}", state='trabajando' if r['estado'] == 'trabaja' else 'permiso', fuera=r['id']))
    return sorted(rows, key=lambda r: r['state'] != 'permiso')


def helpers(source):
    return [dict(role=a.get('role') if a.get('role') in TEAM else 'nuevo', name=a.get('name', 'Ayudante'), text=a.get('text', ''), state='trabajando', conv=source['id'], agent=a['id'])
            for a in (source.get('agents') or {}).values() if a.get('state') not in ('hecho', 'fallido')]


class Working(QWidget):
    """Tarjeta «Trabajo en curso»: quién hace qué ahora mismo. Cada fila lleva a su sitio."""
    chosen = pyqtSignal(dict)

    def __init__(self, compact=False):
        super().__init__()
        self.rows, self.hits, self.clock, self.over = [], [], 0.0, -1
        self.step, self.count = (23, 4) if compact else (31, 5)
        self.compact = compact
        self.setFixedHeight(self.step * self.count)
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAccessibleName('Trabajo en curso')
        self.timer = QTimer(self)
        self.timer.setInterval(70)
        self.timer.timeout.connect(self.tick)

    def set_rows(self, live, next_up='', favourites=()):
        """Primero lo vivo; después lo próximo; y si sobra sitio, los especialistas que más usas."""
        rows = live[:self.count]
        if len(live) > self.count:
            rows[-1] = dict(role='hq', name=f'Y {len(live) - self.count + 1} más', text='Verlos en la ciudad', state='trabajando', city=True)
        if next_up and len(rows) < self.count:
            rows.append(dict(role='reloj', name='Próxima tarea', text=next_up, state='luego', mine=True))
        busy = {r['role'] for r in rows}
        for key in favourites:
            if len(rows) >= self.count:
                break
            if key not in busy:
                rows.append(dict(role=key, name=TEAM[key].title.capitalize(), text='Libre · ' + TEAM[key].detail, state='libre'))
        if rows != self.rows:
            self.rows = rows
            self.setAccessibleDescription('. '.join(r['name'] + ': ' + r['text'] for r in rows))
            self.update()
        active = any(r['state'] in ('trabajando', 'permiso') for r in rows)
        if active and self.isVisible() and not self.timer.isActive():
            self.timer.start()
        elif not active:
            self.timer.stop()

    def tick(self):
        self.clock += .07
        self.update()

    def hideEvent(self, event):
        super().hideEvent(event)
        self.timer.stop()

    def paintEvent(self, _):
        p, t, w = QPainter(self), self.clock, self.width()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        import vitral
        tone = vitral.tone
        for i, row in enumerate(self.rows):
            y, h, live = i * self.step, self.step, row['state'] in ('trabajando', 'permiso')
            color = QColor('#c9822b' if row['state'] == 'permiso' else '#5b7f9f' if row['role'] in ('hq', 'reloj') else TEAM[row['role']].color)
            p.setPen(Qt.PenStyle.NoPen)
            if row['state'] == 'permiso' or self.over == i or live:
                back = tone('#fff1d2', 'background') if row['state'] == 'permiso' else QColor(color)
                if row['state'] != 'permiso':
                    back.setAlpha(40 if self.over == i else 22)
                p.setBrush(back)
                p.drawRoundedRect(QRectF(0, y + 1, w, h - 2), 8, 8)
            self.robot(p, QPointF(13 if self.compact else 17, y + h / 2), .62 if self.compact else .86, color, live, t + i, row['role'])
            x = 28 if self.compact else 37
            name = QFont('Noto Sans', 8 if self.compact else 9)
            name.setBold(True)
            p.setFont(name)
            p.setPen(tone('#243d55') if live or row['state'] == 'luego' else tone('#7d93a4'))
            if self.compact:
                wide = min(int(w * .42), p.fontMetrics().horizontalAdvance(row['name']) + 8)
                p.drawText(QRectF(x, y, wide, h), Qt.AlignmentFlag.AlignVCenter, p.fontMetrics().elidedText(row['name'], Qt.TextElideMode.ElideRight, wide - 4))
                place = QRectF(x + wide, y, w - x - wide - 6, h)
            else:
                p.drawText(QRectF(x, y + 1, w - x - 20, 15), Qt.AlignmentFlag.AlignVCenter, p.fontMetrics().elidedText(row['name'], Qt.TextElideMode.ElideRight, int(w - x - 20)))
                place = QRectF(x, y + 14, w - x - 8, 15)
            p.setFont(QFont('Noto Sans', 8))
            p.setPen(tone(color.darker(130).name()) if live else tone('#7d93a4'))
            p.drawText(place, Qt.AlignmentFlag.AlignVCenter, p.fontMetrics().elidedText(' '.join(row['text'].split()), Qt.TextElideMode.ElideRight, int(place.width())))
            if live and not self.compact:
                p.setPen(Qt.PenStyle.NoPen)
                for k in range(3):
                    dot = QColor(color)
                    dot.setAlpha(int(70 + 180 * max(0, math.sin(t * 6 - k * .9))))
                    p.setBrush(dot)
                    p.drawEllipse(QPointF(w - 20 + k * 6, y + 9), 1.9, 1.9)
        p.end()

    def robot(self, p, at, s, color, live, t, role):
        p.save()
        p.translate(at.x(), at.y() + (math.sin(t * 7) * 1.1 if live else 0))
        p.scale(s, s)
        p.setPen(Qt.PenStyle.NoPen)
        if not live and role != 'reloj':
            p.setOpacity(.72)
        if role == 'reloj':
            p.setBrush(QColor('#ffffff'))
            p.setPen(QPen(color, 2.4))
            p.drawEllipse(QPointF(0, 0), 11, 11)
            p.drawLine(QPointF(0, 0), QPointF(0, -6.5))
            p.drawLine(QPointF(0, 0), QPointF(4.6, 2.6))
        else:
            p.setBrush(color.lighter(120))
            p.drawRoundedRect(QRectF(-8, 1, 16, 11), 4.5, 4.5)
            p.setPen(QPen(color, 1.5))
            p.setBrush(QColor('#ffffff'))
            p.drawRoundedRect(QRectF(-10, -13, 20, 15), 6, 6)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(color)
            p.drawEllipse(QPointF(0, -15.5), 2.3, 2.3)
            p.setBrush(QColor('#243d55'))
            closed = not live or (t % 3.4) < .14
            for x in (-4, 4):
                p.drawRoundedRect(QRectF(x - 1.7, -6.2 if closed else -8, 3.4, 1.2 if closed else 4.6), .8, .8)
        p.restore()

    def mouseMoveEvent(self, event):
        over = int(event.position().y() // self.step)
        over = over if 0 <= over < len(self.rows) else -1
        if over != self.over:
            self.over = over
            self.setToolTip(self.rows[over]['name'] + '\n' + self.rows[over]['text'] if over >= 0 else '')
            self.setCursor(Qt.CursorShape.PointingHandCursor if over >= 0 else Qt.CursorShape.ArrowCursor)
            self.update()

    def leaveEvent(self, _):
        self.over = -1
        self.update()

    def mouseReleaseEvent(self, event):
        at = int(event.position().y() // self.step)
        if event.button() == Qt.MouseButton.LeftButton and 0 <= at < len(self.rows):
            self.chosen.emit(self.rows[at])


__all__ = ['Shortcut', 'Sky', 'Working', 'icon', 'kind_of', 'working']
