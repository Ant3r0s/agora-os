"""La ciudad de Ágora: una ciudad 2D viva donde cada personaje es trabajo real.

Los edificios son especialidades. Los personajes son encargos y subagentes que existen de verdad: salen de la
torre, van andando al edificio donde ocurre su paso actual y cuentan lo que hacen. Las nubes, los coches y la
hora del día son solo ambiente.
"""
import math
import random
import re
import time

from PyQt6.QtCore import QPointF, QRectF, QSettings, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF, QRadialGradient
from PyQt6.QtWidgets import QMenu, QWidget

import monstruos
import pluma
import temporada
from nimbo_equipo import ORDER, TEAM
from nimbo_habilidades import levels

ROLES = [(r.key, r.title, r.detail) for r in TEAM.values()]
COLORS = {r.key: r.color for r in TEAM.values()}
PLACES = {r.key: r.place for r in TEAM.values()}
SCARVES = ('#e0705a', '#3c9d8f', '#d99a32', '#6f7fd0', '#c4608f', '#5c9a4c', '#9a69c2', '#3f8fc4')
NIGHT, DUSK, DAY = 'noche', 'atardecer', 'día'


def moment(hour):
    return NIGHT if hour < 7 or hour >= 21 else DUSK if hour in (7, 19, 20) else DAY


def glass_moment(hour):
    """La ciudad dibujada lleva la misma luz que el escritorio."""
    try:
        import vitral
        return {'dia': DAY, 'tarde': DUSK, 'noche': NIGHT}[vitral.hour()]
    except Exception:
        return moment(hour)


SKY = {DAY: ('#bfe0f5', '#f3f8fb'), DUSK: ('#8f8fc4', '#fbd9bd'), NIGHT: ('#1d2a4d', '#4d5f8c')}
GROUND = {DAY: '#dcebdd', DUSK: '#d8d6cf', NIGHT: '#52637f'}
ROAD = {DAY: '#c3d0d9', DUSK: '#b3b3c0', NIGHT: '#3a4865'}


# ---------- los demás edificios ----------
def poly(p, x, y, w, h, *points):
    p.drawPolygon(QPolygonF([QPointF(x + w * a, y + h * b) for a, b in points]))


def _datos(c, p, x, y, w, h, u, main, wall, dark, rect, night):      # laboratorio con matraz
    p.setBrush(wall); p.drawRect(rect(.08, .42, .84, .58)); p.setBrush(main); p.drawRect(rect(.08, .42, .84, .07))
    p.setBrush(c.tone('#ffffff')); p.setPen(QPen(main, 1.6)); poly(p, x, y, w, h, (.42, .02), (.58, .02), (.58, .16), (.76, .42), (.24, .42), (.42, .16)); p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(main); poly(p, x, y, w, h, (.36, .26), (.64, .26), (.745, .41), (.255, .41)); c.windows(p, rect(.14, .54, .72, .17), 5, 1, night, 21)


def _profe(c, p, x, y, w, h, u, main, wall, dark, rect, night):      # escuela con reloj
    p.setBrush(wall); p.drawRect(rect(.03, .5, .94, .5)); p.drawRect(rect(.36, .22, .28, .78))
    p.setBrush(main); poly(p, x, y, w, h, (.3, .24), (.5, .02), (.7, .24)); poly(p, x, y, w, h, (.0, .51), (.08, .4), (.36, .4), (.36, .51)); poly(p, x, y, w, h, (.64, .51), (.64, .4), (.92, .4), (1, .51))
    p.setBrush(c.tone('#ffffff')); p.setPen(QPen(main, 1.4)); q = QPointF(x + w * .5, y + h * .37); p.drawEllipse(q, 8 * u, 8 * u); p.drawLine(q, QPointF(q.x(), q.y() - 5 * u)); p.drawLine(q, QPointF(q.x() + 4 * u, q.y())); p.setPen(Qt.PenStyle.NoPen)
    c.windows(p, rect(.05, .56, .28, .15), 2, 1, night, 22); c.windows(p, rect(.67, .56, .28, .15), 2, 1, night, 23)


def _idiomas(c, p, x, y, w, h, u, main, wall, dark, rect, night):    # embajada con banderas
    p.setBrush(wall); p.drawRect(rect(.06, .36, .88, .64)); p.setBrush(main); p.drawRect(rect(.03, .31, .94, .07)); c.windows(p, rect(.1, .42, .8, .28), 5, 2, night, 24)
    for a, col in ((.14, '#e0705a'), (.38, '#f0c04f'), (.62, '#4c96c4'), (.86, '#5aa98f')):
        p.setBrush(c.tone('#7d93a4')); p.drawRect(rect(a, .02, .015, .3)); p.setBrush(c.tone(col)); poly(p, x, y, w, h, (a + .015, .02), (a + .15, .07), (a + .015, .15))


def _normas(c, p, x, y, w, h, u, main, wall, dark, rect, night):     # juzgado con balanza
    p.setBrush(wall); p.drawRect(rect(.06, .44, .88, .56)); p.setBrush(main); p.drawRect(rect(.02, .38, .96, .08)); p.setBrush(dark)
    for i in range(5):
        p.drawRect(rect(.12 + i * .172, .5, .07, .5))
    p.setBrush(Qt.BrushStyle.NoBrush); p.setPen(QPen(main, 2.2 * u)); p.drawLine(QPointF(x + w * .5, y + h * .06), QPointF(x + w * .5, y + h * .38)); p.drawLine(QPointF(x + w * .27, y + h * .11), QPointF(x + w * .73, y + h * .11)); p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(main); poly(p, x, y, w, h, (.17, .25), (.37, .25), (.27, .33)); poly(p, x, y, w, h, (.63, .25), (.83, .25), (.73, .33)); p.setPen(QPen(main, 1)); poly2 = ((.27, .11, .18, .25), (.27, .11, .36, .25), (.73, .11, .64, .25), (.73, .11, .82, .25))
    for a, b, d, e in poly2:
        p.drawLine(QPointF(x + w * a, y + h * b), QPointF(x + w * d, y + h * e))
    p.setPen(Qt.PenStyle.NoPen)


def _arquitecto(c, p, x, y, w, h, u, main, wall, dark, rect, night):  # volúmenes modernos
    p.setBrush(main); p.drawRect(rect(.1, .34, .56, .3)); p.setBrush(wall); p.drawRect(rect(.24, .62, .68, .38)); p.setBrush(c.tone('#ffffff')); p.drawRect(rect(.4, .08, .5, .28))
    c.windows(p, rect(.14, .39, .48, .2), 3, 1, night, 25); c.windows(p, rect(.44, .12, .42, .2), 2, 1, night, 26); p.setBrush(dark); p.drawRect(rect(.12, .64, .03, .36)); p.drawRect(rect(.18, .64, .03, .36))


def _pruebas(c, p, x, y, w, h, u, main, wall, dark, rect, night):    # circuito con meta a cuadros
    p.setBrush(c.tone('#8593a0')); p.drawRoundedRect(rect(.0, .7, 1, .3), 14 * u, 14 * u); p.setBrush(c.tone('#a9cfae')); p.drawRoundedRect(rect(.18, .8, .64, .11), 6 * u, 6 * u)
    p.setBrush(main); p.drawRect(rect(.12, .2, .05, .62)); p.drawRect(rect(.83, .2, .05, .62)); p.drawRoundedRect(rect(.08, .14, .84, .24), 4, 4)
    for i in range(10):
        for j in range(2):
            p.setBrush(QColor('#ffffff' if (i + j) % 2 else '#2e4153')); p.drawRect(rect(.13 + i * .074, .19 + j * .07, .074, .07))


def _diseno(c, p, x, y, w, h, u, main, wall, dark, rect, night):     # atelier con paleta
    p.setBrush(wall); p.drawRoundedRect(rect(.06, .4, .88, .6), 8 * u, 8 * u); p.setBrush(main); roof = QPainterPath(QPointF(x + w * .06, y + h * .46)); roof.quadTo(x + w * .3, y + h * .22, x + w * .94, y + h * .34); roof.lineTo(x + w * .94, y + h * .46); roof.closeSubpath(); p.drawPath(roof)
    p.setBrush(c.tone('#ffffff')); p.setPen(QPen(main, 1.4)); p.drawEllipse(rect(.3, .0, .42, .31)); p.setPen(Qt.PenStyle.NoPen)
    for a, b, col in ((.39, .09, '#e0705a'), (.5, .05, '#f0c04f'), (.61, .1, '#4c96c4'), (.42, .19, '#5aa98f')):
        p.setBrush(c.tone(col)); p.drawEllipse(QPointF(x + w * a, y + h * b), 4 * u, 4 * u)
    c.windows(p, rect(.12, .52, .76, .17), 4, 1, night, 27)


def _ilustrador(c, p, x, y, w, h, u, main, wall, dark, rect, night):  # galería con cuadro
    p.setBrush(wall); p.drawRect(rect(.06, .22, .88, .78)); p.setBrush(dark); p.drawRect(rect(.03, .17, .94, .07)); p.setBrush(main); p.drawRect(rect(.24, .29, .52, .36)); p.setBrush(c.tone('#dff0f8')); p.drawRect(rect(.28, .32, .44, .3))
    p.setBrush(c.tone('#f4cf7a')); p.drawEllipse(QPointF(x + w * .62, y + h * .39), 5 * u, 5 * u); p.setBrush(c.tone('#6aa584')); poly(p, x, y, w, h, (.28, .62), (.42, .42), (.53, .55), (.6, .48), (.72, .62))


def _flujos(c, p, x, y, w, h, u, main, wall, dark, rect, night):     # central con engranaje
    p.setBrush(wall); p.drawRect(rect(.05, .46, .9, .54)); p.setBrush(c.tone('#dfe8ee')); poly(p, x, y, w, h, (.62, .46), (.67, .08), (.85, .08), (.9, .46)); p.setBrush(main); p.drawRect(rect(.655, .13, .21, .06)); p.drawRect(rect(.05, .46, .9, .05))
    p.save(); p.translate(x + w * .3, y + h * .29)
    for i in range(8):
        p.rotate(45); p.drawRect(QRectF(-3 * u, -18 * u, 6 * u, 36 * u))
    p.drawEllipse(QPointF(0, 0), 14 * u, 14 * u); p.setBrush(c.tone('#ffffff')); p.drawEllipse(QPointF(0, 0), 6 * u, 6 * u); p.restore(); c.windows(p, rect(.1, .55, .8, .16), 5, 1, night, 28)


def _seguridad(c, p, x, y, w, h, u, main, wall, dark, rect, night):  # fortaleza
    p.setBrush(c.tone('#c3ced7')); p.drawRect(rect(.18, .44, .64, .56)); p.setBrush(c.tone('#d6dfe6')); p.drawRect(rect(.02, .24, .24, .76)); p.drawRect(rect(.74, .24, .24, .76))
    for base, count, top in ((.02, 3, .16), (.74, 3, .16), (.28, 4, .36)):
        for i in range(count):
            p.drawRect(rect(base + i * .1, top, .055, .09))
    p.setBrush(main); poly(p, x, y, w, h, (.4, .48), (.6, .48), (.6, .6), (.5, .7), (.4, .6)); p.setBrush(c.tone('#4a6075')); p.drawRect(rect(.11, .4, .05, .12)); p.drawRect(rect(.84, .4, .05, .12))


def _producto(c, p, x, y, w, h, u, main, wall, dark, rect, night):   # ayuntamiento con balcón
    p.setBrush(wall); p.drawRect(rect(.06, .34, .88, .66)); p.drawRect(rect(.4, .12, .2, .3)); p.setBrush(main); poly(p, x, y, w, h, (.36, .14), (.5, .0), (.64, .14)); p.drawRect(rect(.03, .3, .94, .06)); p.setBrush(c.tone('#ffffff')); p.setPen(QPen(main, 1.3)); p.drawEllipse(QPointF(x + w * .5, y + h * .22), 6 * u, 6 * u); p.setPen(Qt.PenStyle.NoPen)
    c.windows(p, rect(.1, .4, .8, .2), 6, 1, night, 29); p.setBrush(main); p.drawRect(rect(.34, .6, .32, .035))


def _redactor(c, p, x, y, w, h, u, main, wall, dark, rect, night):   # periódico con titulares
    p.setBrush(wall); p.drawRect(rect(.08, .1, .84, .9)); p.setBrush(main); p.drawRect(rect(.08, .1, .84, .15)); p.setBrush(c.tone('#ffffff')); p.drawRect(rect(.14, .145, .5, .06)); p.setBrush(c.tone('#b9c6d0'))
    for j in range(4):
        p.drawRect(rect(.14, .31 + j * .08, .34 if j < 3 else .24, .035))
    p.setBrush(c.tone('#cfe0ea')); p.drawRect(rect(.55, .31, .31, .28))


def _seo(c, p, x, y, w, h, u, main, wall, dark, rect, night):        # mirador con lupa
    p.setBrush(wall); poly(p, x, y, w, h, (.36, 1), (.42, .4), (.58, .4), (.64, 1)); p.setBrush(main); p.drawRoundedRect(rect(.14, .32, .72, .14), 5 * u, 5 * u); c.windows(p, rect(.17, .34, .66, .1), 7, 1, night, 30)
    p.setBrush(c.tone('#e8f6fb')); p.setPen(QPen(main, 3.4 * u)); p.drawEllipse(QPointF(x + w * .47, y + h * .14), 12 * u, 12 * u); p.drawLine(QPointF(x + w * .47 + 9 * u, y + h * .14 + 9 * u), QPointF(x + w * .47 + 18 * u, y + h * .14 + 18 * u)); p.setPen(Qt.PenStyle.NoPen)


def _redes(c, p, x, y, w, h, u, main, wall, dark, rect, night):      # quiosco con toldo y corazón
    p.setBrush(wall); p.drawRect(rect(.14, .46, .72, .54)); p.setBrush(c.tone('#4a6075')); p.drawRect(rect(.2, .54, .6, .14))
    for i in range(6):
        p.setBrush(main if i % 2 == 0 else c.tone('#ffffff')); a = .06 + i * .147; poly(p, x, y, w, h, (a + .02, .3), (a + .127, .3), (a + .147, .46), (a, .46)); p.drawEllipse(rect(a, .42, .147, .08))
    p.setBrush(c.tone('#ffffff')); p.setPen(QPen(main, 1.4)); p.drawRoundedRect(rect(.33, .02, .34, .23), 6 * u, 6 * u); p.setPen(Qt.PenStyle.NoPen); p.setBrush(main); cx, cy = x + w * .5, y + h * .125
    p.drawEllipse(QPointF(cx - 3 * u, cy - 1.5 * u), 3.6 * u, 3.6 * u); p.drawEllipse(QPointF(cx + 3 * u, cy - 1.5 * u), 3.6 * u, 3.6 * u); p.drawPolygon(QPolygonF([QPointF(cx - 6.2 * u, cy), QPointF(cx + 6.2 * u, cy), QPointF(cx, cy + 7 * u)]))


def _cuentas(c, p, x, y, w, h, u, main, wall, dark, rect, night):    # banco con moneda
    p.setBrush(wall); p.drawRect(rect(.05, .36, .9, .64)); p.setBrush(main); poly(p, x, y, w, h, (.02, .37), (.5, .08), (.98, .37)); p.setBrush(dark)
    for i in range(4):
        p.drawRect(rect(.12 + i * .22, .42, .09, .58))
    p.setBrush(c.tone('#f0c04f')); p.drawEllipse(QPointF(x + w * .5, y + h * .25), 8 * u, 8 * u); p.setBrush(c.tone('#d9a432')); p.drawRect(QRectF(x + w * .5 - 1.2 * u, y + h * .25 - 4.5 * u, 2.4 * u, 9 * u))


def _nuevo(c, p, x, y, w, h, u, main, wall, dark, rect, night):      # vivero: aquí nacen especialistas
    dome = QPainterPath(QPointF(x + w * .06, y + h)); dome.lineTo(x + w * .06, y + h * .62); dome.quadTo(x + w * .5, y - h * .12, x + w * .94, y + h * .62); dome.lineTo(x + w * .94, y + h); dome.closeSubpath()
    glass = c.tone('#d9f1e2'); glass.setAlpha(225); p.setBrush(glass); p.setPen(QPen(main, 1.8 * u)); p.drawPath(dome)
    for a, b in ((.28, .37), (.5, .25), (.72, .37)):
        p.drawLine(QPointF(x + w * a, y + h * b), QPointF(x + w * a, y + h))
    p.setPen(Qt.PenStyle.NoPen); p.setBrush(c.tone('#4f9a5f'))
    for a, s in ((.18, 9), (.39, 12), (.61, 11), (.82, 9)):
        p.drawEllipse(QPointF(x + w * a, y + h * .74), s * u, s * u)


def _propio(c, p, x, y, w, h, u, main, wall, dark, rect, night):     # taller propio con estrella
    p.setBrush(wall); p.drawRect(rect(.08, .36, .84, .64)); p.setBrush(main); poly(p, x, y, w, h, (.03, .38), (.2, .18), (.8, .18), (.97, .38))
    star = [(.5 + .11 * math.sin(i * math.pi / 5) * (1 if i % 2 == 0 else .45), .2 - .16 * math.cos(i * math.pi / 5) * (1 if i % 2 == 0 else .45)) for i in range(10)]
    p.setBrush(c.tone('#f0c04a')); poly(p, x, y, w, h, *star)
    c.windows(p, rect(.14, .45, .72, .24), 5, 2, night, 31)


EXTRA = {'datos': _datos, 'profe': _profe, 'idiomas': _idiomas, 'normas': _normas, 'arquitecto': _arquitecto, 'pruebas': _pruebas,
         'diseno': _diseno, 'ilustrador': _ilustrador, 'flujos': _flujos, 'seguridad': _seguridad, 'producto': _producto,
         'redactor': _redactor, 'seo': _seo, 'redes': _redes, 'cuentas': _cuentas, 'nuevo': _nuevo}


class Actor:
    """Un personaje. Su posición solo cambia andando por las calles."""

    def __init__(self, ident, pos):
        self.id, self.pos, self.path = ident, QPointF(pos), []
        self.role = self.name = self.text = self.state = self.goal = self.title = self.conv = self.agent = ''
        self.kind, self.task, self.scarf, self.gone, self.flip, self.born = 'job', None, SCARVES[0], None, False, time.monotonic()
        self.wait = 0.0

    @property
    def walking(self):
        return bool(self.path)

    def move(self, distance, dt=0.0):
        if self.wait > 0:
            self.wait -= dt
            return
        while self.path and distance > 0:
            target = self.path[0]
            dx, dy = target.x() - self.pos.x(), target.y() - self.pos.y()
            gap = math.hypot(dx, dy)
            if abs(dx) > .5:
                self.flip = dx < 0
            if gap <= distance:
                self.pos, distance = QPointF(target), distance - gap
                self.path.pop(0)
            else:
                self.pos = QPointF(self.pos.x() + dx / gap * distance, self.pos.y() + dy / gap * distance)
                distance = 0


class City(QWidget):
    agentSelected = pyqtSignal(str)
    agentActivated = pyqtSignal(str)
    actorSelected = pyqtSignal(dict)
    permissionClicked = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.state, self.jobs, self.engine, self.selected = {}, [], 'Codex', ''
        self.actors, self.lots, self.hits, self.sparks = {}, {}, [], []
        self.clock, self.last, self.scene, self.scene_key = 0.0, time.monotonic(), None, None
        self.zoom, self.offset, self.grab_at, self.dragged = 1.0, QPointF(0, 0), None, False
        self.finished, self.fall, self.feast = None, '', ''
        self.clouds = [(random.random(), .05 + random.random() * .16, .6 + random.random() * .7) for _ in range(5)]
        self.motion = QSettings('Ágora', 'Apariencia').value('animar_ciudad', True, type=bool)
        self.setMouseTracking(True)
        self.setMinimumSize(280, 210)
        self.setAccessibleName('Ciudad de subagentes')
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.animate)
        if self.motion:
            self.timer.start(250)

    # ---------- datos reales ----------
    def set_state(self, state):
        if state != self.state:
            self.state = dict(state)
            self.sync()

    def set_jobs(self, jobs, engine='Codex'):
        if jobs != self.jobs or engine != self.engine:
            self.jobs, self.engine = list(jobs), engine
            self.sync()

    def running(self):
        """{tarea: especialidad} de todo lo que está en marcha o en cola."""
        found = {}
        for key, label in self.state.get('_labels', {}).items():
            for number in re.findall(r'(?:EN CURSO|EN COLA|CONFIRMACIÓN) #(\d+)', label):
                found[int(number)] = key
        return found

    def working(self, key):
        return any(a.role == key and not a.walking and a.gone is None and a.state != 'espera' for a in self.actors.values())

    def sync(self):
        self.layout_city()
        wanted, now, tasks = {}, time.time(), self.running()
        details = {job.get('task'): job for job in self.jobs if job.get('status') in ('preparando', 'ejecutando') and job.get('kind') != 'conversacion'}
        for number in {*tasks, *(t for t in details if t)}:
            job = details.get(number, {})
            ask = (job.get('ask') or {}).get('text')
            last = re.sub(r'^[A-ZÁÉÍÓÚ ]+ · ', '', str(job.get('last') or ''))
            waiting = bool(ask) or 'CONFIRMACIÓN #' + str(number) in ' '.join(self.state.get('_labels', {}).values())
            wanted[f't{number}'] = dict(kind='job', task=number, role=tasks.get(number, 'forge'), name=f'Encargo {number}',
                                        text='¿Me dejas ' + ask + '?' if ask else 'Esperando tu confirmación' if waiting else last or 'Trabajando…',
                                        state='permiso' if waiting else 'trabajando', goal=job.get('goal', ''))
            for agent in (job.get('agents') or {}).values():
                done = agent.get('state') in ('hecho', 'fallido')
                if done and now - agent.get('at', 0) > 14:
                    continue
                wanted[f"{job.get('id')}-{agent['id']}"] = dict(kind='agent', task=number, conv=job.get('id', ''), agent=agent['id'], role=agent.get('role', 'research'), name=agent.get('name', 'Ayudante'),
                                                                text=agent.get('text', ''), state=agent.get('state', ''), goal=agent.get('goal', ''), title=agent.get('title', ''))
        for talk in (j for j in self.jobs if j.get('kind') == 'conversacion' and j.get('status') == 'ejecutando'):
            ask = (talk.get('ask') or {}).get('text')
            place = talk.get('place') if talk.get('place') in COLORS else 'hq'
            wanted['c' + talk['id']] = dict(kind='talk', task=None, conv=talk['id'], agent='', role=place, name={'claude': 'Claude', 'local': 'IA local', 'reserva': 'Ágora'}.get(talk.get('route'), 'Codex'), goal=talk.get('goal', ''),
                                            title='', text='Necesito tu permiso: ' + ask if ask else talk.get('last') or 'Pensando…', state='permiso' if ask else 'trabajando')
            for agent in (talk.get('agents') or {}).values():
                done = agent.get('state') in ('hecho', 'fallido')
                if done and now - agent.get('at', 0) > 14:
                    continue
                wanted[f"{talk['id']}-{agent['id']}"] = dict(kind='agent', task=None, conv=talk['id'], agent=agent['id'], role=agent.get('role', 'nuevo'), name=agent.get('name', 'Ayudante'),
                                                             text=agent.get('text', ''), state=agent.get('state', ''), goal=agent.get('goal', ''), title=agent.get('title', ''))
        for ident, info in wanted.items():
            actor = self.actors.get(ident)
            if actor is None or actor.gone is not None:
                actor = self.actors[ident] = Actor(ident, self.door('hq'))
                actor.wait = .55 * sum(a.kind == 'agent' and a.walking and a.gone is None for a in self.actors.values()) if self.motion else 0
                actor.scarf = SCARVES[((info['task'] or 0) + sum(map(ord, ident))) % len(SCARVES)]
            before = actor.role, actor.state
            for key, value in info.items():
                setattr(actor, key, value)
            if before != (actor.role, actor.state) or not self.motion:
                self.send(actor, 'hq' if actor.state in ('permiso', 'hecho', 'fallido') else actor.role)
        for ident, actor in self.actors.items():
            if ident not in wanted and actor.gone is None:
                actor.gone = time.monotonic()
                self.send(actor, 'hq')
        done = {job['id'] for job in self.jobs if job.get('id') and job.get('status') == 'terminado' and (job.get('kind') != 'conversacion' or job.get('agents'))}
        if self.finished is not None and done - self.finished and self.motion:
            self.celebrate()
        self.finished = done
        if not self.motion:
            self.actors = {k: a for k, a in self.actors.items() if a.gone is None}
        self.update()

    def send(self, actor, place):
        target = self.spot(actor, place)
        actor.path = self.route(actor.pos, target, place)
        if not self.motion:
            actor.pos, actor.path = QPointF(target), []

    def celebrate(self):
        hq = self.lots['hq']
        self.sparks = [[hq.center().x(), hq.top() + 10, random.uniform(-95, 95), random.uniform(-150, -50),
                        random.choice(SCARVES), self.clock] for _ in range(46)]

    # ---------- urbanismo ----------
    def layout_city(self):
        """Calles horizontales unidas por una avenida central. En vertical, más calles y menos edificios por calle."""
        w, h = max(280, self.width()), max(210, self.height())
        self.levels = getattr(self, 'levels', None) or levels()
        key = (w, h, tuple(self.levels.values()))
        if getattr(self, 'layout_key', None) == key:
            return
        self.layout_key = key
        self.tall = w < 620
        per_row = 4 if self.tall else 8
        rows = -(-len(ORDER) // per_row)
        top = h * (.09 if self.tall else .07)
        band = (h - top - 4) / (rows + (.8 if self.tall else .12))
        first = top + band * (.8 if self.tall else .12)
        avenue = max(40, w * (.13 if self.tall else .125))
        self.unit = min((w - avenue) / per_row / 158, band / 168, 1.55)
        self.center_x, self.streets, old = w / 2, [], dict(self.lots)
        self.lots = {}
        for row in range(rows):
            street = first + band * (row + 1) - 28 * self.unit
            self.streets.append(street)
            side = per_row // 2
            for i in range(min(per_row, len(ORDER) - row * per_row)):
                left = i < side
                cell = (w - avenue) / per_row
                cx = cell * (i + .5) if left else w / 2 + avenue / 2 + cell * (i - side + .5)
                bw, bh = min(cell * .82, 138 * self.unit), 112 * self.unit * (1 + .075 * self.levels.get(ORDER[row * per_row + i], 0))
                self.lots[ORDER[row * per_row + i]] = QRectF(cx - bw / 2, street - 21 * self.unit - bh, bw, bh)
        hq_w = min(w * .2, 118 * self.unit * (1.5 if self.tall else 1))
        base = first - 2 if self.tall else self.streets[0] - 21 * self.unit
        hq_h = band * .72 if self.tall else min(self.streets[0] - 21 * self.unit - 22 * self.unit, 205 * self.unit)
        self.lots['hq'] = QRectF(w / 2 - hq_w / 2, base - hq_h, hq_w, hq_h)
        if old:
            for actor in self.actors.values():      # al cambiar de tamaño se recolocan sin paseo
                place = 'hq' if actor.state in ('permiso', 'hecho', 'fallido') or actor.gone is not None else actor.role
                actor.pos, actor.path = self.spot(actor, place), []

    def door(self, place):
        lot = self.lots[place]
        return QPointF(lot.center().x(), lot.bottom() + 6 * self.unit)

    def street_of(self, y):
        return min(self.streets, key=lambda s: abs(s - y))

    def spot(self, actor, place):
        """Hueco propio en la acera, para que nadie se pise."""
        mates = sorted(a.id for a in self.actors.values() if a.gone is None and (
            'hq' if a.state in ('permiso', 'hecho', 'fallido') else a.role) == place)
        i = mates.index(actor.id) if actor.id in mates else 0
        door, lot = self.door(place), self.lots[place]
        shift = ((i + 1) // 2) * (1 if i % 2 else -1) * min(34 * self.unit, lot.width() * .3)
        return QPointF(door.x() + shift, self.street_of(door.y()) - 4 * self.unit if place != 'hq' or not self.tall else door.y())

    def route(self, start, end, _place):
        a, b = self.street_of(start.y()), self.street_of(end.y())
        path = [QPointF(start.x(), a)]
        if a != b or abs(start.y() - a) > 30 * self.unit and start.y() < a:
            path = [QPointF(start.x(), a)] if abs(start.x() - self.center_x) > 4 else []
            path += [QPointF(self.center_x, a), QPointF(self.center_x, b)]
        return path + [QPointF(end.x(), b), QPointF(end)]

    # ---------- la ciudad que baila ----------
    def listen(self):
        """Oye la salida del PC solo mientras la ciudad se ve."""
        now = time.monotonic()
        if now - getattr(self, 'dance_at', -9) > 4:
            self.dance_at = now
            try:
                import nimbo_extras
                self.dance_on = nimbo_extras.on('baile')
            except Exception:
                self.dance_on = False
        if not self.dance_on:
            self.sound = None
            return False
        from musica import LISTENER
        self.sound = LISTENER.want()
        return self.sound.playing

    def paint_sound(self, p):
        """Ecualizador entre los rascacielos del fondo."""
        levels = self.sound.levels
        w, base, high = self.width(), self.streets[0] - 40 * self.unit, min(150 * self.unit, self.streets[0] * .55)
        count, p_w = len(levels) * 2, w / (len(levels) * 2)
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(count):
            v = levels[i] if i < len(levels) else levels[count - 1 - i]
            if v < .03:
                continue
            color = QColor.fromHsvF(.52 + .8 * (i if i < count / 2 else count - i) / count, .62, 1)
            blocks = int(v * 11) + 1
            for k in range(blocks):
                color.setAlpha(int(200 - k * 11))
                p.setBrush(color)
                p.drawRoundedRect(QRectF(i * p_w + 3, base - (k + 1) * high / 11, p_w - 6, high / 11 - 3), 2, 2)

    @staticmethod
    def spotlight(p, lot, color, v, n):
        """Dos focos que se abren hacia el cielo desde detrás del edificio."""
        light = QLinearGradient(0, lot.bottom(), 0, lot.top() - lot.height() * .35)
        color.setAlpha(int(170 * v))
        light.setColorAt(0, color)
        color.setAlpha(0)
        light.setColorAt(1, color)
        p.setBrush(light)
        x, top, half = lot.center().x(), lot.top() - lot.height() * .35, lot.width() * .5
        for side in (-1, 1):
            lean = side * half * (.75 + .3 * v)
            p.drawPolygon(QPolygonF([QPointF(x + side * half * .5, lot.bottom()), QPointF(x + side * half * .95, lot.bottom()), QPointF(x + lean + half * .3, top), QPointF(x + lean - half * .3, top)]))

    def sway(self, p, role, n):
        """El edificio se estira con su banda y se cimbrea: así baila sin mover su puerta."""
        lot, v = self.lots[role], self.sound.levels[n % len(self.sound.levels)]
        p.translate(lot.center().x(), lot.bottom())
        p.shear(.05 * v * math.sin(self.clock * 6 + n), 0)
        p.scale(1 - .03 * v, 1 + .13 * v)
        p.translate(-lot.center().x(), -lot.bottom())

    def sprites(self, key):
        """Cada edificio suelto y la ciudad sin ellos; solo se hacen cuando suena algo."""
        if getattr(self, 'sprite_key', None) != key:
            self.sprite_key, self.bare, self.loose = key, self.build_scene(bare=True), {}
            ratio, u = self.devicePixelRatioF(), self.unit
            for role in ORDER:
                box = self.lots[role].adjusted(-14 * u, -self.lots[role].height() * .3, 14 * u, 8 * u)
                pix = QPixmap(int(box.width() * ratio) + 1, int(box.height() * ratio) + 1)
                pix.fill(Qt.GlobalColor.transparent)
                pix.setDevicePixelRatio(ratio)
                q = QPainter(pix)
                q.setRenderHint(QPainter.RenderHint.Antialiasing)
                q.translate(-box.topLeft())
                self.building(q, role, self.lots[role], u, self.when == NIGHT)
                q.end()
                self.loose[role] = (box.topLeft(), pix)
        return self.bare

    def paint_dance(self, p):
        """Luz de su color detrás de cada edificio, notas y farolas al compás."""
        levels, u, beat = self.sound.levels, self.unit, self.sound.beat
        p.setPen(Qt.PenStyle.NoPen)
        for n, role in enumerate(ORDER):
            lot, v = self.lots[role], levels[n % len(levels)]
            if v < .08:
                continue
            color = QColor(COLORS[role]).lighter(150)
            glow = QRadialGradient(lot.center().x(), lot.bottom(), lot.width() * .75)
            color.setAlpha(int(150 * v))
            glow.setColorAt(0, color)
            color.setAlpha(0)
            glow.setColorAt(1, color)
            p.setBrush(glow)
            p.drawEllipse(QPointF(lot.center().x(), lot.bottom()), lot.width() * .75, 20 * u)
            self.spotlight(p, lot, QColor(COLORS[role]).lighter(150), v, n)
        lot = self.lots['media']
        p.setFont(QFont('Noto Sans', max(8, int(12 * u))))
        for i in range(4):
            f = (self.clock * .45 + i / 4) % 1
            c = QColor('#ffffff' if self.when == NIGHT else '#5b4bb0')
            c.setAlpha(int(240 * (1 - f)))
            p.setPen(c)
            p.drawText(QPointF(lot.x() + lot.width() * (.2 + .2 * i) + math.sin(f * 7 + i) * 8 * u, lot.y() + 8 * u - f * 60 * u), '♪♫'[i % 2])
        p.setPen(Qt.PenStyle.NoPen)
        if beat > .5:
            for street in self.streets[1:]:
                for x in (self.center_x - 27 * u, self.center_x + 27 * u):
                    c = QColor(255, 240, 170, int(130 * beat))
                    p.setBrush(c)
                    p.drawEllipse(QPointF(x, street - 52 * u), 13 * u, 13 * u)

    # ---------- tiempo y fiestas ----------
    def season(self):
        now = time.monotonic()
        if now - getattr(self, 'season_at', -99) > 20:
            self.season_at, self.fall, self.feast = now, temporada.falling(), temporada.feast()
            try:
                import taller_vista
                self.works = len(taller_vista.works()) if self.window() is not self else 0
            except Exception:
                self.works = 0

    def paint_corners(self, p):
        """El museo, a la izquierda de la avenida; el árbol, a la derecha en Navidad."""
        box = temporada.corner(self, -1)
        if box:
            temporada.paint_museum(p, self, box, getattr(self, 'works', 0))
            self.hits.append((box, 'museo', 'museo'))
        box = temporada.corner(self, 1) if self.feast == 'navidad' else None
        if box:
            temporada.paint_tree(p, self, box)

    # ---------- animación ----------
    def animate(self):
        now = time.monotonic()
        dt, self.last = min(.3, now - self.last), now
        if not self.motion or not self.isVisible() or not self.window().isVisible():
            return
        self.clock += dt
        for actor in list(self.actors.values()):
            actor.move(dt * max(95, 140 * self.unit), dt)
            if actor.gone is not None and not actor.walking:
                del self.actors[actor.id]
        dancing = self.listen()
        self.season()
        busy = bool(self.actors or self.sparks or self.state.get('_nimbo_busy')) or dancing
        self.sparks = [s for s in self.sparks if self.clock - s[5] < 2.4]
        wanted = 50 if busy or monstruos.HORDE.fallen else 90 if self.fall or self.feast == 'año' else 160
        if self.timer.interval() != wanted:
            self.timer.setInterval(wanted)
        self.update()

    def showEvent(self, event):
        self.levels = levels()
        self.last = time.monotonic()
        super().showEvent(event)

    def resizeEvent(self, event):
        self.layout_city()
        super().resizeEvent(event)

    # ---------- dibujo ----------
    def paintEvent(self, _event):
        self.layout_city()
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            clip = QPainterPath()
            clip.addRoundedRect(QRectF(self.rect()), 16, 16)
            p.setClipPath(clip)
            now = time.localtime()
            self.when = getattr(self, 'force_moment', None) or glass_moment(now.tm_hour)
            key = (self.width(), self.height(), tuple(self.levels.values()), self.when, self.engine, self.devicePixelRatioF())
            if self.scene_key != key:
                self.scene_key, self.scene = key, self.build_scene()
            p.translate(self.offset)
            p.scale(self.zoom, self.zoom)
            p.drawPixmap(0, 0, self.sky)
            self.paint_sky_life(p)
            loud = getattr(self, 'sound', None) is not None and self.sound.playing
            if loud:
                self.paint_sound(p)
            p.drawPixmap(0, 0, self.sprites(key) if loud else self.scene)
            self.hits = []
            self.paint_traffic(p)
            if loud:
                self.paint_dance(p)
                p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            self.season()
            self.paint_corners(p)
            self.paint_links(p)
            for n, role in enumerate(ORDER):
                p.save()
                if loud:
                    self.sway(p, role, n)
                    p.drawPixmap(*self.loose[role])
                self.paint_life(p, role)
                p.restore()
            self.paint_hq(p)
            if self.fall == 'nieve':
                temporada.paint_snow(p, self)
            if self.feast:
                temporada.paint_lights(p, self)
            if self.feast == 'año':
                temporada.paint_fireworks(p, self)
            monstruos.paint(p, self)
            people = sorted(self.actors.values(), key=lambda a: a.pos.y())
            for actor in people:
                self.paint_actor(p, actor)
            if self.fall:
                temporada.paint_fall(p, self, self.fall)
            self.paint_bubbles(p, people)
            for x, y, vx, vy, color, born in self.sparks:
                age = self.clock - born
                c = QColor(color)
                c.setAlphaF(max(0, 1 - age / 2.4))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(c)
                p.drawRect(QRectF(x + vx * age, y + vy * age + 80 * age * age, 5, 3.4))
        finally:
            p.end()

    def build_scene(self, bare=False):
        """Todo lo que no se mueve, dibujado una sola vez."""
        ratio, w, h, u = self.devicePixelRatioF(), self.width(), self.height(), self.unit
        pix, self.sky = QPixmap(int(w * ratio), int(h * ratio)), QPixmap(int(w * ratio), int(h * ratio))
        for layer in (pix, self.sky):
            layer.fill(Qt.GlobalColor.transparent)
            layer.setDevicePixelRatio(ratio)
        p = QPainter(self.sky)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        night, rng = self.when == NIGHT, random.Random(7)
        horizon = self.lots['hq'].bottom() - 34 * u if not self.tall else self.lots['hq'].bottom() - 10
        sky = QLinearGradient(0, 0, 0, horizon)
        sky.setColorAt(0, QColor(SKY[self.when][0]))
        sky.setColorAt(1, QColor(SKY[self.when][1]))
        p.fillRect(QRectF(0, 0, w, h), sky)
        p.setPen(Qt.PenStyle.NoPen)
        if night:
            for _ in range(70):
                p.setBrush(QColor(255, 255, 255, rng.randint(70, 210)))
                r = rng.uniform(.5, 1.4)
                p.drawEllipse(QPointF(rng.uniform(0, w), rng.uniform(0, horizon * .75)), r, r)
        p.setBrush(QColor('#f2ecd2' if night else '#ffd9a0' if self.when == DUSK else '#fff3c9'))
        p.drawEllipse(QPointF(w * .885, h * .085 + 6), 15 * u, 15 * u)
        p.end()
        p = QPainter(pix)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        # perfil lejano
        for layer, alpha in ((0, 60), (1, 95)):
            c = QColor('#2c3a63' if night else '#8fb0c9')
            c.setAlpha(alpha if not night else alpha + 60)
            p.setBrush(c)
            x = -10
            while x < w:
                bw, bh = rng.uniform(22, 54) * u, rng.uniform(34, 104 - layer * 30) * u
                p.drawRect(QRectF(x, horizon - bh, bw, bh + 4))
                if rng.random() < .3:
                    p.drawRect(QRectF(x + bw / 2 - 1, horizon - bh - 12 * u, 2, 12 * u))
                x += bw + rng.uniform(-2, 9)
        p.setBrush(QColor(GROUND[self.when]))
        p.drawRect(QRectF(0, horizon, w, h - horizon))
        # avenida y calles
        lane, road, mark = 25 * u, QColor(ROAD[self.when]), QColor(255, 255, 255, 60 if night else 170)
        walk = QColor('#6a7a96' if night else '#eef3f5')
        p.setBrush(walk)
        p.drawRect(QRectF(self.center_x - 19 * u, self.lots['hq'].bottom() - 4, 38 * u, self.streets[-1] - self.lots['hq'].bottom() + 6))
        for y in self.streets:
            p.setBrush(walk)
            p.drawRect(QRectF(0, y - 21 * u, w, 25 * u))
            p.setBrush(road)
            p.drawRect(QRectF(0, y + 4 * u, w, lane * .92))
            p.setPen(QPen(mark, 1.6, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(0, y + 4 * u + lane * .46), QPointF(w, y + 4 * u + lane * .46))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(mark)
            for i in range(5):       # paso de peatones de la avenida
                p.drawRect(QRectF(self.center_x - 17 * u + i * 7.4 * u, y + 5 * u, 4 * u, lane * .84))
        # árboles y farolas
        for y in self.streets:
            for lot in self.lots.values():
                if abs(lot.bottom() + 21 * u - y) > 3:
                    continue
                for x in (lot.left() - 9 * u, lot.right() + 9 * u):
                    if 6 < x < w - 6 and abs(x - self.center_x) > 24 * u:
                        self.tree(p, x, y - 19 * u, u * rng.uniform(.8, 1.12), night)
            for x in (self.center_x - 27 * u, self.center_x + 27 * u):
                self.lamp(p, x, y - 16 * u, u, night)
        self.park(p, u, night, rng)
        for role in () if bare else ORDER:
            self.building(p, role, self.lots[role], u, night)
        self.tower(p, self.lots['hq'], u, night)
        p.end()
        return pix

    def park(self, p, u, night, rng):
        """Jardines entre calles: flores, setos y claros de césped."""
        w = self.width()
        for a, b in zip(self.streets, self.streets[1:]):
            top, room = a + 30 * u, b - a - 51 * u
            for _ in range(int(w / 20)):
                x, y = rng.uniform(8, w - 8), top + rng.uniform(.03, .97) * room
                if abs(x - self.center_x) < 28 * u:
                    continue
                p.setBrush(QColor(255, 255, 255, 30 if night else 85))
                p.drawEllipse(QPointF(x, y), rng.uniform(5, 15) * u, rng.uniform(1.6, 3.2) * u)
                if rng.random() < .45:
                    p.setBrush(QColor('#8a93b8') if night else QColor(rng.choice(('#f0a6b6', '#f4cf7a', '#c9a9e0', '#ffffff'))))
                    for k in range(3):
                        p.drawEllipse(QPointF(x + (k - 1) * 4 * u, y - (k % 2) * 2.4 * u), 1.8 * u, 1.8 * u)

    @staticmethod
    def tree(p, x, y, u, night):
        p.setBrush(QColor('#4c4a5e' if night else '#a98b6d'))
        p.drawRect(QRectF(x - 1.6 * u, y - 9 * u, 3.2 * u, 10 * u))
        p.setBrush(QColor('#35566a' if night else '#8fc09a'))
        p.drawEllipse(QPointF(x, y - 18 * u), 9 * u, 11 * u)
        p.setBrush(QColor('#3f6478' if night else '#a6d0ab'))
        p.drawEllipse(QPointF(x - 2.4 * u, y - 21 * u), 5 * u, 6 * u)

    @staticmethod
    def lamp(p, x, y, u, night):
        if night:
            glow = QColor('#ffe7a8')
            for r, a in ((22, 26), (13, 46)):
                glow.setAlpha(a)
                p.setBrush(glow)
                p.drawEllipse(QPointF(x, y - 29 * u), r * u, r * u)
        p.setBrush(QColor('#8a99b5' if night else '#7d93a4'))
        p.drawRect(QRectF(x - u, y - 28 * u, 2 * u, 28 * u))
        p.setBrush(QColor('#fff0bd' if night else '#ffffff'))
        p.drawEllipse(QPointF(x, y - 29 * u), 3.4 * u, 3.4 * u)

    def tone(self, color, amount=0):
        c = QColor(color)
        if self.when == NIGHT:
            c = QColor((c.red() + 40) // 2, (c.green() + 52) // 2, (c.blue() + 96) // 2)
        elif self.when == DUSK:
            c = QColor(min(255, c.red() + 6), int(c.green() * .95), int(c.blue() * .95))
        return c.lighter(100 + amount) if amount >= 0 else c.darker(100 - amount)

    def windows(self, p, box, cols, rows, night, seed=1):
        rng = random.Random(seed)
        gw, gh = box.width() / cols, box.height() / rows
        for i in range(cols):
            for j in range(rows):
                p.setBrush(QColor('#ffe39a') if night and rng.random() < .55 else QColor('#3c4d74') if night else QColor('#d6ebf7'))
                p.drawRoundedRect(QRectF(box.x() + i * gw + gw * .2, box.y() + j * gh + gh * .18, gw * .6, gh * .62), 1.5, 1.5)

    def building(self, p, role, r, u, night):
        """Cada especialidad tiene su propio edificio."""
        x, y, w, h, c = r.x(), r.y(), r.width(), r.height(), QColor(COLORS[role])
        wall, dark, main = self.tone('#fbfdff'), self.tone('#dfe8ee'), self.tone(c)
        rect = lambda a, b, cw, ch: QRectF(x + w * a, y + h * b, w * cw, h * ch)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(30, 50, 80, 26))
        p.drawEllipse(QRectF(x - 5, r.bottom() - 5 * u, w + 10, 10 * u))
        if role == 'audit':          # observatorio
            p.setBrush(wall); p.drawRect(rect(.14, .48, .72, .52))
            p.setBrush(main); dome = QPainterPath(QPointF(x + w * .16, y + h * .5)); dome.arcTo(rect(.16, .14, .68, .72), 180, -180); p.drawPath(dome)
            p.setBrush(self.tone('#23384c')); p.drawPolygon(QPolygonF([QPointF(x + w * .5, y + h * .36), QPointF(x + w * .82, y + h * .06), QPointF(x + w * .9, y + h * .15), QPointF(x + w * .57, y + h * .45)]))
            self.windows(p, rect(.2, .58, .6, .2), 4, 1, night, 2)
        elif role == 'forge':        # fábrica
            p.setBrush(self.tone('#c98f55')); p.drawRect(rect(.76, .08, .11, .5))
            p.setBrush(wall); p.drawRect(rect(.04, .46, .92, .54))
            p.setBrush(main)
            for i in range(3):
                a = .04 + i * .235
                p.drawPolygon(QPolygonF([QPointF(x + w * a, y + h * .47), QPointF(x + w * a, y + h * .26), QPointF(x + w * (a + .235), y + h * .47)]))
            self.windows(p, rect(.08, .54, .84, .2), 6, 1, night, 3)
        elif role == 'web':          # estación con antena
            p.setBrush(self.tone('#7d93a4')); p.drawRect(rect(.485, .0, .03, .34))
            p.setBrush(main); roof = QPainterPath(QPointF(x + w * .03, y + h * .56)); roof.quadTo(x + w * .5, y + h * .04, x + w * .97, y + h * .56); p.drawPath(roof)
            p.setBrush(wall); p.drawRect(rect(.08, .55, .84, .45))
            p.setBrush(self.tone('#ffffff')); p.drawEllipse(QPointF(x + w * .5, y + h * .42), 11 * u, 11 * u)
            p.setBrush(Qt.BrushStyle.NoBrush); p.setPen(QPen(main, 1.3)); center = QPointF(x + w * .5, y + h * .42)
            p.drawEllipse(center, 9 * u, 9 * u); p.drawEllipse(center, 4 * u, 9 * u); p.drawLine(QPointF(center.x() - 9 * u, center.y()), QPointF(center.x() + 9 * u, center.y())); p.setPen(Qt.PenStyle.NoPen)
            self.windows(p, rect(.12, .6, .76, .2), 5, 1, night, 4)
        elif role == 'files':        # archivo clásico
            p.setBrush(main); p.drawPolygon(QPolygonF([QPointF(x + w * .02, y + h * .4), QPointF(x + w * .5, y + h * .1), QPointF(x + w * .98, y + h * .4)]))
            p.setBrush(wall); p.drawRect(rect(.05, .4, .9, .6))
            p.setBrush(dark); p.drawRect(rect(.05, .4, .9, .08))
            for i in range(6):
                p.drawRect(rect(.1 + i * .148, .5, .055, .44))
            p.setBrush(self.tone('#ffffff')); p.drawRoundedRect(rect(.43, .22, .14, .12), 2, 2)
        elif role == 'docker':       # muelle de contenedores
            colors = ('#8d70b4', '#4c96c4', '#e0a04a', '#5aa98f', '#c86f7c')
            for i, (a, b) in enumerate(((.02, .78), (.35, .78), (.68, .78), (.02, .56), (.35, .56), (.02, .34))):
                p.setBrush(self.tone(colors[i % 5])); p.drawRect(rect(a, b, .31, .205))
                p.setBrush(QColor(255, 255, 255, 60))
                for k in range(5):
                    p.drawRect(rect(a + .035 + k * .054, b + .03, .012, .14))
            p.setBrush(self.tone('#e0a04a')); p.drawRect(rect(.84, .06, .045, .72)); p.drawRect(rect(.3, .06, .68, .05))
        elif role == 'system':       # faro
            tower = QPolygonF([QPointF(x + w * .36, y + h), QPointF(x + w * .42, y + h * .22), QPointF(x + w * .58, y + h * .22), QPointF(x + w * .64, y + h)])
            p.setBrush(wall); p.drawPolygon(tower)
            p.setBrush(main)
            for b in (.34, .6, .86):
                p.drawPolygon(QPolygonF([QPointF(x + w * (.42 - (b - .22) * .077), y + h * b), QPointF(x + w * (.58 + (b - .22) * .077), y + h * b), QPointF(x + w * (.58 + (b - .09) * .077), y + h * (b + .13)), QPointF(x + w * (.42 - (b - .09) * .077), y + h * (b + .13))]))
            p.setBrush(self.tone('#23384c')); p.drawRect(rect(.4, .19, .2, .035))
            p.setBrush(QColor('#fff0bd')); p.drawRect(rect(.44, .09, .12, .1))
            p.setBrush(main); p.drawPolygon(QPolygonF([QPointF(x + w * .41, y + h * .09), QPointF(x + w * .5, y), QPointF(x + w * .59, y + h * .09)]))
            p.setBrush(wall); p.drawRect(rect(.62, .7, .32, .3)); p.setBrush(main); p.drawPolygon(QPolygonF([QPointF(x + w * .6, y + h * .7), QPointF(x + w * .78, y + h * .56), QPointF(x + w * .96, y + h * .7)]))
            self.windows(p, rect(.66, .76, .24, .12), 2, 1, night, 6)
        elif role == 'media':        # teatro
            p.setBrush(wall); p.drawRoundedRect(rect(.04, .24, .92, .76), 9 * u, 9 * u)
            p.setBrush(main); p.drawRoundedRect(rect(.0, .5, 1, .12), 4, 4)
            p.setBrush(self.tone('#23384c')); p.drawRoundedRect(rect(.14, .3, .72, .17), 4, 4)
        elif role.startswith('propio_'):
            _propio(self, p, x, y, w, h, u, main, wall, dark, rect, night)
        elif role in EXTRA:
            EXTRA[role](self, p, x, y, w, h, u, main, wall, dark, rect, night)
        else:                        # biblioteca
            p.setBrush(wall); p.drawRect(rect(.05, .4, .9, .6))
            p.setBrush(main); p.drawRect(rect(.02, .34, .96, .08))
            book = QPainterPath(QPointF(x + w * .5, y + h * .33)); book.quadTo(x + w * .34, y + h * .2, x + w * .2, y + h * .26); book.lineTo(x + w * .2, y + h * .08); book.quadTo(x + w * .36, y + h * .03, x + w * .5, y + h * .15); book.quadTo(x + w * .64, y + h * .03, x + w * .8, y + h * .08); book.lineTo(x + w * .8, y + h * .26); book.quadTo(x + w * .66, y + h * .2, x + w * .5, y + h * .33)
            p.setBrush(self.tone('#ffffff')); p.setPen(QPen(main, 1.6)); p.drawPath(book); p.drawLine(QPointF(x + w * .5, y + h * .15), QPointF(x + w * .5, y + h * .33)); p.setPen(Qt.PenStyle.NoPen)
            self.windows(p, rect(.09, .47, .82, .32), 6, 2, night, 8)
        for i in range(self.levels.get(role, 0)):       # una estrella por planta ganada
            p.setBrush(QColor('#f0b93a')); p.drawEllipse(QPointF(r.center().x() + (i - (self.levels[role] - 1) / 2) * 9 * u, r.bottom() - 40 * u), 2.8 * u, 2.8 * u)
        # puerta y rótulo
        if role not in ('docker', 'pruebas', 'nuevo', 'redes'):
            p.setBrush(self.tone('#35566e')); p.drawRoundedRect(QRectF(r.center().x() - 6 * u, r.bottom() - 18 * u, 12 * u, 18 * u), 3, 3)
        name = next(n for k, n, _ in ROLES if k == role)
        font = QFont('Noto Sans', max(6, round(7.2 * min(1.3, u))))
        font.setBold(True)
        p.setFont(font)
        tw = p.fontMetrics().horizontalAdvance(name) + (8 if u < .7 else 14)
        sign = QRectF(r.center().x() - tw / 2, r.bottom() - 34 * u, tw, max(12, 13 * u))
        p.setBrush(QColor(c).darker(118))
        p.drawRoundedRect(sign, 4, 4)
        p.setPen(QColor('#ffffff'))
        p.drawText(sign, Qt.AlignmentFlag.AlignCenter, name)
        p.setPen(Qt.PenStyle.NoPen)

    def tower(self, p, r, u, night):
        """La torre de Ágora, con el color del motor que piensa."""
        accent = QColor('#7d62ad' if self.engine == 'Claude' else '#3f8fc4' if self.engine == 'Codex' else '#4a9a7c')
        x, y, w, h = r.x(), r.y(), r.width(), r.height()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(30, 50, 80, 30))
        p.drawEllipse(QRectF(x - 8, r.bottom() - 5 * u, w + 16, 10 * u))
        body = QLinearGradient(x, 0, x + w, 0)
        body.setColorAt(0, self.tone('#ffffff'))
        body.setColorAt(1, self.tone('#cfe2ee'))
        p.setBrush(self.tone('#e6eff5')); p.drawRoundedRect(QRectF(x, y + h * .42, w, h * .58), 6, 6)
        p.setBrush(body); p.drawRoundedRect(QRectF(x + w * .16, y + h * .1, w * .68, h * .9), 8, 8)
        p.setBrush(self.tone(accent)); p.drawRoundedRect(QRectF(x + w * .16, y + h * .1, w * .68, h * .07), 4, 4)
        self.windows(p, QRectF(x + w * .22, y + h * .44, w * .56, h * .26), 4, 3, night, 11)
        p.setBrush(self.tone('#35566e')); p.drawRoundedRect(QRectF(r.center().x() - 9 * u, r.bottom() - 22 * u, 18 * u, 22 * u), 4, 4)
        font = QFont('Noto Sans', max(7, int(8.5 * min(1.3, u))))
        font.setBold(True)
        p.setFont(font)
        sign = QRectF(x + w * .1, r.bottom() - 41 * u, w * .8, 15 * u)
        p.setBrush(accent.darker(110)); p.drawRoundedRect(sign, 5, 5)
        p.setPen(QColor('#ffffff')); p.drawText(sign, Qt.AlignmentFlag.AlignCenter, 'ÁGORA')
        p.setPen(Qt.PenStyle.NoPen)

    def paint_sky_life(self, p):
        w, h = self.width(), self.height()
        for start, height, size in self.clouds:
            x = ((start + self.clock * .0032 * size) % 1.25 - .12) * w
            c = QColor(255, 255, 255, 46 if self.when == NIGHT else 185)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(c)
            blob = QPainterPath()
            blob.setFillRule(Qt.FillRule.WindingFill)
            for dx, dy, r in ((-16, 3, 10), (0, -3, 14), (16, 2, 11), (4, 5, 12)):
                blob.addEllipse(QPointF(x + dx * size, h * height + dy * size), r * size * 1.2, r * size * .8)
            p.drawPath(blob)

    def paint_traffic(self, p):
        u = self.unit
        p.setPen(Qt.PenStyle.NoPen)
        for i, y in enumerate(self.streets):
            for k, color in enumerate(('#e88f6d', '#6fa8cf')):
                way = 1 if (i + k) % 2 else -1
                span = self.width() + 120
                x = (self.clock * (26 + 9 * k) * way + 300 * k + 190 * i) % span - 60
                self.car(p, x, y + (23 if way > 0 else 13) * u, u * .82, self.tone(color), way)

    def car(self, p, x, y, u, color, way):
        p.setBrush(color)
        p.drawRoundedRect(QRectF(x - 13 * u, y - 8 * u, 26 * u, 7 * u), 3, 3)
        p.drawRoundedRect(QRectF(x - 7 * u, y - 13 * u, 14 * u, 7 * u), 3, 3)
        p.setBrush(QColor('#d6ebf7'))
        p.drawRect(QRectF(x - 5 * u, y - 11.5 * u, 10 * u, 3.6 * u))
        p.setBrush(QColor('#2e4153'))
        for dx in (-7, 7):
            p.drawEllipse(QPointF(x + dx * u, y - 1 * u), 2.7 * u, 2.7 * u)
        if self.when == NIGHT:
            p.setBrush(QColor(255, 240, 180, 90))
            p.drawPolygon(QPolygonF([QPointF(x + 13 * u * way, y - 5 * u), QPointF(x + 36 * u * way, y - 10 * u), QPointF(x + 36 * u * way, y + 2 * u)]))

    def paint_life(self, p, role):
        """Lo que cambia en un edificio cuando alguien trabaja de verdad dentro."""
        r, u, on, t = self.lots[role], self.unit, self.working(role), self.clock
        x, y, w, h = r.x(), r.y(), r.width(), r.height()
        self.hits.append((QRectF(x - 4, y - 4, w + 8, h + 12 * u), 'role', role))
        color = QColor(COLORS[role])
        if role == self.selected or on:
            # luz en el suelo y banderín en el tejado; nada de recuadros
            glow = QColor(color).lighter(125)
            p.setPen(Qt.PenStyle.NoPen)
            for k in (1, 2, 3):
                glow.setAlpha(int((40 + 16 * math.sin(t * 4)) if on else 40))
                p.setBrush(glow)
                p.drawEllipse(QPointF(x + w / 2, y + h + 3 * u), w * (.36 + .09 * k), (5 + 4 * k) * u)
            if role == self.selected:
                top, wave = y - 7 * u + math.sin(t * 3) * 2 * u, math.sin(t * 5) * 2 * u
                p.setBrush(QColor('#3b5266'))
                p.drawRect(QRectF(x + w * .08, top - 14 * u, 2 * u, 34 * u))
                p.setBrush(color)
                p.drawPolygon(QPolygonF([QPointF(x + w * .08 + 2 * u, top - 14 * u), QPointF(x + w * .08 + 24 * u, top - 8 * u + wave), QPointF(x + w * .08 + 2 * u, top - 1 * u)]))
        p.setPen(Qt.PenStyle.NoPen)
        if role == 'forge' and on:
            for i in range(5):
                f = (t * .42 + i / 5) % 1
                p.setBrush(QColor(235, 240, 245, int(150 * (1 - f))))
                p.drawEllipse(QPointF(x + w * .815 + math.sin(f * 5 + i) * 7 * u, y + h * .06 - f * 46 * u), (4 + 9 * f) * u, (4 + 9 * f) * u)
        if role == 'system':
            angle = t * .9 if on else .35
            beam = QColor(255, 238, 170, 105 if on or self.when == NIGHT else 0)
            cx, cy, reach = x + w * .5, y + h * .14, 92 * u * math.cos(angle)
            p.setBrush(beam)
            p.drawPolygon(QPolygonF([QPointF(cx, cy - 2), QPointF(cx + reach, cy - 15 * u), QPointF(cx + reach, cy + 15 * u), QPointF(cx, cy + 2)]))
        if role == 'media':
            for i in range(11):
                v = .2 + (.75 * abs(math.sin(t * 5.2 + i * 1.3)) if on else .1)
                p.setBrush(color.lighter(135))
                p.drawRect(QRectF(x + w * (.17 + i * .061), y + h * .455 - h * .14 * v, w * .035, h * .14 * v))
        if role == 'docker':
            f = (math.sin(t * .8) + 1) / 2 if on else .25
            cx = x + w * (.42 + .36 * f)
            p.setBrush(QColor('#5c6f80'))
            p.drawRect(QRectF(cx - 1, y + h * .1, 2, h * (.12 + .1 * f)))
            p.setBrush(self.tone('#4c96c4'))
            p.drawRect(QRectF(cx - w * .1, y + h * (.22 + .1 * f), w * .2, h * .13))
        if role == 'web' and on:
            for i in range(3):
                f = (t * .7 + i / 3) % 1
                c = QColor(color)
                c.setAlpha(int(200 * (1 - f)))
                p.setPen(QPen(c, 2))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(QPointF(x + w * .5, y), 26 * u * f, 26 * u * f)
            p.setPen(Qt.PenStyle.NoPen)
        if role == 'research' and on:
            for i in range(3):
                f = (t * .35 + i / 3) % 1
                p.setBrush(QColor(255, 255, 255, int(230 * (1 - f))))
                p.save(); p.translate(x + w * .5 + math.sin(f * 6 + i * 2) * 18 * u, y + h * .1 - 40 * u * f); p.rotate(f * 160)
                p.drawRect(QRectF(-4 * u, -5 * u, 8 * u, 10 * u)); p.restore()
        if role == 'audit' and on:
            p.setPen(QPen(QColor(160, 215, 250, 200), 1.6))
            for i in range(3):
                a = -.75 + math.sin(t * 1.4 + i) * .08
                p.drawLine(QPointF(x + w * .87, y + h * .1), QPointF(x + w * .87 + math.cos(a) * (18 + i * 9) * u, y + h * .1 + math.sin(a) * (18 + i * 9) * u + i * 4))
            p.setPen(Qt.PenStyle.NoPen)
        if role == 'files' and on:
            for i in range(3):
                p.setBrush(QColor('#fff6d8'))
                p.drawRect(QRectF(x + w * (.2 + .25 * i), y + h * (.62 + .12 * abs(math.sin(t * 3 + i))), w * .09, h * .1))

    def paint_hq(self, p):
        r, u, t = self.lots['hq'], self.unit, self.clock
        self.hits.append((QRectF(r), 'role', 'hq'))
        busy = bool(self.state.get('_nimbo_busy')) or bool(self.actors)
        center, rad = QPointF(r.center().x(), r.y() + r.height() * .3), min(r.width() * .23, 17 * u)
        accent = QColor('#7d62ad' if self.engine == 'Claude' else '#3f8fc4')
        p.setBrush(QColor('#ffffff'))
        p.setPen(QPen(accent, 2))
        p.drawEllipse(center, rad, rad)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for i in range(2):
            p.save(); p.translate(center); p.rotate(i * 62 + t * (70 if busy else 12)); p.drawEllipse(QPointF(0, 0), rad * .82, rad * .34); p.restore()
        p.setPen(Qt.PenStyle.NoPen)
        if self.engine == 'Claude':
            pluma.draw(p, r.center().x() + r.width() * .1, r.y() + r.height() * .105, max(.42, .55 * u), t, mood='think' if busy else 'idle')
        else:
            p.setBrush(accent)
            p.drawRect(QRectF(r.center().x() - 1.2, r.y() - 13 * u, 2.4, 13 * u + r.height() * .1))
            p.setBrush(QColor('#ff8a6b' if busy and int(t * 2) % 2 else '#cfdde6'))
            p.drawEllipse(QPointF(r.center().x(), r.y() - 14 * u), 3.4 * u, 3.4 * u)
        # tablón con el plan del encargo
        job = next((j for j in self.jobs if j.get('status') == 'ejecutando' and j.get('plan')), None)
        if job and not self.tall:
            plan = job['plan']
            done = sum(s.get('state') == 'hecho' for s in plan)
            now = next((s['text'] for s in plan if s.get('state') == 'en curso'), 'Preparando el siguiente paso' if done < len(plan) else 'Plan completado')
            u = max(u, .8)
            board = QRectF(self.center_x - 82 * u, self.streets[0] + 40 * self.unit, 164 * u, 45 * u)
            p.setBrush(QColor('#8a7257'))
            for dx in (-58, 58):
                p.drawRect(QRectF(self.center_x + dx * u, board.bottom() - 3, 4 * u, 15 * u))
            p.setBrush(QColor('#ffffff')); p.setPen(QPen(accent, 1.6)); p.drawRoundedRect(board, 7, 7)
            font = QFont('Noto Sans', max(7, int(7.6 * u))); font.setBold(True); p.setFont(font); p.setPen(QColor('#243d55'))
            p.drawText(board.adjusted(9, 3, -9, -25 * u), Qt.AlignmentFlag.AlignVCenter, f'Plan · {done} de {len(plan)}')
            font.setBold(False); p.setFont(font)
            p.drawText(board.adjusted(9, 16 * u, -9, -13 * u), Qt.AlignmentFlag.AlignVCenter, p.fontMetrics().elidedText(now, Qt.TextElideMode.ElideRight, int(board.width() - 18)))
            bar = QRectF(board.x() + 9, board.bottom() - 10 * u, board.width() - 18, 4.5)
            p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor('#dbe6ed')); p.drawRoundedRect(bar, 2, 2)
            p.setBrush(accent); p.drawRoundedRect(QRectF(bar.x(), bar.y(), bar.width() * done / len(plan), bar.height()), 2, 2)

    def paint_links(self, p):
        """El equipo en conjunto: de la torre salen encargos y vuelven informes por las calles."""
        for i, actor in enumerate(a for a in self.actors.values() if a.kind == 'agent' and a.gone is None and a.state not in ('hecho', 'fallido')):
            points = [self.door('hq'), *self.route(self.door('hq'), self.door(actor.role), actor.role)]
            sizes = [math.hypot(b.x() - a.x(), b.y() - a.y()) for a, b in zip(points, points[1:])]
            total = sum(sizes)
            if total < 5:
                continue
            color = QColor(COLORS.get(actor.role, '#4881ad'))
            soft = QColor(color)
            soft.setAlpha(120)
            pen = QPen(soft, 2.4 * self.unit, Qt.PenStyle.CustomDashLine, Qt.PenCapStyle.RoundCap)
            pen.setDashPattern([1, 3])
            pen.setDashOffset(-self.clock * 5)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPolyline(QPolygonF(points))
            for k in range(2):                      # uno va con el encargo y otro vuelve con lo encontrado
                f = (self.clock * 90 * self.unit / total + i * .37 + k * .5) % 1
                left = total * (f if k == 0 else 1 - f)
                for a, b, size in zip(points, points[1:], sizes):
                    if left <= size or b is points[-1]:
                        q = min(1, left / size) if size else 0
                        spot = QPointF(a.x() + (b.x() - a.x()) * q, a.y() + (b.y() - a.y()) * q)
                        break
                    left -= size
                p.setPen(QPen(color.darker(120), 1))
                p.setBrush(QColor('#fff8e2') if k else color.lighter(150))
                p.drawRoundedRect(QRectF(spot.x() - 4.5 * self.unit, spot.y() - 3.2 * self.unit, 9 * self.unit, 6.4 * self.unit), 1.5, 1.5)

    def paint_actor(self, p, actor):
        """Encargos: robot con casco. Subagentes: robot con bufanda y nombre."""
        u, t = max(.72, self.unit * 1.12) * (1.08 if actor.kind == 'job' else .96), self.clock + sum(map(ord, actor.id)) * .1
        x, y = actor.pos.x(), actor.pos.y()
        self.hits.append((QRectF(x - 13 * u, y - 37 * u, 26 * u, 40 * u), 'actor', actor.id))
        color, walk = QColor(COLORS.get(actor.role, '#4881ad')), actor.walking
        step, bob = (math.sin(t * 11) * 4.4 * u, abs(math.sin(t * 11)) * 2 * u) if walk else (0, math.sin(t * 2.2) * .7 * u)
        if getattr(self, 'sound', None) is not None and self.sound.playing:
            bob += 7 * u * self.sound.beat
        fade = 1.0 if actor.gone is None else max(.25, 1 - (time.monotonic() - actor.gone) / 9)
        p.save()
        p.setOpacity(fade)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(30, 40, 70, 45))
        p.drawEllipse(QPointF(x, y), 10 * u, 2.8 * u)
        p.setPen(QPen(QColor('#3b5266'), 3 * u, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(x - 4 * u, y - 8 * u), QPointF(x - 4 * u + step, y - 1 * u))
        p.drawLine(QPointF(x + 4 * u, y - 8 * u), QPointF(x + 4 * u - step, y - 1 * u))
        p.translate(0, -bob)
        arm = math.sin(t * (11 if walk else 7)) * (5 if walk or actor.state == 'trabajando' else 1) * u
        p.drawLine(QPointF(x - 8 * u, y - 15 * u), QPointF(x - 11 * u, y - 9 * u + arm))
        p.drawLine(QPointF(x + 8 * u, y - 15 * u), QPointF(x + 11 * u, y - 9 * u - arm))
        p.setPen(QPen(color.darker(125), 1.3))
        p.setBrush(color.lighter(125))
        p.drawRoundedRect(QRectF(x - 8 * u, y - 20 * u, 16 * u, 14 * u), 5 * u, 5 * u)
        p.setBrush(QColor('#ffffff'))
        p.drawRoundedRect(QRectF(x - 9.5 * u, y - 34 * u, 19 * u, 15 * u), 6 * u, 6 * u)
        look = -1.6 * u if actor.flip else 1.6 * u
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor('#243d55'))
        blink = (t % 3.7) < .12
        for dx in (-3.6, 3.6):
            p.drawEllipse(QPointF(x + dx * u + look, y - 27 * u), 1.7 * u, (.4 if blink else 2.1) * u)
        if actor.kind == 'agent':
            p.setBrush(QColor(actor.scarf))
            p.drawRoundedRect(QRectF(x - 9 * u, y - 21 * u, 18 * u, 4.4 * u), 2 * u, 2 * u)
            p.drawRoundedRect(QRectF(x + (-11 if not actor.flip else 5) * u, y - 20 * u, 5 * u, (10 + 2 * math.sin(t * 5)) * u), 2 * u, 2 * u)
            p.drawEllipse(QPointF(x, y - 37 * u), 2.3 * u, 2.3 * u)
        else:
            p.setBrush(QColor('#f0b64a'))
            helmet = QPainterPath(QPointF(x - 10 * u, y - 32 * u))
            helmet.arcTo(QRectF(x - 9.5 * u, y - 41 * u, 19 * u, 18 * u), 180, -180)
            p.drawPath(helmet)
            p.drawRoundedRect(QRectF(x - 12 * u, y - 33 * u, 24 * u, 2.8 * u), 1.4 * u, 1.4 * u)
        if actor.state == 'hecho':                      # trae su informe
            p.setBrush(QColor('#fff8e2')); p.setPen(QPen(QColor('#c9a94e'), 1))
            p.drawRect(QRectF(x + 8 * u, y - 19 * u, 9 * u, 11 * u))
        p.restore()

    def paint_bubbles(self, p, people):
        """Bocadillos con lo que hace cada uno. Se apilan sin taparse y nunca salen de la vista."""
        taken, u = [], self.unit
        scale = max(.95, min(1.25, u))
        for actor in sorted(people, key=lambda a: a.state != 'permiso'):
            if actor.gone is not None or not actor.text or actor.wait > 0:
                continue
            ask = actor.state == 'permiso'
            if actor.walking and not ask:                 # de camino: solo su nombre
                tag = QFont('Noto Sans', max(6, int(round(6.6 * scale)))); tag.setBold(True); p.setFont(tag)
                width = p.fontMetrics().horizontalAdvance(actor.name) + 10
                chip = QRectF(actor.pos.x() - width / 2, actor.pos.y() - 56 * max(.72, u * 1.12), width, 13 * scale)
                p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor(COLORS.get(actor.role, '#4881ad')).darker(115)); p.drawRoundedRect(chip, 5, 5)
                p.setPen(QColor('#ffffff')); p.drawText(chip, Qt.AlignmentFlag.AlignCenter, actor.name)
                continue
            head = QFont('Noto Sans', int(round(7.4 * scale))); head.setBold(True)
            body = QFont('Noto Sans', int(round(7.4 * scale)))
            p.setFont(body)
            limit = min(self.width() * .56, (230 if ask else 158) * scale)
            fm = p.fontMetrics()
            text = actor.text if len(actor.text) < 90 else actor.text[:87] + '…'
            text = re.sub(r'([/_?&=])', '\\1\u200b', text)       # las direcciones largas parten por sus separadores
            area = fm.boundingRect(0, 0, int(limit), 200, int(Qt.TextFlag.TextWordWrap), text)
            lines = min(area.height(), fm.height() * (3 if ask else 2))
            title = actor.name + (' · clic para responder' if ask else ' · ' + (actor.title if len(actor.title) < 4 else actor.title.capitalize()) if actor.kind == 'agent' and actor.title else '')
            p.setFont(head)
            width = max(area.width(), p.fontMetrics().horizontalAdvance(title)) + 18
            box = QRectF(actor.pos.x() - width / 2, actor.pos.y() - 47 * u - lines - fm.height() - 9, width, lines + fm.height() + 9)
            lot = self.lots.get(actor.role)
            if lot and not ask and not actor.walking and actor.state == 'trabajando':
                box.moveBottom(lot.top() + 14 * u)       # sobre el tejado: deja ver edificio y rótulo
            box.moveLeft(max(5, min(self.width() - width - 5, box.x())))
            box.moveTop(max(4, box.y()))
            for _ in range(14):
                clash = next((o for o in taken if o.intersects(box)), None)
                if not clash:
                    break
                if clash.top() - box.height() - 4 > 4:
                    box.moveTop(clash.top() - box.height() - 4)
                else:
                    box.moveLeft(clash.right() + 4 if clash.right() + 4 + width < self.width() else max(5, clash.left() - width - 4))
            taken.append(QRectF(box))
            tone = QColor('#c9822b' if ask else COLORS.get(actor.role, '#4881ad'))
            p.setPen(QPen(tone, 2 if ask else 1.2))
            p.setBrush(QColor('#fff4d9' if ask else '#ffffff'))
            p.drawRoundedRect(box, 9, 9)
            if box.bottom() < actor.pos.y() - 38 * u:
                at = min(max(actor.pos.x(), box.left() + 14), box.right() - 14)
                tail = QPainterPath(QPointF(at - 6, box.bottom() - .5))
                tail.lineTo(at, box.bottom() + 8)
                tail.lineTo(at + 6, box.bottom() - .5)
                p.drawPath(tail)
            p.setPen(tone.darker(125))
            p.drawText(box.adjusted(9, 3, -9, 0), Qt.AlignmentFlag.AlignTop, title)
            p.setFont(body)
            p.setPen(QColor('#243d55'))
            p.save(); p.setClipRect(box, Qt.ClipOperation.IntersectClip)
            p.drawText(box.adjusted(9, fm.height() + 4, -9, 20), int(Qt.TextFlag.TextWordWrap | Qt.AlignmentFlag.AlignTop), text)
            p.restore()
            self.hits.append((box, 'ask' if ask else 'actor', actor.id))

    # ---------- interacción ----------
    def at(self, point):
        spot = (point - self.offset) / self.zoom
        return next(((kind, key) for box, kind, key in reversed(self.hits) if box.contains(spot)), None)

    def mousePressEvent(self, event):
        self.grab_at, self.dragged = event.position() - self.offset, False

    def mouseMoveEvent(self, event):
        if self.grab_at is not None and self.zoom > 1:
            target = event.position() - self.grab_at
            if (target - self.offset).manhattanLength() > 4 or self.dragged:
                self.dragged, self.offset = True, self.bounded(target)
                self.update()
            return
        hit = self.at(event.position())
        self.setCursor(Qt.CursorShape.PointingHandCursor if hit else Qt.CursorShape.ArrowCursor)
        self.setToolTip(self.describe(hit))

    def describe(self, hit):
        if not hit:
            return 'Rueda del ratón: acercar. Arrastra para moverte. Doble clic en la calle: vista completa.'
        kind, key = hit
        if kind == 'role':
            if key == 'hq':
                return 'Torre de Ágora · piensa con ' + self.engine + '\nClic: abrir la conversación principal'
            name, detail = next((n, d) for k, n, d in ROLES if k == key)
            label = self.state.get('_labels', {}).get(key, '◌ EN ESPERA').replace('◌ EN ESPERA', 'Libre')
            return f'{PLACES[key]} · {name} · {detail}\n{label}\nClic: entrar y hablar con su especialista'
        if kind == 'museo':
            return 'Museo · los trabajos terminados\nClic: visitar la sala'
        if kind == 'bicho':
            row = next((r for r in monstruos.HORDE.rows if r[0] == key), None)
            return f'{monstruos.LOOK[row[1]][1]} · {row[2]}\nClic: preparar el arreglo' if row else ''
        actor = self.actors.get(key)
        return f'{actor.name} · {getattr(actor, "title", "") or PLACES.get(actor.role, "")}\n{actor.text}' + (f'\nObjetivo: {actor.goal[:140]}' if actor.goal else '') if actor else ''

    def mouseReleaseEvent(self, event):
        dragged, self.grab_at = self.dragged, None
        if dragged or event.button() != Qt.MouseButton.LeftButton:
            return
        hit = self.at(event.position())
        if not hit:
            return
        kind, key = hit
        if kind == 'role' and key != 'hq':
            self.selected = key
            self.agentSelected.emit(key)
        elif kind == 'role':
            self.agentSelected.emit('hq')
        elif kind == 'museo':
            self.agentSelected.emit('museo')
        elif kind == 'bicho':
            self.agentSelected.emit('bicho:' + key)
        elif kind != 'role' and key in self.actors:
            actor = self.actors[key]
            if kind == 'ask' and actor.task:
                self.permissionClicked.emit(actor.task)
            self.actorSelected.emit({k: getattr(actor, k) for k in ('id', 'name', 'title', 'role', 'text', 'state', 'goal', 'task', 'kind', 'conv', 'agent')})
        self.update()

    def mouseDoubleClickEvent(self, event):
        hit = self.at(event.position())
        if hit and hit[0] == 'role' and hit[1] != 'hq':
            self.agentActivated.emit(hit[1])
        elif not hit:
            self.zoom, self.offset = 1.0, QPointF(0, 0)
            self.update()

    def bounded(self, point):
        low_x, low_y = self.width() * (1 - self.zoom), self.height() * (1 - self.zoom)
        return QPointF(min(0, max(low_x, point.x())), min(0, max(low_y, point.y())))

    def wheelEvent(self, event):
        old = self.zoom
        self.zoom = max(1.0, min(2.6, self.zoom * (1.15 if event.angleDelta().y() > 0 else 1 / 1.15)))
        at = event.position()
        self.offset = self.bounded(at - (at - self.offset) * (self.zoom / old))
        self.update()
        event.accept()

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        action = menu.addAction('Animar la ciudad')
        action.setCheckable(True)
        action.setChecked(self.motion)

        def toggle(value):
            QSettings('Ágora', 'Apariencia').setValue('animar_ciudad', value)
            self.motion = value
            self.timer.start(160) if value else self.timer.stop()
            self.sync()
        action.toggled.connect(toggle)
        menu.addAction('Vista completa', lambda: (setattr(self, 'zoom', 1.0), setattr(self, 'offset', QPointF(0, 0)), self.update()))
        menu.exec(event.globalPos())
