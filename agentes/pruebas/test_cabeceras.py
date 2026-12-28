"""Los botones propios de los programas: se quitan, se recuerdan y vuelven.   python pruebas/test_cabeceras.py"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'nimbo-centro'))
import cabeceras  # noqa: E402


class Cabeceras(unittest.TestCase):
    def setUp(self):
        self.now, self.sets = 'close:appmenu', 0
        cabeceras.FILE = Path(tempfile.mkdtemp()) / 'cabeceras.json'

        def run(what, *args):
            if what == 'set':
                self.now, self.sets = args[-1], self.sets + 1
            return subprocess.CompletedProcess(args, 0, f"'{self.now}'\n", '')
        cabeceras._run = run

    def test_quita_y_devuelve_los_que_habia(self):
        self.assertTrue(cabeceras.follow())
        self.assertEqual(self.now, ':')
        cabeceras.follow()
        self.assertEqual(self.sets, 1)                      # si ya está como toca, no se toca
        cabeceras.follow(loose=True)
        self.assertEqual(self.now, 'close:appmenu')
        cabeceras.follow()
        self.assertEqual(self.now, ':')

    def test_apagado(self):
        cabeceras.settings(quitar=False)
        cabeceras.follow()
        self.assertEqual((self.now, self.sets), ('close:appmenu', 0))

    def test_apagarlo_devuelve(self):
        cabeceras.follow()
        cabeceras.settings(quitar=False)
        cabeceras.follow()
        self.assertEqual(self.now, 'close:appmenu')


if __name__ == '__main__':
    unittest.main()
