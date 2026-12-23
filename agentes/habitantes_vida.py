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
        if not area[0] + 14 <= self.x <= area[0] + area[2] - 14:
            self.x, self.vx = min(max(self.x, area[0] + 14), area[0] + area[2] - 14), -self.vx * .7
        hit = min((p for p in places if p[0] - 4 <= self.x <= p[1] + 4 and before - 2 <= p[2] <= self.y), key=lambda p: p[2], default=None)
        if hit and self.vy > 0:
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
    kind, limit = 'balon', 24

    def play(self, dt):
        a, b = self.cast[:2]
        if not self.turn:
            if self.gather(110):
                self.turn = 1
                self.ball = Prop('balon', a.x + (20 if b.x > a.x else -20), a.y - 60, life=25)
                self.life.props.append(self.ball)
                a.say('¡Mira qué balón!', 1.6)
            return
        ball = self.ball
        if ball.life <= 0 or ball not in self.life.props:
            self.end()
            return
        for who, other in ((a, b), (b, a)):
            if not who.on_ground:
                continue
            side = -1 if who.x < other.x else 1
            who.flip = ball.x < who.x
            lo, hi = who.support[0] + 10, who.support[1] - 10
            mine = abs(ball.x - who.x) < abs(ball.x - other.x) and abs(ball.y - who.y) < 60
            who.speed = 2.1
            who.target = min(max(ball.x + side * 8 if mine else other.x + side * 120, lo), hi)
            if mine and self.beat <= 0 and abs(ball.x - who.x) < 24 and abs(ball.y - who.y) < 34:
                push = max(110, min(250, abs(other.x - who.x) * 1.35))
                ball.vx, ball.vy = -side * push * self.life.rng.uniform(.9, 1.15), -self.life.rng.uniform(250, 430)
                who.pose, self.beat = 'chuta', .45
                self.turn += 1
                if self.turn % 5 == 0:
                    other.say(self.life.rng.choice(('¡Pásala!', '¡Qué golazo!', '¡Esa era mía!', '¡Toma toque!')), 1.5)
        if ball.y > max(a.y, b.y) + 40 and self.age > 4:
            a.say('Se ha caído…', 2)
            self.end()

    def end(self):
        super().end()
        if getattr(self, 'ball', None):
            self.ball.life = min(self.ball.life, 9)     # el balón se queda un rato por ahí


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
            found += [(Chase, 2), (Football, 2.5)]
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
        for scene in list(self.scenes):
            if any(w not in people for w in scene.cast):
                scene.end()
            if not scene.over:
                scene.step(dt)
            if scene.over:
                self.scenes.remove(scene)
                self.wait = self.rng.uniform(4, 11)
        for prop in list(self.props):
            area = min((w.area for w in people), key=lambda a: abs(a[0] + a[2] / 2 - prop.x), default=None)
            if area:
                prop.step(dt, places_of(area), area)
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
        if not pairs:
            self.wait = 2
            return
        a, b = self.rng.choice(pairs)
        options = self.games(a, b)
        # Lo que acaban de hacer pesa menos, para que no se repitan.
        weights = [w * (.25 if kind.kind in self.log[-2:] else 1) for kind, w in options]
        self.start(self.rng.choices([k for k, _ in options], weights)[0](self, (a, b)))
        self.wait = self.rng.uniform(3, 7)
