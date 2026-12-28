"""El modo cine y el puntito: solo cuentas, sin ventanas."""
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HOME = Path.home()
sys.path[:0] = [str(HOME / '.local/share/nimbo-centro'), str(HOME / '.local/share/taller')]
import cine  # noqa: E402
from avisos import Book  # noqa: E402

CHROME = {'id': 'a', 'pid': 100, 'app': 'google-chrome', 'at': (0, 0)}
GAME = {'id': 'b', 'pid': 200, 'app': 'steam_app_1', 'at': (0, 0)}
TREE = {100: [100], 101: [101, 100], 200: [200], 300: [300]}


def kin(pid):
    return TREE.get(pid, [pid])


class Pelicula(unittest.TestCase):
    def test_que_es_un_video(self):
        show = lambda *a, **k: cine.showing(*a, kin=kin, **k)
        self.assertEqual(show([CHROME], [(100, 'Playing')], []), (CHROME, 'marcha'))
        self.assertEqual(show([CHROME], [], [101]), (CHROME, 'marcha'))                     # suena un proceso hijo del navegador
        self.assertEqual(show([CHROME], [(300, 'Playing')], [300]), (None, ''))             # suena otro programa
        self.assertEqual(show([GAME], [], [200]), (None, ''))                               # un juego suena, pero no es un vídeo
        self.assertEqual(show([CHROME], [(100, 'Paused')], []), (None, ''))                 # en pausa y sin haber empezado: no
        self.assertEqual(show([CHROME], [(100, 'Paused')], [], was='a'), (CHROME, 'pausa'))
        self.assertEqual(show([], [(100, 'Playing')], [], was='a'), (None, ''))

    def test_programas(self):
        for app in ('google-chrome', 'org.nimbo.Navegador', 'org.nimbo.Visor', 'org.mozilla.firefox', 'mpv', 'chrome-netflix.com__-Default'):
            self.assertTrue(cine.knows(app), app)
        for app in ('org.nimbo.Archivos', 'libreoffice-impress', 'steam_app_1'):
            self.assertFalse(cine.knows(app), app)

    def test_familia(self):
        with tempfile.TemporaryDirectory() as d:
            for pid, name, up in ((9, 'audio (raro) x', 5), (5, 'chrome', 1)):
                Path(d, str(pid)).mkdir()
                Path(d, str(pid), 'stat').write_text(f'{pid} ({name}) S {up} 1 1')
            self.assertEqual(cine.family(9, Path(d)), [9, 5])
            self.assertEqual(cine.family(77, Path(d)), [77])


class Luces(unittest.TestCase):
    def setUp(self):
        self.t = 0
        self.l = cine.Luces(lambda: self.t)

    def test_raton(self):
        self.l.start('tele', 'tele')
        self.assertEqual((self.l.lit('tele'), self.l.lit('pc')), (True, False))
        self.l.hand('pc')
        self.assertTrue(self.l.lit('pc'))
        self.t = cine.HAND + 1
        self.assertFalse(self.l.lit('pc'))
        self.l.hand('pc')
        self.l.hand('tele')
        self.t += cine.BACK + .1
        self.assertFalse(self.l.lit('pc'))

    def test_trabajar(self):
        self.l.start('tele', 'pc')                       # ya trabajabas en la otra
        self.t = 9999
        self.assertTrue(self.l.lit('pc'))
        self.l.start('tele', 'pc')                       # mirar otra vez no cambia nada
        self.l.hand('pc')
        self.t += 9999
        self.assertTrue(self.l.lit('pc'))
        self.l.work('tele')
        self.t += cine.BACK + .1
        self.assertFalse(self.l.lit('pc'))
        self.l.start(None, None)
        self.assertEqual(self.l.keep, {})


class Velo(unittest.TestCase):
    def test_vidrios(self):
        for left in (True, False):
            rows = cine.shards(1366, 768, left)
            area = lambda t: abs((t[1][0] - t[0][0]) * (t[2][1] - t[0][1]) - (t[2][0] - t[0][0]) * (t[1][1] - t[0][1])) / 2
            self.assertTrue(math.isclose(sum(area(p) for p, _ in rows), 1366 * 768, rel_tol=1e-6))      # no queda hueco
            self.assertTrue(all(0 <= late <= 1 for _, late in rows))
            first = min(rows, key=lambda r: r[1])[0]
            self.assertEqual(sum(p[0] for p in first) / 3 < 683, left)                                    # del lado lejano a la película

    def test_ajuste(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(cine, 'CONF', Path(d, 'x', 'cine.json')):
            self.assertTrue(cine.settings()['activo'])
            cine.settings(activo=False)
            self.assertFalse(cine.settings()['activo'])
            for bad in ('basura', '[1]', 'null'):
                cine.CONF.write_text(bad)
                self.assertTrue(cine.settings()['activo'])


class Avisos(unittest.TestCase):
    def setUp(self):
        self.t = 0
        self.b = Book(lambda: self.t)

    def test_esperan(self):
        self.b.cinema(True)
        self.assertFalse(self.b.add('Chat', 'Ana', 'hola')[1])
        self.assertTrue(self.b.add('Batería', 'Queda poca', '', urgency=2)[1])
        self.t = 5000
        self.assertEqual(self.b.cinema(False), [])
        self.assertEqual([r['title'] for r in self.b.live], ['Queda poca', 'Ana'])
        self.assertEqual(self.b.due(), [])               # le queda todo su tiempo

    def test_muchos_se_resumen(self):
        self.b.cinema(True)
        for k in range(4):
            self.b.add('Chat', str(k), 'x')
        self.assertEqual(len(self.b.cinema(False)), 4)
        self.assertEqual((self.b.live, self.b.held), ([], []))
        self.assertEqual(self.b.cinema(False), [])

    def test_en_silencio_no_salen(self):
        self.b.cinema(True)
        self.b.add('Chat', 'Ana', 'hola')
        self.b.quiet_until = 100
        self.assertEqual(self.b.cinema(False), [])
        self.assertEqual(self.b.live, [])


if __name__ == '__main__':
    unittest.main()
