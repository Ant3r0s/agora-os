"""La cámara unida a una ventana: a qué borde va y cuánto se aparta la aplicación.   python pruebas/test_acople.py"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path.home() / '.local/share/nimbo-centro'))
import acople  # noqa: E402

FRAME = (10, 55, 1346, 627)


def cross(a, b):
    return max(0, min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])) * max(0, min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]))


class Acople(unittest.TestCase):
    def test_borde(self):
        for box, side in (((1150, 300, 149, 84), 'derecha'), ((1250, 300, 149, 84), 'derecha'), ((20, 300, 149, 84), 'izquierda'), ((600, 60, 149, 84), 'arriba'), ((600, 590, 149, 84), 'abajo'),
                          ((600, 300, 149, 84), ''), ((1203, 676, 149, 84), ''), ((1200, 60, 149, 84), 'derecha')):
            self.assertEqual(acople.side_of(FRAME, box), side, box)

    def test_no_se_pisan(self):
        hole = (18, 82, 1330, 592)
        for side in acople.SIDES:
            for want in ((149, 84), (302, 170), (747, 420), (996, 560)):
                for at in (0, .5, 1):
                    rest, cam, free = acople.carve(hole, side, at, want)
                    for box in (rest, cam, *(f for f in free if f[2] > 0 and f[3] > 0)):
                        self.assertTrue(hole[0] <= box[0] and hole[1] <= box[1] and box[0] + box[2] <= hole[0] + hole[2] and box[1] + box[3] <= hole[1] + hole[3], (side, want, at, box))
                    self.assertEqual(cross(rest, cam), 0)
                    self.assertTrue(all(cross(f, cam) == 0 for f in free if f[2] > 0 and f[3] > 0))
                    self.assertAlmostEqual(cam[2] / cam[3], 16 / 9, delta=.05)
                    self.assertGreater(rest[2] * rest[3], hole[2] * hole[3] * .5)

    def test_no_cabe(self):
        self.assertIsNone(acople.carve((0, 0, 300, 200), 'derecha', .5, (300, 170)))
        self.assertIsNone(acople.carve((0, 0, 900, 600), 'derecha', .5, (300, 170), (850, 0)))

    def test_vuelve_al_mismo_sitio(self):
        hole = (18, 82, 1330, 592)
        cam = acople.carve(hole, 'derecha', .4, (149, 84))[1]
        again = acople.carve(hole, 'derecha', acople.along(hole, cam, 'derecha'), (149, 84))[1]
        self.assertLess(abs(cam[1] - again[1]), 9)


if __name__ == '__main__':
    unittest.main()
