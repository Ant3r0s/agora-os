"""La cámara fundida con una ventana: a qué borde va y dónde queda, sin cambiar la ventana.   python pruebas/test_acople.py"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'nimbo-centro'))
import acople  # noqa: E402

FRAME, HOLE = (10, 55, 1346, 627), (18, 82, 1330, 592)


class Acople(unittest.TestCase):
    def test_borde(self):
        for box, side in (((1150, 300, 149, 84), 'derecha'), ((1250, 300, 149, 84), 'derecha'), ((20, 300, 149, 84), 'izquierda'), ((600, 60, 149, 84), 'arriba'), ((600, 590, 149, 84), 'abajo'),
                          ((600, 300, 149, 84), ''), ((1203, 676, 149, 84), ''), ((1200, 60, 149, 84), 'derecha')):
            self.assertEqual(acople.side_of(FRAME, box), side, box)

    def test_dentro_y_pegada(self):
        for side in acople.SIDES:
            for want in ((149, 84), (302, 170), (996, 560)):
                for at in (0, .3, .5, 1):
                    for pad in (0, 8):
                        (x, y, w, h), first, last = acople.nest(HOLE, side, at, want, pad)
                        self.assertTrue(HOLE[0] <= x and HOLE[1] <= y and x + w <= HOLE[0] + HOLE[2] and y + h <= HOLE[1] + HOLE[3], (side, want, at))
                        gap = {'izquierda': x - HOLE[0], 'derecha': HOLE[0] + HOLE[2] - x - w, 'arriba': y - HOLE[1], 'abajo': HOLE[1] + HOLE[3] - y - h}[side]
                        self.assertEqual(gap, pad)
                        self.assertAlmostEqual(w / h, 16 / 9, delta=.05)
                        self.assertEqual((first, last), (at == 0, at == 1))

    def test_esquina(self):
        box, first, last = acople.nest(HOLE, 'derecha', .97, (149, 84))      # casi en la esquina: a la esquina
        self.assertTrue(last and not first and box[1] + box[3] == HOLE[1] + HOLE[3])

    def test_no_cabe(self):
        self.assertIsNone(acople.nest((0, 0, 150, 90), 'derecha', .5, (300, 170)))

    def test_vuelve_al_mismo_sitio(self):
        cam = acople.nest(HOLE, 'derecha', .4, (149, 84))[0]
        again = acople.nest(HOLE, 'derecha', acople.along(HOLE, cam, 'derecha'), (149, 84))[0]
        self.assertLess(abs(cam[1] - again[1]), 2)


if __name__ == '__main__':
    unittest.main()
