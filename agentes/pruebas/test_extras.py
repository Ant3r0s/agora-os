"""Habitantes, memoria visual, móvil y música.   python pruebas/test_extras.py"""
import array
import math
import os
import random
import sys
import tempfile
import time
import unittest
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix='nimbo-extras-'))
os.environ.update(HOME=str(TMP), XDG_RUNTIME_DIR=str(TMP), QT_QPA_PLATFORM='offscreen')
HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE), str(HERE.parent / 'nimbo-centro')]
import habitantes_mundo as mundo        # noqa: E402
import nimbo_recuerdos as rec            # noqa: E402

AREA = (0, 0, 1000, 700)


class Habitantes(unittest.TestCase):
    def test_bordes_visibles(self):
        found = mundo.ledges([[100, 300, 400, 300, False], [300, 200, 300, 300, False]], AREA)
        self.assertIn((106, 300, 300, 0), found)                    # el trozo que no tapa la de arriba
        self.assertIn((306, 594, 200, 1), found)
        self.assertEqual(mundo.ledges([[0, 0, 1000, 700, False]], AREA), [(0, 1000, 700, -1)])

    def test_nadie_se_pierde(self):
        rng = random.Random(3)
        boxes = [[100, 300, 400, 300, False], [500, 220, 300, 300, False]]
        people = [mundo.Dweller(str(i), 'robot', AREA, rng) for i in range(8)]
        for frame in range(6000):
            if frame % 500 == 0:
                boxes[0][0] += rng.choice((-40, 40))
            if frame == 3000:
                boxes.pop()
            for who in people:
                who.step(.04, mundo.ledges(boxes, AREA), AREA)
                self.assertTrue(-5 <= who.x <= 1005 and -200 <= who.y <= 701, (who.state, who.x, who.y))

    def test_mensajero_llega_y_se_va(self):
        who = mundo.Dweller('m', 'robot', AREA, random.Random(1))
        who.goal = 500
        for _ in range(900):
            who.step(.04, mundo.ledges([], AREA), AREA)
        self.assertEqual(who.state, 'saluda')
        who.goal, who.leaving = None, True
        for _ in range(900):
            who.step(.04, mundo.ledges([], AREA), AREA)
        self.assertTrue(who.gone)


class KWinFalso:
    """Numera por cantidad de guiones cargados: así se repiten los números."""
    def __init__(self):
        self.scripts, self.ran = [], []

    def objects(self):
        out = {}
        for number, name in self.scripts:
            out.setdefault(number, name)
        return out

    def __call__(self, argv, **_):
        import subprocess
        out, ok = '', 0
        method, args = argv[3].rsplit('.', 1)[-1], argv[4:]
        if method == 'loadScript':
            out = str(len(self.scripts))
            self.scripts.append((len(self.scripts), args[1]))
        elif method == 'unloadScript':
            self.scripts = [s for s in self.scripts if s[1] != args[0]]
        elif method == 'isScriptLoaded':
            out = 'true' if any(s[1] == args[0] for s in self.scripts) else 'false'
        elif method == 'Introspect':
            out = ''.join(f'<node name="Script{n}"/>' for n in self.objects())
        elif method == 'run':
            number = int(argv[2].rsplit('Script', 1)[1])
            name = self.objects().get(number)
            ok = 0 if name else 1
            if name not in self.ran:
                self.ran.append(name)
        return subprocess.CompletedProcess(argv, ok, out, '')


class Kwin(unittest.TestCase):
    def setUp(self):
        import os
        import tempfile
        from unittest import mock
        hold = tempfile.TemporaryDirectory()
        self.addCleanup(hold.cleanup)
        self.dir = Path(hold.name)
        for name in 'abc':
            (self.dir / f'{name}.js').write_text(name)
        env = mock.patch.dict(os.environ, XDG_RUNTIME_DIR=hold.name)
        env.start()
        self.addCleanup(env.stop)

    def test_un_guion_que_cambia_se_recarga_una_vez(self):
        from unittest import mock

        import workspace
        fake, file = KWinFalso(), self.dir / 'a.js'
        loads = []
        def run(argv, **k):
            loads.extend(argv[4:] if argv[3].endswith('.loadScript') else [])
            return fake(argv, **k)
        with mock.patch.object(workspace.subprocess, 'run', run):
            for text in ('a', 'a', 'nuevo', 'nuevo'):
                file.write_text(text)
                workspace.register('uno', file)
        self.assertEqual(loads.count('uno'), 2)
        self.assertEqual([s[1] for s in fake.scripts], ['uno'])

    def test_un_numero_repetido_no_deja_a_centro_sin_manos(self):
        import workspace
        fake, real = KWinFalso(), workspace.subprocess.run
        workspace.subprocess.run = fake
        try:
            workspace.register('uno', self.dir / 'a.js')
            fake('q w e x.loadScript f otro'.split())            # un guion ajeno, a medias
            workspace.register('nimbo-habitantes', self.dir / 'b.js')
            fake('q w e x.unloadScript otro'.split())            # al irse deja el hueco
            self.assertEqual(len(fake.scripts), fake.scripts[-1][0])      # el siguiente chocaría
            before = len(fake.ran)
            for _ in range(3):
                workspace.kwin('x')
            self.assertEqual(len(fake.ran), before + 3)
            workspace.register('dos', self.dir / 'c.js')
            self.assertIn('dos', fake.ran)
            self.assertEqual({s[1] for s in fake.scripts}, {'uno', 'nimbo-habitantes', 'dos'})   # sin rellenos olvidados
            workspace.unregister('nimbo-habitantes')
            workspace.kwin('y')
            self.assertEqual(len(fake.ran), before + 5)
        finally:
            workspace.subprocess.run = real


class Recuerdos(unittest.TestCase):
    def setUp(self):
        rec.forget()
        rec.CONFIG.unlink(missing_ok=True)

    def test_excluidas(self):
        for app, title in (('org.keepassxc.KeePassXC', 'x'), ('google-chrome', 'Recibidos - Gmail'), ('firefox', 'Navegación privada'), ('google-chrome', 'BBVA net'), ('chrome', 'Iniciar sesión'), ('org.telegram.desktop', 'Telegram'), ('', 'x')):
            self.assertFalse(rec.allowed(app, title), (app, title))
        self.assertTrue(rec.allowed('google-chrome', 'Vuelos a Lisboa'))
        rec.configure(palabras=['Banco Olmo'])
        self.assertFalse(rec.allowed('google-chrome', 'linea directa - plan'))

    def test_guardar_buscar_y_olvidar(self):
        rec.store('Vuelo Madrid Lisboa 43 euros, tarjeta 4111 1111 1111 1111', 'Vuelos', 'chrome')
        rec.store('Receta de croquetas', 'Cocina', 'chrome', at=time.time() - 9 * 86400)
        self.assertEqual(rec.search('lisb')[0]['titulo'], 'Vuelos')
        self.assertEqual(rec.search('4111'), [])
        self.assertEqual(rec.search('" OR *'), [])
        rec.clean(7)
        self.assertEqual(rec.search('croquetas'), [])
        rec.forget(since=time.time() - 60)
        self.assertEqual(rec.stats()['vistas'], 0)

    def test_mirada(self):
        eye, shots = rec.Eye(), []
        rec.locked, rec.shrink = lambda: False, lambda a, b: True
        window = [('google-chrome', 'Vuelos')]
        rec.active = lambda: window[0]
        rec.grab = lambda target: (shots.append(target), Path(target).write_bytes(b'x'))
        rec.read_text = lambda image: 'Vuelo a Lisboa el martes por 43 euros con maleta'
        self.assertEqual(eye.look(), 'guardada')
        self.assertFalse(Path(shots[0]).exists())
        self.assertEqual(eye.look(), 'sin cambios')
        window[0] = ('google-chrome', 'Recibidos - Gmail')
        self.assertEqual(eye.look(), 'excluida')
        self.assertEqual(len(shots), 1)                              # lo excluido ni se fotografía
        rec.configure(pausa=int(time.time()) + 100)
        self.assertEqual(eye.look(), 'en pausa')


class Movil(unittest.TestCase):
    def test_portero(self):
        import movil
        gate, now = movil.Gatekeeper('k' * 32), int(time.time())
        sig = movil.sign('k' * 32, now, 'nonce-uno', '{}')
        self.assertTrue(gate.check(str(now), 'nonce-uno', '{}', sig))
        self.assertFalse(gate.check(str(now), 'nonce-uno', '{}', sig))                                   # repetida
        self.assertFalse(gate.check(str(now), 'nonce-dos', '{"a":1}', movil.sign('k' * 32, now, 'nonce-dos', '{}')))       # alterada
        self.assertFalse(gate.check(str(now - 900), 'nonce-tres', '{}', movil.sign('k' * 32, now - 900, 'nonce-tres', '{}')))
        for i in range(20):
            gate.check(str(now), f'malo-{i}-xx', '{}', 'x')
        self.assertFalse(gate.check(str(now), 'nonce-bueno', '{}', movil.sign('k' * 32, now, 'nonce-bueno', '{}')))         # demasiados fallos

    def test_solo_botones_de_la_lista(self):
        import movil
        remote = movil.Remote.__new__(movil.Remote)
        for bad in ('rm', '../x', ''):
            with self.assertRaises(ValueError):
                movil.Remote.act(remote, 'boton', {'cual': bad})
        self.assertNotIn('poweroff', str(movil.BUTTONS))


class Musica(unittest.TestCase):
    def test_cada_tono_en_su_banda(self):
        import musica
        def tone(hz):
            return array.array('h', [int(9000 * math.sin(2 * math.pi * hz * i / musica.RATE)) for i in range(musica.SIZE)])
        order = [max(range(musica.BANDS), key=musica.bands(tone(hz)).__getitem__) for hz in (60, 200, 800, 3000)]
        self.assertEqual(order, sorted(set(order)))
        ear = musica.Listener()
        ear.feed(array.array('h', [0] * musica.SIZE))
        self.assertFalse(ear.playing)
        ear.feed(tone(100))
        self.assertTrue(ear.playing and max(ear.levels) > .9)


if __name__ == '__main__':
    unittest.main()
