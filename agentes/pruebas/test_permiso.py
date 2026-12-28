"""Compartir pantalla: se entiende lo que guarda KDE, y lo recordado solo vale si sigue ahí."""
import sys
import unittest
from pathlib import Path

LIVE = Path.home() / '.local/share/nimbo-centro'
sys.path[:0] = [str(LIVE), str(Path(__file__).resolve().parents[1])]
import portal_pantalla as pp  # noqa: E402

# Tal como lo escribió KDE 6.8.4 al compartir la pantalla de la esquina 1366x0
KDE = bytes.fromhex('00000004' '0000000e' '006f00750074007000750074007300000009000000000100' '00000a000000000c0031003300360036007800300000000c0072006500670069006f006e' '00000013000000000000000000ffffffffffffffff'
                    '00000016007600690072007400750061006c00530069007a0065' '00000015000000078000000438' '0000000e00770069006e0064006f00770073' '000100000000000019514c6973743c57696e646f77526573746f7265496e666f3e0000000000')


class Permiso(unittest.TestCase):
    def test_igual_que_kde(self):
        self.assertEqual(pp.pack(['1366x0'], []), KDE)
        self.assertEqual(pp.unpack(KDE), (['1366x0'], []))

    def test_ida_y_vuelta(self):
        for got in (([], [('org.a', 'Título ñ')]), (['0x0', '0x457'], [('a', ''), ('b', 'c')])):
            self.assertEqual(pp.unpack(pp.pack(*got)), got)

    def test_lo_que_no_se_entiende(self):
        for bad in (b'', b'\xff' * 60, KDE[:-3], KDE + b'\0'):
            self.assertIsNone(pp.unpack(bad))

    def test_recordado(self):
        import permiso
        open_ = [{'app': 'org.a', 'titulo': 'Uno'}]
        self.assertTrue(permiso.still({'pantallas': ['0x0'], 'ventanas': []}, {'0x0'}, open_))
        self.assertTrue(permiso.still({'pantallas': [], 'ventanas': [['org.a', 'Uno']]}, set(), open_))
        for no in (None, {'pantallas': [], 'ventanas': []}, {'pantallas': ['9x9'], 'ventanas': []}, {'pantallas': [], 'ventanas': [['org.a', 'Otro']]}):
            self.assertFalse(permiso.still(no, {'0x0'}, open_))

    def test_registrado(self):
        import propios
        text = propios.preferred()
        self.assertIn('ScreenCast=nimbopantalla;kde', text)      # KDE detrás, por si acaso
        self.assertNotIn('RemoteDesktop=', text)                 # manejar el equipo de lejos sigue siendo cosa suya


if __name__ == '__main__':
    unittest.main()
