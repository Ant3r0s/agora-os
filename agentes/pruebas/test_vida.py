"""Vida de los habitantes, sofá, ratón, buzón, duelo, acta, cerca y gestos.   python pruebas/test_vida.py"""
import array
import os
import random
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix='nimbo-vida-'))
os.environ.update(HOME=str(TMP), XDG_RUNTIME_DIR=str(TMP), NIMBO_PRUEBAS='1')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import habitantes_mundo as mundo         # noqa: E402
import habitantes_vida as vida            # noqa: E402
import nimbo_acta as acta                 # noqa: E402
import nimbo_buzon as buzon               # noqa: E402
import nimbo_cerca as cerca               # noqa: E402
import nimbo_duelo as duelo               # noqa: E402
import nimbo_gestos as gestos             # noqa: E402
import nimbo_raton as raton               # noqa: E402
import nimbo_sofa as sofa                 # noqa: E402

AREA = (0, 0, 1366, 768)


class Vida(unittest.TestCase):
    def test_se_encuentran_y_nadie_se_queda_atrapado(self):
        kinds = set()
        for seed in range(6):
            rng = random.Random(seed)
            boxes = [[100, 300, 500, 300, False], [500, 220, 600, 400, False]]
            people, life = [mundo.Dweller(str(i), 'robot', AREA, rng) for i in range(3)], vida.Life(rng)
            life.mood = [{}, {'musica': 1}, {'nieve': 1}, {'navidad': 1}, {'noche': 1}, {}][seed]
            for frame in range(6000):
                if frame == 2500:
                    boxes.pop()
                places = mundo.ledges(boxes, AREA)
                for who in people:
                    who.step(.04, places, AREA)
                    self.assertTrue(-5 <= who.x <= 1371 and -200 <= who.y <= 769)
                life.step(.04, people, lambda _: places)
                kinds |= {s.kind for s in life.scenes}
                self.assertTrue(all(s.age <= s.limit + 1 for s in life.scenes))
                self.assertLess(len(life.props), 8)
        self.assertGreaterEqual(kinds, {'charla', 'pilla', 'balon', 'baile'})

    def test_uno_que_se_va_acaba_la_escena(self):
        rng = random.Random(1)
        people, life = [mundo.Dweller(str(i), 'robot', AREA, rng) for i in range(2)], vida.Life(rng)
        places = mundo.ledges([], AREA)
        for _ in range(60):
            for w in people:
                w.step(.04, places, AREA)
        life.start(vida.Chat(life, people))
        life.step(.04, people[:1], lambda _: places)
        self.assertIsNone(people[0].scene)

    def test_ventana_nueva_atrae(self):
        rng = random.Random(2)
        who, life = mundo.Dweller('a', 'robot', AREA, rng), vida.Life(rng)
        boxes = []
        for f in range(400):
            places = mundo.ledges(boxes, AREA)
            who.step(.04, places, AREA)
            life.step(.04, [who], lambda _: places)
            if f == 60:
                boxes.append([300, 350, 600, 300, False])
                who.state = 'quieto'
                life.visitors([who], boxes[0], AREA)
            if who.y == 350:
                return
        self.fail('no fue a verla')


class Trucos(unittest.TestCase):
    def match(self, seed, areas, seconds=45):
        rng = random.Random(seed)
        people, life = [mundo.Dweller(str(i), 'robot', AREA, rng) for i in range(2)], vida.Life(rng)
        life.areas, life.wait = areas, 999
        places = lambda area: mundo.ledges([], area)  # noqa: E731
        for _ in range(100):
            for p in people:
                p.step(.04, places(p.area), p.area)
        for p in people:
            p.state, p.left, p.sink, p.trick = 'quieto', 99, 0, ''
        scene, seen, flips, last = life.start(vida.Football(life, people)), set(), 0, {}
        for tick in range(int(seconds / .04)):
            for p in people:
                p.step(.04, places(p.area), p.area)
                if p.cross:
                    p.area, side, p.cross = p.to, p.cross, 0
                    p.x, p.y, p.state, p.support = (p.area[0] + 40 if side > 0 else p.area[0] + p.area[2] - 40), p.area[1] + 200, 'cae', None
            life.step(.04, people, places)
            for p in people:
                seen |= {p.trick, 'fuera' if p.area != AREA else ''}
                if scene.turn and p.flip != last.get(p, (p.flip, 0))[0]:
                    flips += tick - last[p][1] < 5
                    last[p] = (p.flip, tick)
                last.setdefault(p, (p.flip, tick))
            if scene.over:
                break
        return seen, flips

    def test_chilenas_sin_temblar(self):
        runs = [self.match(seed, [AREA]) for seed in range(12)]
        self.assertTrue(any('chilena' in seen for seen, _ in runs))
        self.assertLess(sum(flips for _, flips in runs), 12)          # antes: cientos de giros de un fotograma

    def test_el_partido_sigue_en_la_otra_pantalla(self):
        other = (AREA[0] + AREA[2], 0, 1366, 768)
        self.assertTrue(any('fuera' in self.match(seed, [AREA, other])[0] for seed in range(12)))

    def test_escondite(self):
        rng, box = random.Random(4), [AREA[0] + 200, AREA[1] + 250, 700, 400, 0]
        self.assertEqual([(w[0], w[3]) for w in mundo.walls([box], AREA)], [(box[0], -1), (box[0] + 700, 1)])
        cover = [box[0] - 60, box[1] - 60, 200, 700, 0]
        self.assertEqual([w[3] for w in mundo.walls([box, cover], AREA) if w[4] == 0], [1])      # el canto tapado no vale
        people, life = [mundo.Dweller(str(i), 'robot', AREA, rng) for i in range(3)], vida.Life(rng)
        places, life.walls_of, life.wait = lambda area: mundo.ledges([box], area), lambda area: mundo.walls([box], area), 999
        for _ in range(100):
            for p in people:
                p.step(.04, places(AREA), AREA)
        for p in people:
            p.state, p.left, p.trick = 'quieto', 99, ''
        scene, deep = life.start(vida.Hide(life, people, vida.Hide.spots(places(AREA), life.walls_of(AREA)))), 0
        while not scene.over:
            for p in people:
                p.step(.04, places(AREA), AREA)
            life.step(.04, people, places)
            deep = max(deep, *(p.sink for p in people))
        self.assertEqual((scene.phase, len(scene.hidden), deep), ('fin', 2, 1.0))
        for _ in range(60):
            for p in people:
                p.step(.04, places(AREA), AREA)
        self.assertFalse(any(p.state == 'pared' or p.wall for p in people))


class Escenas(unittest.TestCase):
    def stage(self, make, areas=None, count=3, box=None, each=None, limit=80):
        rng, areas = random.Random(7), areas or [AREA]
        people, life = [mundo.Dweller(str(i), 'robot', AREA, rng, name=n) for i, n in enumerate(('Pluma', 'Noa', 'Teo')[:count])], vida.Life(rng)
        life.areas, life.wait = areas, 9999
        places = lambda area: mundo.ledges([box] if box else [], area)  # noqa: E731
        for _ in range(120):
            for p in people:
                p.step(.04, places(p.area), p.area)
        for p in people:
            p.state, p.left, p.trick, p.sink = 'quieto', 999, '', 0
        scene = life.start(make(life, people))
        for _ in range(int(limit / .04)):
            for p in people:
                p.step(.04, places(p.area), p.area)
                if p.cross:
                    p.area, p.cross = p.to, 0
                    p.x, p.y = p.area[0] + 40, p.area[1] + 90
            if each:
                each(life, people, scene)
            life.step(.04, people, places)
            if scene.over:
                break
        for _ in range(100):
            for p in people:
                p.step(.04, places(p.area), p.area)
        self.assertTrue(scene.over)
        self.assertFalse(any(p.hidden or p.sheet or p.wall or p.state == 'flota' for p in people))
        return life, people, scene

    def test_ovni_a_la_otra_pantalla(self):
        other, seen = (AREA[2], 0, 1366, 768), []
        life, people, _ = self.stage(lambda life, p: (setattr(life, 'on_event', seen.append), vida.Ufo(life, [p[0]]))[1], [AREA, other])
        self.assertEqual((people[0].area, seen), (other, ['ovni']))

    def test_torre_fantasma_y_casa(self):
        high = []
        self.stage(lambda life, p: vida.Tower(life, p), each=lambda life, p, s: high.append(p[0].y - p[2].y))
        self.assertGreater(max(high), 85)
        self.stage(lambda life, p: vida.Ghost(life, p[:2]))

        def home(life, p):
            life.home = vida.Prop('casa', 500, AREA[3], life=9e9)
            life.home.area = AREA
            return vida.Home(life, [p[0]])
        lit = []
        self.stage(home, each=lambda life, p, s: lit.append(life.home.lit))
        self.assertTrue(any(lit))

    def test_llevas_tu_y_ganas(self):
        table, events = [], []

        def begin(life, p):
            life.on_match, life.on_event = lambda score, o: table.append(score), events.append
            p[0].pilot = {'x': 0, 'abajo': False}
            return vida.Versus(life, p[:2])

        def play(life, p, s):                          # un humano sencillo: va detrás del balón y chuta a la derecha
            you, rival = p[:2]
            rival.speed = 0
            if s.ball:
                you.pilot['x'] = 1 if s.ball.x > you.x + 14 else -1 if s.ball.x < you.x - 4 else 0
                if 0 <= s.ball.x - you.x < 40 and not you.pilot.get('patada', 0) > 0:
                    you.flip = False
                    life.shoot(you)
        self.stage(begin, count=2, each=play, limit=290)
        self.assertEqual((table[0]['Tú'], events), (3, ['tuyo']))

    def test_salto_y_borde(self):
        who = mundo.Dweller('a', 'robot', AREA, random.Random(1))
        who.x, who.y, who.state, who.support, who.pilot = 200, 768, 'quieto', (0, 1366, 768, -1), {'x': 1, 'abajo': False}
        who.jump()
        who.step(.04, mundo.ledges([], AREA), AREA)
        who.jump()
        who.jump()
        self.assertEqual(who.trick, 'voltereta')
        for _ in range(400):
            who.step(.04, mundo.ledges([], AREA), AREA)
        self.assertEqual((who.cross, who.x), (0, AREA[2] - 32))      # sin otra pantalla, no se sale
        who.exits = (1,)
        who.step(.04, mundo.ledges([], AREA), AREA)
        self.assertEqual(who.cross, 1)

    def test_trineo(self):
        rng = random.Random(1)
        life = vida.Life(rng)
        life.sleigh(AREA)
        boxes = set()
        for _ in range(400):
            life.step(.04, [], lambda a: mundo.ledges([], a))
            boxes |= {p for p in life.props if p.kind == 'regalo'}
        self.assertEqual((len(boxes), all(b.y == 768 for b in boxes)), (3, True))


class Liga(unittest.TestCase):
    def test_tabla_copa_logros_y_noticias(self):
        import nimbo_liga as liga
        import nimbo_logros as logros
        import nimbo_telediario as tele
        now = time.time()
        self.assertFalse(liga.match({'Noa': 0, 'Teo': 0}, {}))
        liga.match({'Noa': 3, 'Teo': 1}, {'Noa': 1}, now - 8 * 86400)
        liga.match({'Noa': 0, 'Teo': 2}, {}, now)
        self.assertEqual([r['nombre'] for r in liga.table(liga.week(now))], ['Teo', 'Noa'])
        self.assertEqual((liga.crown(now), liga.crown(now)), ('Noa', ''))
        self.assertEqual(liga.house()[2], 6)
        self.assertEqual(liga.house_pos(), (.42, 1.0))                         # por defecto, donde siempre
        liga.move_house(.9, .3)
        self.assertEqual(liga.house_pos(), (.9, .3))
        liga.move_house(-1, 5)                                                 # se guarda siempre dentro de pantalla
        self.assertEqual(liga.house_pos(), (0.0, 1.0))
        logros.mark('ovni')
        self.assertEqual(sorted(logros.check()), ['copa', 'ovni'])
        self.assertEqual(logros.check(), [])
        lines = tele.news({'temp': 7.4}, now, random.Random(1), [{'last': now}], [{'at': now, 'status': 'terminado'}])
        text = ' '.join(lines)
        self.assertIn('un encargo', text)
        self.assertIn('una conversación', text)
        self.assertIn('7 grados', text)
        heard = []
        tele.air(['a', 'b'], heard.append)
        self.assertEqual((heard, '"fin": true' in tele.LIVE.read_text()), (['a', 'b'], True))


class Campanadas(unittest.TestCase):
    def test_horario(self):
        import fiesta
        self.assertEqual([fiesta.moment(t) for t in (-60, -20, 0, 2.9, 3, 35.9, 36, 90)], [('espera', 0), ('cuartos', 0), ('campanadas', 1), ('campanadas', 1), ('campanadas', 2), ('campanadas', 12), ('fiesta', 12), ('fin', 12)])
        zero = fiesta.midnight(time.mktime((2026, 12, 31, 23, 58, 0, 0, 0, -1)))
        self.assertEqual(time.localtime(zero)[:6], (2027, 1, 1, 0, 0, 0))


class Pantallas(unittest.TestCase):
    def test_apagadas(self):
        import workspace
        with tempfile.TemporaryDirectory() as base:
            for name, status, dpms in (('card1-eDP-1', 'connected', 'Off'), ('card1-HDMI-A-1', 'connected', 'On'), ('card1-DP-1', 'disconnected', 'On')):
                card = Path(base) / name
                card.mkdir()
                for key, value in (('status', status), ('enabled', 'enabled'), ('dpms', dpms)):
                    (card / key).write_text(value + '\n')
            self.assertFalse(workspace.screens_off(base))
            (Path(base) / 'card1-HDMI-A-1/dpms').write_text('Off\n')
            self.assertTrue(workspace.screens_off(base))
        self.assertFalse(workspace.screens_off('/no/existe'))


class Sofa(unittest.TestCase):
    def test_enlaces(self):
        for url in ('https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=3', 'https://youtu.be/dQw4w9WgXcQ?si=x', 'https://m.youtube.com/shorts/dQw4w9WgXcQ'):
            self.assertEqual(sofa.video(url), 'dQw4w9WgXcQ')
        for url in ('https://youtube.com.malo.es/watch?v=dQw4w9WgXcQ', 'https://ejemplo.com', 'texto', 'https://youtu.be/--exec=rm'):
            self.assertEqual(sofa.video(url), '')

    def test_tramos_solo_del_video(self):
        rows = [{'videoID': 'a', 'segments': [{'segment': [10, 20], 'actionType': 'skip'}, {'segment': [5, 6], 'actionType': 'mute'}]}, {'videoID': 'b', 'segments': [{'segment': [1, 9]}]}]
        self.assertEqual(sofa.pick(rows, 'a'), [(10., 20.)])

    def test_la_tele(self):
        self.assertEqual(sofa.tv(['eDP-1', 'HDMI-A-1']), 'HDMI-A-1')
        self.assertEqual(sofa.tv(['eDP-1']), 'eDP-1')
        self.assertEqual(sofa.arguments('--malo')[-2:], ['--', '--malo'])


class Mando(unittest.TestCase):
    def test_gestos_validos(self):
        out = raton.steps([{'t': 'mueve', 'x': 9e9, 'y': -3}, {'t': 'clic', 'b': 'derecho'}, {'t': 'texto', 'v': 'ñ€'}])
        self.assertEqual(out[0][2], (600., -3.))
        self.assertEqual([o[2] for o in out[1:3]], [(0x111, 1), (0x111, 0)])
        self.assertEqual([o[2][0] for o in out[3::2]], [0xf1, 0x10020ac])
        for bad in ({'t': 'orden'}, {'t': 'tecla', 'k': 'F4'}, {'t': 'clic', 'b': 'x'}):
            with self.assertRaises((ValueError, KeyError)):
                raton.steps([bad])

    def test_buzon(self):
        path = buzon.keep('../../.bashrc', b'x')
        self.assertEqual(path.parent, buzon.folder())
        self.assertNotIn('/', path.name)
        self.assertFalse(path.name.startswith('.'))
        self.assertEqual(path.stat().st_mode & 0o111, 0)
        self.assertNotEqual(buzon.keep('../../.bashrc', b'y'), path)
        self.assertEqual(buzon.find(path.name), path)
        for bad in ('../x', '/etc/passwd', 'nada'):
            with self.assertRaises(ValueError):
                buzon.find(bad)
        for bad in ('javascript:alert(1)', 'file:///etc/passwd', 'https://a@b.com', 'https://a b'):
            with self.assertRaises(ValueError):
                buzon.link(bad)


class Falso:
    """Un turno que cambia archivos sin gastar cuota."""
    def __init__(self, conv, text, route=None):
        import threading
        self.conv, self.route, self.stopped = conv, route, threading.Event()

    def run(self):
        here = Path(self.conv['cwd'])
        (here / 'a.txt').write_text('hola desde ' + self.route + '\n')
        (here / 'nuevo.txt').write_text(self.route)
        (here / 'viejo.bin').unlink()
        return 'Hecho por ' + self.route


class Duelo(unittest.TestCase):
    def play(self, repo):
        project = Path(tempfile.mkdtemp(dir=TMP)) / 'web'
        (project / 'node_modules').mkdir(parents=True)
        (project / 'node_modules/x.js').write_text('x')
        (project / 'a.txt').write_text('hola\n')
        (project / 'viejo.bin').write_bytes(bytes(range(256)))
        if repo:
            (project / '.gitignore').write_text('node_modules\n')
            subprocess.run('git init -q && git add -A && git -c user.name=a -c user.email=a@a commit -qm a && echo sucio >> a.txt', shell=True, cwd=project, check=True)
        first = (project / 'a.txt').read_text()
        ident = duelo.start(project, 'saluda', turn=Falso)
        end = time.time() + 10
        while any(p['estado'] == 'trabajando' for p in duelo.load(ident)['partes'].values()) and time.time() < end:
            time.sleep(.05)
        self.assertEqual((project / 'a.txt').read_text(), first)                   # nada cambia hasta elegir
        part = duelo.load(ident)['partes']['claude']
        self.assertEqual(sorted(part['archivos']), ['a.txt', 'nuevo.txt', 'viejo.bin'])
        self.assertFalse((Path(part['carpeta']) / 'node_modules').exists())
        duelo.choose(ident, 'claude')
        self.assertEqual((project / 'a.txt').read_text(), 'hola desde claude\n')
        self.assertFalse((project / 'viejo.bin').exists())
        duelo.undo(ident)
        self.assertEqual((project / 'a.txt').read_text(), first)
        self.assertEqual((project / 'viejo.bin').read_bytes(), bytes(range(256)))
        self.assertFalse((project / 'nuevo.txt').exists())
        (project / 'a.txt').write_text('otra cosa\n')                              # choca: no se toca nada
        with self.assertRaises(RuntimeError):
            duelo.choose(ident, 'codex')
        self.assertEqual((project / 'a.txt').read_text(), 'otra cosa\n')
        self.assertFalse((project / 'nuevo.txt').exists())
        duelo.forget(ident)
        self.assertTrue(project.exists())

    def test_con_git_y_cambios_sin_guardar(self):
        self.play(True)

    def test_carpeta_normal(self):
        self.play(False)

    def test_carpeta_personal_no(self):
        with self.assertRaises(ValueError):
            duelo.start(TMP, 'x', turn=Falso)


class Acta(unittest.TestCase):
    def test_silencios_y_eco(self):
        samples = array.array('h', [3000, -3000] * (acta.RATE * 2) + [0] * (acta.RATE * 4))
        raw = '[00:00:00.000 --> 00:00:03.000]  Hola a todos\n[00:00:05.000 --> 00:00:07.000]  Subtítulos por la comunidad\n[00:00:01.000 --> 00:00:02.000]  [Música]'
        self.assertEqual([r[2] for r in acta.parse(raw, samples)], ['Hola a todos'])
        mine = [(0, 3, 'Buenas, empezamos'), (10, 12, 'el presupuesto son mil euros')]
        others = [(9.5, 12, 'El presupuesto son mil euros.'), (14, 16, 'De acuerdo')]
        self.assertEqual(acta.merge(mine, others), [(0, 'yo', 'Buenas, empezamos'), (9.5, 'ellos', 'El presupuesto son mil euros. De acuerdo')])
        path = acta.write(TMP, 'Prueba', acta.merge(mine, others), 960)
        self.assertIn('**Los demás** · 00:09', path.read_text())


class Cerca(unittest.TestCase):
    def test_solo_bloquea_si_te_fuiste(self):
        g = cerca.Guard()
        self.assertFalse(any(g.look(False, 999) for _ in range(20)))                # nunca lo vio: no bloquea
        g.look(True, 0)
        self.assertFalse(any(g.look(False, 10) for _ in range(30)))                 # estás escribiendo
        self.assertTrue(g.look(False, 60))
        self.assertFalse(any(g.look(False, 999) for _ in range(30)))                # una vez
        g.look(True, 0)
        self.assertFalse(any(g.look(None, 999) for _ in range(30)))                 # Bluetooth apagado
        g.look(False, 999)
        g.look(True, 999)
        self.assertFalse(g.look(False, 999))                                        # un fallo suelto no cuenta


def hand(fingers, thumb='fuera', x=.9, v=False):
    """Mano sintética en alturas de imagen, con la muñeca abajo."""
    p = [(x, .8)] * 21
    for i, up in enumerate(fingers):
        fx = x + (i - 1.5) * (.05 if not v else .09)
        base = 5 + i * 4
        p[base], p[base + 1] = (fx, .55), (fx, .45)
        p[base + 2], p[base + 3] = ((fx, .37), (fx, .3)) if up else ((fx, .52), (fx, .6))
    p[1], p[2] = (x - .06, .74), (x - .1, .66)
    p[3], p[4] = {'fuera': ((x - .15, .58), (x - .2, .52)), 'arriba': ((x - .1, .5), (x - .1, .38)), 'abajo': ((x - .1, .8), (x - .1, .93)), 'dentro': ((x - .06, .6), (x - .02, .58))}[thumb]
    return p


class Fans(unittest.TestCase):
    def test_se_juntan_en_la_camara_y_reaccionan(self):
        area, box = (0, 0, 1366, 768), (1194, 670, 149, 98)
        life = vida.Life(random.Random(3))
        people = [mundo.Dweller(f'vecino{k}', 'gato', area, random.Random(k)) for k in range(3)]
        places = lambda _a: mundo.ledges([[*box, False]], area)           # noqa: E731
        for _ in range(80):
            for w in people:
                w.step(.05, places(area), area)
        scene = life.start(vida.Fans(life, [], box))
        for w in people:
            scene.join(w)
        def run(n):
            for _ in range(n):
                for w in people:
                    w.step(.05, places(area), area)
                life.step(.05, people, places)
        run(400)
        self.assertEqual(sorted(round(w.y) for w in people), [670, 670, 768])          # dos encima y uno delante
        scene.react('corazon')
        run(4)
        self.assertEqual({w.pose for w in people}, {'rie'})
        self.assertTrue(any(w.message for w in people))
        scene.react('cuernos')
        run(30)
        run(1100)                                                                       # sin manos a la vista, se cansan
        self.assertTrue(scene.over)
        self.assertTrue(all(w.scene is not scene for w in people))


class Gestos(unittest.TestCase):
    def test_posturas(self):
        self.assertEqual(gestos.pose(hand([1, 1, 1, 1])), 'palma')
        self.assertEqual(gestos.pose(hand([1, 1, 0, 0], 'dentro', v=True)), 'uve')
        self.assertEqual(gestos.pose(hand([0, 0, 0, 0], 'arriba')), 'arriba')
        self.assertEqual(gestos.pose(hand([0, 0, 0, 0], 'abajo')), 'abajo')
        self.assertEqual(gestos.pose(hand([0, 0, 0, 0], 'dentro')), 'puno')
        self.assertEqual(gestos.pose(hand([1, 0, 0, 1], 'dentro')), 'cuernos')
        ring = hand([1, 1, 1, 1])
        ring[8] = ring[4]
        self.assertEqual(gestos.pose(ring), 'circulo')
        for side, name in ((-1, 'siguiente'), (1, 'anterior')):
            point = hand([0, 0, 0, 0], 'dentro')
            for n, k in ((6, .1), (7, .17), (8, .25)):
                point[n] = point[5][0] + side * k, point[5][1] - .02
            self.assertEqual(gestos.pose(point), name)

    def test_corazon_con_dos_manos(self):
        one, two = hand([1, 1, 1, 1], x=.7), hand([1, 1, 1, 1], x=1.1)
        self.assertFalse(gestos.heart(one, two))
        one[8], two[8], one[4], two[4] = (.88, .4), (.92, .4), (.88, .62), (.92, .62)
        self.assertTrue(gestos.heart(one, two))

    def test_el_silencio_es_cerrar_la_mano(self):
        r = gestos.Reader()
        self.assertEqual([o for o in (r.see(hand([0, 0, 0, 0], 'dentro'), i * .07) for i in range(30)) if o], [])      # un puño suelto no hace nada
        r = gestos.Reader()
        out = [r.see(hand([1, 1, 1, 1]), i * .07) for i in range(5)] + [r.see(hand([0, 0, 0, 0], 'dentro'), .35 + i * .07) for i in range(20)]
        self.assertEqual([o for o in out if o], ['puno'])

    def test_pellizco_agarra_mueve_y_suelta(self):
        def pinched(x, gap=.05, tip=1.3):
            p = [(x, .9)] * 21
            for k, at in ((9, (x, .6)), (5, (x + .08, .62)), (17, (x - .1, .66)), (8, (x + .1, .9 - .3 * tip)), (4, (x + .1 + .3 * gap, .9 - .3 * tip))):
                p[k] = at
            return p
        pinch, reader = gestos.Pinch(), gestos.Reader()
        self.assertFalse(pinch.see(pinched(.8), 0))
        self.assertTrue(pinch.see(pinched(.8), .2))
        self.assertFalse(pinch.moved)
        for k in range(20):
            pinch.see(pinched(.8 - .02 * k), .25 + k * .04)
        self.assertTrue(pinch.moved)
        self.assertGreater(pinch.x, .3)                      # la cámara ve al revés: a tu derecha
        where = pinch.x
        pinch.see(pinched(.3, 1), 1.1)
        self.assertFalse(pinch.see(pinched(.2, 1), 1.3))
        self.assertEqual(pinch.x, where)                     # abrir los dedos no la desplaza
        reader.hush(1.3)
        palm = hand((1, 1, 1, 1))
        self.assertEqual([reader.see(palm, 1.3 + k * .05) for k in range(60)], [''] * 60)      # soltar con la palma abierta no para la música
        fist = gestos.Pinch()
        self.assertFalse(any(fist.see(pinched(.8, .05, .8), k * .1) for k in range(9)))
        lost = gestos.Pinch()
        lost.see(pinched(.8), 0), lost.see(pinched(.8), .2)
        self.assertTrue(lost.see(None, .5))
        self.assertFalse(lost.see(None, 1.2))

    def test_dos_camaras(self):
        import types
        sys.modules.setdefault('numpy', types.ModuleType('numpy'))
        import nimbo_ojo
        near, far = [hand([1, 1, 1, 1])], [[(x * .4, y * .4) for x, y in hand([1, 1, 1, 1])]]
        self.assertEqual(nimbo_ojo.judge([([], ''), ([], '')]), (0, '', 1.0))
        self.assertEqual(nimbo_ojo.judge([([], ''), (far, 'palma')])[:2], (1, 'palma'))                 # solo la ve la segunda
        self.assertEqual(nimbo_ojo.judge([(near, 'palma'), (far, 'palma')]), (0, 'palma', .6))          # coinciden: más rápido
        self.assertEqual(nimbo_ojo.judge([(near, 'palma'), (far, 'uve')]), (0, '', 1.0))                # se contradicen: quieto
        r, out = gestos.Reader(), []
        for i in range(8):
            out.append(r.see(near[0], i * .07, 'palma', .6))
        self.assertIn('palma', out)

    def test_solo_camaras_rapidas(self):
        import nimbo_ojo
        root = TMP / 'v4l'
        for n, speed, index in ((0, 12, 0), (1, 12, 1), (2, 480, 0)):
            (root / f'usb{n}/video4linux/video{n}').mkdir(parents=True)
            (root / f'usb{n}/if').mkdir()
            (root / f'usb{n}/speed').write_text(str(speed))
            node = root / f'video{n}'
            node.mkdir()
            (node / 'index').write_text(str(index))
            (node / 'name').write_text(f'Cam{n}: x')
            (node / 'device').symlink_to(root / f'usb{n}/if')
        self.assertEqual(nimbo_ojo.cameras(root), [('/dev/video2', 'Cam2', True), ('/dev/video0', 'Cam0', False)])

    def test_quieta_una_vez_y_barrido(self):
        r, out = gestos.Reader(), []
        for i in range(40):
            out.append(r.see(hand([1, 1, 1, 1]), i * .07))
        self.assertEqual([o for o in out if o], ['palma'])                          # mantenerla no repite
        r, out = gestos.Reader(), []
        for i in range(8):
            out.append(r.see(hand([1, 1, 1, 1], x=.4 + i * .09), 10 + i * .07))
        self.assertEqual([o for o in out if o], ['izquierda'])
        self.assertEqual([o for o in (r.see(None, 20 + i) for i in range(5)) if o], [])


if __name__ == '__main__':
    unittest.main()
