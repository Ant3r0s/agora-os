"""El brillo de cada pantalla y bajarlas de noche, sin tocar ninguna de verdad.   python pruebas/test_luz.py"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path.home() / '.local/share/nimbo-centro'))
import luz  # noqa: E402

TMP = Path(tempfile.mkdtemp())
luz.FILE = TMP / 'luz.json'


class Luz(unittest.TestCase):
    def setUp(self):
        self.now, self.sent, self.dead = {'3': [80, 100], '4': [30, 60]}, [], False
        self.lap = 90
        luz.wires = lambda: {'HDMI-A-1': 3, 'DP-1': 4}
        luz.FILE.unlink(missing_ok=True)

        def out(*argv, wait=6):
            if argv[0] == 'brightnessctl':
                if 'set' in argv:
                    self.lap = int(argv[-1][:-1])
                    return ''
                return f'amdgpu_bl1,backlight,1,{self.lap}%,255\n'
            if self.dead:
                return None
            bus = argv[2]
            if 'setvcp' in argv:
                self.now[bus][0] = int(argv[-1])
                self.sent.append((bus, int(argv[-1])))
                return ''
            return f'VCP 10 C {self.now[bus][0]} {self.now[bus][1]}\n'
        luz.out = out

    def test_leer_y_poner(self):
        self.assertEqual([(s['id'], s['valor']) for s in luz.screens()], [('portatil', 90), ('HDMI-A-1', 80), ('DP-1', 50)])
        self.assertTrue(luz.put('DP-1', 50))
        self.assertEqual(self.sent, [('4', 30)])                                  # cada monitor tiene su escala
        luz.put('HDMI-A-1', 0)
        luz.put('portatil', 0)
        self.assertEqual((self.now['3'][0], self.lap), (luz.LEAST, luz.LEAST))     # nunca a oscuras

    def test_mudo(self):
        self.dead = True
        self.assertEqual([s['id'] for s in luz.screens()], ['portatil'])
        self.assertFalse(luz.put('HDMI-A-1', 50))
        self.assertFalse(luz.put('VGA-9', 50))

    def test_noche(self):
        self.assertFalse(luz.follow(True))                                        # apagado de fábrica
        luz.save(noche=True, nivel=40)
        self.assertTrue(luz.follow(True))
        self.assertEqual((self.lap, self.now['3'][0], self.now['4'][0]), (40, 40, 24))
        self.assertFalse(luz.follow(True))
        luz.put('portatil', 70)                                                   # lo cambia la persona
        self.assertTrue(luz.follow(False))
        self.assertEqual((self.lap, self.now['3'][0], self.now['4'][0]), (70, 80, 30))
        self.assertFalse(luz.follow(False))

    def test_archivo_roto(self):
        luz.FILE.write_text('[1,2')
        self.assertEqual(luz.settings(), {'noche': False, 'nivel': 40, 'antes': None})


if __name__ == '__main__':
    unittest.main()
