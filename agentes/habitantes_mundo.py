"""Física y vida de los habitantes que salen de la ciudad. Sin ventanas ni dibujo: solo dónde está cada uno y qué hace."""
import random

import nimbo_juegos as juegos
import nimbo_vestuario as vestuario

SIZE = 64                  # lado de cada superficie; los pies van en (SIZE/2, SIZE-4)
FOOT = 4
SCALE = 0.80               # el muñeco se dibuja a este tamaño (fuera de legacy los queremos algo más pequeños)
SPEED, GRAVITY = 58.0, 1500.0


def ledges(boxes, area):
    """Bordes superiores visibles: [(x1, x2, y, índice de ventana)]. boxes va de abajo arriba: [x, y, w, h, completa]."""
    ax, ay, aw, ah = area
    found = [(ax, ax + aw, ay + ah, -1)]
    for i, (x, y, w, h, *_) in enumerate(boxes):
        if y < ay + SIZE - 6 or y > ay + ah - 20:      # sin sitio para estar de pie, o ya casi en el suelo
            continue
        parts = [(max(x, ax) + 6, min(x + w, ax + aw) - 6)]
        for bx, by, bw, bh, *_ in boxes[i + 1:]:
            if by <= y < by + bh:
                parts = [piece for a, b in parts for piece in ((a, min(b, bx)), (max(a, bx + bw), b)) if piece[1] - piece[0] > 0]
        found += [(a, b, y, i) for a, b in parts if b - a > 40]
    return found


def walls(boxes, area):
    """Cantos laterales donde esconderse: [(x, y1, y2, lado, índice de ventana)]. lado 1: asoma por la derecha."""
    ax, ay, aw, ah = area
    found = []
    for i, (x, y, w, h, *_) in enumerate(boxes):
        for side, edge in ((-1, x), (1, x + w)):
            if not ax + 44 < edge < ax + aw - 44:
                continue
            parts = [(max(y + 40, ay + SIZE), min(y + h - 30, ay + ah - 40))]
            for bx, by, bw, bh, *_ in boxes[i + 1:]:
                if bx < max(edge, edge + side * 34) and bx + bw > min(edge, edge + side * 34):
                    parts = [p for a, b in parts for p in ((a, min(b, by)), (max(a, by + bh), b)) if p[1] - p[0] > 0]
            found += [(edge, a, b, side, i) for a, b in parts if b - a > 60]
    return found


class Dweller:
    """state: anda, quieto, sienta, duerme, pesca, lee, mira, mareado, cae, sube, vuela, lleva, saluda, agarrado; en una escena, la postura que ella mande."""

    def __init__(self, ident, kind, area, rng=random, color='#4881ad', name=''):
        self.id, self.kind, self.color, self.name, self.rng = ident, kind, color, name, rng
        self.x, self.y = area[0] + area[2] * rng.uniform(.2, .8), area[1] + SIZE + 2.0
        self.vx = self.vy = 0.0
        self.state, self.left, self.flip, self.age, self.support = 'cae', 0.0, False, 0.0, None
        self.goal, self.message, self.leaving, self.gone = None, '', False, False
        self.area, self.scene, self.pose, self.target, self.speed = tuple(area), None, 'quieto', None, 1.0
        self.curious, self.hit, self.holding, self.phase, self.trip = None, 0.0, False, 0, None

    def say(self, text, seconds=6, think=False):
        self.message, self.talk, self.think = text, seconds, think

    talk, crashed, trek, cross, think = 0.0, False, 0, 0, False
    trick, trick_t, trick_len = '', 0.0, 1.0            # voltereta, doble o chilena, en el aire
    low_floor = False                                    # está delante de la barra: que no se ponga a jugar ahí
    skin, home, door, homing, trip = 'vidriera', 'hq', None, False, None      # door: por dónde sale y vuelve, si su edificio está a la vista
    out, out_way = 0.0, 0                                # saliendo por el canto de la pantalla, camino del móvil
    pilot, exits, calm, hidden, sheet, spun = None, (), False, False, False, False      # pilot: {'x': -1|0|1, 'abajo': bool} cuando lo llevas tú
    sink, low, wall, going, rest, to = 0.0, 0.0, 0, False, 1.0, None      # sink: cuánto está metido detrás de una ventana

    def stunt(self, name, vx=0, vy=-470):
        """Salto con giro. Dura justo lo que el salto."""
        if self.on_ground:
            self.state, self.vx, self.vy, self.support = 'cae', vx, vy, None
            self.trick, self.trick_t, self.trick_len = name, 0.0, 2 * abs(vy) / GRAVITY

    def pop(self):
        """Sale de detrás de un canto."""
        if self.state == 'pared':
            self.state, self.vx, self.vy, self.wall, self.sink, self.support = 'cae', self.wall * 130, -260, 0, 0.0, None

    def jump(self):
        """El salto de quien lo lleva: en el aire, una voltereta por salto."""
        if self.on_ground:
            self.state, self.vy, self.support, self.spun = 'cae', -620, None, False
        elif self.state == 'cae' and not self.spun:
            self.spun, self.vy = True, min(self.vy, -330)
            self.trick, self.trick_t, self.trick_len = 'voltereta', 0.0, .5

    def choose(self):
        if self.calm:                                  # hay alguien concentrado
            self.state, self.left = self.rng.choice(('lee', 'teclea', 'sienta', 'lee', 'duerme')), self.rng.uniform(15, 40)
            return
        up = self.support and self.support[3] >= 0
        extra = self.rng.random()
        if extra < .07:
            self.stunt(self.rng.choice(('voltereta', 'voltereta', 'doble')), self.rng.choice((-60, 0, 60)), self.rng.uniform(-560, -470))
            return
        if extra < .12:
            self.state, self.left = 'pino', self.rng.uniform(2.5, 5)
            return
        if extra < .24 and up:
            self.state, self.left = 'asoma', self.rng.uniform(6, 12)
            return
        roll = self.rng.random()
        self.state, self.left = (('anda', self.rng.uniform(2, 6)) if roll < .34 else ('quieto', self.rng.uniform(1, 3)) if roll < .44 else ('sienta', self.rng.uniform(4, 9)) if roll < .52 else
                                 ('teclea', self.rng.uniform(7, 16)) if roll < .64 else ('analiza', self.rng.uniform(6, 12)) if roll < .72 else
                                 ('pesca' if up else 'mira', self.rng.uniform(6, 12)) if roll < .79 else ('lee', self.rng.uniform(6, 13)) if roll < .86 else
                                 ('mira', self.rng.uniform(2, 5)) if roll < .91 else ('duerme', self.rng.uniform(8, 16)) if roll < .95 else ('sube', 0))
        if self.state == 'anda':
            self.flip = self.rng.random() < .5

    @property
    def on_ground(self):
        return self.support is not None and self.state not in ('cae', 'vuela', 'sube', 'agarrado', 'flota')

    def hop(self, vx=0):
        if self.on_ground:
            self.state, self.vx, self.vy, self.support = 'cae', vx, -330, None

    def fly(self, x, place, hold=0):
        """Vuelo corto hasta otro borde. hold: se queda detrás del canto de ese lado."""
        if self.on_ground:
            far = ((x - self.x) ** 2 + (place[2] - self.y) ** 2) ** .5
            self.trip = [self.x, self.y, x, place[2], 0.0, max(.7, far / 330), hold]
            self.state, self.flip, self.support, self.target = 'vuela', x < self.x, None, None

    def come_out(self, door, place):
        """Sale de su edificio volando hasta un borde."""
        self.x, self.y, self.support, self.state, self.age = door[0], door[1], place, 'quieto', 0.0
        self.fly(min(max(door[0] + self.rng.uniform(-160, 160), place[0] + 30), place[1] - 30), place)

    @property
    def size(self):
        """De 0 a 1: crece al salir por la puerta y mengua al volver a entrar."""
        if self.homing and self.trip:
            return max(.05, min(1.0, (self.trip[5] - self.trip[4]) / .5))
        return min(1.0, .15 + self.age / .6) if self.door else 1.0

    def stand_on(self, places):
        """El apoyo bajo los pies, si sigue ahí. Si su ventana se mueve poco, viaja con ella."""
        near = [p for p in places if p[0] - 4 <= self.x <= p[1] + 4 and abs(p[2] - self.y) < 5]
        if near:
            return min(near, key=lambda p: abs(p[2] - self.y))
        if self.support and self.support[3] >= 0:
            same = [p for p in places if p[3] == self.support[3] and abs(p[2] - self.support[2]) < 90 and p[0] - 90 <= self.x <= p[1] + 90]
            if same:
                best = same[0]
                self.x += (best[0] - self.support[0]) if abs(best[0] - self.support[0]) < 90 else 0
                self.x = min(max(self.x, best[0]), best[1])
                return best
        return None

    def step(self, dt, places, area):
        self.age += dt
        self.talk = max(0, self.talk - dt)
        if not self.talk:
            self.message = '' if self.goal is None else self.message
        self.hit = max(0, self.hit - dt)
        self.trick_t += dt
        if self.trick and self.state != 'cae':
            self.trick = ''
        if self.state in ('cae', 'vuela', 'sube', 'agarrado', 'flota'):
            self.sink = 0.0
        else:
            if self.state == 'asoma' and self.scene is None:      # se mete, asoma los ojos y se vuelve a meter
                self.low = .44 if self.age * .4 % 1 < .6 else 1.0
            aim = self.low if self.state in ('asoma', 'pared') else 0.0
            self.sink += min(max(aim - self.sink, -3 * dt), 3 * dt)
        if self.state == 'pared':
            if self.scene is None:
                self.pop()
            return
        if self.state in ('agarrado', 'flota'):
            return
        if self.pilot is not None and self.state == 'cae':
            self.vx = self.pilot['x'] * SPEED * 3
        if self.state == 'vuela':
            x, y, tx, ty, t, whole, hold = self.trip
            t = self.trip[4] = min(whole, t + dt)
            k = t / whole
            k = k * k * (3 - 2 * k)
            self.x, self.y = x + (tx - x) * k, y + (ty - y) * k - 4 * k * (1 - k) * min(120, 40 + abs(tx - x) * .2)
            self.y = max(area[1] + SIZE, self.y)
            if t >= whole and self.homing:
                self.gone = True
            elif t >= whole and hold:
                self.x, self.y, self.state, self.wall, self.sink, self.low = tx, ty, 'pared', hold, 1.0, 1.0
            elif t >= whole:
                self.y, self.state, self.vx, self.vy = ty - 1, 'cae', 0, 0
            return
        if self.state == 'sube':                       # globo hasta el borde que tenga encima
            target = min((p for p in places if p[0] + 14 < self.x < p[1] - 14 and p[2] < self.y - 30), key=lambda p: self.y - p[2], default=None)
            if not target:
                self.state, self.left = 'anda', 3
            else:
                self.y = max(target[2], self.y - 90 * dt)
                if self.y <= target[2] + .5:
                    self.y, self.support = target[2], target
                    self.state, self.left = 'quieto', 1
                return
        if self.state == 'cae':
            before = self.y
            self.vy = min(900, self.vy + GRAVITY * dt)
            self.y += self.vy * dt
            self.x += self.vx * dt
            edge = area[0] + SIZE / 2, area[0] + area[2] - SIZE / 2
            if not edge[0] <= self.x <= edge[1]:
                self.x, self.vx = min(max(self.x, edge[0]), edge[1]), -self.vx * .5
            hit = min((p for p in places if p[0] <= self.x <= p[1] and before - 1 <= p[2] <= self.y), key=lambda p: p[2], default=None)
            if hit:
                hard = self.vy > 780
                self.y, self.vy, self.vx, self.support = hit[2], 0, 0, hit
                self.state, self.left = ('mareado', 3.2) if hard and self.scene is None else ('quieto', .6)
                self.crashed = self.crashed or hard
            return
        place = self.stand_on(places)
        if place is None:
            self.state, self.vy, self.support = 'cae', 0, None
            return
        self.support, self.y = place, place[2]
        if self.pilot is not None:
            way = self.pilot['x']
            if way:
                self.state, self.flip = 'corre', way < 0
                self.x += way * SPEED * 3 * dt
                if not area[0] + SIZE / 2 <= self.x <= area[0] + area[2] - SIZE / 2:
                    if way in self.exits and (self.x < area[0] + area[2] / 2) == (way < 0):
                        self.cross = way
                    self.x = min(max(self.x, area[0] + SIZE / 2), area[0] + area[2] - SIZE / 2)
                elif not place[0] <= self.x <= place[1]:
                    self.state, self.vy, self.support = 'cae', -60, None
            else:
                self.state, self.low = ('asoma', .44) if self.pilot['abajo'] and place[3] >= 0 else ('sienta', 0) if self.pilot['abajo'] else ('chuta' if self.pilot.get('patada', 0) > 0 else 'quieto', 0)
            self.pilot['patada'] = self.pilot.get('patada', 0) - dt
            return
        if self.leaving and self.door:                 # a casa: entra volando por su puerta
            self.fly(self.door[0], (0, 0, self.door[1], -1))
            self.homing = True
            return
        if self.leaving:                               # vuelve a casa andando hacia el lado más cercano
            self.state = 'anda'
            self.flip = self.x < area[0] + area[2] / 2
            self.x += (-1 if self.flip else 1) * SPEED * 1.6 * dt
            if self.x < area[0] + 8 or self.x > area[0] + area[2] - 8:
                self.gone = True
            elif not place[0] <= self.x <= place[1]:
                self.state, self.vx, self.vy = 'cae', (-60 if self.flip else 60), -120
            return
        if self.trek and self.goal is None:      # se muda de pantalla, corriendo hacia ese lado
            self.state, self.flip = 'corre', self.trek < 0
            self.x += self.trek * SPEED * 2.3 * dt
            if self.x <= area[0] + SIZE / 2 or self.x >= area[0] + area[2] - SIZE / 2:
                self.cross, self.trek = self.trek, 0
            elif not place[0] <= self.x <= place[1]:
                self.state, self.vx, self.vy, self.support = 'cae', self.trek * 150, -260, None
            return
        if self.goal is not None:                      # mensajero: va a su sitio y espera
            gap = self.goal - self.x
            if abs(gap) > 6:
                self.state, self.flip = 'lleva', gap < 0
                self.x += (1 if gap > 0 else -1) * min(abs(gap), SPEED * 1.7 * dt)
                if not place[0] <= self.x <= place[1]:
                    self.state, self.vx, self.vy = 'cae', (-50 if gap < 0 else 50), -100
            else:
                self.state = 'saluda'
            return
        if self.scene is not None:                     # manda la escena
            gap = 0 if self.target is None else min(max(self.target, place[0]), place[1]) - self.x
            slack = getattr(self.scene, 'slack', 4)      # arranca tarde y para pronto: sin temblores si el objetivo se mueve
            self.rest = 0.0 if self.going else self.rest + dt
            self.going = abs(gap) > 4 if self.going else abs(gap) > slack and (slack == 4 or self.rest > .3)
            if self.going:
                self.state = 'corre' if self.speed > 1.8 else 'anda'
                if slack == 4:
                    self.flip = gap < 0
                self.x += (1 if gap > 0 else -1) * min(abs(gap), SPEED * self.speed * dt)
            else:
                self.state = self.pose
            return
        self.left -= dt
        if self.state == 'anda':
            self.x += (-1 if self.flip else 1) * SPEED * dt
            if self.x <= max(place[0], area[0] + SIZE / 2) or self.x >= min(place[1], area[0] + area[2] - SIZE / 2):
                inside = area[0] + SIZE / 2 + 8 < self.x < area[0] + area[2] - SIZE / 2 - 8
                if place[3] >= 0 and inside and self.rng.random() < .4:      # salta de la ventana
                    self.state, self.vx, self.vy = 'cae', (-70 if self.flip else 70), -220
                    self.x += -3 if self.flip else 3
                    return
                self.x = min(max(self.x, place[0], area[0] + SIZE / 2), place[1], area[0] + area[2] - SIZE / 2)
                self.flip = not self.flip
        if self.left <= 0:
            self.choose()

    def throw(self, vx, vy):
        self.state, self.vx, self.vy, self.support = 'cae', max(-900, min(900, vx)), max(-900, min(900, vy)), None

    @property
    def moving(self):
        return self.state in ('anda', 'corre', 'cae', 'sube', 'vuela', 'lleva', 'agarrado', 'flota', 'baila', 'chuta', 'tira', 'choca', 'rie', 'habla', 'pino') or self.hit > 0 or (self.sink > 0 and abs(self.sink - self.low) > .03)


# los compañeros de barrio (además del protagonista, que lo pone el motor elegido): cada uno distinto
RESIDENTS = (('Noa', 'gato'), ('Teo', 'seta'), ('Lía', 'estrella'))


def color_of(role, other):
    from habitantes_vidrio import HOMES
    return HOMES[role][1] if role in HOMES else other


def cast(talks, jobs, engine, residents=3):
    """Quién debe estar fuera ahora: {id: {kind, color, name, text}}.

    El protagonista ('vecino') es el del motor elegido: Pluma con Claude, Codex con ChatGPT o Candil con la IA local. 'residents' marca cuántos vecinos en total (2 por pantalla con la tele, 3 en el PC a secas).
    """
    from nimbo_equipo import TEAM
    cupo = max(4, residents + 1)                        # deja sitio a los agentes reales y a los vecinos
    people = {}
    for source in [t for t in talks if t.get('status') == 'ejecutando'] + [j for j in jobs if j.get('status') == 'ejecutando']:
        for a in (source.get('agents') or {}).values():
            if a.get('state') not in ('hecho', 'fallido') and len(people) < cupo:
                role = TEAM.get(a.get('role'), TEAM['nuevo'])
                people[f"{source['id']}-{a['id']}"] = dict(kind='robot', color=color_of(a.get('role'), role.color), name=a.get('name', ''), text=a.get('text', ''), home=a.get('role') or 'nuevo')
        if len(people) < cupo and source.get('slot') in TEAM:
            role = TEAM[source['slot']]
            people['d-' + source['id']] = dict(kind='robot', color=color_of(source['slot'], role.color), name=role.title.capitalize(), text=source.get('last', ''), home=source['slot'])
    star = juegos.STARS.get(engine, 'Codex')
    kind, color, home = vestuario.PEOPLE[star]
    people['vecino'] = dict(kind=kind, color=color, name=star, text='', home=home)
    for i, (name, kind) in enumerate(RESIDENTS[:max(0, residents - 1)]):
        if len(people) < cupo:
            people[f'vecino{i + 2}'] = dict(kind=kind, color=vestuario.PEOPLE[name][1], name=name, text='', home=vestuario.PEOPLE[name][2])
    return people
