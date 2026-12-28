"""La vida de los escritorios: coches, tranvía, gente, barcos y gaviotas; y los hilos de luz entre
los agentes que trabajan juntos.

Se pinta por encima de la ciudad, no dentro del vidrio: así la gráfica no tiene que redibujar el
fondo. Solo corre con el escritorio a la vista, a 12 imágenes por segundo, y repinta solo lo que se mueve.
"""
import math
import random

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF, QRadialGradient

import vitral_ciudad as ciudad
from vitral_cielo import Cielo
from lazos import KINDS
from vitral_ciudad import AG, BY_ID, CLAUDE, GPT, LOCAL, HH, HW, PI0, PJ0, SEA, WH, WW, iso, pixmap, site

BEAT = 80
DONE = ('hecho', 'fallido')
ENGINE = {'claude': CLAUDE, 'codex': GPT, 'local': LOCAL}
FACE = {'claude': 'claude', 'codex': 'gpt', 'local': 'local'}        # motor → icono y lámina


def engine_of(row, default='codex'):
    route = str(row.get('route') or row.get('engine') or default).lower()
    return 'claude' if route.startswith('claude') else 'local' if route.startswith(('local', 'reserva')) else 'codex'


def network(jobs, default='codex'):
    """Quién trabaja con quién: [(de, a, motor, texto)]. 'plaza' es quien reparte el trabajo.

    Del jefe a cada ayudante; entre dos ayudantes, con texto si uno le ha dejado un recado al otro y sin él si solo comparten encargo."""
    links = []
    for job in jobs:
        if job.get('status') not in ('ejecutando', 'preparando'):
            continue
        motor = engine_of(job, default)
        lead = job.get('place') if job.get('place') in BY_ID else 'plaza'
        team = [a for a in (job.get('agents') or {}).values() if a.get('state') not in DONE and a.get('role') in BY_ID]
        seen = []
        for a in team:
            if a['role'] not in seen and a['role'] != lead:
                links.append((lead, a['role'], motor, a.get('text') or a.get('goal') or ''))
                seen.append(a['role'])
        told = {}
        for r in job.get('recados') or []:
            a, b = (lead if x == 'jefe' else x for x in (r.get('de'), r.get('para')))
            for b in ([lead, *(k for k in seen if k != a)] if b == 'todos' else [b]):
                if a != b and all(k == 'plaza' or k in BY_ID for k in (a, b)):
                    told[a, b] = r.get('texto') or 'recado'
        links = [k for k in links if (k[0], k[1]) not in told]
        links += [(a, b, motor, text) for (a, b), text in told.items()]
        links += [(one, two, motor, '') for one, two in zip(seen, seen[1:]) if (one, two) not in told and (two, one) not in told]
        if not seen and lead != 'plaza':
            links.append(('plaza', lead, motor, job.get('last') or job.get('goal') or ''))
    return links


def place(scene, ident):
    """El punto del edificio del que salen los hilos."""
    if ident == 'plaza':
        s = site(scene, 'pedidos')
        return QPointF(s['x'], s['y'] - 30)
    s = site(scene, ident)
    return QPointF(s['x'], s['y'] - s['h'] * (.72 if scene == 'ciudad' else 1.02))


def thread(scene, one, two):
    """El arco de luz entre dos edificios."""
    a, b = place(scene, one), place(scene, two)
    lift = 60 + math.hypot(a.x() - b.x(), a.y() - b.y()) * .28
    path = QPainterPath(a)
    path.quadTo(QPointF((a.x() + b.x()) / 2, min(a.y(), b.y()) - lift), b)
    return path


class Veil:
    """Qué edificios tapan un punto de la calle: los que están delante, con su silueta de verdad."""

    def __init__(self):
        self.rows = [(i, j, path.boundingRect(), path) for (i, j), path in ciudad.Shadow().shapes.items()]
        self.near, self.merged = {}, {}

    def over(self, x, y, r):
        """(silueta que tapa o None, si no se ve nada). El punto es donde pisa."""
        key = round(x / 10), round(y / 8), r
        if key not in self.near:
            x, y = key[0] * 10, key[1] * 8
            i, j = PI0 + ((x - ciudad.CX) / HW + (y - ciudad.CY) / HH) / 2, PJ0 + ((y - ciudad.CY) / HH - (x - ciudad.CX) / HW) / 2
            box = QRectF(x - r, y - r, 2 * r, 2 * r)
            front = tuple(k for k, (bi, bj, area, _p) in enumerate(self.rows) if i < bi + .3 and j < bj + .3 and area.intersects(box))
            if front and front not in self.merged:
                whole = QPainterPath()
                for k in front:
                    whole = whole.united(self.rows[k][3])
                self.merged[front] = whole
            hole = self.merged.get(front)
            self.near[key] = (None, False) if hole is None or not hole.intersects(box) else (hole, hole.contains(QRectF(x - r * .6, y - r * .6, r * 1.2, r * 1.1)))
        return self.near[key]


_VEIL = None


def veil():
    global _VEIL
    _VEIL = _VEIL or Veil()
    return _VEIL


class Street:
    """Un tramo de calle."""

    def __init__(self, a, b):
        self.a, self.b, self.long = a, b, math.hypot(b.x() - a.x(), b.y() - a.y())
        self.side = QPointF(-(b.y() - a.y()) / self.long, (b.x() - a.x()) / self.long)

    def at(self, t):
        return QPointF(self.a.x() + (self.b.x() - self.a.x()) * t, self.a.y() + (self.b.y() - self.a.y()) * t)


class Mover:
    __slots__ = ('kind', 'street', 't', 'speed', 'color', 'x', 'y', 'seed', 'size')

    def __init__(self, kind, **k):
        self.kind, self.street, self.t, self.speed, self.color, self.x, self.y, self.seed, self.size = kind, None, 0.0, 0.0, '#ffffff', 0.0, 0.0, random.random() * 100, 1.0
        for key, value in k.items():
            setattr(self, key, value)


class Life:
    def __init__(self, scene, seed=5):
        self.scene, self.clock, self.links, self.arcs = scene, 0.0, [], {}
        self.rng, self.movers, self.asked = random.Random(seed), [], []
        self.cables, self.strong, self.pings, self.dark = [], False, [], False
        self.falls, self.net, self.wish, self.dove = [], [0.0, 0.0], [0.0, 0.0], None
        self.ties, self.focus, self.open_ties, self.rate = [], None, False, (0, 0)
        self.bridges, self.sky = [], Cielo(scene)
        getattr(self, 'fill_' + scene)()

    # ---------- quién hay ----------
    def fill_ciudad(self):
        r = self.rng
        roads = [Street(iso(k + .5, -9), iso(k + .5, 15)) for k in range(-6, 12)] + [Street(iso(-9, k - .5), iso(17, k - .5)) for k in range(-7, 12)]
        tones = ('#ffd38a', '#ff8a63', '#8fe9e4', '#f6f4ee', '#ff6f8f', '#9fd8ff')
        for k in range(30):
            self.movers.append(Mover('coche', street=r.choice(roads), t=r.random(), speed=r.choice((-1, 1)) * r.uniform(46, 92), color=r.choice(tones)))
        for k in range(2):
            self.movers.append(Mover('tranvia', street=roads[7 + k * 18], t=r.random(), speed=52 * (1 - 2 * k), color=('#ff8f6b', '#2fd3a0')[k]))
        for k in range(16):
            self.movers.append(Mover('gente', x=r.uniform(-.9, .9), y=r.uniform(-.9, .9), speed=r.uniform(.05, .14), color=r.choice(tones), seed=r.random() * 100))
        for k in range(18):                                 # y por las aceras, cada cual a su paso
            self.movers.append(Mover('gente', street=r.choice(roads), t=r.random(), speed=r.choice((-1, 1)) * r.uniform(9, 17), y=r.choice((-17, 17)), color=r.choice(tones)))
        self.movers.append(Mover('globo', x=r.uniform(300, 2000), y=330, speed=11, color='#ff8f6b'))
        self.movers.append(Mover('globo', x=r.uniform(300, 2000), y=1090, speed=-8, color='#5a8df0', size=.8))
        for k in range(2):
            self.movers.append(Mover('bandada', x=r.uniform(0, WW), y=r.uniform(250, 900), speed=r.uniform(38, 56)))
        self.windows = [(QPointF(a['x'] + r.uniform(-46, 46), a['y'] - r.uniform(4, a['h'] * .8)), a['col'], r.random() * 9) for a in AG for _ in range(3)]

    def fill_bahia(self):
        r = self.rng
        for k in range(7):
            y = SEA + 38 + k * 52
            self.movers.append(Mover('velero', x=r.uniform(0, WW), y=y, speed=r.choice((-1, 1)) * r.uniform(7, 17) * (1 + k * .12), color=r.choice(('#ff8a63', '#ffd38a', '#8fe9e4', '#ee6fae', '#9fd8ff', '#f6f4ee')), size=.55 + k * .17))
        self.movers.append(Mover('barco', x=r.uniform(400, 2000), y=SEA + 20, speed=21, color='#f6f4ee', size=.9))
        for k in range(3):
            self.movers.append(Mover('bandada', x=r.uniform(0, WW), y=r.uniform(330, 760), speed=r.uniform(26, 48)))
        self.movers.append(Mover('globo', x=640, y=300, speed=9, color='#ee6fae', size=1.2))
        self.movers.append(Mover('faro', x=site('bahia', 'system')['x'], y=SEA - site('bahia', 'system')['h'], color='#fff2c4'))
        self.windows = [(QPointF(s['x'] + r.uniform(-.8, .8) * s['w'], SEA - r.uniform(12, s['h'] * .8)), a['col'], r.random() * 9) for a in AG for s in (site('bahia', a['id']),) for _ in range(4)]

    def set_links(self, links):
        self.links = links
        self.arcs = {(a, b): self.arcs.get((a, b)) or thread(self.scene, a, b) for a, b, *_ in links}

    def set_asked(self, rows):
        """Los últimos doce pedidos, [(color, en marcha)]: cada uno es una columna de la plaza."""
        self.asked = rows[:12]

    def set_cables(self, rows, strong=False):
        """[(de, a, encendido)]. strong: se está trabajando con ellos y se ven bien."""
        self.strong = strong
        self.cables = [(a, b, on, self.strand(a, b)) for a, b, on in rows if a in BY_ID and b in BY_ID and a != b]

    def set_ties(self, rows, strong=False):
        """Lo ya vivido: [(uno, otro, veces)]. En reposo, una telaraña fina; fuertes, con su lámina abierta."""
        known = {(a, b): path for a, b, _n, path in self.ties}
        self.open_ties = strong
        self.ties = [(a, b, n, known.get((a, b)) or thread(self.scene, a, b)) for a, b, n in rows if all(k == 'plaza' or k in BY_ID for k in (a, b))]

    def set_bridges(self, rows):
        """Lo que has unido: [(edificio, edificio, veces, clase, clase)]. Un puente de vidrio entre los dos."""
        known = {b['key']: b for b in self.bridges}
        self.bridges = [{**(known.get((a, b)) or self.span(a, b)), 'n': n, 'pieces': (one, two)} for a, b, n, one, two in rows if all(k == 'plaza' or k in BY_ID for k in (a, b))]

    def span(self, one, two):
        """El tablero, en doce vidrios que van del color de un edificio al del otro."""
        a, b, path = place(self.scene, one), place(self.scene, two), QPainterPath()
        path.moveTo(a)
        path.quadTo(QPointF((a.x() + b.x()) / 2, min(a.y(), b.y()) - 26 - math.hypot(a.x() - b.x(), a.y() - b.y()) * .16), b)
        ends = [QColor(BY_ID[k]['col'] if k in BY_ID else '#ffd38a') for k in (one, two)]
        panes, steps = [], 12
        for k in range(steps):
            p, q, t = path.pointAtPercent(k / steps), path.pointAtPercent((k + 1) / steps), k / (steps - 1)
            deep = 9 + 5 * abs(2 * t - 1)
            c = QColor(*(round(u + (v - u) * t) for u, v in zip(ends[0].getRgb()[:3], ends[1].getRgb()[:3]))).lighter((112, 96, 124)[k % 3])
            panes.append((QPolygonF([p, q, QPointF(q.x(), q.y() + deep), QPointF(p.x(), p.y() + deep)]), c))
        return {'key': (one, two), 'path': path, 'panes': panes, 'ends': (a, b), 'colors': ends}

    def paint_bridges(self, p, night):
        """Se encienden con el uso. La luz va y viene por encima."""
        for k, b in enumerate(self.bridges):
            lit = self.open_ties or self.focus in b['key']
            power = min(1.0, .42 + math.log2(1 + b['n']) * .13) if not lit else 1.0
            lead = QColor(255, 255, 255, round((70 if night else 150) * power))
            p.setPen(QPen(lead, 1))
            for shape, color in b['panes']:
                color.setAlpha(round(200 * power))
                p.setBrush(color)
                p.drawPolygon(shape)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(255, 250, 225, round(235 * power)), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawPath(b['path'])
            p.setPen(Qt.PenStyle.NoPen)
            for lamp in range(min(3, 1 + b['n'] // 4)):
                t = (self.clock * .07 + k * .23 + lamp / 3) % 2
                at = b['path'].pointAtPercent(t if t <= 1 else 2 - t)
                self.glow(p, at.x(), at.y(), 15 if lit else 11, '#ffe9b0', round(235 * power))
            if lit:
                for end, kind in zip(b['ends'], b['pieces']):
                    p.drawPixmap(QRectF(end.x() - 17, end.y() - 44, 34, 34), pixmap(KINDS[kind][1], 34, 2), QRectF(0, 0, 68, 68))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(Qt.BrushStyle.NoBrush)

    def lit(self, one, two):
        """¿Se ve fuerte? Con el ratón encima de uno de los dos, o con la lámina abierta."""
        return self.open_ties if self.focus is None else self.focus in (one, two)

    def paint_ties(self, p, night):
        p.setBrush(Qt.BrushStyle.NoBrush)
        for one, two, times, path in self.ties:
            c, wide = QColor(BY_ID[two]['col']), min(4.0, 1.3 + math.log2(1 + times) * .55)
            lit = self.lit(one, two)
            for w, alpha in ((wide * 3.6, 60), (wide, 245)) if lit else ((wide, 105 if night else 125),):
                c.setAlpha(alpha)
                p.setPen(QPen(c, w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawPath(path)
            if lit:
                p.setPen(Qt.PenStyle.NoPen)
                at = path.pointAtPercent((self.clock * .28 + times * .13) % 1)
                self.glow(p, at.x(), at.y(), 14, BY_ID[two]['col'], 230)
                p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(Qt.PenStyle.NoPen)

    def strand(self, one, two):
        """Un cable tendido: cuelga entre dos edificios."""
        a, b = place(self.scene, one), place(self.scene, two)
        path = QPainterPath(a)
        path.quadTo(QPointF((a.x() + b.x()) / 2, max(a.y(), b.y()) + 26 + math.hypot(a.x() - b.x(), a.y() - b.y()) * .13), b)
        return path

    def ping(self, ident, color=None, goal=None):
        """Algo ha pasado en ese edificio; con goal, la chispa viaja hasta el otro."""
        if ident in BY_ID or ident == 'plaza':
            self.pings = [*self.pings, [ident, color or (BY_ID[ident]['col'] if ident in BY_ID else '#ffd38a'), 0.0, self.strand(ident, goal) if goal in BY_ID and ident in BY_ID and goal != ident else None]][-24:]

    def land(self, ident):
        """Una tarjeta que viene del móvil cae girando en ese edificio."""
        if ident in BY_ID:
            self.falls = [*self.falls[-4:], [ident, 0.0]]

    def set_net(self, down, up):
        """Bytes por segundo. De 1 KB a 20 MB, en escala de oído: lo poco también se nota."""
        self.rate = (max(0, down), max(0, up))
        self.wish = [min(1.0, max(0.0, math.log10(max(1, v) / 1000) / 4.3)) for v in (down, up)]

    def set_dove(self, flight):
        self.dove = flight

    def dove_at(self):
        k = self.dove[0]
        return QPointF(WW / 2 + 1000 * k, 620 - 470 * k + math.sin(self.clock * 3) * 14)

    def posts(self):
        """Dónde va cada columna, de atrás adelante."""
        s = site(self.scene, 'pedidos')
        rows = [(k, s['x'] + math.cos(k / 12 * math.tau - math.pi / 2) * HW * .8, s['y'] + math.sin(k / 12 * math.tau - math.pi / 2) * HH * .8) for k in range(12)]
        return sorted(rows, key=lambda r: r[2])

    # ---------- el paso del tiempo ----------
    def step(self, dt):
        self.clock += dt
        self.sky.step(dt)
        for p in self.pings:
            p[2] += dt / 1.5
        self.pings = [p for p in self.pings if p[2] < 1]
        self.net = [v + (w - v) * min(1, dt * 2.5) for v, w in zip(self.net, self.wish)]
        for f in self.falls:
            f[1] += dt / 1.1
        for ident, t in self.falls:
            if t >= 1:
                self.ping(ident)
        self.falls = [f for f in self.falls if f[1] < 1]
        for m in self.movers:
            if m.street:
                m.t += m.speed * dt / m.street.long
                if not 0 <= m.t <= 1:
                    m.t %= 1.0
            elif m.kind == 'gente':
                m.t += m.speed * dt
            elif m.kind != 'faro':
                m.x += m.speed * dt
                if m.x > WW + 160:
                    m.x = -150
                elif m.x < -160:
                    m.x = WW + 150

    def spot(self, m):
        """Punto y radio que ocupa, en el mundo; None si algo lo tapa."""
        if m.street:
            at, r = m.street.at(m.t) + m.street.side * m.y, {'tranvia': 34, 'gente': 14}.get(m.kind, 22)
            return None if veil().over(at.x(), at.y(), r)[1] else (at, r)
        if m.kind == 'gente':
            t = m.t * 3 + m.seed
            u, v = m.x * .22 + math.sin(t) * .2, m.y * .22 + math.cos(t * .73) * .2        # sin salirse del círculo de la plaza
            at = iso(PI0 + u, PJ0 + v)
            return None if veil().over(at.x(), at.y(), 14)[1] else (at, 14)
        if m.kind == 'faro':
            return QPointF(m.x, m.y), 420
        bob = math.sin(self.clock * .9 + m.seed) * (7 if m.kind == 'globo' else 2)
        return QPointF(m.x, m.y + bob), {'velero': 78, 'barco': 95, 'bandada': 74, 'globo': 84}[m.kind] * m.size

    def areas(self, movers=True):
        """Los rectángulos del mundo que hay que repintar. Sin movers: a los que van y vienen los pinta la gráfica."""
        rows = [QRectF(p.x() - r, p.y() - r, 2 * r, 2 * r) for p, r in filter(None, map(self.spot, self.movers))] if movers else []
        rows += [QRectF(p.x() - 7, p.y() - 7, 14, 14) for p, _c, _s in self.windows] if movers else []
        rows += [QRectF(x - 20, y - 92, 40, 100) for k, x, y in self.posts() if k < len(self.asked) and self.asked[k][1]]
        rows += [QRectF(at.x() - 95, at.y() - 95, 190, 190) for who, _c, _t, _w in self.pings for at in (place(self.scene, who),)] + [w.boundingRect().adjusted(-30, -30, 30, 30) for *_x, w in self.pings if w]
        if movers or max(*self.net, *self.wish) > .004:           # sin tráfico, la antena se queda quieta
            rows.append(self.net_area())
        for ident, _t in self.falls:
            at = place(self.scene, ident)
            rows.append(QRectF(at.x() - 70, 0, 140, at.y() + 40))
        if self.dove:
            at = self.dove_at()
            rows.append(QRectF(at.x() - 170, at.y() - 130, 340, 260))
        if self.strong:
            rows += [path.boundingRect().adjusted(-14, -14, 14, 14) for *_x, path in self.cables]
        rows += self.sky.areas()
        rows += [path.boundingRect().adjusted(-18, -18, 18, 18) for a, b, _n, path in self.ties if self.lit(a, b)]
        return rows + [arc.boundingRect().adjusted(-24, -24, 24, 24) for arc in self.arcs.values()]

    # ---------- dibujo, en coordenadas del mundo ----------
    def draw_still(self, p, m, night, frame):
        """Una figura sola y quieta, para el atlas de vitral_calle."""
        clock, seed, self.clock = self.clock, m.seed, 0.0
        m.seed = frame / 10 * math.tau if m.kind == 'bandada' else 0.0
        if m.kind == 'faro' and frame:
            self.glow(p, 0, 0, 26, '#fff2c4', 230)
        elif m.kind == 'faro':
            self.beam(p, 400, night)
        else:
            getattr(self, 'draw_' + m.kind)(p, m, night)
        self.clock, m.seed = clock, seed

    def paint(self, p, night=True, movers=True):
        p.setPen(Qt.PenStyle.NoPen)
        for at, color, seed in self.windows if movers else ():
            glow = math.sin(self.clock * .7 + seed * 5) - .35
            if glow > 0 and not self.dark:
                c = QColor('#fff4cf')
                c.setAlphaF(min(.95, glow * 1.3))
                p.setBrush(c)
                p.drawRect(QRectF(at.x() - 3.2, at.y() - 5, 6.4, 10))
        for m in self.movers if movers else ():             # los de la plaza van detrás de sus columnas
            if m.kind == 'gente' and not m.street:
                self.paint_mover(p, m, night)
        self.paint_plaza(p, night)
        for m in self.movers if movers else ():
            if m.kind != 'gente' or m.street:
                self.paint_mover(p, m, night)
        self.paint_ties(p, night)
        self.paint_bridges(p, night)
        self.paint_cables(p, night)
        self.paint_links(p)
        self.paint_pings(p)
        self.paint_net(p, night)
        for ident, t in self.falls:
            self.paint_fall(p, ident, t)
        if self.dove:
            self.paint_dove(p)

    def paint_mover(self, p, m, night):
        spot = self.spot(m)
        if spot is None:
            return
        at, r = spot
        p.save()
        if m.street or m.kind == 'gente':
            hole = veil().over(at.x(), at.y(), r)[0]
            if hole is not None:                            # se mete por detrás del edificio, no por encima
                clip = QPainterPath()
                clip.addRect(QRectF(at.x() - r * 2, at.y() - r * 2, r * 4, r * 4))
                p.setClipPath(clip.subtracted(hole), Qt.ClipOperation.IntersectClip)
        p.translate(at)
        getattr(self, 'draw_' + m.kind)(p, m, night)
        p.restore()

    def lamp(self):
        """La punta del Faro: ahí está la antena de tu internet."""
        s = site(self.scene, 'system')
        return QPointF(s['x'], s['y'] - s['h'] - 30)

    def net_area(self):
        at = self.lamp()
        return QRectF(at.x() - 78, at.y() - 58, 156, 116)

    def paint_net(self, p, night):
        """La red vive en el Faro: una piedra de vidrio en lo alto, y ondas que llegan (azul) o salen (naranja). Sin tráfico, solo la piedra."""
        at, (down, up) = self.lamp(), self.net
        color, much = QColor('#ff9a5c' if up > down else '#58b8f0'), max(down, up)
        p.save()
        p.translate(at)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(230, 240, 240, 210) if night else QColor(70, 96, 104, 210), 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(0, 8), QPointF(0, 26))
        for value, tone, way in ((down, '#58b8f0', -1), (up, '#ff9a5c', 1)):
            if value <= .02:
                continue
            for k in range(3):
                t = (self.clock * (.35 + .75 * value) * way + k / 3) % 1.0
                r, c = 16 + 44 * t, QColor(tone)
                c.setAlphaF(min(1.0, .35 + value) * math.sin(math.pi * t) * (.95 if night else .85))
                p.setPen(QPen(c, 2.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                for side in (-38, 142):
                    p.drawArc(QRectF(-r, -r, 2 * r, 2 * r), side * 16, 76 * 16)
        p.setPen(Qt.PenStyle.NoPen)
        self.glow(p, 0, 0, 15 + 12 * much, color.name(), 90 + int(110 * much))
        for pts, light in (((0, -10, 8, 0, 0, 2), 140), ((0, -10, -8, 0, 0, 2), 116), ((-8, 0, 0, 10, 0, 2), 92), ((8, 0, 0, 10, 0, 2), 106)):
            p.setBrush(QColor(color.name()).lighter(light))
            p.drawPolygon(QPolygonF([QPointF(pts[i], pts[i + 1]) for i in (0, 2, 4)]))
        p.restore()
        p.setPen(Qt.PenStyle.NoPen)

    def paint_fall(self, p, ident, t):
        at, color = place(self.scene, ident), QColor(BY_ID[ident]['col'])
        p.save()
        p.translate(at.x() + math.sin(t * 9) * 22 * (1 - t), -50 + (at.y() + 50) * t * t)
        p.rotate(t * 380)
        p.scale(1.15 - .6 * t, 1.15 - .6 * t)
        p.setPen(QPen(QColor(255, 255, 255, 230), 2))
        for pts, light in (((-26, -32, 26, -32, -26, 32), 128), ((26, -32, 26, 32, -26, 32), 100)):
            c = color.lighter(light)
            c.setAlpha(235)
            p.setBrush(c)
            p.drawPolygon(QPolygonF([QPointF(pts[i], pts[i + 1]) for i in (0, 2, 4)]))
        p.restore()
        p.setPen(Qt.PenStyle.NoPen)

    def paint_dove(self, p):
        """La paloma sale de la plaza hacia tu móvil. Con mala wifi va perdiendo plumas."""
        _k, messy = self.dove
        flap = math.sin(self.clock * (7 + 9 * messy))
        p.save()
        p.translate(self.dove_at())
        p.rotate(-14 + messy * 9 * math.sin(self.clock * 11))
        p.scale(2.2, 2.2)
        p.setPen(QPen(QColor(255, 255, 255, 235), 1))
        for color, *pts in (('#7fb4dc', -22, 2, -42, -6, -38, 8), ('#a9d0ee', -24, 2, 0, -10, 2, 12), ('#dcebf7', 0, -10, 20, -4, 2, 12), ('#8fc3e6', 2, 12, 20, -4, 14, 10), ('#f4f9fd', 16, -8, 28, -14, 31, -4),
                            ('#f5b21d', 30, -11, 40, -7, 31, -5), ('#5f9ccb', -14, -3, 4, -6, -18, -6 - 34 * flap), ('#c5e0f4', -2, -5, 12, -4, -12, -8 - 38 * flap), ('#ff8a63', -5, 14, 11, 14, 3, 27)):
            p.setBrush(QColor(color))
            p.drawPolygon(QPolygonF([QPointF(pts[i], pts[i + 1]) for i in (0, 2, 4)]))
        for k in range(round(messy * 5)):
            y = (self.clock * 26 + k * 17) % 44
            p.setBrush(QColor('#cfe3f3'))
            p.drawPolygon(QPolygonF([QPointF(-26 - k * 8, y - 12), QPointF(-19 - k * 8, y - 14), QPointF(-21 - k * 8, y - 7)]))
        p.restore()
        p.setPen(Qt.PenStyle.NoPen)

    def paint_plaza(self, p, night):
        """Tus pedidos, en pie: una columna de vidrio por cada uno, del color de quien lo hizo."""
        s, bay = site(self.scene, 'pedidos'), self.scene == 'bahia'
        p.save()
        if bay:                                            # en la bahía es un muelle redondo
            p.setPen(QPen(QColor(255, 255, 255, 150), 2))
            for r, a in ((1.02, 90), (.62, 70)):
                p.setBrush(QColor(20, 60, 84, a) if night else QColor(255, 255, 255, a + 40))
                p.drawEllipse(QPointF(s['x'], s['y']), HW * r, HH * r)
        else:                                              # la aguja del Ayuntamiento queda delante
            a = BY_ID['producto']
            x, y, h = a['x'], a['y'], a['h']
            tip = QPolygonF([QPointF(x, y - h * 1.87), QPointF(x + 37, y - h * 1.08), QPointF(x + 37, y), QPointF(x - 37, y), QPointF(x - 37, y - h * 1.08)])
            hole, whole = QPainterPath(), QPainterPath()
            hole.addPolygon(tip)
            whole.addRect(QRectF(s['x'] - 220, s['y'] - 220, 440, 400))
            p.setClipPath(whole.subtracted(hole), Qt.ClipOperation.IntersectClip)
        for k, x, y in self.posts():
            asked = self.asked[k] if k < len(self.asked) else None
            if asked is None and not bay:
                continue
            color, busy = asked or ('#ffffff', False)
            lit = .5 + .5 * math.sin(self.clock * 3.2) if busy else 0
            high = 66 + 12 * lit if asked else 22
            if asked:
                self.glow(p, x, y - high * .5, 30 + 14 * lit, color, int(60 + 120 * lit))
            p.setPen(QPen(QColor(255, 255, 255, 170), 1))
            for side, light in ((-1, 122), (1, 96)):          # dos caras y la tapa, como los edificios
                c = QColor(color).lighter(light)
                c.setAlpha(225 if asked else 120)
                p.setBrush(c)
                p.drawPolygon(QPolygonF([QPointF(x, y + 4), QPointF(x + 9 * side, y), QPointF(x + 9 * side, y - high), QPointF(x, y - high + 4)]))
            c = QColor(color).lighter(150)
            p.setBrush(c)
            p.drawPolygon(QPolygonF([QPointF(x, y - high + 4), QPointF(x + 9, y - high), QPointF(x, y - high - 4), QPointF(x - 9, y - high)]))
        p.restore()
        p.setPen(Qt.PenStyle.NoPen)

    @staticmethod
    def glow(p, x, y, r, color, alpha=170):
        g = QRadialGradient(QPointF(x, y), r)
        c = QColor(color)
        c.setAlpha(alpha)
        g.setColorAt(0, c)
        c = QColor(color)
        c.setAlpha(0)
        g.setColorAt(1, c)
        p.setBrush(QBrush(g))
        p.drawEllipse(QPointF(x, y), r, r)

    def draw_coche(self, p, m, night, long=11, wide=5):
        s = m.street
        way = math.copysign(1, m.speed)
        ux, uy = (s.b.x() - s.a.x()) / s.long * way, (s.b.y() - s.a.y()) / s.long * way
        side = QPointF(-uy * 5, ux * 5)                      # cada sentido por su carril
        p.translate(side)
        self.glow(p, ux * long, uy * long, 11, '#fff1c0', 150 if night else 90)
        px, py = -uy * wide * .8, ux * wide * .5
        a, b = QPointF(ux * long * .8, uy * long * .8), QPointF(-ux * long * .8, -uy * long * .8)
        p.setBrush(QColor(m.color))
        p.drawPolygon(QPolygonF([a + QPointF(px, py), a - QPointF(px, py), b - QPointF(px, py), b + QPointF(px, py)]))
        p.setBrush(QColor('#ff4f5e'))
        p.drawEllipse(b, 1.7, 1.7)

    def draw_tranvia(self, p, m, night):
        self.draw_coche(p, m, night, 26, 9)
        p.setBrush(QColor(255, 255, 255, 170))
        for k in (-13, -4, 5):
            s, way = m.street, math.copysign(1, m.speed)
            ux, uy = (s.b.x() - s.a.x()) / s.long * way, (s.b.y() - s.a.y()) / s.long * way
            p.drawEllipse(QPointF(ux * k, uy * k), 2.6, 2.2)

    def draw_gente(self, p, m, _night):
        p.setBrush(QColor(10, 30, 45, 90))
        p.drawEllipse(QPointF(0, 1), 4, 1.8)
        p.translate(0, -abs(math.sin(self.clock * 6 + m.seed)) * 1.4)         # a pasitos
        p.setBrush(QColor(m.color))
        p.drawRoundedRect(QRectF(-2.4, -9, 4.8, 9), 2.2, 2.2)
        p.setBrush(QColor('#ffe3cb'))
        p.drawEllipse(QPointF(0, -11), 2.5, 2.5)

    def draw_globo(self, p, m, _night):
        s = m.size
        base = QColor(m.color)
        for k in range(5):
            c = QColor.fromHsl((base.hslHue() + k * 14 - 28) % 360, base.hslSaturation(), min(235, base.lightness() + 26 - k * 9), 232)
            p.setBrush(c)
            p.setPen(QPen(QColor(255, 255, 255, 130), .9))
            u0, u1 = -1 + k * .4, -1 + (k + 1) * .4
            piece = QPainterPath(QPointF(0, -64 * s))
            piece.quadTo(QPointF(u0 * 62 * s, -36 * s), QPointF(u0 * 9 * s, 20 * s))
            piece.lineTo(QPointF(u1 * 9 * s, 20 * s))
            piece.quadTo(QPointF(u1 * 62 * s, -36 * s), QPointF(0, -64 * s))
            p.drawPath(piece)
        p.drawLine(QPointF(-7 * s, 20 * s), QPointF(-5 * s, 32 * s))
        p.drawLine(QPointF(7 * s, 20 * s), QPointF(5 * s, 32 * s))
        p.setBrush(QColor('#c79a5b'))
        p.drawRoundedRect(QRectF(-6 * s, 32 * s, 12 * s, 9 * s), 2, 2)
        p.setPen(Qt.PenStyle.NoPen)

    def draw_bandada(self, p, m, night):
        p.setPen(QPen(QColor(255, 255, 255, 215 if night else 150), 2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        way = math.copysign(1, m.speed)
        for k, (x, y) in enumerate(((0, 0), (-22, -12), (-24, 13), (-46, -22), (-48, 25))):
            flap = 4 + 4 * math.sin(self.clock * 7 + k * 1.3 + m.seed)
            wing = QPainterPath(QPointF(x * way - 8, y - flap))
            wing.quadTo(QPointF(x * way - 3, y - 1), QPointF(x * way, y + 1))
            wing.quadTo(QPointF(x * way + 3, y - 1), QPointF(x * way + 8, y - flap))
            p.drawPath(wing)
        p.setPen(Qt.PenStyle.NoPen)

    def draw_velero(self, p, m, _night):
        s, way = m.size, math.copysign(1, m.speed)
        p.rotate(math.sin(self.clock * 1.1 + m.seed) * 2.2)
        p.scale(way * s, s)
        base = QColor(m.color)
        for flip in (1, -1):                               # la vela y su reflejo
            p.setOpacity(1 if flip > 0 else .24)
            for pts, light in (((0, -66, 0, -8, 34, -8), 100), ((0, -44, 0, -8, 18, -8), 122), ((-4, -56, -4, -8, -26, -8), 84)):
                c = QColor(base).lighter(light)
                c.setAlpha(235)
                p.setBrush(c)
                p.drawPolygon(QPolygonF([QPointF(pts[i], pts[i + 1] * flip * (1 if flip > 0 else .7)) for i in (0, 2, 4)]))
            p.setBrush(QColor('#fff6e6' if flip > 0 else '#9fb4c8'))
            p.drawPolygon(QPolygonF([QPointF(-34, -4 * flip), QPointF(38, -4 * flip), QPointF(26, 7 * flip), QPointF(-26, 7 * flip)]))
        p.setOpacity(1)

    def draw_barco(self, p, m, _night):
        s = m.size
        p.scale(math.copysign(s, m.speed), s)
        p.setBrush(QColor('#f6f4ee'))
        p.drawPolygon(QPolygonF([QPointF(-70, -6), QPointF(78, -10), QPointF(60, 8), QPointF(-62, 8)]))
        for k, c in enumerate(('#29a3e0', '#2fd3a0', '#f5b21d', '#ff8038', '#ee4f9b')):
            p.setBrush(QColor(c))
            p.drawRect(QRectF(-52 + k * 20, -24, 18, 16))
        p.setBrush(QColor(255, 244, 207))
        p.drawEllipse(QPointF(74, -12), 3, 3)

    def draw_faro(self, p, m, night):
        turn = self.clock * .55
        for k in (0, math.pi):
            u = math.cos(turn + k)
            if abs(u) < .08:
                continue
            self.beam(p, 400 * u, night)
        self.glow(p, 0, 0, 26, '#fff2c4', 230)

    @staticmethod
    def beam(p, reach, night):
        beam = QLinearGradient(0, 0, reach, 0)
        beam.setColorAt(0, QColor(255, 244, 200, 120 if night else 60))
        beam.setColorAt(1, QColor(255, 244, 200, 0))
        p.setBrush(QBrush(beam))
        p.drawPolygon(QPolygonF([QPointF(0, 0), QPointF(reach, -52), QPointF(reach, 34)]))

    def paint_cables(self, p, night):
        for one, _two, on, path in self.cables:
            c = QColor(BY_ID[one]['col'] if on else '#8fa3aa')
            p.setBrush(Qt.BrushStyle.NoBrush)
            for wide, alpha in ((7, 70), (2.6, 255)) if self.strong and on else ((1.8, 150 if on else 80),):
                c.setAlpha(alpha)
                p.setPen(QPen(c, wide, Qt.PenStyle.SolidLine if on else Qt.PenStyle.DotLine, Qt.PenCapStyle.RoundCap))
                p.drawPath(path)
            p.setPen(Qt.PenStyle.NoPen)
            if self.strong and on:                          # la luz corre hacia donde va el cable
                at = path.pointAtPercent((self.clock * .35) % 1)
                self.glow(p, at.x(), at.y(), 13, BY_ID[one]['col'], 230)
            end = path.pointAtPercent(1)
            c.setAlpha(255 if self.strong else 170)
            p.setBrush(c)
            p.drawEllipse(end, 5, 5)

    def paint_pings(self, p):
        for who, color, t, wire in self.pings:
            at = place(self.scene, who)
            if wire is not None:
                spark = wire.pointAtPercent(min(1, t * 1.15))
                self.glow(p, spark.x(), spark.y(), 28, color, 250)
                p.setBrush(QColor('#ffffff'))
                p.drawEllipse(spark, 5, 5)
            self.glow(p, at.x(), at.y(), 22 + 60 * t, color, int(210 * (1 - t)))
            c = QColor(color).lighter(140)
            c.setAlpha(int(230 * (1 - t)))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(c, 3 * (1 - t) + .6))
            p.drawEllipse(at, 14 + 74 * t, (14 + 74 * t) * .55)
            p.setPen(Qt.PenStyle.NoPen)

    def paint_links(self, p):
        for a, b, motor, text in self.links:
            arc, color = self.arcs[a, b], QColor(ENGINE[motor])
            boss = bool(text) or a == 'plaza'
            for wide, alpha in ((11, 34), (5, 80), (2, 235)) if boss else ((2, 120),):
                c = QColor(color)
                c.setAlpha(alpha)
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(c, wide, Qt.PenStyle.SolidLine if boss else Qt.PenStyle.DashLine, Qt.PenCapStyle.RoundCap))
                p.drawPath(arc)
            p.setPen(Qt.PenStyle.NoPen)
            for k in range(3 if boss else 2):               # el encargo va y el resultado vuelve
                t = (self.clock * .22 + k / 3) % 1
                at = arc.pointAtPercent(1 - t if k == 1 else t)
                self.glow(p, at.x(), at.y(), 19, color, 220)
                p.setBrush(QColor('#ffffff'))
                p.drawEllipse(at, 4, 4)
