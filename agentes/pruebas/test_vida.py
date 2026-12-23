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


class Gestos(unittest.TestCase):
    def test_posturas(self):
        self.assertEqual(gestos.pose(hand([1, 1, 1, 1])), 'palma')
        self.assertEqual(gestos.pose(hand([1, 1, 0, 0], 'dentro', v=True)), 'uve')
        self.assertEqual(gestos.pose(hand([0, 0, 0, 0], 'arriba')), 'arriba')
        self.assertEqual(gestos.pose(hand([0, 0, 0, 0], 'abajo')), 'abajo')
        self.assertEqual(gestos.pose(hand([0, 0, 0, 0], 'dentro')), '')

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
