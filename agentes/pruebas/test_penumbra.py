"""Atenuar sin nadie y devolver siempre el brillo.   python pruebas/test_penumbra.py"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'nimbo-centro'))
import dia  # noqa: E402
import penumbra  # noqa: E402

SAYS = '\x1b[01;32mOutput: \x1b[0;0m1 HDMI-A-1 aa\n\tBrightness control: unsupported\n\x1b[01;32mOutput: \x1b[0;0m2 eDP-1 bb\n\t\x1b[01;33mBrightness control: \x1b[0;0msupported, set to 80% and dimming to {}%\n\tAutomatic brightness: unsupported\n'


class Penumbra(unittest.TestCase):
    def setUp(self):
        home = Path(tempfile.mkdtemp())
        penumbra.FILE, penumbra.MARK = home / 'penumbra.json', home / 'marca'
        self.now, self.deaf, self.sets = 100, 0, 0
        dia.on_battery = lambda: False

        def tell(*argv):
            if argv[1] == '-o':
                return SAYS.format(self.now)
            self.sets += 1
            self.assertEqual([a.rsplit('.', 1)[0] for a in argv[1:]], ['output.eDP-1.dimming'])
            if self.deaf:                                   # la pantalla aún no está lista
                self.deaf -= 1
            else:
                self.now = int(argv[1].rsplit('.', 1)[1])
            return ''
        penumbra._tell = tell

    def test_va_y_vuelve(self):
        penumbra.down()
        self.assertEqual(self.now, 30)
        penumbra.up(sleep=lambda _s: None)
        self.assertEqual((self.now, self.sets), (100, 2))

    def test_insiste_si_no_se_ha_quitado(self):
        penumbra.down()
        self.deaf = 2
        penumbra.up(sleep=lambda _s: None)
        self.assertEqual(self.now, 100)

    def test_si_te_vuelves_a_ir_no_la_sube(self):
        penumbra.down()
        penumbra.up(sleep=lambda s: penumbra.down() if s else None)
        self.assertEqual(self.now, 30)

    def test_apagado_y_con_bateria(self):
        penumbra.down('bateria')
        self.assertEqual(self.now, 100)
        dia.on_battery = lambda: True
        penumbra.down('bateria')
        self.assertEqual(self.now, 30)
        penumbra.up(sleep=lambda _s: None)
        penumbra.settings(activo=False)
        penumbra.down()
        self.assertEqual(self.now, 100)


if __name__ == '__main__':
    unittest.main()
