"""La vida de la ciudad, pintada por la gráfica: coches, gente, globos, pájaros y barcos.

Cada figura se dibuja una sola vez en un atlas; después solo se dice dónde está. En cada paso el cristal repinta los
huecos por donde ha pasado alguien, no la pantalla entera, y por eso puede ir a treinta imágenes por segundo.
Sin gráfica usable, vitral_vida las sigue pintando a mano."""
import math

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QImage, QPainter

from vitral_ciudad import CX, CY, HH, HW, PI0, PJ0, WH, WW, Shadow, iso

MOST = 150
WINGS = 10                                                 # dibujos distintos del aleteo
FREE = 900.0                                               # una parcela que nada tapa: lo que va por el aire
ROOM = {'coche': (28, 22), 'tranvia': (44, 32), 'gente': (6, 10), 'bandada': (60, 38), 'velero': (44, 60), 'barco': (84, 20)}      # medio ancho y medio alto, en el mundo

VS = '''#version 410 core
uniform vec2 res,atlas;uniform vec3 cam;uniform vec4 A[%d];uniform vec4 B[%d];uniform vec4 U[%d];
out vec2 t;out vec2 w;flat out vec3 e;
void main(){
 int k=gl_InstanceID;vec2 q=vec2(gl_VertexID%%2,gl_VertexID/2)*2.-1.;
 float a=B[k].x;vec2 d=q*A[k].zw;d=vec2(d.x*cos(a)-d.y*sin(a),d.x*sin(a)+d.y*cos(a));
 w=A[k].xy+d;e=B[k].yzw;t=mix(U[k].xy,U[k].zw,q*.5+.5)/atlas;
 vec2 p=(w-cam.xy)*cam.z+res*.5;gl_Position=vec4(p.x/res.x*2.-1.,1.-p.y/res.y*2.,0,1);}''' % (MOST, MOST, MOST)
FS = '''#version 410 core
in vec2 t;in vec2 w;flat in vec3 e;out vec4 o;
uniform sampler2D figuras,tapa;uniform vec2 res,mundo;uniform vec3 cam;uniform int n;uniform vec4 R[20];uniform vec4 Q[20];
void main(){
 vec3 b=texture(tapa,w/mundo).rgb*255.;
 if(b.b>100.&&e.x<b.r-63.7&&e.y<b.g-63.7)discard;
 vec2 p=(w-cam.xy)*cam.z+res*.5;
 for(int i=0;i<n;i++){vec2 d=abs(p-R[i].xy)-R[i].zw+Q[i].x;if(length(max(d,0.))+min(max(d.x,d.y),0.)-Q[i].x<0.)discard;}
 o=texture(figuras,t)*e.z;}'''


def cover():
    """Qué parcela se ve en cada punto del dibujo: con eso, un coche se mete por detrás del edificio y no por encima."""
    img = QImage(WW // 2, WH // 2, QImage.Format.Format_RGBX8888)
    img.fill(QColor(0, 0, 0))
    p = QPainter(img)
    p.scale(.5, .5)
    p.setPen(Qt.PenStyle.NoPen)
    for (i, j), path in sorted(Shadow().shapes.items(), key=lambda row: sum(row[0])):
        p.setBrush(QColor(round(i) + 64, round(j) + 64, 255))
        p.drawPath(path)
    p.end()
    return img


class Atlas:
    """Todas las figuras de este paisaje en una imagen, y dónde está cada una."""

    def __init__(self, life, night):
        self.at, self.w, self.h, jobs = {}, 512, 0, []
        for m in life.movers:
            for key, frame in self.faces(m):
                if key not in self.at:
                    self.at[key] = None
                    jobs.append((key, m, frame, (26, 26) if key == ('lampara',) else self.room(m)))
        jobs.append((('luz',), None, 0, (4, 4)))
        x = y = high = 0
        for key, m, frame, (rx, ry) in sorted(jobs, key=lambda r: -r[3][1]):      # estantes, de la más alta a la más baja
            w, h = math.ceil(rx * 2) + 4, math.ceil(ry * 2) + 4
            if x + w > self.w:
                x, y, high = 0, y + high, 0
            self.at[key] = x + 2, y + 2, x + 2 + rx * 2, y + 2 + ry * 2
            x, high = x + w, max(high, h)
        self.h = y + high
        self.image = QImage(self.w, self.h, QImage.Format.Format_RGBA8888_Premultiplied)
        self.image.fill(0)
        p = QPainter(self.image)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        for key, m, frame, (rx, ry) in jobs:
            a, b, *_ = self.at[key]
            p.save()
            p.setPen(Qt.PenStyle.NoPen)
            if m is None:
                p.fillRect(QRectF(a - 1, b - 1, 10, 10), QColor('#fff4cf'))
            else:
                p.setClipRect(QRectF(a - 1, b - 1, rx * 2 + 2, ry * 2 + 2))
                p.translate(a + (0 if m.kind == 'faro' and not frame else rx), b + self.foot(m, ry))
                life.draw_still(p, m, night, frame)
            p.restore()
        p.end()
        self.image.reinterpretAsFormat(QImage.Format.Format_RGBA8888)      # ya lleva su transparencia dentro: que nadie la deshaga al subirla

    @staticmethod
    def room(m):
        if m.kind == 'globo':
            return 40 * m.size, 54 * m.size
        if m.kind == 'faro':
            return 200, 54
        rx, ry = ROOM[m.kind]
        return (rx * m.size, ry * m.size) if m.kind in ('velero', 'barco') else (rx, ry)

    @staticmethod
    def foot(m, ry):
        """A qué altura del hueco está el punto por el que se coloca."""
        return {'gente': 16, 'globo': 66 * m.size, 'velero': 69 * m.size, 'barco': 28 * m.size}.get(m.kind, ry)

    @staticmethod
    def faces(m):
        """(clave, dibujo) de lo que hace falta de cada uno."""
        way = m.speed > 0
        if m.kind in ('coche', 'tranvia'):
            return [((m.kind, m.color, way, round(m.street.b.x() - m.street.a.x()) > 0, m.street.b.y() > m.street.a.y()), 0)]
        if m.kind == 'bandada':
            return [((m.kind, way, k), k) for k in range(WINGS)]
        if m.kind == 'faro':
            return [((m.kind,), 0), (('lampara',), 1)]
        return [((m.kind, m.color, way, m.size), 0)]


class Calle:
    """Lo que hay que decirle a la gráfica en cada paso."""

    def __init__(self, life, night):
        self.life, self.night, self.atlas = life, night, Atlas(life, night)
        self.a, self.b, self.u, self.n, self.boxes, self.seen = [], [], [], 0, [], []
        self.face = [[self.atlas.at[key] for key, _k in Atlas.faces(m)] for m in life.movers]
        self.size = [Atlas.room(m) for m in life.movers]
        self.lift = [ry - Atlas.foot(m, ry) for m, (_rx, ry) in zip(life.movers, self.size)]
        self.dirty = True

    def put(self, x, y, rx, ry, turn, i, j, alpha, face):
        self.a.extend((x, y, rx, ry))
        self.b.extend((turn, i, j, alpha))
        self.u.extend(face)
        self.n += 1
        if turn:                                            # girado ocupa algo más
            rx, ry = abs(rx * math.cos(turn)) + abs(ry * math.sin(turn)), abs(ry * math.cos(turn)) + abs(rx * math.sin(turn))
        self.boxes.append((x - abs(rx), y - ry, x + abs(rx), y + ry))

    def place(self):
        """Coloca a todos. Deja en boxes los huecos del mundo que ocupan ahora; en seen quedan los de la última vez que se pintó."""
        life, clock = self.life, self.life.clock
        self.boxes, self.n = [], 0
        self.a, self.b, self.u = [], [], []
        light = self.atlas.at['luz',]
        if not life.dark:
            for at, _color, seed in life.windows:
                glow = math.sin(clock * .7 + seed * 5) - .35
                if glow > 0:
                    self.put(at.x(), at.y(), 3.2, 5, 0, FREE, FREE, min(.95, glow * 1.3), light)
        for m, faces, (rx, ry), lift in zip(life.movers, self.face, self.size, self.lift):
            if self.n >= MOST - 2:
                break
            face, turn, i, j, alpha = faces[0], 0, FREE, FREE, 1.0
            if m.kind == 'gente' and not m.street:
                t = m.t * 3 + m.seed
                i, j = PI0 + m.x * .22 + math.sin(t) * .2, PJ0 + m.y * .22 + math.cos(t * .73) * .2
                at = iso(i, j)
                x, y = at.x(), at.y()
            elif m.street:
                s, k = m.street, m.t
                x, y = s.a.x() + (s.b.x() - s.a.x()) * k + s.side.x() * m.y, s.a.y() + (s.b.y() - s.a.y()) * k + s.side.y() * m.y
                i, j = PI0 + ((x - CX) / HW + (y - CY) / HH) / 2, PJ0 + ((y - CY) / HH - (x - CX) / HW) / 2
            else:
                x, y = m.x, m.y
                if m.kind != 'faro':
                    y += math.sin(clock * .9 + m.seed) * (7 if m.kind == 'globo' else 2)
            if not (-rx < x < WW + rx and -ry - 60 < y < WH + ry + 60):
                continue
            if m.kind == 'gente':
                y -= abs(math.sin(clock * 6 + m.seed)) * 1.4                   # a pasitos
            elif m.kind == 'bandada':
                face = faces[int((clock * 7 + m.seed) / math.tau * WINGS) % WINGS]
            elif m.kind == 'velero':
                turn = math.sin(clock * 1.1 + m.seed) * .038
            elif m.kind == 'faro':                                              # el haz da la vuelta: se estira a un lado y a otro
                for part in (0, math.pi):
                    u = math.cos(clock * .55 + part)
                    if abs(u) > .08:
                        self.put(x + 200 * u, y, 200 * u, ry, 0, FREE, FREE, 1.0, face)
                self.put(x, y, 26, 26, 0, FREE, FREE, 1.0, faces[1])
                continue
            self.put(x, y + lift, rx, ry, turn, i, j, alpha, face)


def quads(boxes, cam, size, pad=2):
    """Los huecos del mundo, en puntos de la pantalla: (x1, y1, x2, y2) seguidos. Fuera quedan los que no se ven."""
    (cx, cy, z), (w, h), out = cam, size, []
    for x1, y1, x2, y2 in boxes:
        x1, y1, x2, y2 = (x1 - cx) * z + w / 2 - pad, (y1 - cy) * z + h / 2 - pad, (x2 - cx) * z + w / 2 + pad, (y2 - cy) * z + h / 2 + pad
        if x2 > 0 and y2 > 0 and x1 < w and y1 < h:
            out.extend((math.floor(x1), math.floor(y1), math.ceil(x2), math.ceil(y2)))
    return out

