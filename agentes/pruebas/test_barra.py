"""La barra: al cerrarse una ventana los sitios corren y nadie se queda señalando un icono que ya no está."""
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

os.environ['QT_QPA_PLATFORM'] = 'offscreen'
HOME = Path.home()
sys.path[:0] = [str(HOME / '.local/share/nimbo-centro'), str(HOME / '.local/share/taller')]
from PyQt6.QtGui import QIcon  # noqa: E402
from PyQt6.QtWidgets import QApplication, QWidget  # noqa: E402

APP = QApplication.instance() or QApplication(['barra'])
import vitral  # noqa: E402


class Pantalla(QWidget):
    compact = False

    def __init__(self):
        super().__init__()
        self.glass = mock.MagicMock(saving=False)


def row(*names):
    return [(n, n, QIcon(), '#ffffff', lambda: None, None, '') for n in names]


class Barra(unittest.TestCase):
    def setUp(self):
        self.screen = Pantalla()
        self.screen.resize(1366, 768)
        self.bar = vitral.Muelle(self.screen)
        self.told = []
        self.bar.pointed.connect(self.told.append)

    def test_se_cierra_la_ultima(self):
        self.bar.set_items(row('a', 'b', 'c'))
        self.bar.index = 2
        self.bar.set_items(row('a', 'b'))
        self.assertEqual(self.bar.index, -1)
        self.assertEqual(self.told, [-1])
        self.bar.grab()                                  # pintar no revienta

    def test_se_sigue_al_icono(self):
        self.bar.set_items(row('a', 'b', 'c'))
        self.bar.index = self.bar.pressed = 2
        self.bar.set_items(row('b', 'c', 'd'))
        self.assertEqual((self.bar.index, self.bar.pressed), (1, 1))
        self.assertEqual(self.told, [])
        self.bar.grab()

    def test_vacia(self):
        self.bar.set_items(row('a'))
        self.bar.index = 0
        self.bar.set_items([])
        self.assertEqual(self.bar.index, -1)


if __name__ == '__main__':
    unittest.main()
