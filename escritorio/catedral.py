"""La catedral del año: cada día con trabajo es una ventana, y cada trabajo terminado, un vidrio del color de su edificio."""
import datetime
import math
import random
import time
from collections import Counter

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF, QRadialGradient

import vitral_ciudad as ciudad

MONTHS = ('enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre')
LEAD = '#1c2f3a'


def colour(row):
    """El color de un trabajo: el de su edificio o, si no lo tuvo, el de quien lo hizo."""
    home = next((k for k in row['team'] if k in ciudad.BY_ID), None)
    motor = ' '.join(map(str, row['motor']))
    return ciudad.BY_ID[home]['col'] if home else ciudad.CLAUDE if 'claude' in motor else ciudad.LOCAL if 'local' in motor else ciudad.GPT


def days(asked, year=None):
    """{día: [colores]} con lo terminado bien, en orden."""
    found = {}
    for r in sorted(asked, key=lambda r: r['at']):
        if not r['busy'] and not r['fail']:
            day = datetime.date.fromtimestamp(r['end'] or r['at'])
            if year in (None, day.year):
                found.setdefault(day, []).append(colour(r))
    return found


def _split(shape, line):
    """Parte un polígono convexo por una recta (punto, dirección)."""
    (px, py), (dx, dy) = line
    side = lambda q: (q[0] - px) * dy - (q[1] - py) * dx
    halves = ([], [])
    for a, b in zip(shape, shape[1:] + shape[:1]):
        sa, sb = side(a), side(b)
        halves[sa > 0].append(a)
        if (sa > 0) != (sb > 0):
            k = sa / (sa - sb)
            cut = (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k)
            halves[0].append(cut)
            halves[1].append(cut)
    return halves


def _area(shape):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(shape, shape[1:] + shape[:1]))) / 2


def shards(count, box, seed):
    """Trocea un rectángulo en vidrios irregulares, siempre igual para la misma semilla."""
    rng = random.Random(seed)
    x, y, w, h = box
    pieces = [[(x, y), (x + w, y), (x + w, y + h), (x, y + h)]]
    while len(pieces) < count:
        big = max(range(len(pieces)), key=lambda k: _area(pieces[k]))
        shape = pieces.pop(big)
        xs, ys = [p[0] for p in shape], [p[1] for p in shape]
        wide = max(xs) - min(xs) > max(ys) - min(ys)
        turn = rng.uniform(-.5, .5) + (math.pi / 2 if wide else 0)
        middle = (sum(xs) / len(xs) + rng.uniform(-.1, .1) * (max(xs) - min(xs)), sum(ys) / len(ys) + rng.uniform(-.1, .1) * (max(ys) - min(ys)))
        halves = _split(shape, (middle, (math.cos(turn), math.sin(turn))))
        pieces += [p for p in halves if len(p) > 2] or [shape]
    return sorted(pieces, key=lambda p: -sum(q[1] for q in p) / len(p))


def arch(box):
    """Una ventana ojival."""
    x, y, w, h = box.x(), box.y(), box.width(), box.height()
    spring = y + min(h * .5, w * .87)
    path = QPainterPath(QPointF(x, y + h))
    path.lineTo(x, spring)
    path.quadTo(QPointF(x + w * .04, y + (spring - y) * .35), QPointF(x + w / 2, y))
    path.quadTo(QPointF(x + w * .96, y + (spring - y) * .35), QPointF(x + w, spring))
    path.lineTo(x + w, y + h)
    path.closeSubpath()
    return path


def window(p, box, colours, seed, least=16, lead=2.4):
    """Una ventana. Los trabajos se encienden de abajo arriba; lo que falta es vidrio claro, a la espera."""
    frame, rng = arch(box), random.Random(str(seed) + 'luz')
    p.save()
    p.setClipPath(frame)
    p.fillPath(frame, QColor('#dfeae8'))
    for k, piece in enumerate(shards(max(least, len(colours)), (box.x(), box.y(), box.width(), box.height()), seed)):
        shape = QPolygonF([QPointF(*q) for q in piece])
        if k < len(colours):
            c, r = QColor(colours[k]), shape.boundingRect()
            shine = QLinearGradient(r.topLeft(), r.bottomRight())
            shine.setColorAt(0, c.lighter(rng.randint(122, 150)))
            shine.setColorAt(1, c.darker(rng.randint(100, 116)))
            p.setBrush(shine)
        else:
            p.setBrush(QColor.fromHsl(rng.randint(165, 205), 60, rng.randint(206, 232)))
        p.setPen(QPen(QColor(LEAD), lead, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawPolygon(shape)
    p.restore()
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor(LEAD), lead * 2.2))
    p.drawPath(frame)


def _sheet(w, h):
    image = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(0)
    p = QPainter(image)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    return image, p


def today(asked, when=None, size=(380, 460)):
    """La ventana de un día."""
    when = when or datetime.date.today()
    image, p = _sheet(*size)
    window(p, QRectF(size[0] * .14, 8, size[0] * .72, size[1] - 16), days(asked).get(when, []), when.isoformat())
    p.end()
    return image


def rose(p, at, r, counts):
    """El rosetón: el año entero repartido por colores."""
    top = counts.most_common(24)
    total, turn = sum(n for _c, n in top), 0.0
    p.setPen(QPen(QColor(LEAD), max(1.2, r * .035)))
    p.setBrush(QColor('#dfeae8'))
    p.drawEllipse(at, r, r)
    for color, n in top:
        c, part = QColor(color), 5760 * n / total
        light = QRadialGradient(at, r)
        light.setColorAt(.2, c.lighter(150))
        light.setColorAt(1, c)
        p.setBrush(light)
        p.drawPie(QRectF(at.x() - r, at.y() - r, 2 * r, 2 * r), round(turn), round(part))
        turn += part
    p.setBrush(Qt.BrushStyle.NoBrush)
    for k in range(12):
        t = k / 12 * math.tau
        p.drawEllipse(QPointF(at.x() + math.cos(t) * r * .66, at.y() + math.sin(t) * r * .66), r * .2, r * .2)
    p.setBrush(QColor('#fff4cf'))
    p.drawEllipse(at, r * .24, r * .24)


def cathedral(asked, year, size=(1600, 1200)):
    """La fachada: doce ventanas, una por mes, con un vidrio por trabajo, y el rosetón del año."""
    w, h = size
    found = days(asked, year)
    image, p = _sheet(w, h)
    sky = QLinearGradient(0, 0, 0, h)
    for k, c in enumerate(('#1b3a52', '#4d7f92', '#e8b48c')):
        sky.setColorAt(k / 2, QColor(c))
    p.fillRect(0, 0, w, h, sky)
    stone, edge = QColor('#e9e4d8'), QPen(QColor('#b9b09c'), 3)
    p.setPen(edge)

    def wall(points):
        g = QLinearGradient(0, 0, w, 0)
        g.setColorAt(0, stone.lighter(104))
        g.setColorAt(1, stone.darker(112))
        p.setBrush(g)
        p.setPen(edge)
        p.drawPolygon(QPolygonF([QPointF(x * w, y * h) for x, y in points]))
    wall([(.2, .97), (.2, .36), (.5, .07), (.8, .36), (.8, .97)])
    for x in (.05, .78):
        wall([(x, .97), (x, .3), (x + .085, .04), (x + .17, .3), (x + .17, .97)])
    counts = Counter(c for row in found.values() for c in row)
    rose(p, QPointF(w * .5, h * .29), h * .115, counts)
    spots = [(.075, .33), (.075, .65), (.803, .33), (.803, .65)]
    middle = [(.232 + k * .137, y) for y in (.44, .7) for k in range(4)]
    order = [spots[0], *middle[:4], spots[2], spots[1], *middle[4:], spots[3]]
    font = QFont(ciudad.font(15))
    font.setPixelSize(round(h * .017))
    for month, (x, y) in enumerate(order, 1):
        colours = [c for day, row in sorted(found.items()) if day.month == month for c in row]
        box = QRectF(x * w, y * h, .122 * w, .215 * h)
        window(p, box, colours[-220:], f'{year}-{month}', 18, 1.6)
        p.setPen(QColor('#5a5343'))
        p.setFont(font)
        p.drawText(QRectF(box.x() - 20, box.bottom() + 3, box.width() + 40, h * .026), Qt.AlignmentFlag.AlignCenter, MONTHS[month - 1].capitalize())
    p.fillRect(QRectF(0, h * .97, w, h * .03), QColor('#33525c'))
    p.end()
    return image


def sentence(asked, when=None):
    when = when or datetime.date.today()
    found = days(asked)
    n, year = len(found.get(when, [])), sum(len(v) for d, v in found.items() if d.year == when.year)
    windows = sum(d.year == when.year for d in found)
    return (f"Hoy {n} {'vidrio' if n == 1 else 'vidrios'}. " if n else 'Hoy todavía no hay ningún vidrio de color: cada pedido terminado pone uno. ') + f'En {when.year} van {year}, en {windows} {"día" if windows == 1 else "días"}.'


def stamp(when=None):
    return time.strftime('%Y-%m-%d', (when or datetime.date.today()).timetuple())
