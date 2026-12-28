"""Lo que flota sobre la ciudad: los forasteros, en globos de vidrio, y la luna de los sueños.

Un globo por cada agente que tienes abierto fuera de Ágora. Se pone encima del edificio donde trabajaría aquí y cambia de sitio con lo que hace;
sus ayudantes son globos pequeños atados a él. Si te espera, levanta la mano. Al acabar, sube y se va.
"""
import math

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPixmap, QPen, QPolygonF, QRadialGradient

import vitral_ciudad as ciudad
from vitral_ciudad import BY_ID, CLAUDE, GPT, WW, pixmap

COLOR = {'claude': CLAUDE, 'codex': GPT}
FACE = {'claude': 'claude', 'codex': 'gpt'}
WAITS = ('pregunta', 'permiso')
MOON = 'files'                       # la luna sale sobre el Archivo


def envelope(r):
    """La silueta de un globo, con el centro de la bola en el origen."""
    path = QPainterPath(QPointF(0, -r))
    path.cubicTo(QPointF(r * 1.32, -r), QPointF(r * 1.12, r * .42), QPointF(r * .24, r * 1.16))
    path.lineTo(-r * .24, r * 1.16)
    path.cubicTo(QPointF(-r * 1.12, r * .42), QPointF(-r * 1.32, -r), QPointF(0, -r))
    return path


def panes(r, color):
    """El globo en gajos y dos cortes: vidrios de un mismo color, unos más claros."""
    base, out, whole = QColor(color), [], envelope(r)
    cuts = (-1.2, -.62, -.2, .2, .62, 1.2)
    for k, (a, b) in enumerate(zip(cuts, cuts[1:])):
        for n, (top, low) in enumerate(((-1.1, -.28), (-.28, .42), (.42, 1.2))):
            box = QPainterPath()
            lean = lambda x, y: x * r * (1 - max(0, y) * .52 - max(0, -y - .3) * .45)
            box.addPolygon(QPolygonF([QPointF(lean(a, top), top * r), QPointF(lean(b, top), top * r), QPointF(lean(b, low), low * r), QPointF(lean(a, low), low * r)]))
            box.closeSubpath()
            c = base.lighter((108, 138, 162, 128, 98)[k] - n * 12) if (k + n) % 2 else base.darker((112, 100, 94, 104, 124)[k])
            c.setAlpha(232)
            out.append((box.intersected(whole), c))
    return out, whole


class Cielo:
    def __init__(self, scene):
        self.scene, self.clock, self.guests, self.moon, self.focus, self.made = scene, 0.0, {}, 0, None, {}
        self.shop, self.shop_photo = {}, None             # el taller aparte de un agente: su pantalla cuelga sobre su edificio

    # ---------- quién hay ----------
    def home(self, place, slot=0):
        from vitral_vida import place as roof
        at = roof(self.scene, place if place in BY_ID else 'plaza')
        side = (0, 1, -1, 2, -2, 3, -3, 4)[slot % 8]
        if place not in BY_ID:                           # en la plaza, a los lados: que se vea el centro
            side = (-1, 1, -2, 2, -3, 3, -4, 4)[slot % 8]
        return QPointF(min(WW - 130, max(130, at.x() + side * 132)), max(118, at.y() - 128 - 16 * (slot % 2)))

    def set_guests(self, rows):
        """Lo que da forasteros.look(). Los que ya no están suben y desaparecen."""
        here, taken = set(), {}
        for row in rows:
            if row['estado'] == 'acabado' and row['id'] not in self.guests:
                continue                                 # terminó antes de que miráramos: no hace falta despedirlo
            here.add(row['id'])
            g = self.guests.setdefault(row['id'], {'at': None, 'age': 0.0, 'gone': 0.0, 'kids': {}})
            slot = taken[row['sitio']] = taken.get(row['sitio'], -1) + 1
            g.update(row=row, goal=self.home(row['sitio'], slot), leaving=row['estado'] == 'acabado')
            if g['at'] is None:
                g['at'] = QPointF(g['goal'].x() + (240 if g['goal'].x() < WW / 2 else -240), g['goal'].y() - 150)
            old = g['kids']
            g['kids'] = {ident: {'place': place, 'at': (old.get(ident) or {}).get('at') or QPointF(g['at'])} for ident, place in row['equipo']}
        for ident, g in self.guests.items():
            if ident not in here:
                g['leaving'] = True

    def copy(self, old):
        self.moon, self.shop, self.shop_photo = old.moon, old.shop, old.shop_photo
        self.set_guests([g['row'] for g in old.guests.values() if not g['leaving']])

    # ---------- el tiempo ----------
    def step(self, dt):
        self.clock += dt
        pull = min(1, dt * 1.1)
        for ident, g in list(self.guests.items()):
            g['age'] += dt
            if g['leaving']:
                g['gone'] += dt / 7
                if g['gone'] >= 1:
                    del self.guests[ident]
                continue
            g['gone'] = max(0.0, g['gone'] - dt)
            g['at'] += (g['goal'] - g['at']) * pull
            for k, kid in enumerate(g['kids'].values()):
                goal = self.home(kid['place']) if kid['place'] != g['row']['sitio'] else g['goal'] + QPointF(96 * (1 if k % 2 else -1), 26 + 34 * (k // 2))
                kid['at'] += (goal + QPointF(0, 44) - kid['at']) * pull

    def where(self, g):
        """El centro del globo ahora: se mece, y al irse sube."""
        seed = sum(map(ord, g['row']['id'][:9]))
        up = g['gone'] ** 2 * 520
        return g['at'] + QPointF(math.sin(self.clock * .5 + seed) * 7, math.sin(self.clock * .85 + seed) * 6 - up)

    def moon_at(self):
        from vitral_vida import place as roof
        at = roof(self.scene, MOON)
        return QPointF(min(WW - 90, at.x() + 92), max(80, at.y() - 96 + math.sin(self.clock * .6) * 5))

    def shop_at(self):
        at = self.home(self.shop.get('quien'), 0)
        return QRectF(min(WW - 250, max(20, at.x() - 115)), max(24, at.y() - 66 + math.sin(self.clock * .7) * 4), 230, 144)

    # ---------- qué se toca y qué se repinta ----------
    def hit(self, at):
        """La sesión bajo el punto, 'luna', 'obrador' o None."""
        if self.shop and self.shop_at().adjusted(-6, -6, 6, 34).contains(at):
            return 'obrador'
        for ident, g in self.guests.items():
            c = self.where(g)
            if not g['leaving'] and abs(at.x() - c.x()) < 52 and -52 < at.y() - c.y() < 98:
                return ident
        if self.moon and math.hypot(at.x() - self.moon_at().x(), at.y() - self.moon_at().y()) < 44:
            return 'luna'
        return None

    def areas(self):
        out = []
        for g in self.guests.values():
            c = self.where(g)
            out.append(QRectF(c.x() - 130, c.y() - 76, 260, 196))
            for kid in g['kids'].values():
                out.append(QRectF(c, kid['at']).normalized().adjusted(-34, -40, 34, 46))
        if self.shop:
            out.append(self.shop_at().adjusted(-16, -20, 16, 48))
        if self.moon:
            c = self.moon_at()
            out.append(QRectF(c.x() - 70, c.y() - 70, 140, 140))
        return out

    # ---------- dibujo ----------
    def paint(self, p, night):
        for g in self.guests.values():
            for kid in g['kids'].values():
                self.paint_kid(p, g, kid)
        for ident, g in self.guests.items():
            self.paint_guest(p, g, night, ident == self.focus)
        if self.moon:
            self.paint_moon(p, self.focus == 'luna')
        if self.shop:
            from obrador_vista import paint_city
            paint_city(p, self.shop_at(), self.shop_photo, self.shop.get('dice', ''), self.focus == 'obrador', self.clock)

    def balloon(self, p, r, color, lead):
        """Se dibuja una vez y se guarda: son quince vidrios y se repintan muchas veces por segundo."""
        key, half = (r, color, lead.rgba()), r * 1.4
        if key not in self.made:
            pix = QPixmap(round(half * 4), round(half * 4))
            pix.fill(Qt.GlobalColor.transparent)
            q = QPainter(pix)
            q.setRenderHint(QPainter.RenderHint.Antialiasing)
            q.scale(2, 2)
            q.translate(half, half)
            self.draw_balloon(q, r, color, lead)
            q.end()
            self.made[key] = pix
        pix = self.made[key]
        p.drawPixmap(QRectF(-half, -half, half * 2, half * 2), pix, QRectF(pix.rect()))

    @staticmethod
    def draw_balloon(p, r, color, lead):
        pieces, whole = panes(r, color)
        p.setPen(QPen(lead, max(1.0, r / 26)))
        for shape, c in pieces:
            p.setBrush(c)
            p.drawPath(shape)
        shine = QRadialGradient(QPointF(-r * .38, -r * .45), r * .8)
        shine.setColorAt(0, QColor(255, 255, 255, 150))
        shine.setColorAt(1, QColor(255, 255, 255, 0))
        p.setPen(QPen(lead, max(1.4, r / 17)))
        p.setBrush(shine)
        p.drawPath(whole)

    def paint_kid(self, p, g, kid):
        color = COLOR[g['row']['motor']]
        a, b = self.where(g) + QPointF(0, 66), kid['at']
        p.save()
        p.setOpacity(1 - g['gone'])
        path = QPainterPath(a)
        path.quadTo(QPointF((a.x() + b.x()) / 2, max(a.y(), b.y()) + 26), b + QPointF(0, 28))
        c = QColor(color)
        c.setAlpha(190)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(c, 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(path)
        p.translate(b)
        self.balloon(p, 20, color, QColor(16, 36, 46, 190))
        p.restore()

    def paint_guest(self, p, g, night, hot):
        row, color, r = g['row'], COLOR[g['row']['motor']], 46
        at, waits = self.where(g), row['estado'] in WAITS
        p.save()
        p.setOpacity(min(1.0, g['age'] * 1.4) * (1 - g['gone']) ** .7)
        p.translate(at)
        halo = QRadialGradient(QPointF(0, 0), 74)
        beat = .5 + .5 * math.sin(self.clock * 4.2) if waits else .3
        glow = QColor('#ffd75e' if waits else color)
        glow.setAlpha(round((70 if not hot else 130) + 110 * beat * waits))
        halo.setColorAt(.45, glow)
        glow = QColor(glow)
        glow.setAlpha(0)
        halo.setColorAt(1, glow)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(halo)
        p.drawEllipse(QPointF(0, 0), 74, 74)
        lead = QColor(16, 36, 46, 220) if night else QColor(28, 52, 62, 220)
        p.setPen(QPen(lead, 1.8))                        # las cuerdas y la barquilla
        for x in (-9, 9):
            p.drawLine(QPointF(x, r * 1.14), QPointF(x * .95, r * 1.14 + 13))
        self.balloon(p, r, color, lead)
        basket = QPolygonF([QPointF(-13, r * 1.14 + 12), QPointF(13, r * 1.14 + 12), QPointF(10, r * 1.14 + 27), QPointF(-10, r * 1.14 + 27)])
        p.setPen(QPen(lead, 1.6))
        p.setBrush(QColor('#e8b765'))
        p.drawPolygon(basket)
        p.setPen(QPen(lead, 1.4))
        p.setBrush(QColor(255, 255, 255, 236))
        p.drawEllipse(QPointF(0, -6), 25, 25)
        p.drawPixmap(QRectF(-18, -24, 36, 36), pixmap(FACE[row['motor']], 36, 2), QRectF(0, 0, 72, 72))
        if waits:                                        # la mano levantada
            p.save()
            p.translate(37, -35)
            p.rotate(12 * math.sin(self.clock * 6))
            p.setPen(QPen(lead, 1.6))
            p.setBrush(QColor('#ffd75e'))
            p.drawEllipse(QPointF(0, 0), 17, 17)
            p.setPen(QPen(QColor('#3a2a05'), 3.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            for x, top in ((-6, -6), (-2, -9), (2, -9), (6, -6)):
                p.drawLine(QPointF(x, 2), QPointF(x, top))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor('#3a2a05'))
            p.drawRoundedRect(QRectF(-7.6, -1, 15.2, 10), 4.5, 4.5)
            p.restore()
        font = QFont(ciudad.font(19, 650))
        text = QFontMetricsF(font).elidedText(row['proyecto'], Qt.TextElideMode.ElideRight, 200)
        wide = QFontMetricsF(font).horizontalAdvance(text) + 24
        plate = QRectF(-wide / 2, r * 1.14 + 32, wide, 29)
        c = QColor(color)
        p.setPen(QPen(c, 1.5))
        p.setBrush(QColor(8, 28, 38, 220))
        p.drawRoundedRect(plate, 10, 10)
        p.setPen(QColor('#f3fbfd'))
        p.setFont(font)
        p.drawText(plate, Qt.AlignmentFlag.AlignCenter, text)
        p.restore()

    def paint_moon(self, p, hot):
        """Una luna de vidrio con lo que la ciudad ha soñado."""
        at = self.moon_at()
        p.save()
        p.translate(at)
        halo = QRadialGradient(QPointF(0, 0), 66)
        halo.setColorAt(.3, QColor(196, 178, 255, 190 if hot else 130))
        halo.setColorAt(1, QColor(196, 178, 255, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(halo)
        p.drawEllipse(QPointF(0, 0), 66, 66)
        disc, bite = QPainterPath(), QPainterPath()
        disc.addEllipse(QPointF(0, 0), 33, 33)
        bite.addEllipse(QPointF(15, -9), 27, 27)
        moon = disc.subtracted(bite)
        p.save()
        p.setClipPath(moon)
        for k, c in enumerate(('#fff1c2', '#ffd98a', '#e9d6ff', '#c9b4ff', '#ffe9b0', '#d8c6ff')):
            a, b = 95 + k * 38, 95 + (k + 1) * 38
            p.setPen(QPen(QColor(48, 38, 80, 200), 1.4))
            p.setBrush(QColor(c))
            p.drawPolygon(QPolygonF([QPointF(4, -4)] + [QPointF(48 * math.cos(math.radians(t)), 48 * math.sin(math.radians(t))) for t in (a, (a + b) / 2, b)]))
        p.restore()
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(48, 38, 80, 230), 2.4))
        p.drawPath(moon)
        p.setPen(QPen(QColor(48, 38, 80, 230), 1.6))
        p.setBrush(QColor('#fff6da'))
        p.drawEllipse(QPointF(14, -8), 14, 14)
        p.setPen(QColor('#33245f'))
        p.setFont(ciudad.font(19, 750))
        p.drawText(QRectF(0, -22, 28, 28), Qt.AlignmentFlag.AlignCenter, str(self.moon))
        p.restore()
