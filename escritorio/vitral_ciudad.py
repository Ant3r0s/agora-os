"""La ciudad de Vitral: 24 edificios de vidrio de color, los iconos y el sello.

Todo se dibuja con QPainter en memoria normal (no toca la gráfica) y se guarda en
~/.cache/agora-vitral, así que solo se calcula una vez por hora del día. El escritorio,
el bloqueo, el acceso y el arranque salen de aquí: por eso cuadran entre sí.
"""
import colorsys
import hashlib
import json
import math
import os
import re
from pathlib import Path

from PyQt6.QtCore import QByteArray, QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QFont, QIcon, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF, QRadialGradient

from vitral_fondos import FONDOS, Vidriera

VERSION = 4                                        # súbelo al cambiar el dibujo: invalida la caché
CACHE = Path.home() / '.cache/agora-vitral'
FAMILIES = ['Familjen Grotesk', 'Adwaita Sans', 'Noto Sans']

AG = [dict(zip(('id', 'n', 'lugar', 'col', 'hace', 'f', 're'), row)) for row in (
    ('seguridad', 'Escudo', 'Fortaleza', '#4f7fd6', 'Seguridad del código, la red y el equipo', 'fort', 'segur|red local|puerto|vulner|ataque'),
    ('forge', 'Código', 'Fábrica', '#f08a24', 'Programar', 'sierra', r'códig|codig|program|web nueva|script|\bapp\b'),
    ('research', 'Lector', 'Biblioteca', '#5a8df0', 'Documentos y fuentes', 'esc', r'\blee\b|document|investig|\bpdf\b'),
    ('cuentas', 'Cuentas', 'Banco', '#7cc043', 'Presupuestos y facturas', 'templo', 'factur|gasto|presupuest|dinero|cuentas'),
    ('diseno', 'Diseño', 'Atelier', '#ee4f9b', 'Interfaces y estilo', 'gem', 'diseñ|logo|interfaz|bonit'),
    ('producto', 'Producto', 'Ayuntamiento', '#29a3e0', 'Qué hacer y por qué', 'aguja', 'producto|decid|priori'),
    ('files', 'Archivo', 'Archivo', '#d6457c', 'Carpetas y archivos', 'caja', 'archiv|carpeta|orden|descarg'),
    ('datos', 'Datos', 'Laboratorio', '#12b5c9', 'Análisis y cálculos', 'cil', 'datos|gráfic|calcul|analiz'),
    ('web', 'Navegante', 'Estación', '#17b39b', 'Web y aplicaciones', 'bov', 'reserv|compra|navega|página'),
    ('redactor', 'Redactor', 'Periódico', '#c79a5b', 'Textos y documentos', 'esc', 'escrib|redact|correo|carta'),
    ('arquitecto', 'Arquitecto', 'Estudio', '#6fa1c9', 'Planos y estructura', 'gemelas', 'arquitect|estructur|plano'),
    ('media', 'Sonido', 'Teatro', '#c4c21f', 'Audio y vídeo', 'bov', 'músic|vídeo|video|sonido|audio'),
    ('pruebas', 'Pruebas', 'Circuito', '#ee4438', 'Probar y romper', 'cil', r'prueba|\btest|romp'),
    ('system', 'Vigía', 'Faro', '#22c08f', 'Estado del equipo', 'faro', r'lento|batería|equipo|memoria|\bram\b'),
    ('docker', 'Operador', 'Muelle', '#9b6be0', 'Contenedores y despliegue', 'cajas', 'docker|desplieg|contened|servidor'),
    ('profe', 'Profe', 'Escuela', '#f5b21d', 'Explicar y enseñar', 'templo', 'explic|enseñ|aprend|qué es'),
    ('audit', 'Lupa', 'Observatorio', '#3f8fe0', 'Revisión crítica', 'bov', 'revis|critic|compar'),
    ('idiomas', 'Idiomas', 'Embajada', '#55b86f', 'Traducción y adaptación', 'caja', 'traduc|inglés|idioma'),
    ('redes', 'Redes', 'Quiosco', '#ff5d73', 'Redes sociales', 'gem', r'instagram|redes|\bpost\b|publica'),
    ('seo', 'SEO', 'Mirador', '#19b8a6', 'Buscadores e IA', 'aguja', r'\bseo\b|google|posicion'),
    ('flujos', 'Flujos', 'Central', '#1fbf83', 'Automatizar tareas', 'sierra', 'automat|cada (día|lunes|semana|mes)|rutina'),
    ('ilustrador', 'Ilustrador', 'Galería', '#ff8038', 'SVG y diagramas', 'esc', 'dibuj|ilustr|diagram'),
    ('normas', 'Normas', 'Juzgado', '#8c79d8', 'Privacidad y normativa', 'templo', 'legal|privac|norma|contrato'),
    ('nuevo', 'Vivero', 'Vivero', '#6cc24a', 'Crear especialistas a medida', 'bov', 'especialista|crea un agente'))]
CLAUDE, GPT, LOCAL = '#ff8a63', '#2fd3a0', '#a99bff'
PLAZA = {'id': 'pedidos', 'n': 'Tus pedidos', 'lugar': 'Tus pedidos', 'col': '#ffc861', 'hace': 'Todo lo que has pedido y dónde está'}   # el centro: no es un especialista

WW, WH, HW, HH = 2560, 1440, 128, 66
CX, CY, PI0, PJ0 = WW / 2, WH / 2 + 34, 3, 2


def iso(i, j, z=0):
    return QPointF(CX + ((i - PI0) - (j - PJ0)) * HW, CY + ((i - PI0) + (j - PJ0)) * HH - z)


def _sites():
    cells = []
    for i in range(-6, 13):
        for j in range(-7, 12):
            p, q = i - 3 - (j - 2), i - 3 + j - 2
            if p % 2 == 0 and (q - p) % 4 == 0 and (p or q):
                cells.append((i, j))
    cells.sort(key=lambda c: math.hypot((iso(*c).x() - CX) / 1.9, iso(*c).y() - CY))
    for k, a in enumerate(AG):
        a['i'], a['j'] = cells[k]
        a['h'] = 84 + ((k * 47) % 84)
        a['x'], a['y'] = iso(a['i'], a['j']).x(), iso(a['i'], a['j']).y()


_sites()
BY_ID = {a['id']: a for a in AG}
PROJ, LOTS = [], []                                 # los edificios de tus proyectos y los solares donde se levantan


def _lots():
    """Solares donde un edificio, con su letrero, ni tapa a nadie ni queda tapado. Los más céntricos, primero."""
    room = lambda x, y, h, w=56: QRectF(x - w, y - h, 2 * w, h + 62)      # noqa: E731
    busy = [room(a['x'], a['y'], a['h'] * (1.7 if a['f'] in ('aguja', 'faro') else 1.05), 70) for a in AG] + [QRectF(CX - 150, CY - 170, 300, 250), QRectF(WW - 340, 0, 240, 430)]
    free = [(i, j) for i in range(-7, 14) for j in range(-8, 13) if 190 < iso(i, j).x() < WW - 190 and 270 < iso(i, j).y() < WH - 190]
    free.sort(key=lambda c: math.hypot((iso(*c).x() - CX) / 1.9, iso(*c).y() - CY))
    out = []
    for c in free:
        box = room(iso(*c).x(), iso(*c).y(), 118)
        if not any(box.intersects(b) for b in busy):
            out.append(c)
            busy.append(box)
    return out


def set_projects(rows):
    """[{id, n, sitio, forma, color, nivel}]. Entre los especialistas, más bajos, y crecen con lo que haces."""
    if not LOTS:
        LOTS.extend(_lots())
    for a in PROJ:
        BY_ID.pop(a['id'], None)
    PROJ.clear()
    for r in rows:
        if not 0 <= r['sitio'] < len(LOTS):
            continue
        i, j = LOTS[r['sitio']]
        at, tall = iso(i, j), min(4, max(0, r['nivel']))
        a = {'id': r['id'], 'n': r['n'], 'lugar': r['n'], 'col': r['color'], 'hace': 'Entrar en tu proyecto', 'f': r['forma'], 're': '', 'i': i, 'j': j, 'x': at.x(), 'y': at.y(), 'h': 46 + 19 * tall, 'nivel': tall, 'sitio': r['sitio'], 'obra': True}
        PROJ.append(a)
        BY_ID[a['id']] = a


def project_mark():
    """La firma de lo que hay levantado: con ella se guarda cada dibujo."""
    return hashlib.sha1(json.dumps([(a['sitio'], a['f'], a['col'], a['nivel']) for a in PROJ]).encode()).hexdigest()[:10] if PROJ else ''


def read_projects():
    try:
        set_projects(json.loads((Path.home() / '.local/state/nimbo/proyectos-ciudad.json').read_text())[:12])
    except (OSError, ValueError, KeyError, TypeError):
        set_projects([])


HOURS = {
    'dia': dict(name='Día', a='#f8f9f5', m='#edf3ef', b='#dfe9e6', via='#ffffffff', rel=(186, 14, 84), l=0, som=.8, glass=(.965, .98, .97), mz=.7, osc=.16, dark=False),
    'tarde': dict(name='Tarde', a='#17566f', m='#8a6c94', b='#ffab7d', via='#38ffe3cf', rel=(200, 42, 62), l=4, som=.85, glass=(.06, .175, .24), mz=.82, osc=.3, dark=True),
    'noche': dict(name='Noche', a='#0a2333', m='#12364a', b='#1d4a5c', via='#1c8fd0d8', rel=(200, 34, 24), l=-2, som=.7, glass=(.035, .12, .17), mz=.8, osc=.4, dark=True)}


def rgb(color):
    c = QColor(color)
    return c.redF(), c.greenF(), c.blueF()


def specialist_for(text):
    """El especialista al que mejor le va ese encargo, o None."""
    found = [(m.start(), k) for k, a in enumerate(AG) if (m := re.search(a['re'], text, re.I))] if len(text.strip()) > 3 else []
    return AG[min(found)[1]] if found else None           # manda el verbo, que va delante: «traduce este documento»


def _hsl(color):
    h, l, s = colorsys.rgb_to_hls(*rgb(color))
    return h * 360, s * 100, l * 100


def hsla(h, s, l, a=1.0):
    return QColor.fromHslF((h % 360) / 360, min(1, max(0, s / 100)), min(1, max(0, l / 100)), min(1, max(0, a)))


class Painter:
    """Dibuja la ciudad. Es determinista: la misma semilla da siempre la misma vidriera."""

    def __init__(self, hour):
        self.t, self.seed, self.p = HOURS[hour], 7, None

    def rnd(self):
        self.seed = (self.seed * 16807) % 2147483647
        return self.seed / 2147483647

    def quad(self, pts, fill, line=None):
        self.p.setPen(QPen(QColor(line), 1.1) if line else Qt.PenStyle.NoPen)
        self.p.setBrush(fill)
        self.p.drawPolygon(QPolygonF(pts))

    @staticmethod
    def mix(a, b, t):
        return QPointF(a.x() + (b.x() - a.x()) * t, a.y() + (b.y() - a.y()) * t)

    def face(self, a, b, c, d, col, nx, ny, light, al):
        """Una cara de vidriera: paneles de tonos vecinos y junta clara."""
        m = self.mix
        for x in range(nx):
            for y in range(ny):
                def at(u, v):
                    return m(m(a, b, u / nx), m(d, c, u / nx), v / ny)
                fill = hsla(col[0] + (self.rnd() - .5) * 38, col[1], col[2] + light + (self.rnd() - .5) * 20, al)
                self.quad([at(x, y), at(x + 1, y), at(x + 1, y + 1), at(x, y + 1)], fill)
        self.p.setPen(QPen(QColor(255, 255, 255, 102), 1.1))
        for x in range(nx + 1):
            self.p.drawLine(m(a, b, x / nx), m(d, c, x / nx))
        for y in range(ny + 1):
            self.p.drawLine(m(a, d, y / ny), m(b, c, y / ny))

    def prism(self, i, j, sx, sy, z, h, col, al=.84):
        A, B, C, D = iso(i - sx, j + sy, z), iso(i + sx, j + sy, z), iso(i + sx, j - sy, z), iso(i - sx, j - sy, z)
        up = QPointF(0, -h)
        f, nx, ny = max(1, round(h / 26)), max(1, round(sx * 8)), max(1, round(sy * 8))
        self.face(A + up, B + up, B, A, col, nx, f, -3, al)
        self.face(B + up, C + up, C, B, col, ny, f, -15, al)
        self.face(A + up, B + up, C + up, D + up, col, nx, ny, 15, al)

    def pyramid(self, i, j, s, z, h, col):
        T, A, B, C = iso(i, j, z + h), iso(i - s, j + s, z), iso(i + s, j + s, z), iso(i + s, j - s, z)
        for k in range(3):
            tone = col[0] + k * 13 - 13
            self.quad([self.mix(A, B, k / 3), self.mix(A, B, (k + 1) / 3), T], hsla(tone, col[1], col[2] + 7, .88), '#66ffffff')
            self.quad([self.mix(B, C, k / 3), self.mix(B, C, (k + 1) / 3), T], hsla(tone, col[1], col[2] - 12, .88), '#66ffffff')

    def cylinder(self, i, j, r, z, h, col, dome=False):
        c, rx, ry, n, f = iso(i, j, z), r * HW * 1.42, r * HH * 1.42, 10, max(1, round(h / 28))
        x, y = c.x(), c.y()
        for k in range(n):
            a, b, light = math.pi * (1 - k / n), math.pi * (1 - (k + 1) / n), col[2] + 14 - k * 3.4
            for q in range(f):
                pts = [QPointF(x + rx * math.cos(t), y + ry * math.sin(t) - h * v / f) for t, v in ((a, q + 1), (b, q + 1), (b, q), (a, q))]
                self.quad(pts, hsla(col[0] + (self.rnd() - .5) * 36, col[1], light + (self.rnd() - .5) * 14, .86), '#50ffffff')
            if dome:
                def at(t, m):
                    e = m * math.pi / 8
                    return QPointF(x + rx * math.cos(t) * math.cos(e), y - h + ry * math.sin(t) * math.cos(e) - rx * .95 * math.sin(e))
                for q in range(4):
                    self.quad([at(a, q), at(b, q), at(b, q + 1), at(a, q + 1)], hsla(col[0] + (self.rnd() - .5) * 44, col[1], light + 6 + q * 3, .86), '#66ffffff')
        if not dome:
            self.p.setPen(QPen(QColor(255, 255, 255, 80), 1.1))
            self.p.setBrush(hsla(col[0], col[1], col[2] + 18, .9))
            self.p.drawEllipse(QPointF(x, y - h), rx, ry)

    def building(self, a, col):
        i, j, h, P, Y, C = a['i'], a['j'], a['h'], self.prism, self.pyramid, self.cylinder
        kind = a['f']
        if a.get('obra'):                                # los proyectos, en planta más pequeña: así caben entre los demás
            k, prism, spire, tube = .74, P, Y, C
            P = lambda u, v, sx, sy, z, high, c: prism(i + (u - i) * k, j + (v - j) * k, sx * k, sy * k, z, high, c)      # noqa: E731
            Y = lambda u, v, size, z, high, c: spire(i + (u - i) * k, j + (v - j) * k, size * k, z, high, c)      # noqa: E731
            C = lambda u, v, r, z, high, c, dome=False: tube(i + (u - i) * k, j + (v - j) * k, r * k, z, high, c, dome)      # noqa: E731
        if kind == 'caja':
            P(i, j, .29, .29, 0, h, col)
        elif kind == 'esc':
            P(i, j, .32, .32, 0, h * .4, col); P(i - .03, j - .03, .22, .22, h * .4, h * .4, col); P(i - .05, j - .05, .12, .12, h * .8, h * .45, col)
        elif kind == 'gem':
            P(i, j, .2, .2, 0, h * .7, col); Y(i, j, .2, h * .7, h * .6, col)
        elif kind == 'templo':
            P(i, j, .33, .27, 0, h * .55, col); Y(i, j, .3, h * .55, h * .45, col)
        elif kind == 'aguja':
            P(i, j, .26, .26, 0, h * .5, col); P(i, j, .14, .14, h * .5, h * .6, col); Y(i, j, .14, h * 1.1, h * .75, col)
        elif kind == 'cil':
            C(i, j, .27, 0, h, col)
        elif kind == 'bov':
            C(i, j, .28, 0, h * .45, col, True)
        elif kind == 'faro':
            C(i, j, .17, 0, h * 1.5, col); C(i, j, .1, h * 1.5, 18, (46, 96, 70), True)
        elif kind == 'gemelas':
            P(i - .16, j - .1, .12, .2, 0, h * 1.3, col); P(i + .17, j + .08, .12, .2, 0, h * .95, col)
        elif kind == 'cajas':
            for di, dj, k in ((-.15, -.15, .8), (.17, -.13, .5), (-.14, .17, .45), (.17, .17, .3)):
                P(i + di, j + dj, .13, .13, 0, h * k, col)
        elif kind == 'sierra':
            P(i, j, .32, .28, 0, h * .5, col)
            for d in (-.2, 0, .2):
                Y(i + d, j, .1, h * .5, h * .35, col)
        elif kind == 'fort':
            P(i - .24, j - .24, .08, .08, 0, h * 1.1, col); P(i + .24, j - .24, .08, .08, 0, h * 1.1, col)
            P(i, j, .22, .22, 0, h * .65, col)
            P(i - .24, j + .24, .08, .08, 0, h * 1.1, col); P(i + .24, j + .24, .08, .08, 0, h * 1.1, col)

    def cast(self):
        """La luz atraviesa el vidrio y tiñe el suelo. A un cuarto de tamaño: ampliada queda difusa."""
        low = QImage(WW // 4, WH // 4, QImage.Format.Format_ARGB32_Premultiplied)
        low.fill(0)
        self.p = QPainter(low)
        self.p.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.p.scale(.25, .25)
        for a in AG + PROJ:
            c, n, length = _hsl(a['col']), 5, a['h'] * 2.3
            for k in range(n):
                s, e, d = iso(a['i'] - .3 + .6 * k / n, a['j'] + .3), iso(a['i'] - .3 + .6 * (k + 1) / n, a['j'] + .3), QPointF(length * .62, length * .66)
                fade = QLinearGradient(s, s + d)
                tone = (c[0] + (k - 2) * 15, c[1], min(66, max(45, c[2] + 8)))
                fade.setColorAt(0, hsla(*tone, self.t['som']))
                fade.setColorAt(1, hsla(*tone, 0))
                self.quad([s, e, e + d, s + d], QBrush(fade))
        self.p.end()
        return low

    def draw(self):
        low, img = self.cast(), QImage(WW, WH, QImage.Format.Format_RGB32)
        p = self.p = QPainter(img)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        sky = QLinearGradient(WW * .25, 0, WW * .75, WH)
        for at, key in ((0, 'a'), (.5, 'm'), (1, 'b')):
            sky.setColorAt(at, QColor(self.t[key]))
        p.fillRect(img.rect(), sky)
        p.setPen(QPen(QColor(self.t['via']), 26))
        for k in range(-9, 16):
            p.drawLine(iso(k + .5, -14), iso(k + .5, 20))
            p.drawLine(iso(-14, k - .5), iso(22, k - .5))
        p.drawImage(QRectF(0, 0, WW, WH), low)
        plaza = iso(PI0, PJ0)
        p.setPen(QPen(QColor(255, 255, 255, 144), 2))
        for r, alpha in ((1.05, 38), (.8, 46), (.5, 85)):
            p.setBrush(QColor(255, 255, 255, alpha))
            p.drawEllipse(plaza, HW * r, HH * r)
        self.blocks(plaza)
        p.end()
        return img

    def cell(self, i, j):
        """Empieza una parcela. Aquí no hace nada; Shadow apunta qué tapa cada una."""

    def blocks(self, plaza):
        """Los edificios, de atrás adelante."""
        taken, mine = {(a['i'], a['j']): a for a in AG}, {(a['i'], a['j']): a for a in PROJ}
        for s in range(-14, 26):
            for i in range(-10, 18):
                j = s - i
                if not -10 <= j <= 15:
                    continue
                self.cell(i, j)
                if (i, j) == (PI0, PJ0):
                    self.columns(plaza)
                elif (i, j) in taken:
                    c = _hsl(taken[i, j]['col'])
                    self.building(taken[i, j], (c[0], min(92, c[1] + 8), min(66, max(44, c[2] + self.t['l']))))
                else:
                    h, n = 14 + self.rnd() * 34, self.rnd()
                    if n > .62:
                        self.prism(i - .02, j, .14 + self.rnd() * .1, .14 + self.rnd() * .1, 0, h, self.t['rel'], .3 if self.t['dark'] else .6)
                    if (i, j) in mine:                   # encima de la casita de relleno, y sin gastar sus números: el resto de la ciudad no cambia
                        kept, c = self.seed, _hsl(mine[i, j]['col'])
                        self.building(mine[i, j], (c[0], min(92, c[1] + 8), min(66, max(44, c[2] + self.t['l']))))
                        self.seed = kept

    def columns(self, c):
        self.p.setPen(Qt.PenStyle.NoPen)
        for k in sorted(range(12), key=lambda k: math.sin(k / 12 * math.tau)):
            t = k / 12 * math.tau
            x, y = c.x() + math.cos(t) * HW * .8, c.y() + math.sin(t) * HH * .8
            g = QLinearGradient(0, y - 58, 0, y)
            g.setColorAt(0, QColor(255, 255, 255))
            g.setColorAt(1, QColor(255, 255, 255, 64))
            self.p.fillRect(QRectF(x - 4, y - 58, 8, 58), g)


class Shadow(Painter):
    """La misma ciudad, pero en vez de pintarla apunta la silueta de cada parcela: así la vida sabe qué edificio la tapa."""

    def __init__(self):
        super().__init__('dia')
        self.p, self.shapes, self.path = self, {}, QPainterPath()
        self.blocks(iso(PI0, PJ0))
        self.shapes = {at: path for at, path in self.shapes.items() if not path.isEmpty()}

    def cell(self, i, j):
        self.path = self.shapes[i, j] = QPainterPath()
        self.path.setFillRule(Qt.FillRule.WindingFill)

    def add(self, pts):
        """Todas las caras giran hacia el mismo lado: sumadas no dejan huecos."""
        area = sum(a.x() * b.y() - b.x() * a.y() for a, b in zip(pts, [*pts[1:], pts[0]]))
        self.path.addPolygon(QPolygonF(pts if area > 0 else pts[::-1]))
        self.path.closeSubpath()

    def quad(self, pts, fill, line=None):
        self.add(pts)

    def face(self, a, b, c, d, col, nx, ny, light, al):
        for _ in range(2 * nx * ny):                    # gasta los mismos números que el dibujo: los edificios de relleno salen iguales
            self.rnd()
        self.add([a, b, c, d])

    def columns(self, c):
        """Las de la plaza van aparte: se pasea entre ellas."""

    def setPen(self, *_):
        pass

    setBrush = setPen

    def drawEllipse(self, c, rx, ry):
        self.add([QPointF(c.x() + rx * math.cos(k * math.pi / 8), c.y() + ry * math.sin(k * math.pi / 8)) for k in range(16)])


# ---------- la bahía: el otro escritorio ----------
SEA = 985                                          # la línea del agua
SCENES = {'ciudad': 'La ciudad', 'bahia': 'La bahía'}      # lo que abre el icono Ciudad; de fondo van las vidrieras de vitral_fondos
_ROW = ('normas', 'files', 'idiomas', 'profe', 'cuentas', 'research', 'datos', 'redactor', 'diseno', 'producto', 'arquitecto', 'forge',
        'seo', 'pruebas', 'web', 'ilustrador', 'seguridad', 'audit', 'media', 'redes', 'flujos', 'docker', 'nuevo', 'system')
_BAY = {}
for _k, _id in enumerate(_ROW):
    _bell = math.exp(-((_k - 11.2) / 6.2) ** 2)
    _BAY[_id] = dict(x=128 + _k * 100.2, y=SEA, h=130 + 330 * _bell + ((_k * 61) % 97) * (.5 + _bell * .5), w=36 + (_k * 23) % 9)


def site(scene, ident):
    """Dónde está un especialista en ese escritorio: centro, pie, alto y medio ancho."""
    if ident == 'pedidos':
        return dict(x=WW / 2, y=SEA + 236, h=100, w=130) if scene == 'bahia' else dict(x=CX, y=CY, h=172, w=118)
    a = BY_ID[ident]
    if scene == 'bahia':
        return boat(a) if a.get('obra') else _BAY[ident]
    return dict(x=a['x'], y=a['y'], h=a['h'] * (1.9 if a['f'] in ('aguja', 'faro') else 1.35), w=58 if a.get('obra') else 78)


def boat(a):
    """En la bahía un proyecto es un velero: dos filas, con la vela más alta cuanto más crece."""
    k = a['sitio']
    side, row = (-1 if k % 2 else 1), k // 2
    x = WW / 2 + side * (330 + (row % 3) * 330 + (60 if row > 2 else 0))
    return dict(x=x, y=SEA + (150 if row < 3 else 285) + (row % 3) * 16, h=74 + 15 * a['nivel'], w=58)


SKY = {'dia': ('#d9eef4', '#f4f3e4', '#ffe3c2', '#8fc7d2', '#4d93a8'),
       'tarde': ('#2a2f6b', '#a4508f', '#ff9a6b', '#7a4a86', '#1c3157'),
       'noche': ('#070d26', '#14264f', '#2c4a78', '#13264a', '#050c1e')}


class Bay(Painter):
    """La misma ciudad vista desde el mar: torres de vidrio de frente, sol bajo y su reflejo."""

    def __init__(self, hour):
        super().__init__(hour)
        self.hour, self.seed = hour, 23

    def slab(self, x, w, top, h, col, al=.9, nx=0):
        q = lambda u, v: QPointF(x + u, top + v)
        self.face(q(-w, 0), q(w, 0), q(w, h), q(-w, h), col, nx or max(2, round(w / 13)), max(1, round(h / 34)), 0, al)
        shade = QLinearGradient(x - w, 0, x + w, 0)
        shade.setColorAt(0, QColor(255, 255, 255, 60))
        shade.setColorAt(.35, QColor(255, 255, 255, 0))
        shade.setColorAt(1, QColor(6, 10, 40, 110))
        self.p.fillRect(QRectF(x - w, top, 2 * w, h), shade)

    def peak(self, x, w, base, h, col):
        for k in range(4):
            u = -w + w * k / 2
            self.quad([QPointF(x + u, base), QPointF(x + u + w / 2, base), QPointF(x, base - h)], hsla(col[0] + k * 12 - 18, col[1], col[2] + 10 - k * 6, .92), '#78ffffff')

    def tower(self, a, s, col):
        x, w, h, kind, top = s['x'], s['w'], s['h'], a['f'], SEA - s['h']
        if kind == 'esc':
            self.slab(x, w, SEA - h * .55, h * .55, col); self.slab(x, w * .72, SEA - h * .82, h * .27, col); self.slab(x, w * .4, top, h * .18, col)
        elif kind == 'gem':
            self.slab(x, w * .84, SEA - h * .7, h * .7, col); self.peak(x, w * .84, SEA - h * .7, h * .3, col)
        elif kind == 'templo':
            self.slab(x, w, SEA - h * .78, h * .78, col); self.peak(x, w * 1.12, SEA - h * .78, h * .22, col)
        elif kind == 'aguja':
            self.slab(x, w * .9, SEA - h * .6, h * .6, col); self.slab(x, w * .55, SEA - h * .84, h * .24, col); self.peak(x, w * .3, SEA - h * .84, h * .32, col)
        elif kind in ('cil', 'bov', 'faro'):
            slim = w * (.42 if kind == 'faro' else .9)
            self.slab(x, slim, SEA - h * .86, h * .86, col)
            for k in range(5):
                t0, t1 = math.pi * k / 5, math.pi * (k + 1) / 5
                self.quad([QPointF(x, SEA - h * .86)] + [QPointF(x - slim * math.cos(t), SEA - h * .86 - min(slim, h * .14) * math.sin(t)) for t in (t0, (t0 + t1) / 2, t1)], hsla(col[0] + k * 9 - 18, col[1], col[2] + 14 - k * 4, .94), '#78ffffff')
        elif kind == 'gemelas':
            self.slab(x - w * .52, w * .42, top, h, col); self.slab(x + w * .52, w * .42, SEA - h * .84, h * .84, col); self.slab(x, w * .3, SEA - h * .6, h * .07, col)
        elif kind == 'cajas':
            for u, k in ((-.6, .8), (.05, .52), (.66, .95)):
                self.slab(x + u * w, w * .32, SEA - h * k, h * k, (col[0] + u * 34, col[1], col[2]))
        elif kind == 'sierra':
            self.slab(x, w, SEA - h * .82, h * .82, col)
            for u in (-.66, 0, .66):
                self.peak(x + u * w, w * .33, SEA - h * .82, h * .15, col)
        elif kind == 'fort':
            self.slab(x, w * .7, SEA - h * .74, h * .74, col); self.slab(x - w * .8, w * .26, top, h, col); self.slab(x + w * .8, w * .26, top, h, col)
        else:
            self.slab(x, w, top, h, col)

    def draw(self):
        high, middle, low, near, deep = SKY[self.hour]
        img = QImage(WW, WH, QImage.Format.Format_RGB32)
        p = self.p = QPainter(img)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        sky = QLinearGradient(0, 0, 0, SEA)
        for at, color in ((0, high), (.58, middle), (1, low)):
            sky.setColorAt(at, QColor(color))
        p.fillRect(img.rect(), sky)
        # el cielo también es vidriera: grandes piezas con la junta apenas visible
        for k in range(26):
            x, y, r = self.rnd() * WW, self.rnd() * SEA * .8, 160 + self.rnd() * 300
            pts = [QPointF(x + r * math.cos(t + self.rnd() * .5), y + r * .5 * math.sin(t + self.rnd() * .5)) for t in (0, 1.4, 2.7, 4.2, 5.3)]
            self.quad(pts, QColor(255, 255, 255, 4 + int(self.rnd() * 8)), '#0effffff')
        sun, r = QPointF(1770, SEA - 330), 175
        glow = QRadialGradient(sun, r * 3.2)
        warm = QColor('#ffe9b8' if self.hour != 'noche' else '#c9d8ff')
        for at, alpha in ((0, 190), (.3, 80), (1, 0)):
            c = QColor(warm)
            c.setAlpha(alpha)
            glow.setColorAt(at, c)
        p.fillRect(QRectF(0, 0, WW, SEA), glow)
        base = _hsl('#ffb35c' if self.hour != 'noche' else '#dfe7ff')
        for k in range(12):
            t0, t1 = math.tau * k / 12, math.tau * (k + 1) / 12
            for ring in (1, .62):
                pts = [sun] + [QPointF(sun.x() + r * ring * math.cos(t0 + (t1 - t0) * q / 5), sun.y() + r * ring * math.sin(t0 + (t1 - t0) * q / 5)) for q in range(6)]
                self.quad(pts, hsla(base[0] + (self.rnd() - .5) * 26, base[1], base[2] + (9 if ring < 1 else 0) + (self.rnd() - .5) * 10, .92), '#66ffffff')
        # sierra de vidrio al fondo
        for layer, (tall, alpha) in enumerate(((210, 90), (130, 130))):
            x = -80.0
            while x < WW + 80:
                w, h = 130 + self.rnd() * 170, tall * (.6 + self.rnd() * .7)
                c = QColor(middle if layer == 0 else near)
                c.setAlpha(alpha)
                self.quad([QPointF(x - w * .7, SEA), QPointF(x + w * .2, SEA - h), QPointF(x + w * .35, SEA)], c, '#20ffffff')
                self.quad([QPointF(x + w * .35, SEA), QPointF(x + w * .2, SEA - h), QPointF(x + w * 1.1, SEA)], c.darker(118), '#20ffffff')
                x += w
        for k in range(46):
            x, w, h = k * 57 + self.rnd() * 26, 13 + self.rnd() * 15, 60 + self.rnd() * 190
            c = QColor(near).lighter(118 if self.hour != 'noche' else 150)
            c.setAlpha(120)
            p.fillRect(QRectF(x - w, SEA - h, 2 * w, h), c)
        for ident in _ROW:
            a, c = BY_ID[ident], _hsl(BY_ID[ident]['col'])
            self.tower(a, _BAY[ident], (c[0], min(88, c[1] + 4), min(64, max(42, c[2] + self.t['l'])), ))
        # el agua devuelve la ciudad en tiras rotas
        p.end()
        up = img.copy(0, 0, WW, SEA).mirrored(False, True) if hasattr(img, 'mirrored') else img.copy(0, 0, WW, SEA).flipped(Qt.Orientation.Vertical)
        p.begin(img)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        deepest, y, k = WH - SEA, 0.0, 0
        while y < deepest:
            step = 3 + y / 34
            slide = math.sin(k * 1.9) * (1.5 + y / 26) + math.sin(k * .53) * y / 40
            p.drawImage(QRectF(slide - 24, SEA + y, WW + 48, step + 1), up, QRectF(0, y * 1.75, WW, step * 1.75))
            y, k = y + step, k + 1
        water = QLinearGradient(0, SEA, 0, WH)
        for at, color, alpha in ((0, near, 70), (.35, near, 150), (1, deep, 242)):
            c = QColor(color)
            c.setAlpha(alpha)
            water.setColorAt(at, c)
        p.fillRect(QRectF(0, SEA, WW, deepest), water)
        p.setPen(QPen(QColor(255, 255, 255, 120), 2))
        p.drawLine(QPointF(0, SEA), QPointF(WW, SEA))
        for k in range(150):
            y = self.rnd() ** 1.6 * deepest
            x, long = self.rnd() * WW, 14 + self.rnd() * (30 + y / 3)
            p.setPen(QPen(QColor(255, 255, 255, int(20 + self.rnd() * 40)), 1 + y / 220))
            p.drawLine(QPointF(x, SEA + y), QPointF(x + long, SEA + y))
        for a in sorted(PROJ, key=lambda a: boat(a)['y']):
            self.sail(boat(a), _hsl(a['col']))
        p.end()
        return img

    def sail(self, s, c):
        """Un velero de vidrio y su reflejo."""
        x, y, h, w = s['x'], s['y'], s['h'], s['w']
        for up, fade in ((-.45, .28), (1, 1)):          # primero lo que devuelve el agua
            q = lambda u, v: QPointF(x + u * w, y - v * h * up)      # noqa: B023, E731
            al = .94 * fade
            line = '#96ffffff' if up > 0 else None
            self.quad([q(-.06, .2), q(-.06, 1), q(-.74, .24)], hsla(c[0], c[1], c[2] + 12, al), line)
            self.quad([q(-.06, 1), q(-.06, .2), q(-.32, .22)], hsla(c[0] + 14, c[1], c[2] + 2, al), line)
            self.quad([q(.03, .2), q(.03, .84), q(.62, .24)], hsla(c[0] + 26, c[1], c[2] + 8, al), line)
            self.quad([q(-.9, .15), q(.86, .15), q(.58, 0), q(-.62, 0)], hsla(c[0] - 12, max(20, c[1] - 14), max(26, c[2] - 16), al), line)
            self.quad([q(-.9, .15), q(0, .15), q(-.2, 0), q(-.62, 0)], hsla(c[0] - 4, max(20, c[1] - 10), max(30, c[2] - 6), al), line)


def picture(scene, hour):
    """El archivo con ese dibujo. Los fondos no cambian cuando crece la ciudad."""
    if scene in FONDOS:
        return CACHE / f'fondo-{scene}-{hour}-{VERSION}.png'
    mark = project_mark()
    return CACHE / (f'{scene}-{hour}-{VERSION}' + (f'-{mark}' if mark else '') + '.png')


def city(hour, scene='ciudad'):
    """La imagen de ese escritorio a esa hora (QImage RGB32 de 2560×1440), de la caché si ya existe."""
    path = picture(scene, hour)
    image = QImage(str(path)) if path.is_file() else QImage()
    if image.isNull():
        image = (Vidriera(scene, hour) if scene in FONDOS else (Bay if scene == 'bahia' else Painter)(hour)).draw()
        CACHE.mkdir(parents=True, exist_ok=True)
        half = path.with_suffix(f'.{os.getpid()}')
        if image.save(str(half), 'PNG'):                  # entero o nada: otro puede estar leyéndolo
            half.replace(path)
        for old in CACHE.glob(f'{scene}-{hour}-{VERSION}-*.png'):
            if old != path:                              # la ciudad de antes de crecer
                old.unlink(missing_ok=True)
    return image if image.format() == QImage.Format.Format_RGB32 else image.convertToFormat(QImage.Format.Format_RGB32)


# ---------- iconos: piezas de vidrio superpuestas ----------
def _ring(r, q, w):
    return ''.join(f'<circle cx="{w + r * math.cos(k / 12 * math.tau):.1f}" cy="{w + r * math.sin(k / 12 * math.tau):.1f}" r="{q}"/>' for k in range(12))


ICONS = {
    'agora': f'<g fill="#ffd38a">{_ring(19, 3.3, 24)}</g><circle cx="24" cy="24" r="10" fill="#ff8f6b"/><path d="M24 14a10 10 0 0 1 0 20z" fill="#ffd38a"/>',
    'dia_tuyo': '<path d="M4 30a20 20 0 0 1 40 0z" fill="#8cc8ff"/><path d="M4 30a20 20 0 0 1 20-20v20z" fill="#ff8f6b"/><circle cx="24" cy="27" r="9.5" fill="#ffd38a"/><rect x="3" y="31" width="42" height="6" rx="3" fill="#ee4f9b"/><rect x="10" y="39" width="28" height="5" rx="2.5" fill="#9b6be0"/>',
    'claude': '<path d="M41 5C22 6 10 18 9 38c14 0 28-8 32-33z" fill="#ff8a63"/><path d="M41 5C30 12 17 24 9 38c14 0 28-8 32-33z" fill="#e0552f"/><path d="M5 44 24 22" fill="none" stroke-width="2.4" stroke-opacity=".95"/>',
    'gpt': '<rect x="15" y="4" width="18" height="40" rx="9" fill="#2fd3a0"/><rect x="15" y="4" width="18" height="40" rx="9" fill="#0f9e78" transform="rotate(60 24 24)"/><rect x="15" y="4" width="18" height="40" rx="9" fill="#8ff0cd" transform="rotate(120 24 24)" fill-opacity=".6"/>',
    'local': '<path d="M24 4 43 20v18a6 6 0 0 1-6 6H11a6 6 0 0 1-6-6V20z" fill="#a99bff"/><path d="M24 4 43 20v18a6 6 0 0 1-6 6H24z" fill="#6f5be0"/><circle cx="24" cy="28" r="8.5" fill="#ffd38a"/><path d="M24 19.500a8.500 8.500 0 0 1 0 17z" fill="#ff8f6b"/>',
    'ciudad': '<path d="M4 22 14 16l10 6v20l-10 4-10-4z" fill="#2aa4e4"/><path d="m16 10 9-6 9 6v32l-9 4-9-4z" fill="#ee4f9b"/><path d="m27 24 8-5 9 5v18l-9 4-8-4z" fill="#f5b21d"/>',
    'apps': ''.join(f'<rect x="{5 + 14 * (k % 3)}" y="{5 + 14 * (k // 3)}" width="11" height="11" rx="3.5" fill="{c}"/>' for k, c in enumerate(('#29a3e0', '#7cc043', '#f5b21d', '#ee4f9b', '#ffffff', '#ff8038', '#9b6be0', '#2fd3a0', '#ee4438'))),
    'archivos': '<path d="M5 12a4 4 0 0 1 4-4h10l5 6h15a4 4 0 0 1 4 4v18a4 4 0 0 1-4 4H9a4 4 0 0 1-4-4z" fill="#2f7de0"/><path d="M5 22h38v14a4 4 0 0 1-4 4H9a4 4 0 0 1-4-4z" fill="#8cc8ff"/>',
    'web': '<circle cx="24" cy="24" r="19" fill="#12a9c0"/><ellipse cx="24" cy="24" rx="9" ry="19" fill="#8fe9e4"/><path d="M5 24a19 19 0 0 0 38 0z" fill="#1c74c9" fill-opacity=".6"/>',
    'navegador': '<path d="M24 4a20 20 0 0 1 17.3 10H24a10 10 0 0 0-8.7 5L9 10.8A20 20 0 0 1 24 4z" fill="#ff8f6b"/><path d="M41.3 14A20 20 0 0 1 24 44l8.7-15a10 10 0 0 0-1-11.500z" fill="#f5b21d"/><path d="M9 10.800 15.300 19a10 10 0 0 0 8.700 15l-3.600 9.700A20 20 0 0 1 9 10.800z" fill="#1fbf83"/><path d="M24 34a10 10 0 0 0 8.700-5L24 44l-3.600-.3z" fill="#9b6be0"/><circle cx="24" cy="24" r="8" fill="#5a8df0"/>',
    'visor': '<path d="M24 4 44 24 24 44 4 24z" fill="#ff8f6b"/><path d="M24 4 44 24H24z" fill="#f5b21d"/><path d="M4 24h20v20z" fill="#ee4f9b"/><circle cx="24" cy="24" r="9.500" fill="#8fe9e4"/><path d="M24 14.500a9.500 9.500 0 0 1 0 19z" fill="#1c74c9"/>',
    'correo': '<rect x="4" y="10" width="40" height="29" rx="6" fill="#5a8df0"/><path d="M5 13l19 15L43 13v-1a4 4 0 0 0-3-2H8a4 4 0 0 0-3 2z" fill="#ff8f6b"/><path d="M4 36l14-13 6 5 6-5 14 13a6 6 0 0 1-5 3H9a6 6 0 0 1-5-3z" fill="#8cc8ff"/>',
    'editor': '<rect x="7" y="4" width="28" height="40" rx="6" fill="#2fb8a0"/><path d="M12 13h18v3.500H12zM12 21h12v3.500H12zM12 29h15v3.500H12z" fill="#ffffff"/><path d="m44 12-17 21-3 9 8-4 15-20z" fill="#f5b21d"/>',
    'tienda': '<path d="M8 17h32l3 21a5 5 0 0 1-5 6H10a5 5 0 0 1-5-6z" fill="#1fbf83"/><path d="M8 17h32L6 42a5 5 0 0 1-1-4z" fill="#8fe9c4"/><path d="M40 17l3 21a5 5 0 0 1-5 6H24z" fill="#25c0c8"/><path d="M15 21v-7a9 9 0 0 1 18 0v7" fill="none" stroke="#f5b21d" stroke-width="4" stroke-linecap="round"/><path d="M24 25l7 8-7 8-7-8z" fill="#ff8f6b"/><path d="M24 25l7 8h-7z" fill="#ffd97a"/>',
    'ajustes': '<path d="M24 4 41 14v20L24 44 7 34V14z" fill="#25c0c8"/><path d="M24 4 41 14 24 24z" fill="#8cc8ff"/><path d="M41 14v20L24 24z" fill="#9b6be0"/><path d="M24 44 7 34l17-10z" fill="#ff8f6b"/><path d="M7 14 24 4v20z" fill="#2fd3a0"/><circle cx="24" cy="24" r="7.500" fill="#ffd38a"/>',
    'discos': '<path d="M14 6h20v11H14z" fill="#cfd9da"/><path d="M10 17h28v20l-6 6H16l-6-6z" fill="#1fbf83"/><path d="M10 17h28L24 30z" fill="#8fe9c4"/><path d="M18 9.500h4v4h-4zM26 9.500h4v4h-4z" fill="#3c5560"/>',
    'tiempo': '<circle cx="17" cy="17" r="11" fill="#f5b21d"/><path d="M17 6a11 11 0 0 1 11 11H17z" fill="#ffd97a"/><path d="M8 38 15 25l8-5 8 4 10 14z" fill="#8cc8ff"/><path d="M23 20l8 4 10 14H25z" fill="#cfe6ff"/>',
    'mensajes': '<path d="M12 6h24a8 8 0 0 1 8 8v13a8 8 0 0 1-8 8H22l-11 8v-8.200A8 8 0 0 1 4 27V14a8 8 0 0 1 8-8z" fill="#2fd3a0"/><path d="M12 6h24a8 8 0 0 1 8 8L4 27V14a8 8 0 0 1 8-8z" fill="#8fe9c8"/><circle cx="15" cy="21" r="3" fill="#ffd38a"/><circle cx="24" cy="21" r="3" fill="#ff8f6b"/><circle cx="33" cy="21" r="3" fill="#5a8df0"/>',
    'letras': '<path d="M5 41 17 7h7l12 34h-8l-2.4-8H15l-2.4 8z" fill="#9b6be0"/><path d="M17 7h3.500L15 33l-2.400 8H5z" fill="#c9a6ff"/><path d="M17.400 26h6.200L20.500 15z" fill="#ffd38a"/><circle cx="36.500" cy="34" r="7.500" fill="#25c0c8"/><path d="M36.500 26.500a7.500 7.500 0 0 1 0 15z" fill="#8fe9e4"/>',
    'pizarra': '<rect x="5" y="8" width="38" height="28" rx="6" fill="#2fb8a0"/><path d="M5 30 43 14v16a6 6 0 0 1-6 6H11a6 6 0 0 1-6-6z" fill="#8fe9e4"/><path d="m30 33 11-20 5 3-11 20-6 4z" fill="#ff8f6b"/><path d="m30 33 5 3-6 4z" fill="#ffd38a"/>',
    'cerca': '<path d="M5 9h16v30H5z" fill="#5a8df0"/><path d="M5 9h16L5 26z" fill="#8cc8ff"/><path d="M27 15h16v24H27z" fill="#ff8f6b"/><path d="M43 15v24H27z" fill="#f5b21d"/><path d="M14 20h16v-6l12 10-12 10v-6H14z" fill="#1fbf83"/><path d="M30 14l12 10H14v-4h16z" fill="#8fe9c4"/>',
    'emojis': '<circle cx="24" cy="24" r="19" fill="#ee4f9b"/><path d="M24 5a19 19 0 0 1 19 19H24z" fill="#ff9ac6"/><path d="M5 24a19 19 0 0 0 19 19V24z" fill="#c93a80"/><path d="M14 27h20a10 10 0 0 1-20 0z" fill="#fff"/><circle cx="17" cy="19" r="2.800" fill="#fff"/><circle cx="31" cy="19" r="2.800" fill="#fff"/>',
    'calculadora': '<rect x="7" y="4" width="34" height="40" rx="7" fill="#9b6be0"/><rect x="12" y="9" width="24" height="9" rx="3" fill="#8fe9e4"/>' + ''.join(f'<rect x="{12 + 8.6 * (k % 3):.1f}" y="{22 + 6.6 * (k // 3):.1f}" width="6.800" height="4.800" rx="1.800" fill="{c}"/>' for k, c in enumerate(('#ffffff', '#ffffff', '#ff8f6b', '#ffffff', '#ffffff', '#f5b21d', '#ffffff', '#ffffff', '#ee4f9b'))),
    'reloj': '<circle cx="24" cy="25" r="19" fill="#f5b21d"/><path d="M24 6a19 19 0 0 1 19 19H24z" fill="#ff8f6b"/><path d="M5 25a19 19 0 0 0 19 19V25z" fill="#ee4f9b"/><circle cx="24" cy="25" r="12.500" fill="#fff7e2"/><path d="M24 16v9l7 4" fill="none" stroke="#143645" stroke-width="3" stroke-opacity="1" stroke-linecap="round"/>',
    'llaves': '<circle cx="16" cy="17" r="12.500" fill="#f5b21d"/><path d="M16 4.500a12.500 12.500 0 0 1 0 25z" fill="#ff8f6b"/><circle cx="16" cy="17" r="5" fill="#fff7e2"/><path d="m24 23 19 17-4 4-4-4-3 2-4-4 1-3-9-8z" fill="#9b6be0"/>',
    'monitor': '<path d="M4 28h9v15H4z" fill="#29a3e0"/><path d="M15 17h9v26h-9z" fill="#7cc043"/><path d="M26 6h9v37h-9z" fill="#ff5d4d"/><path d="M37 22h8v21h-8z" fill="#f5b21d"/>',
    'capturas': '<path d="M5 17V9a4 4 0 0 1 4-4h8v6h-6v6zM43 17V9a4 4 0 0 0-4-4h-8v6h6v6zM5 31v8a4 4 0 0 0 4 4h8v-6h-6v-6zM43 31v8a4 4 0 0 1-4 4h-8v-6h6v-6z" fill="#25c0c8"/><circle cx="24" cy="24" r="8.500" fill="#ff8f6b"/><path d="M24 15.500a8.500 8.500 0 0 1 0 17z" fill="#f5b21d"/>',
    'bandeja': '<path d="M4 27h40l-4 13a4 4 0 0 1-4 3H12a4 4 0 0 1-4-3z" fill="#9b6be0"/><path d="M12 6h11v18H12z" fill="#ff8f6b"/><path d="M25 11h12v13H25z" fill="#8cc8ff"/>',
    'terminal': '<rect x="4" y="7" width="40" height="34" rx="9" fill="#23414e"/><path d="M12 16 24 24 12 32z" fill="#7cf0b4"/><rect x="25" y="29" width="12" height="5" rx="2" fill="#ffd38a"/>',
    'memoria': '<circle cx="17" cy="17" r="12" fill="#9b6be0"/><circle cx="32" cy="20" r="11" fill="#ee6fae"/><circle cx="23" cy="33" r="11" fill="#5a8df0"/>',
    'encargos': '<rect x="6" y="6" width="28" height="13" rx="5" fill="#f5b21d"/><rect x="10" y="17" width="32" height="13" rx="5" fill="#ff8038"/><rect x="6" y="28" width="22" height="13" rx="5" fill="#ee4438"/>',
    'taller': '<path d="m24 3 13 13-13 13-13-13z" fill="#ffb03a"/><path d="m14 19 13 13-13 13L1 32z" fill="#ee4f9b"/><path d="m34 19 13 13-13 13-13-13z" fill="#29a3e0"/>',
    'juegos': '<circle cx="24" cy="12" r="9" fill="#f5b21d"/><circle cx="36" cy="24" r="9" fill="#ff5d73"/><circle cx="24" cy="36" r="9" fill="#29a3e0"/><circle cx="12" cy="24" r="9" fill="#55c06f"/>',
    'fortaleza': '<path d="M24 4 6 10v13c0 11 8 18 18 21z" fill="#6f9cf0"/><path d="M24 4l18 6v13c0 11-8 18-18 21z" fill="#2c55b0"/><path d="m24 14 8 9-8 11-8-11z" fill="#9fe7ff"/>',
    'conexiones': '<rect x="3" y="15" width="28" height="18" rx="9" fill="#2fb8a0"/><rect x="17" y="15" width="28" height="18" rx="9" fill="#ff8a63"/>',
    'sistema': '<path d="M24 5a19 19 0 0 1 19 19H24z" fill="#7cc043"/><path d="M43 24a19 19 0 0 1-19 19V24z" fill="#f5b21d"/><path d="M24 43A19 19 0 0 1 24 5z" fill="#29a3e0"/><circle cx="24" cy="24" r="8" fill="#ffffff"/>',
    'telegram': '<path d="M4 23 44 6l-7 35-13-9z" fill="#29a3e0"/><path d="M44 6 18 28l2 13 5-8z" fill="#9fe7ff"/>',
    'dia': '<circle cx="24" cy="24" r="10" fill="#f5b21d"/><g fill="#ffd38a">' + _ring(18, 2.6, 24) + '</g>',
    'tarde': '<circle cx="24" cy="26" r="12" fill="#ff8f6b"/><rect x="4" y="26" width="40" height="7" rx="3.5" fill="#ee4f9b"/><rect x="10" y="35" width="28" height="6" rx="3" fill="#9b6be0"/>',
    'noche': '<path d="M30 6a19 19 0 1 0 12 28A16 16 0 0 1 30 6z" fill="#8c9ff0"/><circle cx="37" cy="13" r="4" fill="#ffd38a"/>',
    'agenda': '<circle cx="24" cy="24" r="20" fill="#5a8df0"/><path d="M24 24V4a20 20 0 0 1 17.300 10z" fill="#ff8f6b"/><path d="M24 24l17.300 10A20 20 0 0 1 24 44z" fill="#f5b21d"/><path d="M24 24 6.700 34A20 20 0 0 1 6.700 14z" fill="#8cc8ff"/><circle cx="24" cy="24" r="7" fill="#ffffff"/>',
    'notas': '<path d="M9 5h30a4 4 0 0 1 4 4v21L30 43H9a4 4 0 0 1-4-4V9a4 4 0 0 1 4-4z" fill="#f5b21d"/><path d="M43 30H34a4 4 0 0 0-4 4v9z" fill="#ff8f6b"/><path d="M12 14h24v3.500H12zM12 22h18v3.500H12zM12 30h11v3.500H12z" fill="#ffffff"/>',
    'contactos': '<circle cx="18" cy="16" r="9" fill="#ee6fae"/><path d="M3 41a15 15 0 0 1 30 0z" fill="#9b6be0"/><circle cx="33" cy="20" r="7" fill="#25c0c8"/><path d="M22 41a11.500 11.500 0 0 1 23 0z" fill="#8fe9e4"/>',
    'musica': '<path d="M17 9 42 4v26a7 6 0 1 1-5-5.700V14l-15 3v18a7 6 0 1 1-5-5.700z" fill="#ee4f9b"/><path d="M17 9 42 4v8l-25 5z" fill="#ff8f6b"/><circle cx="15" cy="35" r="7" fill="#f5b21d"/><circle cx="35" cy="30" r="7" fill="#25c0c8"/>',
    'fotos': '<path d="M24 24V6a10 10 0 0 1 0 18z" fill="#f5b21d"/><path d="M24 24h18a10 10 0 0 1-18 0z" fill="#25c0c8"/><path d="M24 24v18a10 10 0 0 1 0-18z" fill="#5a8df0"/><path d="M24 24H6a10 10 0 0 1 18 0z" fill="#ff5d73"/><circle cx="24" cy="24" r="5" fill="#ffffff"/>',
    'hoy': '<path d="M4 34a20 20 0 0 1 40 0z" fill="#ff8f6b"/><path d="M12 34a12 12 0 0 1 24 0z" fill="#ffd38a"/><path d="M22 4h4v8h-4zM6 11l3-3 5.500 5.500-3 3zM42 11l-3-3-5.500 5.500 3 3z" fill="#f5b21d"/><rect x="3" y="37" width="42" height="5" rx="2.500" fill="#25c0c8"/>',
    'calendario': '<rect x="6" y="9" width="36" height="33" rx="8" fill="#8cc8ff"/><path d="M6 20v-3a8 8 0 0 1 8-8h20a8 8 0 0 1 8 8v3z" fill="#ee4438"/><circle cx="24" cy="31" r="6" fill="#ffffff"/>',
}
import vitral_marcas  # noqa: E402

ICONS |= vitral_marcas.ICONS
TINT = dict(agenda='#5a8df0', notas='#f5b21d', contactos='#9b6be0', musica='#ee4f9b', fotos='#25c0c8', hoy='#ff8f6b', agora='#ffd38a', dia_tuyo='#ff8f6b', claude=CLAUDE, gpt=GPT, local=LOCAL, ciudad='#7cc4f0', apps='#cfd9da', archivos='#4f9cf5', web='#25c0c8', terminal='#7cf0b4', memoria='#b78af0', encargos='#f5b21d',
            taller='#ff8f45', juegos='#ff5d73', fortaleza='#4f7fd6', conexiones='#2fd3a0', sistema='#cfd9da', telegram='#29a3e0', calendario='#8cc8ff', visor='#ff8f6b', correo='#5a8df0', editor='#2fb8a0', monitor='#7cc043', ajustes='#25c0c8', calculadora='#9b6be0', discos='#1fbf83', tiempo='#8cc8ff', pizarra='#2fb8a0', letras='#9b6be0', mensajes='#2fd3a0', emojis='#ee4f9b', cerca='#5a8df0', reloj='#f5b21d', llaves='#ff8f6b', capturas='#25c0c8', bandeja='#9b6be0')


def svg(name):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48"><g fill-opacity=".9" stroke="#fff" stroke-opacity=".6" stroke-width=".9">{ICONS.get(name) or ICONS['agora']}</g></svg>'


_pix = {}


def pixmap(name, size, ratio=1.0):
    key = name, size, ratio
    if key not in _pix:
        from PyQt6.QtSvg import QSvgRenderer
        pix = QPixmap(round(size * ratio), round(size * ratio))
        pix.fill(Qt.GlobalColor.transparent)
        p = QPainter(pix)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        QSvgRenderer(QByteArray(svg(name).encode())).render(p)
        p.end()
        pix.setDevicePixelRatio(ratio)
        _pix[key] = pix
    return _pix[key]


def icon(name):
    result = QIcon()
    for size in (24, 48, 96):
        result.addPixmap(pixmap(name, size))
    return result


def seal(p, center, radius, phase=0.0, energy=0.0, ink='#ffffff', core='#ff8f6b'):
    """El sello de Ágora: doce columnas alrededor de una plaza. La voz enciende las columnas."""
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    glow = QRadialGradient(center, radius * 1.5)
    c = QColor(core)
    c.setAlphaF(.20 + .35 * energy)
    glow.setColorAt(0, c)
    c = QColor(core)
    c.setAlpha(0)
    glow.setColorAt(1, c)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(glow)
    p.drawEllipse(center, radius * 1.5, radius * 1.5)
    colors = [a['col'] for a in AG[:12]]
    for k in range(12):
        t = k / 12 * math.tau - math.pi / 2 + phase * .05
        beat = max(0.0, math.cos(t - phase)) ** 6
        q = radius * (.115 + .03 * beat + .07 * energy * (.5 + .5 * math.sin(phase * 3 + k * 2)))
        at = center + QPointF(math.cos(t) * radius * .84, math.sin(t) * radius * .84)
        col = QColor(ink) if ink != 'vidrio' else QColor(colors[k])
        col.setAlphaF(min(1, .72 + .28 * beat + .2 * energy))
        p.setBrush(col)
        p.setPen(QPen(QColor(255, 255, 255, 130), max(.6, radius * .012)))
        p.drawEllipse(at, q, q)
    p.setPen(QPen(QColor(255, 255, 255, 150), max(.6, radius * .014)))
    r = radius * (.40 + .06 * energy)
    p.setBrush(QColor(core))
    p.drawEllipse(center, r, r)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 211, 138, 235))
    p.drawPie(QRectF(center.x() - r, center.y() - r, 2 * r, 2 * r), -90 * 16, 180 * 16)
    p.restore()


def font(px, weight=QFont.Weight.Medium):
    f = QFont()
    f.setFamilies(FAMILIES)
    f.setPixelSize(max(1, round(px)))
    f.setWeight(weight)
    return f


if __name__ == '__main__':
    import sys
    import time
    from PyQt6.QtGui import QGuiApplication
    app = QGuiApplication(sys.argv)
    for key in HOURS:
        began = time.time()
        Painter(key).draw().save(f'{sys.argv[1]}/ciudad-{key}.png')
        print(key, round(time.time() - began, 2), 's')


read_projects()
