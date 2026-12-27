"""Los fondos de vidriera: lo que se ve cuando no hay nada abierto. Quietos y sin nadie dentro.

· sierra    montañas al sol, para el portátil cuando hay otra pantalla.
· mar       olas y la cola de una ballena, para la otra pantalla.
· roseton   una rosa de catedral, para el portátil cuando va solo.

Cada pieza es un trozo de vidrio con su veta y su plomo. Siempre sale el mismo dibujo; cambia con la hora.
"""
import math
import random

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF, QRadialGradient

FONDOS = {'sierra': 'La sierra', 'mar': 'El mar', 'roseton': 'El rosetón'}
W, H = 2560, 1440

# cielo: de la luz hacia fuera; luz: el sol o la luna; plomo: la junta
LIGHT = {
    'dia': dict(sky=('#fff3cf', '#ffe0b8', '#cdeaf0', '#a9d9ea', '#8cc6e2'), sun='#fff6d8', lead='#3f6670', wide=3.2, glow=120, edge=26, hill=((262, 34, 80), (214, 44, 73), (190, 46, 63), (164, 42, 54), (146, 42, 43)),
                sea=((186, 52, 74), (190, 56, 65), (196, 58, 56), (204, 56, 47), (212, 54, 39)), whale=(214, 34, 40), jewel=(66, 64)),
    'tarde': dict(sky=('#ffe2a0', '#ffac6e', '#ef7a74', '#a8568f', '#5a3f86'), sun='#fff0c2', lead='#1d1836', wide=3.4, glow=150, edge=90, hill=((330, 44, 55), (304, 36, 44), (276, 36, 36), (250, 38, 28), (232, 42, 20)),
                  sea=((16, 78, 62), (340, 52, 50), (296, 38, 40), (254, 40, 32), (226, 48, 23)), whale=(250, 40, 17), jewel=(68, 47)),
    'noche': dict(sky=('#5f86b0', '#345d8c', '#1f406d', '#152c52', '#0d1d3b'), sun='#eef4ff', lead='#030b14', wide=3.4, glow=95, edge=120, hill=((216, 40, 34), (206, 42, 27), (194, 44, 21), (184, 46, 16), (176, 48, 11)),
                  sea=((192, 52, 36), (198, 52, 29), (206, 52, 23), (214, 52, 18), (220, 54, 12)), whale=(214, 42, 9), jewel=(62, 31)),
}


def hsl(h, s, l, a=1.0):
    return QColor.fromHslF((h % 360) / 360, min(1, max(0, s / 100)), min(1, max(0, l / 100)), a)


def blend(a, b, t):
    a, b = QColor(a), QColor(b)
    return QColor.fromRgbF(*(x + (y - x) * t for x, y in zip(a.getRgbF()[:3], b.getRgbF()[:3])))


class Vidriera:
    def __init__(self, name, hour):
        self.name, self.hour, self.t, self.r = name, hour, LIGHT[hour], random.Random(name)

    # ---------- una pieza ----------
    def piece(self, shape, color, vary=5, lead=1.0):
        """Un trozo de vidrio: tono propio, una veta de luz y el plomo alrededor."""
        r, p = self.r, self.p
        if not isinstance(shape, QPainterPath):
            path = QPainterPath()
            path.addPolygon(QPolygonF(shape))
            path.closeSubpath()
        else:
            path = shape
        h, s, l, _a = QColor(color).getHslF()
        h, s, l = max(0, h) * 360 + r.uniform(-vary, vary), s * 100, l * 100 + r.uniform(-vary, vary) * .8
        box, turn = path.boundingRect(), r.uniform(0, math.pi)
        half = max(box.width(), box.height()) / 2
        c, way = box.center(), QPointF(math.cos(turn) * half, math.sin(turn) * half)
        vein = QLinearGradient(c - way, c + way)
        for at, up in ((0, 4), (.3, -2.5), (.52, 3.5), (.7, -1), (1, -5)):
            vein.setColorAt(at, hsl(h, s, l + up))
        p.setBrush(vein)
        if lead:
            p.setPen(QPen(QColor(self.t['lead']), self.t['wide'] * lead, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        else:
            p.setPen(Qt.PenStyle.NoPen)
        p.drawPath(path)

    def sky(self, at, reach):
        """El color del cielo a esa distancia de la luz, de 0 a 1."""
        stops = self.t['sky']
        x = min(.9999, max(0, reach)) * (len(stops) - 1)
        return blend(stops[int(x)], stops[int(x) + 1], x % 1)

    def rays(self, sun, disc, spokes, rings):
        """Cielo de rayos: anillos alrededor de la luz, cortados en gajos que se doblan en cada anillo."""
        r, turn, edges = self.r, 0, []
        for k, ring in enumerate(rings):
            n = spokes * (1 if k < 2 else 2)
            edges.append([(turn + (i + r.uniform(-.16, .16)) * math.tau / n, ring * r.uniform(.96, 1.04)) for i in range(n)])
        far = rings[-1]
        for k in range(len(rings) - 1):
            inner, outer = edges[k], edges[k + 1]
            n, m = len(inner), len(outer)
            spot = lambda row, i: QPointF(sun.x() + math.cos(row[i % len(row)][0] + math.tau * (i // len(row))) * row[i % len(row)][1], sun.y() + math.sin(row[i % len(row)][0]) * row[i % len(row)][1])  # noqa: E731
            for i in range(n):
                step = m // n
                pts = [spot(inner, i)] + [spot(outer, i * step + j) for j in range(step + 1)] + [spot(inner, i + 1)]
                self.piece(pts, self.sky(None, (rings[k] + rings[k + 1]) / 2 / far * .96 - .05))
        for i in range(spokes):                            # el disco: una moneda de gajos
            a, b = edges[0][i], edges[0][(i + 1) % spokes]
            self.piece([sun, QPointF(sun.x() + math.cos(a[0]) * a[1], sun.y() + math.sin(a[0]) * a[1]), QPointF(sun.x() + math.cos(b[0]) * b[1], sun.y() + math.sin(b[0]) * b[1])], blend(self.t['sun'], self.t['sky'][0], .45), 3)
        path = QPainterPath()
        path.addEllipse(sun, disc, disc)
        self.piece(path, self.t['sun'], 1)

    # ---------- la sierra ----------
    def sierra(self):
        sun = QPointF(1640, 500)
        self.rays(sun, 96, 16, (170, 330, 560, 860, 1260, 1800, 2500))
        rows = [((-120, 700), (220, 520), (520, 660), (840, 470), (1130, 690), (1420, 600), (1700, 700), (2050, 480), (2360, 640), (2700, 540)),
                ((-160, 800), (120, 700), (430, 560), (760, 790), (1090, 640), (1400, 830), (1760, 720), (2110, 640), (2440, 800), (2740, 690)),
                ((-120, 930), (260, 760), (640, 950), (930, 800), (1290, 960), (1610, 890), (1930, 790), (2290, 940), (2700, 800)),
                ((-160, 1050), (90, 930), (470, 1080), (850, 960), (1160, 1090), (1880, 1080), (2180, 930), (2520, 1060), (2740, 980))]
        for k, row in enumerate(rows):
            self.ridge([QPointF(*q) for q in row], 1200 + k * 30, self.t['hill'][k])
        self.lake(sun, 1090)
        for x, y, tall in ((-10, 1470, 420), (150, 1500, 560), (330, 1490, 380), (480, 1510, 250), (2190, 1510, 300), (2330, 1490, 470), (2480, 1500, 600), (2600, 1480, 400)):
            self.pine(x, y, tall)
        return sun

    def ridge(self, top, base, tone):
        """Una cordillera: cada cumbre, con su cara al sol y su umbría, partidas en lascas."""
        h, s, l = tone
        for a, b in zip(top, top[1:]):
            rising = a.y() > b.y()                          # sube hacia la derecha: esa ladera mira a la izquierda
            light = (-5 if rising else 6) if b.x() < 1640 else (6 if rising else -6)
            n = 3
            high = [a + (b - a) * (i / n) for i in range(n + 1)]
            low = [QPointF(a.x() + (b.x() - a.x()) * (i / n) + self.r.uniform(-34, 34) * (0 < i < n), base) for i in range(n + 1)]
            for i in range(n):
                cut = [high[j] + (low[j] - high[j]) * (.42 + .1 * math.sin(j * 2.1 + a.x())) for j in (i, i + 1)]
                self.piece([high[i], high[i + 1], cut[1]], hsl(h - 6, s, l + light + 6))
                self.piece([high[i], cut[1], cut[0]], hsl(h, s, l + light))
                self.piece([cut[0], cut[1], low[i + 1], low[i]], hsl(h + 6, s, l + light - 4))
            peak = b if rising else None
            if peak is not None and tone is self.t['hill'][0] or peak is not None and peak.y() < 600:      # nieve
                at = lambda q, t: q[0] + (q[1] - q[0]) * t  # noqa: E731
                after = next((q for q in top if q.x() > b.x()), None)
                if after is not None:
                    snow = {'dia': '#ffffff', 'tarde': '#ffd9c4', 'noche': '#9fc0de'}[self.hour]
                    left, right, mid = at((b, a), .26), at((b, after), .24), QPointF(b.x() + 6, b.y() + 92)
                    self.piece([b, left, QPointF((left.x() + b.x()) / 2 + 8, left.y() + 6), mid], blend(snow, self.t['sky'][3], .16), 2)
                    self.piece([b, mid, QPointF((right.x() + b.x()) / 2 - 4, right.y() - 6), right], snow, 2)

    def lake(self, sun, top):
        """El agua: tiras largas, con el camino de luz bajo el sol."""
        y, k = top, 0
        while y < H + 10:
            deep = 26 + k * 15
            x = -60 - self.r.uniform(0, 160)
            while x < W + 40:
                long = self.r.uniform(150, 330) + k * 24
                c = x + long / 2
                shine = max(0, 1 - abs(c - sun.x()) / (170 + k * 70))
                self.piece([QPointF(x + 18, y), QPointF(x + long + 18, y), QPointF(x + long, y + deep), QPointF(x, y + deep)],
                           blend(blend(self.sky(None, .55 + .1 * k), hsl(*self.t['hill'][2]), .34 + .07 * k), self.t['sky'][0], shine * .82))
                x += long
            y, k = y + deep, k + 1

    def pine(self, x, foot, tall):
        h, s, l = self.t['hill'][4]
        for k in range(5):
            y, w = foot - tall * (.12 + k * .17), tall * (.25 - k * .038)
            tip = QPointF(x, y - tall * .3)
            self.piece([QPointF(x - w, y), tip, QPointF(x, y - tall * .035)], hsl(h, s, l + 5 + k))
            self.piece([QPointF(x + w, y), tip, QPointF(x, y - tall * .035)], hsl(h + 8, s, l - 3 + k))

    # ---------- el mar ----------
    def mar(self):
        moon = QPointF(760, 430)
        self.rays(moon, 128, 14, (220, 400, 640, 960, 1380, 1900, 2600))
        waves = [(800, 34, 620, .4, 0), (880, 46, 760, 2.1, 1), (985, 58, 900, 4.0, 2), (1110, 66, 1050, 5.6, 3), (1255, 70, 1200, 1.2, 4)]
        for k, (y, high, long, phase, tone) in enumerate(waves):
            if k == 2:
                self.whale(QPointF(1790, 1010), 1.0)
            low = waves[k + 1] if k + 1 < len(waves) else (H + 120, 40, 1200, 0, 4)
            self.wave(y, high, long, phase, low, self.t['sea'][tone], moon if k < 3 else None)
        for x, y, s in ((1420, 330, 1.0), (1560, 262, .72), (1640, 372, .56)):
            self.gull(x, y, 62 * s)
        return moon

    def wave(self, y, high, long, phase, low, tone, light):
        """Una ola: espuma en la cresta y, debajo, vidrios curvos que siguen el movimiento."""
        crest = lambda x: y + high * (math.sin(x / long * math.tau + phase) * .75 - abs(math.sin(x / long * math.pi + phase)) * .7)  # noqa: E731
        under = lambda x: low[0] + low[1] * .6 + 40  # noqa: E731, ARG005
        h, s, l = tone
        foam = {'dia': '#ffffff', 'tarde': '#ffd7b8', 'noche': '#8fc3d6'}[self.hour]
        x = -140.0
        while x < W + 100:
            step = self.r.uniform(105, 190)
            for lay in range(3):
                top = lambda q, n=lay: crest(q) + (0, 24, 74)[n] + n * 6 * math.sin(q / 170 + phase)  # noqa: E731
                end = (lambda q, n=lay: crest(q) + (24, 74)[n] + (n + 1) * 6 * math.sin(q / 170 + phase)) if lay < 2 else under
                lean = lay * 34
                path = QPainterPath(QPointF(x - lean, top(x - lean)))
                for i in range(1, 9):
                    q = x - lean + step * i / 8
                    path.lineTo(q, top(q))
                for i in range(8, -1, -1):
                    q = x - lean - 34 + step * i / 8
                    path.lineTo(q, end(q))
                path.closeSubpath()
                shine = max(0, 1 - abs(x + step / 2 - light.x()) / 300) if light is not None else 0
                color = blend(hsl(h - lay * 5, s, l + 9 - lay * 7), self.t['sky'][0], shine * (.6 - lay * .16))
                self.piece(path, blend(foam, color, .3) if lay == 0 else color, 5 if lay else 2)
            x += step

    def whale(self, at, k):
        """La cola, justo antes de hundirse."""
        h, s, l = self.t['whale']
        q = lambda x, y: QPointF(at.x() + x * k, at.y() + y * k)  # noqa: E731
        for side in (-1, 1):
            stem = QPainterPath(q(0, 130))
            stem.lineTo(q(side * 104, 130))
            stem.cubicTo(q(side * 74, 20), q(side * 40, -80), q(side * 26, -190))
            stem.lineTo(q(0, -204))
            stem.closeSubpath()
            self.piece(stem, hsl(h, s, l + (5 if side < 0 else -1)), 2)
            root, tip, notch = (0, -204), (side * 330, -372), (side * 14, -286)
            back = QPainterPath(q(*root))                   # el borde de abajo de la aleta
            back.cubicTo(q(side * 110, -196), q(side * 250, -236), q(*tip))
            back.cubicTo(q(side * 230, -330), q(side * 140, -300), q(side * 96, -262))
            back.closeSubpath()
            self.piece(back, hsl(h + 4, s, l + (8 if side < 0 else 3)), 2)
            front = QPainterPath(q(*root))
            front.lineTo(q(side * 96, -262))
            front.cubicTo(q(side * 140, -300), q(side * 230, -330), q(*tip))
            front.cubicTo(q(side * 220, -392), q(side * 90, -372), q(*notch))
            front.closeSubpath()
            self.piece(front, hsl(h - 6, s, l + (16 if side < 0 else 11)), 2)
        for x, y, r in ((-150, 96, 15), (-196, 52, 9), (158, 88, 12), (206, 40, 8), (128, 30, 7)):       # salpica
            drop = QPainterPath()
            drop.addEllipse(q(x, y - 60), r, r * 1.25)
            self.piece(drop, blend(self.t['sky'][0], hsl(*self.t['sea'][0]), .4), 2, .7)

    def gull(self, x, y, s):
        for side in (-1, 1):
            wing = QPainterPath(QPointF(x, y))
            wing.cubicTo(QPointF(x + side * s * .3, y - s * .5), QPointF(x + side * s * .8, y - s * .5), QPointF(x + side * s * 1.25, y - s * .16))
            wing.cubicTo(QPointF(x + side * s * .8, y - s * .24), QPointF(x + side * s * .4, y - s * .12), QPointF(x, y + s * .2))
            wing.closeSubpath()
            self.piece(wing, {'dia': '#ffffff', 'tarde': '#ffe6cc', 'noche': '#a9c8de'}[self.hour], 1, .7)

    # ---------- el rosetón ----------
    def roseton(self):
        c, p = QPointF(W / 2, H / 2 - 14), self.p
        sat, lum = self.t['jewel']
        jewel = lambda h, up=0, less=0: hsl(h, sat - less, lum + up)  # noqa: E731
        side = 118                                          # detrás, una celosía de rombos
        for j in range(-1, 14):
            for i in range(-1, 13):
                x, y = i * side * 2 + (side if j % 2 else 0), j * side
                far = min(1, math.hypot(x - c.x(), y - c.y()) / 1500)
                tone = 212 + 28 * math.sin(i * .9 + j * .5)
                self.piece([QPointF(x, y - side), QPointF(x + side, y), QPointF(x, y + side), QPointF(x - side, y)], jewel(tone, 7 - far * 15, 22), 6)
        spot = lambda a, d: QPointF(c.x() + math.cos(a) * d, c.y() + math.sin(a) * d)  # noqa: E731

        def ring(rad, color):
            path = QPainterPath()
            path.addEllipse(c, rad, rad)
            self.piece(path, color, 1, 1.8)

        def petal(a, near, far, wide, color, lead=1.0):
            """Un pétalo ojival partido en dos mitades, como si lo doblara la luz."""
            for way in (-1, 1):
                path = QPainterPath(spot(a, near))
                path.cubicTo(spot(a + way * wide * .9, near + (far - near) * .3), spot(a + way * wide * 1.05, near + (far - near) * .72), spot(a, far))
                path.closeSubpath()
                h, s, l, _ = color.getHslF()
                self.piece(path, hsl(h * 360, s * 100, l * 100 + way * 4), 3, lead)

        def sector(a, b, near, far, color):
            path, n = QPainterPath(spot(a, near)), 8
            for i in range(n + 1):
                path.lineTo(spot(a + (b - a) * i / n, far))
            for i in range(n, -1, -1):
                path.lineTo(spot(a + (b - a) * i / n, near))
            path.closeSubpath()
            self.piece(path, color, 4)

        p.save()                                            # que quepa entero entre la barra de arriba y la de abajo
        p.translate(c)
        p.scale(.84, .84)
        p.translate(-c)
        ring(690, jewel(224, -12, 20))
        warm = (4, 30, 44, 330, 280, 205, 178, 150)
        for i in range(48):                                 # la cenefa de fuera
            sector(i * math.tau / 48, (i + 1) * math.tau / 48, 640, 684, jewel(warm[i % 8], 4))
        for i in range(24):
            a = i * math.tau / 24
            sector(a, a + math.tau / 24, 400, 636, jewel(216 + 26 * (i % 2), -9, 8))
        for i in range(24):
            a = (i + .5) * math.tau / 24
            petal(a, 404, 632, .125, jewel((348, 24, 44, 286)[i % 4], 5))
        for i in range(24):
            at = spot(i * math.tau / 24, 604)
            path = QPainterPath()
            path.addEllipse(at, 21, 21)
            self.piece(path, jewel(46, 12), 2)
        for i in range(24):
            sector(i * math.tau / 24, (i + 1) * math.tau / 24, 362, 398, jewel(warm[(i * 3) % 8], 8))
        ring(360, jewel(230, -10, 14))
        for i in range(12):
            a = i * math.tau / 12
            sector(a, a + math.tau / 12, 150, 356, jewel(190 + 22 * (i % 2), -4, 6))
        for i in range(12):
            petal((i + .5) * math.tau / 12, 128, 352, .25, jewel((340, 18)[i % 2], 7), 1.1)
        for i in range(12):
            path = QPainterPath()
            path.addEllipse(spot(i * math.tau / 12, 318), 20, 20)
            self.piece(path, jewel(150, 10), 2)
        ring(142, jewel(268, -2, 6))
        for i in range(8):
            petal(i * math.tau / 8, 30, 138, .4, jewel(42 + 8 * (i % 2), 12))
        ring(40, QColor(self.t['sun']))
        p.restore()
        return c

    # ---------- el conjunto ----------
    def draw(self):
        image = QImage(W, H, QImage.Format.Format_RGB32)
        image.fill(QColor(self.t['lead']))
        p = self.p = QPainter(image)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        at = getattr(self, self.name)()
        p.setPen(Qt.PenStyle.NoPen)
        glow = QRadialGradient(at, 1150)                    # la luz que lo atraviesa
        color = QColor(self.t['sky'][0])
        for k, part in ((0, 1), (.18, .55), (.5, .16), (1, 0)):
            color.setAlpha(int(self.t['glow'] * part))
            glow.setColorAt(k, color)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SoftLight)
        p.fillRect(QRectF(0, 0, W, H), glow)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Screen)
        p.setOpacity(.34)
        p.fillRect(QRectF(0, 0, W, H), glow)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        p.setOpacity(1)
        edge = QRadialGradient(QPointF(W / 2, H / 2), W * .62)
        shade = QColor(self.t['lead'])
        for k, part in ((.5, 0), (1, 1)):
            shade.setAlpha(int(self.t['edge'] * part))
            edge.setColorAt(k, shade)
        p.fillRect(QRectF(0, 0, W, H), edge)
        p.end()
        return image


if __name__ == '__main__':
    import sys
    from pathlib import Path
    out = Path(sys.argv[1])
    for name in FONDOS:
        for hour in LIGHT:
            Vidriera(name, hour).draw().save(str(out / f'{name}-{hour}.png'))
