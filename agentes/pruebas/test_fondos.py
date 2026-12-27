"""Los fondos de vidriera: tres, distintos, y la ciudad solo cuando se abre."""
import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path[:0] = [str(Path.home() / '.local/share' / d) for d in ('nimbo-centro', 'taller')]
import vitral_ciudad as ciudad  # noqa: E402
import vitral_escritorio as escritorio  # noqa: E402
import vitral_fondos as fondos  # noqa: E402


class Fondos(unittest.TestCase):
    def test_uno_para_cada_caso(self):
        class Hub:
            dual = True

        class Pantalla(escritorio.Escritorio):
            def __init__(self, role, dual):
                self.role, self.hub = role, Hub()
                self.hub.dual = dual
        names = [Pantalla(*x).walls() for x in (('primary', True), ('satellite', True), ('primary', False))]
        self.assertEqual(len({k for k, _ in names}), 3)
        self.assertEqual({n for _, n in names}, set(fondos.FONDOS))

    def test_no_se_confunden_con_la_ciudad(self):
        self.assertFalse(set(fondos.FONDOS) & set(ciudad.SCENES))
        self.assertEqual(len({ciudad.picture(s, h) for s in (*fondos.FONDOS, *ciudad.SCENES) for h in ciudad.HOURS}), 15)
        self.assertEqual(set(fondos.LIGHT), set(ciudad.HOURS))

    def test_siempre_el_mismo_dibujo(self):
        a, b = (fondos.Vidriera('mar', 'noche').draw() for _ in range(2))
        self.assertEqual((a.width(), a.height()), (2560, 1440))
        self.assertTrue(a == b)


if __name__ == '__main__':
    unittest.main()
