"""La vida social de los habitantes: se buscan, charlan, juegan, bailan y reaccionan. Pura lógica, sin dibujo.

Una escena junta a dos o más vecinos. Mientras dura, ella decide adónde va cada uno y qué postura tiene.
"""
import random

from habitantes_mundo import SIZE

# Cada charla alterna: empieza el que se acerca.
CHATS = {
    'siempre': (
        ('¿Has visto cuántas pestañas?', 'He contado hasta veinte y me he mareado.'), ('Me gusta esta ventana.', 'Tiene buenas vistas.', 'Y calefacción, si abre un vídeo.'),
        ('¿Tú crees que nos ve?', 'Disimula. Camina normal.'), ('Ayer me caí de una ventana.', '¿Te hiciste daño?', 'Solo en el orgullo.'),
        ('¿Qué hay debajo del escritorio?', 'Más escritorio.'), ('Echo de menos la ciudad.', 'Si acabamos de salir.'), ('Te apuesto a que llego antes al borde.', 'El borde no se va a mover.', 'Eso dices tú.'),
        ('¿Cuánta memoria gastas?', 'Eso no se pregunta.'), ('He encontrado un píxel suelto.', 'Déjalo donde estaba.'), ('¿Hacemos algo?', 'Ya estamos haciendo algo.', 'Es verdad.'),
        ('Ese icono me ha mirado.', 'Es un icono.', 'Me ha mirado.'), ('¿Sabes silbar?', 'Con este cuerpo, no.'), ('Hoy no se ha caído nada.', '¡No lo digas en alto!'),
        ('¿Vamos a la ventana de arriba?', 'Tengo vértigo.', 'Vives en un borde.')),
    'trabajo': (('Hay obra en la ciudad.', 'Se oyen los martillos desde aquí.'), ('¿No deberíamos ayudar?', 'Ya vigilamos nosotros.'), ('Van muy concentrados.', 'Chsss.')),
    'musica': (('¡Temazo!', '¡Súbelo!'), ('Esta me la sé.', 'No tiene letra.', 'Por eso.')),
    'noche': (('Qué tarde se ha hecho.', 'Y él sigue ahí.'), ('¿No duerme nunca?', 'Eso mismo dice de nosotros.')),
    'lluvia': (('Está lloviendo fuera.', 'Menos mal que vivimos dentro.'), ('¿Compartimos paraguas?', 'Si lo llevas tú.')),
    'nieve': (('¡Está nevando!', '¡Guerra de bolas!'),),
    'navidad': (('¿Qué has pedido?', 'Un núcleo más.'), ('Te queda bien el gorro.', 'Pica un poco.'), ('¡Felices fiestas!', '¡Y próspera RAM nueva!'))}
ALONE = {'pesca': ('¿Pican?', 'Chsss… que se asustan los peces.'), 'lee': ('Está interesante.', 'No me cuentes el final.'), 'mareado': ('Todo me da vueltas…',), 'mira': ('Desde aquí se ve todo.', '¿Qué será aquello?')}


class Prop:
    """Un objeto del escenario: balón, bola de nieve, hoguera o regalo."""
    WIDTH = {'balon': 26, 'bola': 14, 'hoguera': 44, 'regalo': 28}

    def __init__(self, kind, x, y, vx=0.0, vy=0.0, life=30.0, target=None):
        self.kind, self.x, self.y, self.vx, self.vy, self.life, self.target, self.turn = kind, x, y, vx, vy, life, target, 0.0
        self.area, self.floor, self.through = None, None, False      # through: puede salir por el lado hacia otra pantalla

    @property
    def moving(self):
        return self.kind in ('balon', 'bola') and abs(self.vx) + abs(self.vy) > 4

    def step(self, dt, places, area):
        self.life -= dt
        if self.kind not in ('balon', 'bola'):
            return
        before = self.y
        self.vy += 900 * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.turn += self.vx * dt / 12
        if self.kind == 'bola':
            return
        if not self.through and not area[0] + 14 <= self.x <= area[0] + area[2] - 14:
            self.x, self.vx = min(max(self.x, area[0] + 14), area[0] + area[2] - 14), -self.vx * .7
        hit = min((p for p in places if p[0] - 4 <= self.x <= p[1] + 4 and before - 2 <= p[2] <= self.y), key=lambda p: p[2], default=None)
        if hit and self.vy > 0:
            self.floor = hit
            self.y, self.vy = hit[2], 0 if self.vy < 90 else -self.vy * .58
            self.vx *= .93 if not self.vy else .985


class Scene:
    kind, limit = '', 40

    def __init__(self, life, cast):
        self.life, self.cast, self.age, self.over, self.beat, self.turn = life, list(cast), 0.0, False, 0.0, 0
        for who in self.cast:
            who.scene, who.pose, who.target, who.speed = self, 'quieto', None, 1.0
            who.message, who.talk = '', 0

    def end(self):
        self.over = True
        for who in self.cast:
            if who.scene is self:
                who.scene, who.target, who.pose, who.speed = None, None, 'quieto', 1.0
                if who.state not in ('cae', 'agarrado', 'vuela'):
                    who.state, who.left = 'quieto', who.rng.uniform(.4, 1.5)

    def ready(self, gap=46):
        """¿Están ya juntos y en el mismo borde?"""
        a, b = self.cast[:2]
        return a.on_ground and b.on_ground and abs(a.y - b.y) < 4 and abs(abs(a.x - b.x) - gap) < 12

    def gather(self, gap=46):
        """El primero va hacia el segundo: andando si comparten borde y volando si no."""
        a, b = self.cast[:2]
        b.pose = 'espera'
        if not (a.on_ground and b.on_ground):
            return False
        side = -1 if a.x < b.x else 1
        lo, hi = b.support[0] + 8, b.support[1] - 8
        spot = b.x + side * gap
        if not lo <= spot <= hi:
            spot = b.x - side * gap
        if not lo <= spot <= hi:
            b.target = min(max(b.x, lo + gap), hi - gap)
            spot = b.target + side * gap
            if hi - lo < gap + 10:
                self.end()
                return False
        if abs(a.y - b.y) > 4 or a.support[3] != b.support[3] or a.support[0] != b.support[0]:
            a.fly(spot, b.support)
        else:
            a.target, a.speed = spot, 1.6
        for one, other in ((a, b), (b, a)):
            if one.target is None or abs(one.target - one.x) < 5:
                one.flip = other.x < one.x
        return self.ready(gap)

    def step(self, dt):
        self.age += dt
        self.beat -= dt
        if self.age > self.limit or any(w.leaving or w.gone or w.goal is not None or w.state == 'agarrado' for w in self.cast):
            self.end()
        else:
            self.play(dt)


class Chat(Scene):
    kind = 'charla'

    def __init__(self, life, cast, lines=None):
        super().__init__(life, cast)
        self.lines = lines or life.lines(self.cast)
        self.met = False

    def play(self, dt):
        if not self.met:
            self.met = self.gather()
            return
        a, b = self.cast[:2]
        a.flip, b.flip = b.x < a.x, a.x < b.x
        if self.beat <= 0:
            if self.turn < len(self.lines):
                speaker, other = (a, b) if self.turn % 2 == 0 else (b, a)
                text = self.lines[self.turn]
                self.beat = 1.4 + len(text) * .055
                speaker.say(text, self.beat - .1)
                other.message, speaker.pose, other.pose = '', 'habla', 'escucha'
            elif self.turn == len(self.lines):
                self.beat = 1.3
                a.pose = b.pose = self.life.rng.choice(('choca', 'rie', 'saluda2'))
            else:
                self.end()
            self.turn += 1


class Chase(Scene):
    kind, limit = 'pilla', 16

    def play(self, dt):
        a, b = self.cast[:2]
        if not self.turn:
            if self.gather(60):
                self.turn, self.beat = 1, .8
                a.say('¡Tú la llevas!', 1.6)
            return
        if self.beat > 0 and self.turn == 1:
            return
        self.turn = 2
        if not (a.on_ground and b.on_ground):
            return
        ledge = b.support
        if a.support[3] != ledge[3] or abs(a.y - b.y) > 4:
            a.fly(min(max(b.x, ledge[0] + 10), ledge[1] - 10), ledge)
            return
        b.speed, a.speed = 2.5, 2.9
        if b.target is None or abs(b.target - b.x) < 8:
            away = ledge[1] - 12 if b.x > a.x else ledge[0] + 12
            if abs(away - b.x) < 30:                    # arrinconado: salta por encima
                away = ledge[0] + 12 if away > a.x else ledge[1] - 12
                b.hop(150 if away > b.x else -150)
            b.target = away
        a.target = b.x
        if self.age > 3 and abs(a.x - b.x) < 24 and b.on_ground:
            b.say('¡Me pillaste!', 2)
            a.pose, b.pose, a.target, b.target = 'rie', 'rie', None, None
            self.turn, self.beat, self.play = 3, 1.8, self.rest

    def rest(self, dt):
        if self.beat <= 0:
            self.end()


class Football(Scene):
    """Pases, toques y chilenas. Una chilena puede mandar el balón a la otra pantalla, y allí van los dos."""
    kind, limit, slack = 'balon', 45, 18

    def __init__(self, life, cast):
        super().__init__(life, cast)
        self.mode, self.ball, self.star, self.owner, self.clock, self.count, self.goal, self.side, self.far = 'juego', None, None, None, 0.0, 0, 4, 1, False
        self.looked = {}

    def throw_in(self, who, x):
        self.turn = 1
        self.ball = Prop('balon', x, who.y - 60, life=self.limit)
        self.life.props.append(self.ball)

    def play(self, dt):
        a, b = self.cast[:2]
        if not self.turn:
            if self.gather(110):
                self.throw_in(a, a.x + (20 if b.x > a.x else -20))
                a.say('¡Mira qué balón!', 1.6)
            return
        ball = self.ball
        if ball.life <= 0 or ball not in self.life.props:
            self.end()
            return
        self.clock += dt
        if ball.area and any(w.area != ball.area for w in self.cast) and self.mode in ('juego', 'busca'):
            if self.mode == 'juego':
                self.mode, self.clock = 'busca', 0.0
                self.life.rng.choice(self.cast).say(self.life.rng.choice(('¡Se ha ido a la otra pantalla!', '¡A por ella!', '¡Fuera del estadio!')), 2)
        getattr(self, self.mode)(dt)

    # ----- pases -----
    def juego(self, dt):
        a, b = self.cast[:2]
        ball = self.ball
        near = min((a, b), key=lambda w: abs(ball.x - w.x))
        if self.owner is None or abs(ball.x - near.x) + 24 < abs(ball.x - self.owner.x):
            self.owner = near                           # el balón no cambia de dueño por un píxel
        for who, other in ((a, b), (b, a)):
            if not who.on_ground:
                continue
            side = -1 if who.x < other.x else 1
            if abs(ball.x - who.x) > 9 and who.flip != (ball.x < who.x) and self.age - self.looked.get(who, -1) > .5 and who.pose != 'chuta':
                who.flip, self.looked[who] = ball.x < who.x, self.age
            lo, hi = who.support[0] + 10, who.support[1] - 10
            mine = who is self.owner and abs(ball.y - who.y) < 60
            who.speed = 2.1
            who.target = min(max(ball.x + side * 8 if mine else other.x + side * 120, lo), hi)
            if who.pose == 'chuta':                     # mientras chuta, quieto en el sitio
                who.target = None
                if self.beat <= 0:
                    who.pose = 'quieto'
            if mine and self.beat <= 0 and abs(ball.x - who.x) < 24 and abs(ball.y - who.y) < 34:
                self.turn += 1
                who.pose, self.beat = 'chuta', .45
                if self.turn % 4 == 0:
                    self.show(who)
                    return
                push = max(110, min(250, abs(other.x - who.x) * 1.35))
                ball.vx, ball.vy = -side * push * self.life.rng.uniform(.9, 1.15), -self.life.rng.uniform(250, 430)
                if self.turn % 5 == 0:
                    other.say(self.life.rng.choice(('¡Pásala!', '¡Qué golazo!', '¡Esa era mía!', '¡Toma toque!')), 1.5)
        if ball.y > max(a.y, b.y) + 40 and self.age > 4:
            if self.life.rng.random() < .65 and self.age < 35:
                self.life.rng.choice((a, b)).say(self.life.rng.choice(('¡Voy a por él!', '¡Al suelo!', '¡Que se escapa!')), 1.6)
                self.mode, self.clock = 'busca', 0.0
            else:
                a.say('Se ha caído…', 2)
                self.end()

    def busca(self, dt):
        """Los dos van adonde esté el balón: a la otra pantalla o a otro borde."""
        ball = self.ball
        if self.clock > 16:
            self.end()
            return
        place = ball.floor if ball.area and abs(ball.vx) < 70 else None
        there = 0
        for i, who in enumerate(self.cast):
            if who.area != ball.area:
                if who.on_ground and not who.trek:
                    who.to, who.target, who.trek = ball.area, None, 1 if ball.area[0] + ball.area[2] / 2 > who.area[0] + who.area[2] / 2 else -1
            elif who.on_ground and place:
                if abs(who.y - place[2]) < 4 and place[0] - 6 <= who.x <= place[1] + 6:
                    there += 1
                    who.target, who.speed = min(max(ball.x + (-55 if i else 55), place[0] + 10), place[1] - 10), 2.2
                else:
                    who.fly(min(max(ball.x + (-55 if i else 55), place[0] + 10), place[1] - 10), place)
        if there == len(self.cast):
            self.mode, self.owner = 'juego', None

    # ----- el número -----
    def show(self, who):
        """Unos toques y chilena, o chilena directa."""
        self.star, self.count, self.goal = who, 0, self.life.rng.choice((0, 3, 4, 6))
        for other in self.cast:
            if other is not who:
                other.pose, other.target = 'espera', None
        if self.goal:
            self.mode = 'toques'
            self.touch()
        else:
            self.lob()

    def touch(self):
        star, ball = self.star, self.ball
        ball.x, ball.y = star.x + (-7 if star.flip else 7), min(ball.y, star.y - 16)
        ball.vx, ball.vy, star.pose, star.target, self.beat = 0.0, -self.life.rng.uniform(270, 350), 'chuta', None, .22
        self.count += 1
        star.say(str(self.count), .6)

    def toques(self, dt):
        star, ball = self.star, self.ball
        if not star.on_ground:
            self.mode = 'juego'
            return
        if self.beat <= 0:
            star.pose = 'quieto'
        if ball.vy > 0 and ball.y >= star.y - 20:
            if self.count < self.goal:
                self.touch()
            else:
                self.lob()

    def lob(self):
        """La levanta recta; medio segundo largo después salta de espaldas a la portería."""
        star, ball, life = self.star, self.ball, self.life
        mates = [w for w in self.cast if w is not star]
        self.side = (1 if mates[0].x > star.x else -1) if mates else life.rng.choice((-1, 1))
        exits = [s for s in (-1, 1) if life.neighbor(star.area, s)]
        self.far = bool(exits) and life.rng.random() < .65
        if self.far:
            self.side = life.rng.choice(exits)
        ball.x, ball.y, ball.vx, ball.vy = star.x, star.y - 14, 0.0, -590.0
        star.pose, star.target, star.flip = 'chuta', None, self.side > 0
        self.mode, self.clock, self.count = 'chilena', 0.0, 0
        for w in mates:
            w.flip = star.x < w.x

    def chilena(self, dt):
        star, ball, life = self.star, self.ball, self.life
        if self.count == 0 and self.clock >= .8:
            if not star.on_ground:
                self.mode = 'juego'
                return
            self.count = 1
            star.stunt('chilena', 0, -480)
        elif self.count == 1 and self.clock >= 1.08:
            self.count = 2
            ball.x, ball.y = star.x + self.side * 6, star.y - 46
            if self.far:
                edge = star.area[0] + star.area[2] if self.side > 0 else star.area[0]
                time = max(.55, abs(edge - ball.x) / 1500)
                ball.vx, ball.vy, ball.through = self.side * (abs(edge - ball.x) + 40) / time, max(-620, -470 * time), True
            else:
                mate = next((w for w in self.cast if w is not star), None)
                gap = max(60, min(420, abs(mate.x - star.x))) if mate else 260
                ball.vx, ball.vy = self.side * gap / .75, -170
            star.say(life.rng.choice(('¡CHILENAAA!', '¡De chilena!', '¡Toma ya!')), 2)
            for w in self.cast:
                if w is not star:
                    w.pose = 'rie'
        elif self.count == 2 and self.clock > 2.1 and star.on_ground:
            star.pose = 'rie'
            self.done()

    def done(self):
        self.mode, self.owner, self.beat = 'juego', None, .3
        for w in self.cast:
            w.pose = 'quieto'

    def end(self):
        super().end()
        if getattr(self, 'ball', None):
            self.ball.life = min(self.ball.life, 9)     # el balón se queda un rato por ahí


class Juggle(Football):
    """Uno solo con el balón: cuenta toques y remata."""
    kind, limit = 'toques', 24

    def play(self, dt):
        who = self.cast[0]
        if not self.turn:
            self.throw_in(who, who.x)
            self.star, self.count, self.goal, self.mode = who, 0, self.life.rng.randint(4, 9), 'toques'
            who.say('Mirad esto.', 1.2)
            return
        if self.ball.life <= 0 or self.ball not in self.life.props or self.mode == 'juego':
            self.end()
            return
        self.clock += dt
        getattr(self, self.mode)(dt)

    def done(self):
        self.end()
        self.cast[0].say(self.life.rng.choice(('¿Lo habéis visto?', 'Y sin calentar.', 'Fácil.')), 2)


class Stunts(Scene):
    """A ver quién la hace más difícil."""
    kind, limit = 'trucos', 22
    LINES = ('¿Sabes hacer esto?', 'Bah. Mira.', '¡Pues doble!', '¡Y ahora, los dos!')

    def play(self, dt):
        a, b = self.cast[:2]
        if not self.turn:
            if self.gather(96):
                self.turn, self.beat = 1, .3
            return
        if self.beat > 0 or not (a.on_ground and b.on_ground):
            return
        if self.turn > 8:
            self.end()
            return
        who, other = (a, b) if self.turn in (1, 2, 5, 6) else (b, a)
        a.flip, b.flip = b.x < a.x, a.x < b.x
        if self.turn % 2:                               # lo anuncia…
            who.say(self.LINES[self.turn // 2], 1.1)
            who.pose, other.pose, self.beat = 'habla', 'escucha', 1.1
        elif self.turn == 8:                            # …y lo hace
            a.stunt('doble', 0, -600)
            b.stunt('doble', 0, -600)
            a.pose = b.pose = 'choca'
            self.beat = 2.4
        else:
            who.stunt('doble' if self.turn == 6 else 'voltereta', 0, -600 if self.turn == 6 else -480)
            who.pose, other.pose, self.beat = 'saluda2', 'rie', 1.7
        self.turn += 1


class Hide(Scene):
    """El escondite: uno cuenta y los demás se meten detrás de tus ventanas."""
    kind, limit = 'escondite', 60

    def __init__(self, life, cast, spots):
        super().__init__(life, cast)
        self.seek, self.hidden = self.cast[0], {}
        spots = life.rng.sample(spots, len(spots))
        self.where = dict(zip(self.cast[1:], spots))
        self.decoys = spots[len(self.cast) - 1:][:2]
        self.route, self.now, self.phase = [], None, 'cuenta'

    @staticmethod
    def spots(places, walls):
        """[(x, borde o canto, lado)]: huecos tras el borde de arriba y tras los lados."""
        found = []
        for p in places:
            if p[3] >= 0 and p[1] - p[0] > 110:
                n = min(4, int((p[1] - p[0]) // 130) or 1)
                found += [(p[0] + (i + .5) * (p[1] - p[0]) / n, p, 0) for i in range(n)]
        return found + [(w[0], w, w[3]) for w in walls]

    def play(self, dt):
        rng, seek = self.life.rng, self.seek
        for who, (x, place, side) in self.where.items():
            if who in self.hidden:
                continue
            if who.state == 'pared' and not any(abs(w[0] - who.x) < 12 and w[3] == who.wall and w[1] - 20 <= who.y - 28 <= w[2] + 20 for w in self.life.walls_of(who.area)):
                who.pop()                               # le han movido la ventana
                who.say('¡Eh, que me ves!', 1.8)
            who.pose = 'asoma'
            who.low = .44 if (self.age * .45 + len(who.name) * .37) % 1 < .32 and self.phase != 'cuenta' else 1.0
        if self.phase == 'cuenta':
            seek.pose = 'cuenta'
            if self.beat <= 0:
                if self.turn == 0:
                    seek.say('¡Al escondite! Cuento yo.', 1.5)
                elif self.turn <= 5:
                    seek.say(f'{self.turn}…', .7)
                else:
                    seek.say('¡Ya voy!', 1.2)
                    self.phase = 'busca'
                    real = list(self.where)
                    rng.shuffle(real)
                    self.route = [(None, d) for d in self.decoys[:1]] + [(w, self.where[w]) for w in real[:1]] + [(None, d) for d in self.decoys[1:]] + [(w, self.where[w]) for w in real[1:]]
                if self.turn == 1:
                    for who, (x, place, side) in self.where.items():
                        if side:
                            who.fly(x, (x, x, rng.uniform(place[1] + 10, place[2] - 10) + 28, place[4]), side)
                        else:
                            who.fly(x, place)
                self.beat = 1.5 if self.turn == 0 else .8
                self.turn += 1
            return
        if self.beat > 0 or not seek.on_ground:
            return
        if self.now is None:
            if not self.route:
                for w in self.cast:
                    w.pose = 'rie'
                self.phase, self.beat = 'fin', 2.0
                self.now = ()
                return
            self.now = self.route.pop(0)
            x, place, side = self.now[1]
            if self.now[0] is not None:
                x = self.now[0].x
            if side:                                    # se asoma desde lo alto de esa ventana; si no hay, desde el suelo
                tops = [p for p in self.life.places_of(seek.area) if p[3] in (place[4], -1)]
                place = max(tops, key=lambda p: p[3], default=None)
            if place is None:
                self.now = None
                return
            seek.fly(min(max(x + rng.choice((-42, 42)), place[0] + 12), place[1] - 12), place)
            seek.pose, self.beat = 'mira', 1.5
            seek.say(rng.choice(('¿Dónde estáis?', 'Mmm…', 'Te huelo desde aquí.', 'A ver por aquí…')), 1.6)
        elif self.phase == 'fin':
            self.end()
        else:
            who = self.now[0]
            if who is None:
                seek.say(rng.choice(('Aquí no hay nadie.', 'Nada…', 'Juraría que…')), 1.4)
                rest = [w for w in self.where if w not in self.hidden]
                if rest:
                    rng.choice(rest).say('Ji, ji.', 1.3)
            else:
                self.hidden[who] = True
                who.pop()
                who.pose, who.low = 'rie', 0.0
                seek.flip = who.x < seek.x
                seek.pose = 'saluda2'
                seek.say(rng.choice(('¡Te pillé!', '¡Por Nimbo!', '¡Visto!')), 1.6)
                who.say(rng.choice(('¡Jo!', '¡Has mirado!', 'Era buen sitio.')), 1.8)
            self.now, self.beat = None, 1.6

    def end(self):
        for who in self.cast:
            who.low = 0.0
            who.pop()
        super().end()


class Snowfight(Scene):
    kind, limit = 'nieve', 20

    def play(self, dt):
        a, b = self.cast[:2]
        if not self.turn:
            if self.gather(150):
                self.turn = 1
                a.say('¡Guerra!', 1.2)
            return
        for ball in [p for p in self.life.props if p.kind == 'bola' and p.target in self.cast]:
            who = ball.target
            if abs(ball.x - who.x) < 15 and who.y - 52 < ball.y < who.y:
                ball.life = 0
                who.hit = .7
                if self.life.rng.random() < .35:
                    who.say(self.life.rng.choice(('¡Fría!', '¡En toda la cara!', '¡Me las pagarás!')), 1.4)
        if self.beat <= 0:
            who, other = (a, b) if self.turn % 2 else (b, a)
            who.flip, other.flip = other.x < who.x, who.x < other.x
            if who.on_ground and other.on_ground:
                who.pose, other.pose = 'tira', 'quieto'
                time, gap = .62, other.x - who.x
                self.life.props.append(Prop('bola', who.x, who.y - 34, gap / time + self.life.rng.uniform(-14, 14), -.5 * 900 * time + (other.y - who.y + 4) / time, 1.2, other))
                self.turn += 1
            self.beat = self.life.rng.uniform(.6, 1.1)
            if self.turn > 14:
                a.pose = b.pose = 'rie'
                self.end()


class Campfire(Scene):
    kind, limit = 'hoguera', 32

    def play(self, dt):
        a, b = self.cast[:2]
        if not self.turn:
            if self.gather(84):
                self.turn = 1
                self.fire = Prop('hoguera', (a.x + b.x) / 2, a.y, life=27)
                self.life.props.append(self.fire)
                self.lines = self.life.lines(self.cast)
            return
        a.flip, b.flip = b.x < a.x, a.x < b.x
        a.target = b.target = None
        a.pose = b.pose = 'sienta'
        if self.beat <= 0 and self.turn <= len(self.lines):
            text = self.lines[self.turn - 1]
            (a if self.turn % 2 else b).say(text, 2.2 + len(text) * .05)
            self.turn, self.beat = self.turn + 1, 3.4 + len(text) * .05
        if self.fire.life <= 0 or abs(self.fire.y - a.y) > 6:
            self.end()

    def end(self):
        super().end()
        if getattr(self, 'fire', None):
            self.fire.life = 0


class Gift(Scene):
    kind, limit = 'regalo', 18

    def play(self, dt):
        a, b = self.cast[:2]
        if not self.turn:
            a.holding = True
            if self.gather(52):
                self.turn, self.beat = 1, 1.9
                a.say('Esto es para ti.', 1.8)
            return
        if self.beat > 0:
            return
        if self.turn == 1:
            a.holding, self.turn, self.beat = False, 2, 2.0
            self.box = Prop('regalo', (a.x + b.x) / 2, a.y, life=2)
            self.life.props.append(self.box)
            b.pose = 'rie'
            b.say(self.life.rng.choice(('¡Oh! ¿Qué será?', '¡No tenías que molestarte!')), 1.9)
        elif self.turn == 2:
            self.turn, self.beat = 3, 2.2
            b.say(self.life.rng.choice(('¡Un tornillo dorado!', '¡Una bufanda de píxeles!', '¡Medio giga de RAM!', '¡Otro calcetín!')), 2.1)
            a.pose = b.pose = 'choca'
        else:
            self.end()

    def end(self):
        for who in self.cast:
            who.holding = False
        super().end()


class Dance(Scene):
    """Todos los que puedan, en su sitio, mientras suene la música."""
    kind, limit = 'baile', 14

    def play(self, dt):
        for i, who in enumerate(self.cast):
            who.pose, who.phase = 'baila', i
            if self.beat <= 0:
                who.flip = not who.flip
                if self.life.rng.random() < .25 and who.on_ground:
                    who.hop(0)
        if self.beat <= 0:
            self.beat = 1.0
        if not self.life.mood.get('musica'):
            self.end()


class Race(Scene):
    """El Gran Premio: del borde izquierdo al derecho por el suelo de la pantalla. Todos con las mismas opciones."""
    kind, limit = 'carrera', 60

    def __init__(self, life, cast, area, done):
        super().__init__(life, cast)
        self.area, self.done, self.podium, self.phase, self.beat = area, done, [], 'llegan', 0.0
        self.floor = (area[0], area[0] + area[2], area[1] + area[3], -1)
        self.run = {w: 0.0 for w in cast}
        self.slip = {w: 0.0 for w in cast}

    def play(self, dt):
        gate = {w: self.area[0] + 50 + i * 34 for i, w in enumerate(self.cast)}
        long = self.area[2] - 100 - 34 * len(self.cast)
        if self.phase == 'llegan':
            for w in self.cast:
                if w.on_ground and abs(w.y - self.floor[2]) > 4:
                    w.fly(gate[w], self.floor)
                elif w.on_ground:
                    w.target, w.speed, w.pose = gate[w], 2.2, 'espera'
            if all(w.on_ground and abs(w.y - self.floor[2]) < 4 and abs(w.x - gate[w]) < 6 for w in self.cast):
                self.phase, self.beat, self.turn = 'cuenta', 0, 3
        elif self.phase == 'cuenta':
            for w in self.cast:
                w.flip = False
            if self.beat <= 0:
                if self.turn:
                    self.cast[len(self.cast) // 2].say(f'{self.turn}…', .8)
                    self.turn, self.beat = self.turn - 1, .9
                else:
                    self.cast[len(self.cast) // 2].say('¡YA!', 1)
                    self.phase = 'corren'
        elif self.phase == 'corren':
            for w in self.cast:
                if w in self.podium or not w.on_ground:
                    continue
                self.slip[w] -= dt
                if self.slip[w] <= 0:
                    self.slip[w], w.speed = self.life.rng.uniform(.5, 1.1), self.life.rng.uniform(2.0, 4.4)
                    roll = self.life.rng.random()
                    if roll < .07:
                        w.speed, w.pose, w.target, self.slip[w] = 0, 'mareado', None, .8
                        if self.life.rng.random() < .5:
                            w.say(self.life.rng.choice(('¡Ay!', '¿Quién ha puesto eso ahí?')), .9)
                        continue
                    if roll > .95:
                        w.speed = 5.4
                        w.say('¡Turbo!', .8)
                if w.speed:
                    w.target = gate[w] + long
                self.run[w] = (w.x - gate[w]) / long
                if self.run[w] >= .993:
                    self.podium.append(w)
                    w.target, w.pose = None, 'rie' if len(self.podium) == 1 else 'espera'
                    if len(self.podium) == 1:
                        w.say('¡CAMPEÓN!', 4)
            if len(self.podium) == len(self.cast):
                self.phase, self.beat = 'podio', 3.5
        elif self.beat <= 0:
            self.end()

    def end(self):
        if not self.over:
            self.done([w.name for w in self.podium] if len(self.podium) == len(self.cast) else [])
        super().end()


class Life:
    """Quién se junta con quién, y cuándo. mood: musica, lluvia, nieve, noche, navidad, trabajo."""

    def __init__(self, rng=random):
        self.rng, self.mood, self.props, self.scenes, self.wait, self.told, self.log = rng, {}, [], [], 3.0, [], []
        self.areas, self.walls_of, self.places_of = [], lambda area: [], lambda area: []

    def neighbor(self, area, side):
        """La pantalla libre más cercana hacia ese lado, si la hay."""
        middle = area[0] + area[2] / 2
        near = [a for a in self.areas if a != area and (a[0] + a[2] / 2 - middle) * side > 200]
        return min(near, key=lambda a: abs(a[0] + a[2] / 2 - middle), default=None)

    def lines(self, cast):
        """Una charla que venga a cuento y que no hayan tenido hace poco."""
        topics = [t for t in ('trabajo', 'musica', 'noche', 'lluvia', 'nieve', 'navidad') if self.mood.get(t)]
        pool = [c for t in topics for c in CHATS[t]] if topics and self.rng.random() < .5 else CHATS['siempre']
        fresh = [c for c in pool if c not in self.told] or list(pool)
        chat = self.rng.choice(fresh)
        self.told = (self.told + [chat])[-10:]
        return chat

    def start(self, scene):
        self.scenes.append(scene)
        self.log.append(scene.kind)
        del self.log[:-40]
        return scene

    def free(self, people):
        return [w for w in people if w.scene is None and not w.trek and w.on_ground and w.goal is None and not w.leaving and w.state not in ('duerme', 'mareado', 'saluda')]

    def games(self, a, b):
        """Escenas posibles para estos dos, con su peso."""
        room = b.support[1] - b.support[0]
        found = [(Chat, 5)]
        if room > 260:
            found += [(Chase, 2), (Football, 3), (Stunts, 2)]
        if room > 320 and (self.mood.get('nieve') or self.mood.get('navidad')):
            found.append((Snowfight, 3 if self.mood.get('nieve') else 1.5))
        if room > 150 and self.mood.get('noche'):
            found.append((Campfire, 2.5))
        if room > 90 and self.mood.get('navidad'):
            found.append((Gift, 1.5))
        return found

    def visitors(self, people, box, area):
        """Se ha abierto una ventana: el más cercano va a curiosear."""
        free = [w for w in self.free(people) if area == w.area]
        if free and box:
            who = min(free, key=lambda w: abs(w.x - box[0] - box[2] / 2))
            who.curious = (box[0], box[1], box[2])

    def startle(self, victim, people):
        """Alguien ha salido volando: los demás lo miran."""
        for who in people:
            if who is not victim and who.on_ground and who.scene is None and who.state != 'duerme' and who.area == victim.area:
                who.state, who.left, who.flip = 'mira', 2.2, victim.x < who.x
                if self.rng.random() < .6:
                    who.say(self.rng.choice(('¡Ahí va!', '¿Pero adónde vas?', '¡Uuuh!', '¡Buen vuelo!')), 1.8)

    def step(self, dt, people, places_of):
        self.places_of = places_of
        for scene in list(self.scenes):
            if any(w not in people for w in scene.cast):
                scene.end()
            if not scene.over:
                scene.step(dt)
            if scene.over:
                self.scenes.remove(scene)
                self.wait = self.rng.uniform(4, 11)
        for prop in list(self.props):
            if prop.area is None:
                prop.area = min((w.area for w in people), key=lambda a: abs(a[0] + a[2] / 2 - prop.x), default=None)
            area = prop.area
            if area:
                prop.step(dt, places_of(area), area)
                if prop.through and not area[0] <= prop.x <= area[0] + area[2]:
                    side = 1 if prop.x > area[0] else -1
                    there, prop.through = self.neighbor(area, side), False
                    if there:                           # entra por el borde contrario, a la misma altura
                        prop.area, prop.floor = there, None
                        prop.x = there[0] + 16 if side > 0 else there[0] + there[2] - 16
                        prop.y = there[1] + min(max(prop.y - area[1], 40), there[3] - 60)
                        prop.vx = side * min(abs(prop.vx) * .4, 420)
                        area = there
            if prop.life <= 0 or not area or prop.y > area[1] + area[3] + 60:
                self.props.remove(prop)
        for who in people:
            if who.curious and who.scene is None and who.on_ground:
                x, y, w = who.curious
                ledge = min((p for p in places_of(who.area) if p[3] >= 0 and abs(p[2] - y) < 6 and p[0] < x + w and p[1] > x), key=lambda p: abs(p[0] - x), default=None)
                who.curious = None
                if ledge and ledge[1] - ledge[0] > SIZE:
                    who.fly(self.rng.uniform(ledge[0] + 20, ledge[1] - 20), ledge)
                    who.say(self.rng.choice(('¡Ventana nueva!', 'A ver qué has abierto.', '¡Me la pido!')), 2.4)
        self.wait -= dt
        if self.wait > 0 or len(self.scenes) >= 2:
            return
        free = self.free(people)
        if self.mood.get('musica') and free and not any(s.kind == 'baile' for s in self.scenes) and self.rng.random() < .55:
            self.start(Dance(self, free))
            self.wait = 6
            return
        pairs = [(a, b) for a in free for b in free if a is not b and a.area == b.area]
        if free and 'toques' not in self.log[-3:] and self.rng.random() < (.12 if pairs else .06):
            star = self.rng.choice(free)
            if star.support[1] - star.support[0] > 200:
                self.start(Juggle(self, [star]))
                self.wait = self.rng.uniform(3, 7)
                return
        if not pairs:
            self.wait = 2
            return
        a, b = self.rng.choice(pairs)
        crew = [w for w in free if w.area == a.area][:3]
        spots = Hide.spots(places_of(a.area), self.walls_of(a.area))
        if len(spots) >= len(crew) and self.rng.random() < (.05 if 'escondite' in self.log[-3:] else .2):
            self.start(Hide(self, self.rng.sample(crew, len(crew)), spots))
            self.wait = self.rng.uniform(4, 8)
            return
        options = self.games(a, b)
        # Lo que acaban de hacer pesa menos, para que no se repitan.
        weights = [w * (.25 if kind.kind in self.log[-2:] else 1) for kind, w in options]
        self.start(self.rng.choices([k for k, _ in options], weights)[0](self, (a, b)))
        self.wait = self.rng.uniform(3, 7)
