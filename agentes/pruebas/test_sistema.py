"""Zonas, discos, tiempo, pizarra y emojis: solo cuentas. Los discos son inventados y ninguna orden sale de aquí."""
import math
import sys
import unittest
from pathlib import Path
from unittest import mock

HOME = Path.home()
sys.path[:0] = [str(HOME / '.local/share/nimbo-centro'), str(HOME / '.local/share/taller')]
import cielo_motor as cielo  # noqa: E402
import discos_motor as discos  # noqa: E402
import emojis_motor as emojis  # noqa: E402
import mosaico  # noqa: E402
import pizarra_motor as pizarra  # noqa: E402


def part(path, spot=None, kind='ext4', **more):
    return {'path': path, 'type': 'part', 'size': 10**9, 'fstype': kind, 'label': None, 'mountpoints': [spot], **more}


INSIDE = {'path': '/dev/nvme0n1', 'type': 'disk', 'size': 256 * 10**9, 'model': 'Interno', 'tran': 'nvme', 'rm': False, 'hotplug': False, 'children': [part('/dev/nvme0n1p1', '/boot'), part('/dev/nvme0n1p2', '/')]}
STICK = {'path': '/dev/sdz', 'type': 'disk', 'size': 16 * 10**9, 'model': 'Falsa  USB', 'tran': 'usb', 'rm': True, 'hotplug': True, 'children': [part('/dev/sdz1', '/run/media/x/FOTOS', 'exfat', label='FOTOS')]}


class Zonas(unittest.TestCase):
    def test_formas(self):
        for n, rows in mosaico.FORMS.items():
            for name, form in rows:
                keys = [f'v{k}' for k in range(n)]
                tree = mosaico.fill(form, keys)
                self.assertEqual(sorted(mosaico.leaves(tree)), keys, name)
                self.assertEqual(mosaico.valid(tree), tree, name)
                boxes = list(mosaico.rects(tree, (0, 0, 1880, 900), 12).values())
                for a in range(n):
                    self.assertGreater(min(boxes[a][2:]), 150, name)
                    for b in range(a):
                        x, y = boxes[a], boxes[b]
                        self.assertTrue(x[0] + x[2] <= y[0] or y[0] + y[2] <= x[0] or x[1] + x[3] <= y[1] or y[1] + y[3] <= x[1], name)

    def test_huecos_de_menos(self):
        self.assertEqual(sorted(mosaico.leaves(mosaico.fill(mosaico.FORMS[4][0][1], ['a', 'b', 'c']))), ['a', 'b', 'c'])

    def test_guardar_la_forma(self):
        tree = mosaico.fill(mosaico.FORMS[5][0][1], list('abcde'))
        self.assertEqual(sorted(mosaico.leaves(mosaico.blank(tree))), list('01234'))
        self.assertEqual(mosaico.rects(mosaico.fill(mosaico.blank(tree), mosaico.leaves(tree)), (0, 0, 999, 700), 12), mosaico.rects(mosaico.valid(tree), (0, 0, 999, 700), 12))

    def test_minimos(self):
        tree = mosaico.h(.5, 'a', mosaico.v(.5, 'b', 'c'))
        got = mosaico.rects(mosaico.suit(tree, (0, 0, 1000, 600), {'a': (700, 100), 'c': (100, 400)}, 12), (0, 0, 1000, 600), 12)
        self.assertGreaterEqual(got['a'][2], 699)
        self.assertGreaterEqual(got['c'][3], 399)
        tight = mosaico.rects(mosaico.suit(tree, (0, 0, 500, 300), {'a': (700, 100), 'b': (700, 400)}, 12), (0, 0, 500, 300), 12)
        self.assertTrue(all(r[2] > 0 and r[3] > 0 for r in tight.values()))

    def test_repartir(self):
        for n in range(1, 9):
            self.assertEqual(len(mosaico.leaves(mosaico.spread([str(k) for k in range(n)]))), n)


class Discos(unittest.TestCase):
    def test_de_quien_es(self):
        rows = {d['dev']: d for d in discos.fold([INSIDE, STICK, {'path': '/dev/zram0', 'type': 'disk', 'size': 9}])}
        self.assertEqual(set(rows), {'/dev/nvme0n1', '/dev/sdz'})
        self.assertTrue(rows['/dev/nvme0n1']['sistema'] and not rows['/dev/nvme0n1']['suelto'])
        self.assertTrue(rows['/dev/sdz']['suelto'] and not rows['/dev/sdz']['sistema'])
        self.assertEqual((rows['/dev/sdz']['nombre'], rows['/dev/sdz']['partes'][0]['nombre']), ('Falsa USB', 'FOTOS'))

    def test_arrancar_desde_usb(self):
        usb = {**STICK, 'children': [part('/dev/sdz1', '/')]}
        self.assertFalse(discos.fold([usb])[0]['suelto'])

    def test_cifrado_en_uso(self):
        usb = {**STICK, 'children': [{**part('/dev/sdz1', None, 'crypto_LUKS'), 'children': [{'mountpoints': ['/home']}]}]}
        self.assertTrue(discos.fold([usb])[0]['sistema'])

    def test_no_se_toca_lo_del_equipo(self):
        def never(*_a, **_k):
            raise AssertionError('no debía llegar a ninguna orden')
        inside, stick = discos.fold([INSIDE])[0], discos.fold([STICK])[0]
        with mock.patch.object(discos, 'run', never), mock.patch.object(discos, 'disks', lambda: [inside]):
            self.assertRaises(ValueError, discos.eject, inside)
            self.assertRaises(ValueError, discos.wipe, inside, 'exfat', 'x')
            self.assertRaises(ValueError, discos.wipe, stick, 'exfat', 'x')                          # ya no está
        with mock.patch.object(discos, 'run', never), mock.patch.object(discos, 'disks', lambda: [{**stick, 'tamano': 5}]):
            self.assertRaises(ValueError, discos.wipe, stick, 'exfat', 'x')                          # hay otro en su sitio
        with mock.patch.object(discos, 'run', never), mock.patch.object(discos, 'disks', lambda: [stick]), mock.patch.object(discos, 'ours', lambda _d: True):
            self.assertRaises(ValueError, discos.wipe, stick, 'exfat', 'x')                          # el segundo seguro
        self.assertTrue(discos.ours('/dev/no-existe'))

    def test_ocupada(self):
        said = mock.Mock(returncode=1, stderr='Error: target is busy')
        stick = discos.fold([STICK])[0]
        with mock.patch.object(discos, 'disks', lambda: [stick]), mock.patch.object(discos, 'run', lambda args, *_a: said) as _:
            self.assertRaisesRegex(ValueError, 'usando', discos.eject, stick)

    def test_aviso(self):
        stick, told, done = discos.fold([STICK])[0], [], []

        def run(args, *_a):
            told.append(args)
            return mock.Mock(stdout='sacar\n' if '-A' in args else '', returncode=0)
        with mock.patch.object(discos, 'disks', lambda: [stick]), mock.patch.object(discos, 'run', run), mock.patch.object(discos, 'eject', lambda d: done.append(d['dev'])):
            discos.tell('/dev/sdz1')
        self.assertEqual((done, told[0][-2], told[-1][-2]), (['/dev/sdz'], 'FOTOS', 'Ya puedes sacarla'))
        with mock.patch.object(discos, 'disks', lambda: discos.fold([INSIDE])), mock.patch.object(discos, 'run', lambda *_a: self.fail('del equipo no se avisa')), mock.patch('time.sleep'):
            discos.tell('/dev/nvme0n1p2')

    def test_tamanos(self):
        self.assertEqual([discos.size(n) for n in (500, 16e9, 256e9, 2e12)], ['500 B', '16,0 GB', '256 GB', '2,0 TB'])


class Tiempo(unittest.TestCase):
    hour = staticmethod(lambda h, pop=0, code=0: {'hora': f'{h:02d}:00', 'lluvia': pop, 'codigo': code, 'grados': 9})
    day = staticmethod(lambda top, low=5, uv=1: {'max': top, 'min': low, 'uv': uv})

    def test_frase(self):
        dry, h, d = [self.hour(k) for k in range(12)], self.hour, self.day
        self.assertEqual(cielo.phrase(dry, [d(15), d(15)]), 'Sin lluvia a la vista.')
        self.assertIn('hacia las 03:00', cielo.phrase(dry[:3] + [h(3, 80, 61)], [d(15)]))
        self.assertIn('Nevará', cielo.phrase(dry[:3] + [h(3, 80, 73)], [d(1)]))
        self.assertIn('hasta las 01:00', cielo.phrase([h(0, 70, 61), h(1, 5)], [d(15)]))
        self.assertIn('bajará 8', cielo.phrase(dry, [d(20), d(12)]))

    def test_sol(self):
        self.assertIsNone(cielo.sun_at('23:00', '08:00', '18:00'))
        self.assertAlmostEqual(cielo.sun_at('13:00', '08:00', '18:00'), .5)
        self.assertEqual(cielo.rumbo(359), 'norte')
        self.assertEqual(cielo.said(12345)[1], 'nube')


class Pizarra(unittest.TestCase):
    circle = [[100 + 60 * math.cos(k / 30 * math.tau) + k % 3, 100 + 57 * math.sin(k / 30 * math.tau)] for k in range(31)]

    def test_adivinar(self):
        self.assertEqual(pizarra.guess(self.circle)[0], 'ovalo')
        a, b = pizarra.guess(self.circle)[1]
        self.assertAlmostEqual(b[0] - a[0], b[1] - a[1])
        square = [[k * 10, 0] for k in range(11)] + [[100, k * 8] for k in range(11)] + [[100 - k * 10, 80] for k in range(11)] + [[0, 80 - k * 8] for k in range(11)]
        self.assertEqual(pizarra.guess(square)[0], 'caja')
        roof = [[50 + k * 5, k * 10] for k in range(11)] + [[100 - k * 10, 100] for k in range(11)] + [[k * 5, 100 - k * 10] for k in range(11)]
        self.assertEqual(pizarra.guess(roof)[0], 'triangulo')
        self.assertEqual(pizarra.guess([[k * 10, 5 + k % 2] for k in range(12)])[0], 'linea')
        self.assertIsNone(pizarra.guess([[k * 8, 40 * math.sin(k)] for k in range(30)]))

    def test_tocar_y_limpiar(self):
        ring = {'t': 'ovalo', 'c': 'tinta', 'g': 3, 'p': [[0, 0], [100, 100]], 'x': ''}
        self.assertTrue(pizarra.touches(ring, (100, 50), 6))
        self.assertFalse(pizarra.touches(ring, (50, 50), 6))
        self.assertEqual(pizarra.clean([{'t': 'virus'}, 7, {**ring, 'p': [['a', 1]]}, {**ring, 'p': [[float('nan'), 1]]}]), [])
        self.assertEqual(len(pizarra.clean([ring])), 1)
        self.assertLess(len(pizarra.thin([[k, 0] for k in range(500)], .5)), 3)
        self.assertEqual(pizarra.extent([]), (0, 0, 0, 0))


class Emojis(unittest.TestCase):
    def test_buscar(self):
        rows = emojis.emojis()
        self.assertGreater(len(rows), 3000)
        for words, sign in (('corazón rojo', '❤️'), ('ESPAÑA', '🇪🇸'), ('cafe', '☕'), ('risa', '😂')):
            self.assertEqual(emojis.find(rows, words)[0]['s'], sign)
        self.assertEqual(emojis.find(rows, 'zzzz'), [])
        self.assertEqual(emojis.find(emojis.signs(), 'euro')[0]['s'], '€')
        self.assertRaises(Exception, emojis.read, b'\0\0\0\0basura')


if __name__ == '__main__':
    unittest.main()
