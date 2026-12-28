"""El hueco entre las ventanas, la barra y las esquinas (hueco.py)."""
import sys
import tempfile
import unittest
from pathlib import Path

BASE = Path.home() / '.local/share'
sys.path[:0] = [str(BASE / 'nimbo-centro'), str(BASE / 'taller')]
import hueco  # noqa: E402


class Pruebas(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        hueco.CONF, hueco._kept, hueco._stamp = Path(self.dir.name) / 'hueco.json', {}, None

    def test_normal(self):
        self.assertEqual(hueco.of('eDP-1'), (0.0, 0.0))
        self.assertEqual((hueco.gaps(True, 0), hueco.gaps(False, 0)), ((55, 86), (62, 102)))

    def test_cuanto_mas_cerca_mas_pequena(self):
        for compact in (True, False):
            rows = [hueco.gaps(compact, t / 20) for t in range(21)]
            self.assertEqual(rows, sorted(rows, reverse=True))
            side, high, *_ = hueco.bar(compact, 1)
            self.assertGreater(high, side)

    def test_arrastrar(self):
        self.assertEqual(hueco.split(5, 50), (0.0, 0))       # se agarra a su sitio
        self.assertEqual(hueco.split(25, 50), (.5, 0))
        self.assertEqual(hueco.split(400, 50), (1.0, 0))
        self.assertEqual(hueco.split(-80, 50), (0.0, 80))

    def test_guardar(self):
        hueco.everywhere(.5)
        hueco.hold('HDMI-A-1', 1, 7)
        hueco.save()
        hueco._kept, hueco._stamp = {}, None
        self.assertEqual((hueco.of('HDMI-A-1'), hueco.of('eDP-1')), ((1.0, 1.0), (.5, .5)))
        hueco.CONF.write_text('{"HDMI-A-1": "roto"')
        self.assertEqual(hueco.of('HDMI-A-1'), (1.0, 1.0))


class Actividad(unittest.TestCase):
    def test_el_estado_del_equipo_no_se_pisa(self):
        text = (BASE / 'nimbo-centro/seguridad_vista.py').read_text().split('def sync_actividad')[1].split('\n    def ')[0]
        self.assertEqual(text.count(' state = '), 1)


if __name__ == '__main__':
    unittest.main()
