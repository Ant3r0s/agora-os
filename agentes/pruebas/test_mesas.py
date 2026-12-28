"""Mesas, buscador, día, móvil y navegador: la parte que piensa, con una casa falsa."""
import json
import os
import sqlite3
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
BASE = Path.home() / '.local/share'
sys.path[:0] = [str(BASE / 'taller'), str(Path(os.environ.get('NIMBO_CENTRO', BASE / 'nimbo-centro')))]
import dia
import dia_motor
import navegador_motor as nav
import nimbo_hallar as hallar
import nimbo_mesas as mesas
import recogida
import telefono_motor as tel_motor
import telefono_vista as tel

ARCH, TERM, WEB = list(mesas.OWN)[:3]


class Casa(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.d = Path(self.dir.name)

    def put(self, where, name, value):
        p = mock.patch.object(where, name, value)
        p.start()
        self.addCleanup(p.stop)


class Mesas(Casa):
    def setUp(self):
        super().setUp()
        self.put(mesas, 'PATH', self.d / 'mesas.json')
        self.clients = {'k1': {'app': ARCH, 'title': 'uno', 'screen': 'A', 'space': 0}, 'k2': {'app': TERM + '.desktop', 'title': 'dos', 'screen': 'A', 'space': 0}, 'k3': {'app': 'org.kde.kate', 'title': 'x', 'screen': 'B', 'space': 2}, 'k4': {'app': WEB, 'title': 'Privada', 'screen': 'B', 'space': 1}}
        self.inside = {ARCH: [{'titulo': 'uno', 'tabs': ['/a'], 'at': 0}], TERM: [{'titulo': 'dos', 'tabs': ['/b'], 'at': 0}], WEB: []}
        self.photo = mesas.picture(self.clients, {'A|0': {'d': 'h', 's': .5, 'a': 'k1', 'b': 'k2'}, 'B|1': 'k4'}, {'A|0': 'k2', 'B|1': 'k4'}, {'A': 0, 'B': 2}, self.inside, {'A': [('claude', 'c1')]})

    def test_foto(self):
        self.assertEqual([w['app'] for w in self.photo['ventanas']], [ARCH, TERM, 'org.kde.kate'])
        self.assertNotIn('Privada', json.dumps(self.photo))
        self.assertEqual(self.photo['reparto'], {'A|0': {'d': 'h', 's': .5, 'a': 'v0', 'b': 'v1'}})
        self.assertEqual(self.photo['delante'], {'A|0': 'v1'})

    def test_guardar_y_volver(self):
        one = mesas.save('Bar', self.photo)
        two = mesas.save('bar ', {**self.photo, 'charlas': {}})
        self.assertEqual((one['id'], len(mesas.load()), two['charlas']), (two['id'], 1, {}))
        self.assertEqual(mesas.back(one['id'])['charlas'], {'A': [['claude', 'c1']]})
        self.assertEqual(mesas.PATH.stat().st_mode & 0o77, 0)
        with self.assertRaises(ValueError):
            mesas.save(' ', self.photo)
        mesas.PATH.write_text('{roto')
        self.assertEqual(mesas.load(), [])

    def test_no_duplica(self):
        mesa = mesas.save('Bar', self.photo)
        self.assertEqual([k for _r, k in mesas.plan(mesa, self.clients, self.inside, ['A', 'B'])], ['k1', 'k2', 'k3'])
        steps = mesas.plan(mesa, {}, {}, ['Z'])
        self.assertEqual({r['pantalla'] for r, _k in steps}, {'Z'})
        other = {ARCH: [{'titulo': 'uno', 'tabs': ['/otra'], 'at': 0}]}
        self.assertEqual(mesas.plan(mesa, {'k1': self.clients['k1']}, other, ['A'])[0][1], '')
        self.assertEqual(mesas.swap({'d': 'h', 's': .5, 'a': 'v0', 'b': 'v1'}, {'v1': 'n'}), 'n')


class Hallar(Casa):
    def test_ordenes(self):
        path = self.d / 'h'
        path.write_bytes(b': 100:0;ls caldera\n: 200:0;echo uno \\\ndos caldera\n: 300:0;export K=sk-ant-REDACTED\n: 400:0;ls caldera\n')
        rows = hallar.orders(['caldera'], path=path)
        self.assertEqual([r['at'] for r in rows], [400, 200])

    def test_webs_y_dias(self):
        db = self.d / 'n.db'
        with sqlite3.connect(db) as c:
            c.execute('CREATE TABLE visitas(url,titulo,at)')
            c.execute('CREATE TABLE guardadas(url,titulo,at)')
            c.execute("INSERT INTO visitas VALUES('https://x.es/caldera','Calderas de gas',5)")
        self.assertEqual(hallar.webs(['caldera', 'gas'], path=db)[0]['act'], ('web', 'https://x.es/caldera'))
        self.assertEqual(hallar.words('lo de la caldera'), ['caldera'])
        now = time.mktime((2026, 12, 26, 12, 0, 0, 0, 0, -1))
        self.assertEqual([hallar.day(now - n * 86400, now) for n in (0, 1, 3, 20, 800)], ['Hoy', 'Ayer', 'Miércoles', 'Este último mes', '2024'])


class Dia(unittest.TestCase):
    def test_historia(self):
        now = time.mktime((2026, 12, 26, 12, 0, 0, 0, 0, -1))
        row = lambda **k: {'at': now - 60, 'text': 'algo', 'team': [], 'files': [], 'answer': '', 'fail': '', 'busy': False} | k
        self.assertIn('tranquila', dia_motor.story([row(at=now - 90000)], {}, now)[0]['lineas'][0][1])
        got = dia_motor.story([row(answer='ok', team=['x']), row(fail='no'), row(busy=True, team=['x', 'raro'])], {'x': ('Fábrica', 'Código')}, now)
        self.assertEqual([s['titulo'] for s in got], ['Tu sábado 26 de diciembre', 'Fábrica', 'Tus pedidos', 'Queda a medias'])
        self.assertEqual(got[1]['lineas'][0][0], 'marcha')

    def test_bateria(self):
        with tempfile.TemporaryDirectory() as d:
            for name, kind, on in (('BAT0', 'Battery', None), ('AC', 'Mains', '0')):
                (Path(d) / name).mkdir()
                (Path(d) / name / 'type').write_text(kind)
                if on:
                    (Path(d) / name / 'online').write_text(on)
            self.assertTrue(dia.on_battery(Path(d)))
            (Path(d) / 'AC/online').write_text('1')
            self.assertFalse(dia.on_battery(Path(d)))


class Recoger(unittest.TestCase):
    def test_lo_cerrado(self):
        hub = SimpleNamespace(glass_breaks=False)
        r = recogida.Recogida(hub)
        r.tell(ARCH, json.dumps({'titulo': 'uno', 'tabs': ['/a'], 'at': 0}))
        with mock.patch.dict(sys.modules, {'vitral_escritorio': SimpleNamespace(app_name=lambda a: 'X'), 'espacio_vista': SimpleNamespace(tint=lambda a: '#ffffff')}):
            r.broke({'app': ARCH, 'title': 'uno', 'screen': 'A', 'space': 1}, None)
            r.broke({'app': WEB, 'title': 'Privada'}, None)
            r.broke({'app': 'org.kde.kate', 'title': 'fugaz', 'born': time.time()}, None)
        self.assertEqual([(x['titulo'], x['dentro']) for x in r.rows], [('uno', {'tabs': ['/a'], 'at': 0})])


class Movil(Casa):
    def test_adb(self):
        self.put(tel, 'FILE', self.d / 't.json')
        said = {('devices', '-l'): 'List\nR5 unauthorized usb:1\n1.2.3.4:5 device model:Pixel_9 x\n', ('mdns', 'services'): ''}
        with mock.patch.object(tel_motor, 'adb', lambda *a, **k: said.get(a, 'failed')):
            self.assertEqual(tel.phones()['moviles'], {'R5': ('unauthorized', 'R5'), '1.2.3.4:5': ('device', 'Pixel 9')})
            for spot, code in (('mal', '123456'), ('1.2.3.4:55', '12'), ('1.2.3.4:55', '123456')):
                with self.assertRaises(ValueError):
                    tel.pair(spot, code)
        self.assertIn('--no-audio', tel.order('s', 'n'))
        tel.options(sonido=True)
        self.assertNotIn('--no-audio', tel.order('s', 'n'))


class Navegador(unittest.TestCase):
    def test_direcciones(self):
        self.assertEqual(nav.where('ejemplo.es'), 'https://ejemplo.es')
        self.assertTrue(nav.where('cómo arreglar una caldera').startswith('https://'))
        self.assertNotIn('javascript:', nav.where('javascript:alert(1)')[:11])
        self.assertTrue(nav.blocked('www.google-analytics.com', 'ejemplo.es'))
        self.assertFalse(nav.blocked('img.ejemplo.es', 'ejemplo.es'))


if __name__ == '__main__':
    unittest.main()
