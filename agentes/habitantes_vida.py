"""La vida social de los habitantes: se buscan, charlan, juegan, bailan y reaccionan. Pura lógica, sin dibujo.

Una escena junta a dos o más vecinos. Mientras dura, ella decide adónde va cada uno y qué postura tiene.
"""
import math
import random

import habitantes_musica as musica
from habitantes_mundo import SIZE

# Cada charla alterna: empieza el que se acerca.
CHATS = {
    'siempre': (
        ('¿Has visto cuántas pestañas?', 'He contado hasta veinte y me he mareado.'), ('Me gusta esta ventana.', 'Tiene buenas vistas.', 'Y calefacción, si abre un vídeo.'),
        ('¿Tú crees que nos ve?', 'Disimula. Camina normal.'), ('Ayer me caí de una ventana.', '¿Te hiciste daño?', 'Solo en el orgullo.'),
        ('¿Qué hay debajo del escritorio?', 'Más escritorio.'), ('Echo de menos la ciudad.', 'Si acabamos de salir.'), ('Te apuesto a que llego antes al borde.', 'El borde no se va a mover.', 'Eso dices tú.'),
        ('¿Cuánta memoria gastas?', 'Eso no se pregunta.'), ('He encontrado un píxel suelto.', 'Déjalo donde estaba.'), ('¿Hacemos algo?', 'Ya estamos haciendo algo.', 'Es verdad.'),
        ('Ese icono me ha mirado.', 'Es un icono.', 'Me ha mirado.'), ('¿Sabes silbar?', 'Con este cuerpo, no.'), ('Hoy no se ha caído nada.', '¡No lo digas en alto!'),
        ('¿Vamos a la ventana de arriba?', 'Tengo vértigo.', 'Vives en un borde.'),
        ('¿Tú sueñas?', 'Con escritorios más grandes.'), ('Me pica un píxel.', 'No te rasques, que se corre.'), ('¿Quién mueve el cursor?', 'El de siempre. No preguntes.'),
        ('Hoy va rápido todo.', 'Habrá cerrado el navegador.'), ('¿Jugamos al balón?', 'Como se caiga por el borde, lo buscas tú.'), ('Qué calentito está el procesador.', 'No te acerques tanto.'),
        ('¿Cuántos somos hoy?', 'Los de siempre y el nuevo.'), ('Ese de ahí no habla.', 'Es tímido. O es un icono.'), ('Tengo sueño.', 'Pues duerme, yo vigilo.'),
        ('¿Y si saltamos al móvil?', 'Otro día, que estoy a gusto.'), ('Me he perdido.', 'Si no te has movido.'),
        ('¿Qué haces?', 'Hackeando la nevera.', '¿Para qué?', 'Para que haga hielo con estilo.'), ('Mi código compila.', 'No me lo creo.', 'Yo tampoco.'),
        ('He entrenado un modelo.', '¿Y qué predice?', 'Que vas a preguntar eso.'), ('Tengo un bug.', '¿Lo has apagado y encendido?', 'Eres un genio.'),
        ('Mira este dashboard.', 'Son todo líneas subiendo.', 'Es arte.'), ('¿Esto es seguro?', 'La contraseña es 1234.', 'Me retiro.'),
        ('¿Programas o hackeas?', 'Depende de si funciona.'), ('He metido una IA en la tostada.', '¿Y tuesta mejor?', 'No, pero opina.'),
        ('Pon un print ahí.', 'Ya hay cuarenta.', 'Pues uno más.'), ('Los datos dicen que no.', 'Pues cambia los datos.', 'Eso no se dice en alto.'),
        ('Estoy dentro.', '¿Dentro de qué?', 'De la duda, sobre todo.'), ('Deploy en viernes.', 'Qué valiente.', 'Qué inconsciente, dirás.')),
    'trabajo': (('Hay obra en la ciudad.', 'Se oyen los martillos desde aquí.'), ('¿No deberíamos ayudar?', 'Ya vigilamos nosotros.'), ('Van muy concentrados.', 'Chsss.')),
    'musica': (('¡Temazo!', '¡Súbelo!'), ('Esta me la sé.', 'No tiene letra.', 'Por eso.')),
    'noche': (('Qué tarde se ha hecho.', 'Y él sigue ahí.'), ('¿No duerme nunca?', 'Eso mismo dice de nosotros.')),
    'lluvia': (('Está lloviendo fuera.', 'Menos mal que vivimos dentro.'), ('¿Compartimos paraguas?', 'Si lo llevas tú.')),
    'nieve': (('¡Está nevando!', '¡Guerra de bolas!'),),
    'navidad': (('¿Qué has pedido?', 'Un núcleo más.'), ('Te queda bien el gorro.', 'Pica un poco.'), ('¡Felices fiestas!', '¡Y próspera RAM nueva!'))}
ALONE = {'pesca': ('¿Pican?', 'Chsss… que se asustan los peces.', 'Hoy no es mi día.', 'Uno más y lo dejo.'),
         'lee': ('Está interesante.', 'No me cuentes el final.', 'Un capítulo más.', '¿Esto quién lo escribe?'),
         'mareado': ('Todo me da vueltas…', 'Necesito tierra firme.', 'No vuelvo a dar volteretas.'),
         'mira': ('Desde aquí se ve todo.', '¿Qué será aquello?', 'Vaya vistas.', 'Me quedaría a vivir aquí.'),
         'teclea': ('sudo hazme un café', 'Compila a la primera… sospechoso.', 'ACCESS GRANTED 😎', 'Esto lo arreglo con un print.', 'Son 200 líneas, no lo leas.',
                    '¿Quién ha dejado un TODO de 2019?', 'Estoy dentro.', 'git push --force y a correr.', 'El bug no era mío, era del universo.', 'Entreno un modelito.',
                    'Funciona y no sé por qué.', 'Rm -rf no, que me conozco.', 'Un fine-tuning rapidito.', 'Hola mundo, otra vez.'),
         'analiza': ('Los datos no mienten… casi nunca.', 'Esto es una correlación, no causa.', 'El pico de las 3am da miedo.', 'Necesito más muestras.', 'La IA dice que sí.',
                     'Esto sube como la espuma.', '¿Y si lo miro en log?', 'Dashboard nuevo, ¿quién da más?', 'El churn está feo hoy.', 'Dame un KPI y moveré el mundo.',
                     'Promedio engañoso, ojo.', 'Esto lo explico con una gráfica.')}


class Prop:
    """Un objeto del escenario: balón, bola de nieve, hoguera o regalo."""
    WIDTH = {'balon': 26, 'bola': 14, 'hoguera': 44, 'regalo': 28, 'casa': 210, 'ovni': 128, 'trineo': 168, 'porteria': 84, 'mesa': 76}

    def __init__(self, kind, x, y, vx=0.0, vy=0.0, life=30.0, target=None):
        self.kind, self.x, self.y, self.vx, self.vy, self.life, self.target, self.turn = kind, x, y, vx, vy, life, target, 0.0
        self.level, self.lit, self.flat, self.beam, self.falls = 0, False, False, 0.0, False      # casa: nivel y luz; flat: solo el suelo; ovni: luz
        self.eroded = 0.0                                                                          # casa: desgaste 0..1
        self.area, self.floor, self.through = None, None, False      # through: puede salir por el lado hacia otra pantalla

    @property
    def moving(self):
        return self.kind in ('ovni', 'trineo') or self.falls or self.kind in ('balon', 'bola') and abs(self.vx) + abs(self.vy) > 4

    def step(self, dt, places, area):
        self.life -= dt
        if self.kind in ('ovni', 'trineo'):
            self.x += self.vx * dt
            self.y += self.vy * dt
            return
        if self.falls:                                 # un regalo que cae del cielo, con paracaídas imaginario
            old, self.y = self.y, self.y + 150 * dt
            land = min((p for p in places if p[0] <= self.x <= p[1] and old - 1 <= p[2] <= self.y), key=lambda p: p[2], default=None)
            if land:
                self.y, self.falls, self.life = land[2], False, 12
            return
        if self.kind not in ('balon', 'bola'):
            return
        if self.flat:
            places = [p for p in places if p[3] < 0]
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
        self.looked, self.shot, self.score, self.overheads = {}, None, {w.name: 0 for w in self.cast}, {}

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
        if self.shot:
            who, other, side = self.shot
            if (ball.x - other.x) * -side > 22 and abs(ball.y - other.y) < 80:      # le ha pasado: gol
                self.shot = None
                self.goal_by(who, 1)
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
                ball.vx, ball.vy = -side * push * self.life.rng.uniform(.9, 1.35), -self.life.rng.uniform(250, 430)
                self.shot = (who, other, side)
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

    def goal_by(self, who, points):
        self.score[who.name] = self.score.get(who.name, 0) + points
        if points == 1:
            who.say(self.life.rng.choice(('¡GOL!', '¡Golazo!', '¡Goool!')), 1.4)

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
            self.count, self.shot = 2, None
            self.overheads[star.name] = self.overheads.get(star.name, 0) + 1
            self.goal_by(star, 2)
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
        if not self.over and len(self.score) == 2 and '' not in self.score:
            self.life.on_match(self.score, self.overheads)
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
                seek.say(rng.choice(('¡Te pillé!', '¡Por Ágora!', '¡Visto!')), 1.6)
                who.say(rng.choice(('¡Jo!', '¡Has mirado!', 'Era buen sitio.')), 1.8)
            self.now, self.beat = None, 1.6

    def end(self):
        for who in self.cast:
            who.low = 0.0
            who.pop()
        super().end()


class Versus(Football):
    """Tú contra uno de ellos, en el suelo de la pantalla y a tres goles. Tú atacas hacia la derecha."""
    kind, limit, slack = 'pachanga', 300, 14

    def play(self, dt):
        you, rival = self.cast
        area, life = you.area, self.life
        floor = area[1] + area[3]
        if not self.turn:
            for w, x in ((you, area[0] + area[2] * .35), (rival, area[0] + area[2] * .65)):
                if w.on_ground and abs(w.y - floor) > 4:
                    w.fly(x, (area[0], area[0] + area[2], floor, -1))
            if all(w.on_ground and abs(w.y - floor) < 4 for w in self.cast):
                self.turn, self.score = 1, {'Tú': 0, rival.name: 0}
                self.posts = [Prop('porteria', area[0] + 42, floor, life=self.limit), Prop('porteria', area[0] + area[2] - 42, floor, life=self.limit)]
                self.posts[1].lit = True                # mira al otro lado
                life.props += self.posts
                self.serve()
                rival.say('A tres goles. ¡Tú atacas a la derecha!', 3)
            return
        if you.area != area or rival.area != area or you.pilot is None:
            self.end()
            return
        ball = self.ball
        if self.beat > 0 and self.mode == 'gol':
            return
        if self.mode == 'gol':
            if max(self.score.values()) >= 3:
                self.end()
                return
            self.serve()
        inside = 26 if ball.x < area[0] + 34 else -26 if ball.x > area[0] + area[2] - 34 else 0
        if inside and ball.y > floor - 84:
            name, who = (rival.name, rival) if inside > 0 else ('Tú', you)
            self.score[name] += 1
            self.mode, self.beat, ball.vx, ball.vy = 'gol', 2.4, inside * 2, -60
            text = f"{self.score['Tú']} – {self.score[rival.name]}"
            won = self.score[name] >= 3
            who.say(('¡GANO YO! ' if who is rival else '¡HAS GANADO! ') + text if won else '¡GOL! ' + text, 2.3)
            rival.pose, rival.target = 'rie' if who is rival else 'mareado', None
            return
        # el rival: se pone detrás del balón y chuta hacia tu portería
        rival.speed = 2.05
        near = abs(ball.x - rival.x) < 28 and rival.y - 62 < ball.y < rival.y + 8
        if rival.on_ground:
            rival.target = min(max(ball.x + (12 if ball.x < rival.x + 6 else 26), area[0] + 34), area[0] + area[2] - 34)
            if self.beat <= 0:
                rival.pose = 'quieto'
                rival.flip = ball.x < rival.x or abs(ball.x - rival.x) < 20
                if near and ball.x <= rival.x + 12:
                    rival.pose, rival.flip, self.beat = 'chuta', True, .8
                    ball.vx, ball.vy = -life.rng.uniform(260, 460), -life.rng.uniform(150, 360)
                elif abs(ball.x - rival.x) < 60 and rival.y - 130 < ball.y < rival.y - 62 and life.rng.random() < dt * 2:
                    rival.hop(-60)

    def serve(self):
        area = self.cast[0].area
        if self.ball:
            self.ball.life = 0
        self.ball = Prop('balon', area[0] + area[2] / 2, area[1] + area[3] - 260, self.life.rng.uniform(-50, 50), 0, life=self.limit)
        self.ball.flat = True
        self.life.props.append(self.ball)
        self.mode, self.beat = 'juego', .4

    def end(self):
        if not self.over:
            for p in getattr(self, 'posts', []):
                p.life = 0
            if self.score.get('Tú', 0) >= 3:
                self.life.on_event('tuyo')
            if max(self.score.values(), default=0) < 3:
                self.score = {}                         # dejado a medias: no cuenta
        super().end()


class Home(Scene):
    """Un rato en casa: entra, se enciende la luz y sale."""
    kind, limit = 'casa', 70

    def play(self, dt):
        who, house = self.cast[0], self.life.home
        if not house or who.area != house.area:
            self.end()
            return
        floor = (house.area[0], house.area[0] + house.area[2], house.area[1] + house.area[3], -1)
        if self.turn == 0:
            if abs(who.y - floor[2]) > 4:
                if who.on_ground:
                    who.fly(house.x, floor)
            elif abs(who.x - house.x) > 6:
                who.target, who.speed = house.x, 1.4
            else:
                self.turn, self.beat, who.target = 1, self.life.rng.uniform(14, 30), None
                house.lit = True
        elif self.turn == 1:
            who.pose, who.low = 'asoma', 1.0
            if self.beat <= 0:
                self.turn, self.beat, who.low, who.pose = 2, 1.2, 0.0, 'saluda2'
        elif self.beat <= 0:
            who.say(self.life.rng.choice(('Hogar, dulce hogar.', 'He dejado la luz… no, la he apagado.', 'Huele a píxel recién hecho.')), 2)
            self.end()

    def end(self):
        self.cast[0].low = 0.0
        if self.life.home:
            self.life.home.lit = False
        super().end()


class Errand(Scene):
    """Un recado para ti: va a la ventana o al icono de lo que se habla, lo dice y espera. Tocarlo es decir que sí."""
    kind, limit = 'ayuda', 70

    def __init__(self, life, who, places, order):
        super().__init__(life, [who])
        self.places, self.order, self.tries = places, order, 0

    def spot(self):
        """El borde más cercano a donde tiene que ir, sin taparlo con otra ventana."""
        x, y = self.order['sitio']
        good = [p for p in self.places(self.cast[0].area) if p[1] - p[0] > 60]
        if not good:
            return None
        place = min(good, key=lambda p: max(p[0] + 30 - x, x - p[1] + 30, 0) + abs(p[2] - y) * 1.3)
        return min(max(x, place[0] + 30), place[1] - 30), place

    def play(self, dt):
        who = self.cast[0]
        if self.turn == 0:
            if not who.on_ground:
                return
            found = self.spot()
            if not found:
                return self.end()
            x, place = found
            if abs(who.y - place[2]) > 5 or not place[0] <= who.x <= place[1] or abs(who.x - x) > 260:
                self.tries += 1
                if self.tries > 3:
                    return self.end()
                who.fly(x, place)
            elif abs(who.x - x) > 8:
                who.target, who.speed = x, 2.2
            else:
                self.turn, self.beat, who.target, who.pose = 1, self.order['segundos'], None, 'saluda2'
                who.say(self.order['texto'], self.beat)
        elif self.beat <= 0:
            self.end()
            who.say(self.life.rng.choice(('Nada, luego será.', 'Bueno, aquí ando.', 'Vale, sigo con lo mío.')), 2)

    @property
    def asking(self):
        return self.turn == 1 and not self.over


class Ghost(Scene):
    """De madrugada, uno se pone una sábana."""
    kind, limit = 'fantasma', 24

    def play(self, dt):
        a, b = self.cast[:2]
        a.sheet = True
        if not self.turn:
            b.pose = 'lee'
            if self.gather(44):
                self.turn, self.beat = 1, .5
                a.say('¡BUUUUU!', 1.6)
                a.pose = 'rie'
                b.stunt('voltereta', 0, -560)
            else:
                b.pose = 'lee'
            return
        if self.turn == 1 and b.on_ground:
            self.turn = 2
            b.say(self.life.rng.choice(('¡AAAAH!', '¡Un fantasma!', '¡Mamá!')), 1.6)
            b.speed, b.target = 3.2, b.support[1] - 12 if b.x > a.x else b.support[0] + 12
        elif self.turn == 2 and b.on_ground and (b.target is None or abs(b.x - b.target) < 8 or self.age > 16):
            self.turn, self.beat, a.sheet, b.target, b.pose = 3, 2.4, False, None, 'mareado'
            a.say('Que soy yo, hombre.', 2.2)
        elif self.turn == 3:
            a.sheet = False
            if self.beat <= 0:
                self.end()

    def end(self):
        self.cast[0].sheet = False
        super().end()


class Tower(Scene):
    """Uno encima de otro. Dura lo que dura."""
    kind, limit = 'torre', 26

    def play(self, dt):
        base, high = self.cast[0], self.cast[1:]
        if base.support is None:
            self.fall()
            return
        base.pose, base.target = 'choca', None
        if not self.turn:
            self.turn, self.start, self.t = 1, {w: (w.x, w.y) for w in high}, 0.0
            base.say('¡Subid, que aguanto!', 1.8)
            return
        self.t += dt
        for i, w in enumerate(high):
            k = min(1, max(0, self.t - .6 - i * 1.3) / .8)
            if k <= 0:
                continue
            x, y = self.start[w]
            w.state, w.support = 'flota', None
            sway = math.sin(self.t * 3.1) * (i + 1) * min(9, self.t * 1.1)
            tx, ty = base.x + sway, base.y - 45 * (i + 1)
            w.x, w.y = x + (tx - x) * k, y + (ty - y) * k - 60 * 4 * k * (1 - k)
        if self.t > 4.4 and self.turn == 1:
            self.turn = 2
            high[-1].say('¡Soy el rey del mundo!', 2)
        if self.t > 7 and self.turn == 2:
            self.turn = 3
            base.say('Me pica la nariz…', 1.4)
        if self.t > 8.6:
            self.fall()

    def fall(self):
        for i, w in enumerate(self.cast[1:]):
            if w.state == 'flota':
                w.throw((-1 if i % 2 else 1) * self.life.rng.uniform(160, 320), -260)
        self.end()

    def end(self):
        for w in self.cast:
            if w.state == 'flota':
                w.throw(0, -80)
        super().end()


class Ufo(Scene):
    """Un ovni se lleva a uno y lo devuelve en otra pantalla, si la hay."""
    kind, limit = 'ovni', 40

    def play(self, dt):
        who, life = self.cast[0], self.life
        if not self.turn:
            self.turn, area = 1, who.area
            self.ship = Prop('ovni', area[0] + (70 if who.x > area[0] + area[2] / 2 else area[2] - 70), area[1] + 150, life=self.limit)
            life.props.append(self.ship)
            life.on_event('ovni')
            return
        ship = self.ship
        if self.turn == 1:                              # se coloca encima
            top = max(who.area[1] + 138, who.y - 60)
            dx, dy = who.x - ship.x, top - ship.y
            ship.vx, ship.vy = max(-330, min(330, dx * 3)), max(-200, min(200, dy * 3))
            who.pose = 'mira'
            if abs(dx) < 8 and abs(dy) < 8:
                self.turn, self.beat, ship.vx, ship.vy = 2, 1.0, 0, 0
                who.say('¿Eh?', 1)
        elif self.turn == 2:
            ship.beam = 1
            if self.beat <= 0:
                who.state, who.support = 'flota', None
                who.y -= 46 * dt
                who.x += (ship.x - who.x) * dt * 4
                if who.y < ship.y - 46:
                    self.turn, who.hidden, ship.beam, self.beat = 3, True, 0, 1.4
                    ship.vy = -260
                    sides = [s for s in (-1, 1) if life.neighbor(who.area, s)]
                    self.side = life.rng.choice(sides) if sides else 0
        elif self.turn == 3:
            if self.beat <= 0:
                if self.side:
                    who.to, who.cross = life.neighbor(who.area, self.side), self.side      # la ciudad lo cambia de pantalla
                self.turn, self.beat = 4, .5
        elif self.turn == 4 and self.beat <= 0 and not who.cross:
            area = who.area
            ship.area, ship.x, ship.y, ship.vx, ship.vy = area, area[0] + area[2] * life.rng.uniform(.3, .7), area[1] + 70, 0, 60
            who.state, who.support = 'flota', None
            self.turn, self.beat = 5, 1.2
        elif self.turn == 5:
            who.state, who.support, who.x, who.y = 'flota', None, ship.x, ship.y + 10
            if self.beat <= 0:
                ship.beam, ship.vy, who.hidden = 1, 0, False
                who.throw(0, 60)
                self.turn, self.beat = 6, 1.4
        elif self.turn == 6 and self.beat <= 0:
            ship.beam, ship.vx, ship.vy = 0, 420, -160
            ship.life = min(ship.life, 1.4)
            if who.on_ground:
                who.say(life.rng.choice(('Me han preguntado por la RAM.', 'Querían llevarse el ratón.', 'Tienen Windows. Qué susto.', 'No me creerá nadie.')), 3)
                self.end()

    def end(self):
        who = self.cast[0]
        who.hidden = False
        if who.state == 'flota':
            who.throw(0, 0)
        if getattr(self, 'ship', None):
            self.ship.life = min(self.ship.life, 1.4)
        super().end()


class News(Scene):
    """Presenta el telediario. La frase la pone quien lee en voz alta."""
    kind, limit = 'telediario', 240

    def play(self, dt):
        who = self.cast[0]
        if not self.turn and who.on_ground:
            self.turn = 1
            self.desk = Prop('mesa', who.x, who.y, life=self.limit)
            self.life.props.append(self.desk)
        who.pose, who.flip = 'habla', False
        line = self.life.headline
        if line is None:
            self.end()
        elif line and line != who.message:
            who.say(line, 30)

    def end(self):
        if getattr(self, 'desk', None):
            self.desk.life = 0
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
        kind = (self.life.mood.get('cancion') or {}).get('estilo', 'normal')
        poses, jump = musica.poses(kind), {'suave': 0, 'rock': .5, 'electro': .55, 'latino': .2}.get(kind, .25)
        for i, who in enumerate(self.cast):
            who.pose, who.phase = poses[i % len(poses)], i
            if self.beat <= 0:
                who.flip = not who.flip if kind != 'suave' else who.flip
                if self.life.rng.random() < jump and who.on_ground:
                    who.hop(0)
        if self.beat <= 0:
            self.beat = 2 * math.pi / musica.TEMPO.get(kind, 6.3)          # dan la vuelta a compás del estilo
        if not self.life.mood.get('musica'):
            self.end()


class Fans(Scene):
    """La mini cámara está encendida: unos se suben a ella, otros se ponen delante, y lo flipan con cada gesto."""
    kind, limit = 'ojo', 9e9
    IDLE = ('¿Ese soy yo?', '¡Salgo en la tele!', 'Sácame el lado bueno.', '¿Está grabando?', 'Hola, mamá.', 'Parezco una catedral.', '¿Quién ha puesto un ojo aquí?')
    REACT = {'mano': (('saluda2',), ('¡Una mano!', '¡HOLAAA!', '¡Nos saluda!')), 'palma': (('quieto', 'cuenta'), ('¡Quietos todos!', '¡Uno, dos, tres, estatua!')),
             'puno': (('sienta',), ('Chsss…', '…')), 'arriba': (('baila',), ('¡SÚBELO!', '¡Más, más!')), 'abajo': (('sienta', 'escucha'), ('Bajito, bajito…', 'Que hay vecinos.')),
             'uve': (('choca',), ('¡Ágora!', '¡Paz, hermano!')), 'cuernos': (('baila', 'pino'), ('¡FIESTAAA!', '¡ROCK!', '¡A LO LOCO!')), 'corazon': (('rie',), ('¡Y nosotros a ti!', '♥ ♥ ♥', 'Que me emociono…')),
             'pellizco': (('corre', 'baila'), ('¡Cógela, cógela!', '¡Que se la lleva!', '¡Mudanza!')), 'circulo': (('saluda2', 'choca'), ('¡PATATAAA!', '¡Que salgo con los ojos cerrados!')), 'izquierda': (('corre',), ('¡Para allá!',)), 'derecha': (('corre',), ('¡Para acá!',)),
             'siguiente': (('baila',), ('¡Temazo!', '¡Esta sí!')), 'anterior': (('baila',), ('¡Otra vez esa!',))}

    def __init__(self, life, cast, box):
        super().__init__(life, cast)
        self.box, self.mood, self.quiet, self.tricks = box, '', 0.0, False

    def join(self, who):
        self.cast.append(who)
        who.scene, who.pose, who.target, who.speed, who.message, who.talk = self, 'mira', None, 2.0, '', 0

    def seats(self, area):
        """Dos encima del cristal y los demás a su lado, en el suelo."""
        x, _, w, _ = self.box
        side = -1 if x + w / 2 > area[0] + area[2] / 2 else 1
        edge = x if side < 0 else x + w
        top, low = [(True, x + w * k) for k in ((.28, .72) if w < 260 else (.2, .8, .5, .35))], [(False, edge + side * k) for k in (34, 74, 114, 154)]
        if self.box[1] + self.box[3] < area[1] + area[3] - 60:                      # colgada en mitad de la pantalla: primero, los de arriba
            return top + low
        return [top[0], low[0], top[1], *low[1:], *top[2:]]

    def react(self, name):
        if name == 'nadie':
            self.mood, self.beat = '', 0
            return
        poses, words = self.REACT.get(name, ((), ()))
        if not poses:
            return
        self.mood, self.beat, self.quiet, self.tricks = name, 1.6 if name == 'mano' else 2.6, 0.0, name in ('cuernos', 'arriba', 'siguiente')
        for i, who in enumerate(self.cast):
            who.pose, who.phase = poses[i % len(poses)], i
            who.message = ''
        for who in self.life.rng.sample(self.cast, min(len(self.cast), 1)):
            who.say(self.life.rng.choice(words), 1.9)

    def play(self, dt):
        self.quiet += dt
        x, y, w, _ = self.box
        for i, who in enumerate(self.cast):
            if not who.on_ground:
                continue
            on_top, spot = self.seats(who.area)[min(i, 5)]
            places = self.life.places_of(who.area)
            goal = next((p for p in places if p[3] >= 0 and abs(p[2] - y) < 3 and p[0] - 4 <= spot <= p[1] + 4), None) if on_top else next((p for p in places if p[3] == -1), None)
            if goal is None:                             # pegada al techo no hay sitio encima: la miran desde el suelo
                goal = next((p for p in places if p[3] == -1), None)
            if goal is None:
                continue
            if abs(who.y - goal[2]) > 4:
                who.fly(spot, goal)
                continue
            who.target, who.speed = min(max(spot, who.area[0] + 40), who.area[0] + who.area[2] - 40), 2.0
            if self.mood not in ('izquierda', 'derecha'):
                who.flip = who.x > x + w / 2
            else:
                who.flip = self.mood == 'izquierda'
            if self.tricks and self.beat > .8 and self.life.rng.random() < dt * 1.1:
                who.stunt(self.life.rng.choice(('voltereta', 'doble')), 0, -430)
        if self.beat <= 0 and self.mood:
            self.mood, self.tricks = '', False
            for who in self.cast:
                who.pose = self.life.rng.choice(('mira', 'escucha', 'quieto'))
        elif not self.mood and self.cast and self.life.rng.random() < dt * .14:
            who = self.life.rng.choice(self.cast)
            who.say(self.life.rng.choice(self.IDLE), 2.4)
            who.pose = self.life.rng.choice(('mira', 'saluda2', 'escucha', 'rie'))
        if self.quiet > 50:                             # si nadie enseña la mano, cada uno a lo suyo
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
        self.on_match, self.on_event, self.home, self.headline, self.skies = lambda score, overheads: None, lambda name: None, None, None, 0.0

    def neighbor(self, area, side):
        """La pantalla libre más cercana hacia ese lado, si la hay."""
        middle = area[0] + area[2] / 2
        near = [a for a in self.areas if a != area and (a[0] + a[2] / 2 - middle) * side > 200]
        return min(near, key=lambda a: abs(a[0] + a[2] / 2 - middle), default=None)

    def lines(self, cast):
        """Una charla que venga a cuento y que no hayan tenido hace poco."""
        if self.mood.get('cancion') and self.rng.random() < .65:           # lo que está sonando
            fresh = [c for c in musica.chats(self.mood['cancion']) if c not in self.told]
            if fresh:
                chat = self.rng.choice(fresh)
                self.told = (self.told + [chat])[-10:]
                return chat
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
        return [w for w in people if w.scene is None and w.pilot is None and not w.trek and w.on_ground and w.goal is None and not w.leaving and not w.low_floor and w.state not in ('duerme', 'mareado', 'saluda')]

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

    def song_changed(self, people, before, now):
        """Empieza otra canción, o se para. Uno lo dice y, si hay sitio, todos a bailar. Devuelve si alguien lo ha dicho."""
        if self.mood.get('foco'):
            return True
        able = [w for w in people if w.on_ground and not w.leaving and w.goal is None and w.pilot is None and not w.message and w.state != 'duerme' and (w.scene is None or w.scene.kind == 'baile')]
        if not able:
            return False
        self.rng.choice(able).say(musica.opening(now, self.rng) if now else self.rng.choice(musica.STOP), 3.6)
        free = self.free(people)
        if now and free and len(self.scenes) < 2 and not any(s.kind == 'baile' for s in self.scenes):
            spoken = [(w, w.message, w.talk) for w in free if w.message]
            self.start(Dance(self, free))
            for who, message, talk in spoken:          # la escena les hace callar al empezar
                who.message, who.talk = message, talk
        return True

    def special(self, free):
        """Lo raro: poco y espaciado."""
        roll = self.rng.random()
        mates = next((g for g in ([w for w in free if w.area == a] for a in {w.area for w in free}) if len(g) > 1), [])
        if free and roll < .012 and not self.skies:
            self.skies = 7200
            return self.start(Ufo(self, [self.rng.choice(free)]))
        if self.home and roll > .9 - (.06 if self.mood.get('noche') else 0):
            near = [w for w in free if w.area == self.home.area]
            if near and 'casa' not in self.log[-4:]:
                return self.start(Home(self, [self.rng.choice(near)]))
        if mates and self.mood.get('madrugada') and .1 < roll < .22 and 'fantasma' not in self.log[-5:]:
            return self.start(Ghost(self, self.rng.sample(mates, 2)))
        if len(mates) > 2 and .3 < roll < .36 and 'torre' not in self.log[-6:] and all(w.y - w.area[1] > 210 for w in mates):
            return self.start(Tower(self, self.rng.sample(mates, 3)))
        return None

    def shoot(self, who):
        """La patada de quien llevas tú. En el aire, de chilena. Devuelve si le ha dado."""
        side = -1 if who.flip else 1
        ball = min((p for p in self.props if p.kind == 'balon' and p.area == who.area), key=lambda p: abs(p.x - who.x), default=None)
        if who.on_ground:
            who.pilot['patada'] = .25
        else:
            who.trick, who.trick_t, who.trick_len, who.spun = 'chilena', .22, .6, True
        if ball and abs(ball.x - who.x) < 46 and who.y - 96 < ball.y < who.y + 14:
            ball.vx, ball.vy = (side * 420, -250) if who.on_ground else (side * 680, -90)
            ball.life = max(ball.life, 15)
            return True
        if not ball and who.scene is None:              # sin balón no hay juego
            self.props.append(Prop('balon', who.x + side * 34, who.y - 50, side * 40, -120, life=60))
        return False

    def sleigh(self, area):
        """Papá Noel cruza la pantalla por arriba y suelta regalos."""
        ship = Prop('trineo', area[0] + 90, area[1] + 190, 190, 0, life=(area[2] - 170) / 190)
        ship.area = area
        ship.beam = 3                                   # regalos que le quedan
        self.props.append(ship)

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
            if prop.kind == 'trineo' and prop.beam and prop.x > area[0] + area[2] * (.9 - .22 * prop.beam):
                prop.beam -= 1
                box = Prop('regalo', prop.x - 50, prop.y - 20, life=30)
                box.falls, box.area = True, area
                self.props.append(box)
                near = min((w for w in people if w.area == area and w.on_ground), key=lambda w: abs(w.x - prop.x), default=None)
                if near:
                    near.say(self.rng.choice(('¡Papá Noel!', '¡Un regalo!', '¡Que viene, que viene!', '¡Aquí, aquí!')), 2.2)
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
        self.skies = max(0.0, self.skies - dt)
        if self.wait > 0 or len(self.scenes) >= 2 or self.mood.get('foco'):
            return
        free = self.free(people)
        if self.special(free):
            self.wait = self.rng.uniform(5, 10)
            return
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
