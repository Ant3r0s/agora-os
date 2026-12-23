"""La ciudad según la calle y el calendario: nieve, lluvia, luces de Navidad, árbol, fuegos de Nochevieja y el museo."""
import json
import math
import os
import random
import time
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QPainterPath, QPen, QPolygonF

AIR = Path(os.environ.get('XDG_RUNTIME_DIR', '/tmp')) / 'nimbo-ambiente.json'
BULBS = ('#e8574a', '#f2c23e', '#55b37b', '#4f9fe0', '#c977d6')
FLAKES = [(random.random(), random.random(), .5 + random.random() * .9) for _ in range(90)]


def share(weather):
    """Centro deja aquí el tiempo para la ciudad del móvil y los habitantes. Solo código y si es de día."""
    from nimbo_permisos import _atomic
    _atomic(AIR, {'code': int(weather.get('code', -1)), 'is_day': bool(weather.get('is_day', 1)), 'at': time.time()})


def falling():
    """'nieve', 'lluvia' o ''."""
    try:
        data = json.loads(AIR.read_text())
        code = data['code'] if time.time() - data['at'] < 7200 else -1
    except (OSError, ValueError, KeyError, TypeError):
        return ''
    return 'nieve' if 71 <= code <= 77 or code in (85, 86) else 'lluvia' if 51 <= code <= 67 or 80 <= code <= 82 or code >= 95 else ''


def feast(now=None):
    """'navidad' del 8 de diciembre a Reyes; 'año' en la primera media hora de enero."""
    now = now or time.localtime()
    if (now.tm_mon, now.tm_mday, now.tm_hour) == (1, 1, 0) and now.tm_min < 30:
        return 'año'
    return 'navidad' if (now.tm_mon, now.tm_mday) >= (12, 8) or (now.tm_mon, now.tm_mday) <= (1, 6) else ''


def paint_fall(p, city, kind):
    w, h, t, u = city.width(), city.height(), city.clock, city.unit
    p.setPen(Qt.PenStyle.NoPen)
    if kind == 'nieve':
        for x, y, size in FLAKES:
            fy = (y + t * .045 * (.6 + size)) % 1
            fx = (x + math.sin(t * .7 + x * 20) * .012 + t * .006) % 1
            p.setBrush(QColor(255, 255, 255, int(130 + 110 * min(1, size))))
            p.drawEllipse(QPointF(fx * w, fy * h), 2.6 * size * u + .8, 2.6 * size * u + .8)
    else:
        p.setPen(QPen(QColor(90, 130, 175, 135), 1.3))
        for x, y, size in FLAKES:
            fy = (y + t * .75 * (.7 + size * .4)) % 1
            fx = (x - fy * .05) % 1
            p.drawLine(QPointF(fx * w, fy * h), QPointF(fx * w - 3 * u, fy * h + 13 * u * size))
        p.setPen(Qt.PenStyle.NoPen)


def paint_snow(p, city):
    """Nieve cuajada al pie de cada edificio y en las aceras."""
    u = city.unit
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 255, 255, 225))
    for lot in city.lots.values():
        for i in range(4):
            p.drawEllipse(QPointF(lot.x() + lot.width() * (.06 + i * .29), lot.bottom() + 1.5 * u), (15 + i % 2 * 6) * u, 4 * u)


def paint_lights(p, city):
    """Guirnaldas de edificio a edificio. Parpadean sin prisa y brillan de noche."""
    u, t, night = city.unit, city.clock, city.when == 'noche'
    rows = {}
    for role, lot in city.lots.items():
        if role != 'hq':
            rows.setdefault(round(lot.bottom()), []).append(lot)
    n = 0
    for lots in rows.values():
        lots.sort(key=lambda r: r.x())
        for a, b in zip(lots, lots[1:]):
            y = a.bottom() - 84 * u
            start, end = QPointF(a.right() - 8 * u, y), QPointF(b.left() + 8 * u, y)
            if end.x() - start.x() < 8 * u:
                continue
            sag = min(26, 9 + (end.x() - start.x()) * .1) * u
            path = QPainterPath(start)
            path.quadTo(QPointF((start.x() + end.x()) / 2, y + sag * 2), end)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor('#3c5a4a' if not night else '#8fa3b8'), 1.2 * u))
            p.drawPath(path)
            p.setPen(Qt.PenStyle.NoPen)
            count = max(3, int((end.x() - start.x()) / (13 * u)))
            for i in range(count):
                q = path.pointAtPercent((i + .5) / count)
                n += 1
                glow = .55 + .45 * math.sin(t * 2.1 + n * 1.7)
                c = QColor(BULBS[n % len(BULBS)])
                if night:
                    c.setAlpha(int(75 * glow))
                    p.setBrush(c)
                    p.drawEllipse(q + QPointF(0, 2.5 * u), 7.5 * u, 7.5 * u)
                c.setAlpha(int(150 + 105 * glow))
                p.setBrush(c)
                p.drawEllipse(q + QPointF(0, 2.5 * u), 2.7 * u, 3.4 * u)


def corner(city, side):
    """Rincón libre junto a la avenida, en la segunda calle. None si no cabe."""
    if city.tall or len(city.streets) < 2:
        return None
    lots = [r for k, r in city.lots.items() if k != 'hq' and abs(r.bottom() + 21 * city.unit - city.streets[1]) < 4]
    near = max((r.right() for r in lots if r.right() < city.center_x), default=0) if side < 0 else min((r.left() for r in lots if r.left() > city.center_x), default=city.width())
    edge = city.center_x + side * 38 * city.unit
    lo, hi = sorted((near + side * -18 * city.unit, edge))
    if hi - lo < 46 * city.unit:
        return None
    width = min(hi - lo, 84 * city.unit)
    middle = (lo + hi) / 2
    return QRectF(middle - width / 2, city.streets[1] - 21 * city.unit - 74 * city.unit, width, 74 * city.unit)


def paint_tree(p, city, box):
    u, t = city.unit, city.clock
    x, base = box.center().x(), box.bottom()
    wide = min(box.width(), 66 * u)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(30, 50, 80, 30))
    p.drawEllipse(QPointF(x, base), wide * .5, 4 * u)
    p.setBrush(QColor('#8a5a33'))
    p.drawRect(QRectF(x - 4 * u, base - 12 * u, 8 * u, 12 * u))
    for i, (w, y) in enumerate(((1, 10), (.78, 32), (.54, 53))):
        p.setBrush(QColor(('#2f7d57', '#38906a', '#43a37a')[i]))
        half, y0 = wide * w / 2, base - y * u
        path = QPainterPath(QPointF(x - half, y0))
        path.quadTo(QPointF(x, y0 + 7 * u), QPointF(x + half, y0))
        path.lineTo(x, y0 - 34 * u)
        path.closeSubpath()
        p.drawPath(path)
        for k in range(5 - i):
            f = (k + .5) / (5 - i) - .5
            c = QColor(BULBS[(k + i * 2) % len(BULBS)])
            c.setAlpha(int(150 + 105 * math.sin(t * 2.4 + k * 2 + i)))
            p.setBrush(c)
            p.drawEllipse(QPointF(x + f * wide * w * .86, y0 - 3 * u - (.5 - abs(f)) * 12 * u), 3 * u, 3 * u)
    star = QPolygonF()
    for i in range(10):
        a, r = i * math.pi / 5 - math.pi / 2, (8 if i % 2 == 0 else 3.6) * u * (1 + .08 * math.sin(t * 3))
        star.append(QPointF(x + math.cos(a) * r, base - 89 * u + math.sin(a) * r))
    p.setBrush(QColor('#ffd34d'))
    p.drawPolygon(star)
    for k, tint in ((-1, '#e8574a'), (1, '#4f9fe0')):
        p.setBrush(QColor(tint))
        p.drawRoundedRect(QRectF(x + k * 17 * u - 6 * u, base - 9 * u, 12 * u, 9 * u), 1.5, 1.5)
        p.setBrush(QColor('#fff2b8'))
        p.drawRect(QRectF(x + k * 17 * u - 1.2 * u, base - 9 * u, 2.4 * u, 9 * u))


def paint_museum(p, city, box, works):
    """Aquí acaban los trabajos terminados."""
    u, dark = city.unit, city.when == 'noche'
    x, y, w, h = box.x(), box.y(), box.width(), box.height()
    stone, shade = QColor('#8e97b5' if dark else '#fbf7ee'), QColor('#6c7698' if dark else '#d9cfbb')
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(30, 50, 80, 30))
    p.drawEllipse(QRectF(x - 3 * u, box.bottom() - 4 * u, w + 6 * u, 8 * u))
    p.setBrush(shade)
    p.drawRect(QRectF(x + w * .06, y + h * .34, w * .88, h * .58))
    p.setBrush(stone)
    for i in range(4):
        p.drawRect(QRectF(x + w * (.1 + i * .225), y + h * .36, w * .1, h * .54))
    p.drawRect(QRectF(x, y + h * .9, w, h * .1))
    p.drawRect(QRectF(x, y + h * .28, w, h * .09))
    p.setBrush(QColor('#8c6bb8' if not dark else '#665091'))
    p.drawPolygon(QPolygonF([QPointF(x - 2 * u, y + h * .28), QPointF(x + w / 2, y), QPointF(x + w + 2 * u, y + h * .28)]))
    p.setBrush(QColor('#ffd34d'))
    p.drawEllipse(QPointF(x + w / 2, y + h * .18), 4 * u, 4 * u)
    p.setBrush(QColor('#35536d'))
    p.drawRoundedRect(QRectF(x + w * .42, y + h * .66, w * .16, h * .26), 2, 2)
    p.setBrush(QColor('#7a5aa8'))
    label = QRectF(x + w * .1, y + h * .46, w * .8, 14 * u)
    p.drawRoundedRect(label, 4, 4)
    font = QFont('Noto Sans')
    font.setPixelSize(max(7, int(9.5 * u)))
    font.setBold(True)
    p.setFont(font)
    p.setPen(QColor('#ffffff'))
    p.drawText(label, Qt.AlignmentFlag.AlignCenter, 'MUSEO' + (f' · {works}' if works else ''))
    p.setPen(Qt.PenStyle.NoPen)


def paint_fireworks(p, city):
    w, sky, t = city.width(), city.streets[0] * .6, city.clock
    p.setPen(Qt.PenStyle.NoPen)
    for i in range(5):
        f = (t * .42 + i * .2) % 1
        seed = random.Random(int(t * .42 + i * .2) * 9 + i)
        x, y, color = seed.uniform(.08, .92) * w, seed.uniform(.15, .8) * sky, QColor(seed.choice(BULBS))
        if f < .18:
            p.setBrush(QColor(255, 240, 200))
            p.drawEllipse(QPointF(x, sky + (y - sky) * f / .18), 2.4, 2.4)
            continue
        k = (f - .18) / .82
        color.setAlpha(int(255 * (1 - k)))
        p.setBrush(color)
        for j in range(22):
            a, r = j * math.tau / 22, 74 * city.unit * (1 - (1 - k) ** 3) * (1 if j % 2 else .62)
            p.drawEllipse(QPointF(x + math.cos(a) * r, y + math.sin(a) * r + k * k * 26), 2.6, 2.6)


__all__ = ['corner', 'falling', 'feast', 'paint_fall', 'paint_fireworks', 'paint_lights', 'paint_museum', 'paint_snow', 'paint_tree', 'share']
