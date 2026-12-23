"""Bichos en la ciudad: cada uno es un problema real del PC. Cuando se arregla, salen derrotados."""
import math
import time

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QPainterPath, QPen

LOOK = {'servicio': ('#8e5bb5', 'Glitch'), 'ram': ('#d9695f', 'Tragón'), 'disco': ('#c98a2f', 'Trastero')}


def troubles(state, limit=3):
    """[(clave, tipo, texto, encargo)] de lo que va mal ahora mismo."""
    sample, found = state.get('sample') or {}, []
    for scope in ('user', 'system'):
        for line in (state.get('failed') or {}).get(scope, []):
            if line.split():
                name = line.split()[0]
                found.append(('s-' + name, 'servicio', name.removesuffix('.service') + ' está caído', f'El servicio {name} está fallando. Averigua por qué con sus registros y propón el arreglo.'))
    if sample.get('available', 9) < .6:
        found.append(('ram', 'ram', f"Quedan {sample['available']:.1f} GB de RAM".replace('.', ','), 'Queda muy poca memoria RAM. Mira qué programas gastan más y propón qué cerrar; no cierres nada sin preguntarme.'))
    if sample.get('disk', 0) >= 90:
        found.append(('disco', 'disco', f"Disco al {sample['disk']:.0f} %", 'El disco está casi lleno. Mira qué ocupa más y propón qué se puede borrar sin riesgo; no borres nada todavía.'))
    return found[:limit]


class Horde:
    """La lista viva, común a todas las ciudades abiertas."""

    def __init__(self):
        self.rows, self.since, self.fallen, self.clear = [], {}, [], {}

    def update(self, rows, now=None):
        """Devuelve cuántos han caído. Un problema tiene que faltar 20 s seguidos: así no parpadea."""
        now = time.monotonic() if now is None else now
        keys, dead = {r[0] for r in rows}, 0
        kept = {r[0]: r for r in self.rows}
        for key in list(kept):
            if key in keys:
                self.clear.pop(key, None)
            else:
                gone = self.clear.setdefault(key, now)
                if now - gone > 20:
                    self.fallen.append((kept.pop(key), now))
                    self.clear.pop(key)
                    self.since.pop(key, None)
                    dead += 1
        for r in rows:
            kept[r[0]] = r
            self.since.setdefault(r[0], now)
        self.rows, self.fallen = list(kept.values()), [f for f in self.fallen if now - f[1] < 6]
        return dead


HORDE = Horde()


def place(city, i, t):
    """Pasean por la primera calle, lejos de la torre."""
    street, wide = city.streets[min(i % 2, len(city.streets) - 1)], city.width()
    span = wide * .26
    x = wide * (.2 + .5 * (i % 2)) + math.sin(t * .22 + i * 2) * span * .5
    return QPointF(x, street + 8 * city.unit)


def body(p, kind, u, t, color, dead=0.0):
    """El bicho con los pies en (0, 0)."""
    squash = 1 + math.sin(t * 5) * .06
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(20, 30, 60, 60))
    p.drawEllipse(QPointF(0, 0), 24 * u, 5 * u)
    c = QColor(color)
    w, h = 40 * u * (2 - squash), 38 * u * squash
    p.setBrush(c)
    if kind == 'disco':
        p.drawRoundedRect(QRectF(-w / 2, -h, w, h), 4 * u, 4 * u)
        p.setPen(QPen(c.darker(135), 1.6 * u))
        p.drawLine(QPointF(-w / 2, -h * .3), QPointF(w / 2, -h * .3))
        p.drawLine(QPointF(-w / 2, -h * .75), QPointF(w / 2, -h * .75))
        p.setPen(Qt.PenStyle.NoPen)
    else:
        path = QPainterPath(QPointF(-w / 2, 0))
        path.cubicTo(-w * .62, -h * 1.15, w * .62, -h * 1.15, w / 2, 0)
        for k in range(4):                              # borde de gelatina
            x = w / 2 - w * (k + 1) / 4
            path.quadTo(x + w / 8, (6 if k % 2 else -4) * u, x, 0)
        p.drawPath(path)
        p.setBrush(c.darker(125))
        for k in (-1, 1):                               # cuernos
            horn = QPainterPath(QPointF(k * w * .2, -h * .78))
            horn.lineTo(k * w * .36, -h * 1.12)
            horn.lineTo(k * w * .38, -h * .66)
            horn.closeSubpath()
            p.drawPath(horn)
    for k in (-1, 1):
        p.setBrush(QColor('#ffffff'))
        p.drawEllipse(QPointF(k * 8 * u, -h * .54), 6 * u, 6.5 * u)
        p.setPen(QPen(QColor('#22304a'), 2 * u))
        if dead:
            for a, b in ((-1, -1), (-1, 1)):
                p.drawLine(QPointF(k * 8 * u + 3 * u * a, -h * .54 + 3 * u * b), QPointF(k * 8 * u - 3 * u * a, -h * .54 - 3 * u * b))
        p.setPen(Qt.PenStyle.NoPen)
        if not dead:
            p.setBrush(QColor('#22304a'))
            p.drawEllipse(QPointF(k * 8 * u + math.sin(t * .9) * 2.4 * u, -h * .52), 2.8 * u, 3.2 * u)
    p.setBrush(QColor('#22304a'))
    big = (9 + abs(math.sin(t * 6)) * 5 if kind == 'ram' else 6) * u
    p.drawRoundedRect(QRectF(-9 * u, -h * .34, 18 * u, big), 3 * u, 3 * u)
    p.setBrush(QColor('#ffffff'))
    for k in (-1, 0, 1):
        p.drawRect(QRectF(k * 5 * u - 1.6 * u, -h * .34, 3.2 * u, 3 * u))


def paint(p, city):
    u, t = city.unit, city.clock
    font = QFont('Noto Sans')
    font.setPixelSize(max(8, int(10 * u)))
    font.setBold(True)
    for i, (key, kind, text, _) in enumerate(HORDE.rows):
        at = place(city, i, t)
        p.save()
        p.translate(at)
        body(p, kind, u, t + i, LOOK[kind][0])
        p.setFont(font)
        wide = min(230 * u, p.fontMetrics().horizontalAdvance(text) + 16 * u)
        tag = QRectF(-wide / 2, -64 * u, wide, 17 * u)
        p.setBrush(QColor(LOOK[kind][0]))
        p.drawRoundedRect(tag, 6 * u, 6 * u)
        p.setPen(QColor('#ffffff'))
        p.drawText(tag, Qt.AlignmentFlag.AlignCenter, p.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, int(wide - 8 * u)))
        p.restore()
        city.hits.append((QRectF(at.x() - 30 * u, at.y() - 66 * u, 60 * u, 70 * u), 'bicho', key))
    for j, (row, at) in enumerate(HORDE.fallen):
        f = min(1, (time.monotonic() - at) / 5)
        spot = place(city, j, t)
        p.save()
        p.setOpacity(1 - f)
        p.translate(spot.x(), spot.y() - 70 * u * f)
        p.rotate(f * 200)
        p.scale(1 - .5 * f, 1 - .5 * f)
        body(p, row[1], u, t, LOOK[row[1]][0], 1)
        p.restore()
