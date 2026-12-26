"""Los habitantes que ayudan: qué ofrecen, cuándo callan y cómo van hasta allí. Sin pantalla, sin red y sin IA."""
import os
import random
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta
from pathlib import Path

HOME = Path.home()
sys.path[:0] = [str(HOME / '.local/share/nimbo-centro'), str(HOME / '.local/share/taller')]
import ayudantes_motor as a  # noqa: E402
import nimbo_orden  # noqa: E402
import nimbo_seguir  # noqa: E402
from habitantes_mundo import Dweller  # noqa: E402
from habitantes_vida import Errand, Life  # noqa: E402

AREA = (0, 0, 1366, 768)


class Reglas(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='nimbo-ayuda-'))
        self.old = a.HOME, a.CONF, a.SAID, nimbo_orden.downloads, nimbo_seguir.documents
        a.HOME, a.CONF, a.SAID = self.tmp, self.tmp / 'c.json', self.tmp / 's.json'
        self.down = self.tmp / 'Downloads'
        self.down.mkdir()
        nimbo_orden.downloads, nimbo_seguir.documents = lambda: self.down, lambda n=5: []

    def tearDown(self):
        a.HOME, a.CONF, a.SAID, nimbo_orden.downloads, nimbo_seguir.documents = self.old

    def put(self, name, old=0, text='x'):
        p = self.down / name
        p.write_text(text)
        os.utime(p, (time.time() - old,) * 2)
        return p

    def offer(self, topic='guardado', mark='uno'):
        return {'tema': topic, 'marca': mark}

    def test_lo_ultimo_guardado(self):
        self.assertEqual(a.files(), [])
        self.put('viejo.pdf', 4000)
        new = self.put('informe.odt', 600)
        self.put('.oculto', 1)
        self.put('a medias.zip.part', 1)
        self.put('vacio.txt', 1, '')
        (self.down / 'enlace').symlink_to(new)
        row = a.files()[0]
        self.assertEqual(row['hace']['dato'], {'op': 'ensenar', 'ruta': str(new)})
        self.assertIn('hace 10 min', row['texto'])

    def test_ordenar_si_hay_monton(self):
        for k in range(a.MESSY):
            self.put(f'{k}.txt', 5000 + k)
        self.assertEqual([r['tema'] for r in a.files()], ['guardado', 'ordenar'])

    def test_recien_bajado(self):
        self.put('viejo.zip', 1000)
        self.assertEqual(a.fresh_download(), [])
        self.put('nuevo.zip', 30)
        self.assertIn('nuevo.zip', a.fresh_download()[0]['texto'])

    def test_no_repite_ni_atosiga(self):
        t = time.time()
        self.assertTrue(a.allowed(self.offer(), t))
        a.spoken(self.offer(), t)
        self.assertFalse(a.allowed(self.offer(), t + 86400))                 # lo mismo, nunca
        self.assertFalse(a.allowed(self.offer('correo', 'z'), t + 60))       # otra cosa, enseguida no
        self.assertTrue(a.allowed(self.offer('correo', 'z'), t + a.GAP + 1))
        self.assertFalse(a.allowed(self.offer(mark='dos'), t + a.GAP + 1))   # el mismo tema, más tarde
        self.assertTrue(a.allowed(self.offer(mark='dos'), t + a.SAME + 1))
        self.assertNotIn('uno', a.SAID.read_text())
        self.assertEqual(a.SAID.stat().st_mode & 0o777, 0o600)

    def test_si_no_haces_caso_se_calla(self):
        t = time.time()
        for k in range(a.TIRED):
            a.spoken(self.offer(mark=str(k)), t + k)
        self.assertFalse(a.allowed(self.offer(mark='x'), t + 86400))
        self.assertTrue(a.allowed(self.offer(mark='x'), t + a.REST + 100))
        a.taken('guardado')
        self.assertTrue(a.allowed(self.offer(mark='x'), t + 86400))
        a.hush('guardado')
        self.assertFalse(a.allowed(self.offer(mark='x'), t + 300 * 86400))
        a.settings(activo=True)
        self.assertTrue(a.allowed(self.offer(mark='x'), t + 86400))

    def test_navegador(self):
        import navegador_motor as nav
        old, t = nav.past, time.time()
        nav.past = lambda text='', most=300: [('https://ejemplo.org/ahora', 'Ahora', t - 5), ('https://www.google.com/search?q=x', 'x', t - 900), ('https://banco.example.com/login', 'Entrar', t - 950),
                                              ('https://ejemplo.org/abierta', 'Abierta', t - 1000), ('https://ejemplo.org/receta', 'Receta de pan', t - 1200)]
        try:
            row = a.web(['https://ejemplo.org/abierta'])[0]
            self.assertEqual(row['marca'], 'https://ejemplo.org/receta')
        finally:
            nav.past = old

    def test_agenda(self):
        import agenda_motor as agenda
        old, now = agenda.between, datetime(2026, 12, 27, 10)
        event = {'uid': 'u', 'titulo': 'Dentista', 'de': now + timedelta(minutes=20), 'a': now + timedelta(hours=1), 'todo': False}
        agenda.between = lambda x, y, hidden=False: [event, {**event, 'todo': True}]
        try:
            self.assertIn('dentro de 20 min', a.diary(True, now)[0]['texto'])
            event['de'] = now + timedelta(days=1)
            self.assertIn('mañana a las 10:00', a.diary(False, now)[0]['texto'])
        finally:
            agenda.between = old

    def test_cerrados_no_molestan_si_estan_abiertos(self):
        self.put('nuevo.zip', 30)
        old = a.mail, a.diary
        a.mail = a.diary = lambda closed=False: []
        try:
            self.assertIsNone(a.on_closed({a.FILES}))
            self.assertEqual(a.on_closed(set())['app'], a.FILES)
        finally:
            a.mail, a.diary = old


class Recado(unittest.TestCase):
    def walk(self, places, x, y, seconds=20):
        who = Dweller('v', 'robot', AREA, name='Noa')
        who.x, who.y = 200, 700
        life = Life(random.Random(3))
        for _ in range(60):
            who.step(.05, places, AREA)
        scene = life.start(Errand(life, who, lambda area: places, {'id': 'i', 'texto': '¿Te lo abro?', 'sitio': [x, y], 'segundos': 5}))
        at = None
        for _ in range(int(seconds / .05)):
            who.step(.05, places, AREA)
            if not scene.over:
                scene.step(.05)
            if scene.asking and at is None:
                at = who.x, who.y, who.message
        return at, scene, who

    def test_va_a_la_ventana(self):
        at, scene, who = self.walk([(0, 1366, 768, -1), (500, 1000, 300, 0)], 700, 300)
        self.assertAlmostEqual(at[0], 700, delta=12)
        self.assertAlmostEqual(at[1], 300, delta=3)
        self.assertEqual(at[2], '¿Te lo abro?')
        self.assertTrue(scene.over)
        self.assertIsNone(who.scene)

    def test_sin_borde_arriba_usa_el_mas_cercano(self):
        at, scene, _ = self.walk([(0, 1366, 768, -1), (400, 900, 690, 1)], 850, 5)
        self.assertAlmostEqual(at[1], 690, delta=3)


if __name__ == '__main__':
    unittest.main()
