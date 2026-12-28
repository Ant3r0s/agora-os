"""El escritorio: cada cosa en su sitio, los colores en su carpeta y nada que se pierda de vista."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path[:0] = [os.environ.get('AGORA', str(Path.home() / '.local/share/nimbo-centro')), str(Path.home() / '.local/share/taller')]
from PyQt6.QtTest import QTest  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])
import archivos_motor as A  # noqa: E402
import archivos_piezas as P  # noqa: E402
import carpetas_color as C  # noqa: E402
import escritorio_iconos as E  # noqa: E402


class Cuentas(unittest.TestCase):
    def test_cada_una_en_su_celda_y_las_nuevas_en_columna(self):
        cells, left = E.spread(['a', 'b', 'c'], {'b': {'p': 'pc', 'c': 3, 'r': 1}}, 5, 2)
        self.assertEqual((cells, left), ({'b': (3, 1), 'a': (0, 0), 'c': (0, 1)}, []))

    def test_dos_en_el_mismo_sitio_no_se_tapan(self):
        here = {'p': 'pc', 'c': 1, 'r': 1}
        cells, _ = E.spread(['a', 'b'], {'a': here, 'b': here}, 4, 4)
        self.assertEqual(cells['a'], (1, 1))
        self.assertNotEqual(cells['b'], (1, 1))

    def test_lo_que_no_cabe_se_cuenta(self):
        cells, left = E.spread(list('abcde'), {'e': {'p': 'pc', 'c': 40, 'r': 9}}, 2, 2)
        self.assertEqual((len(cells), left), (4, ['e']))
        self.assertLess(max(cells.values()), (2, 2))

    def test_las_de_casa_van_antes_que_las_de_la_otra_pantalla(self):
        spots = {'a': {'p': 'hdmi', 'c': 0, 'r': 0}, 'b': {'p': 'pc', 'c': 0, 'r': 0}}
        cells, _ = E.spread(['a', 'b'], spots, 3, 3, lambda s: s['p'] == 'pc')
        self.assertEqual(cells['b'], (0, 0))
        self.assertEqual(spots['a'], {'p': 'hdmi', 'c': 0, 'r': 0})      # su sitio en el HDMI no se toca

    def test_un_ajuste_roto_no_rompe_nada(self):
        for bad in (None, [], {'sitios': 3}, {'sitios': {'x': {'c': 'a', 'r': 1}, 'y': {'c': -1, 'r': 0}, 'z': None}, 'tamano': 'enorme'}):
            self.assertEqual(E.clean(bad), {'tamano': 'normal', 'ver': True, 'sitios': {}})


class Carpeta(unittest.TestCase):
    def setUp(self):
        self.box = tempfile.TemporaryDirectory(dir=Path.home() / '.cache')
        self.d = Path(self.box.name) / 'Escritorio'
        self.d.mkdir()
        self.old = E.FILE, A.STATE
        E.FILE = Path(self.box.name) / 'conf/escritorio.json'
        A.STATE = Path(self.box.name) / 'estado'

    def tearDown(self):
        E.FILE, A.STATE = self.old
        self.box.cleanup()

    def wait(self, ok):
        for _ in range(60):
            if ok():
                return True
            QTest.qWait(50)
        return False

    def test_el_color_sigue_a_la_carpeta(self):
        one = self.d / 'Una'
        one.mkdir()
        self.assertEqual(C.paint([str(one)], '#ee4f9b'), [])
        self.assertEqual(P.kind_of(P.Fila.of(str(one)))[1], '#ee4f9b')
        two = A.call_it(str(one), 'Otra')
        self.assertEqual(C.color_of(two), '#ee4f9b')
        copy = A.carry([two], str(self.d))['puestos'][0]
        self.assertEqual(C.color_of(copy), '#ee4f9b')
        C.paint([two], '')
        self.assertEqual((C.color_of(two), P.kind_of(P.Fila.of(two))[1]), ('', C.USUAL))
        self.assertEqual(C.paint([two], ''), [])         # quitarlo dos veces no es un fallo

    def test_sin_portal_las_rutas_llegan_igual(self):
        from PyQt6.QtCore import QMimeData
        data = QMimeData()
        data.setData('x-special/gnome-copied-files', b'cut\nfile:///tmp/a%20b.txt\nhttps://x.es/c')
        self.assertEqual(P.opened(data), (['/tmp/a b.txt'], True))

    def test_un_color_inventado_no_entra(self):
        one = self.d / 'Una'
        one.mkdir()
        with self.assertRaises(ValueError):
            C.paint([str(one)], 'rojo')
        os.setxattr(one, C.MARK, b'url(x)')
        self.assertEqual(C.color_of(one), '')
        self.assertIn('ya no está', C.paint([str(self.d / 'nada')], '#ee4f9b')[0])

    def test_un_cambio_de_nombre_hecho_fuera_conserva_el_sitio(self):
        (self.d / 'Una').mkdir()
        shelf = E.Estante(self.d)
        self.assertTrue(self.wait(lambda: shelf.rows))
        shelf.put('Una', 'hdmi', (4, 2))
        shelf.save()
        os.rename(self.d / 'Una', self.d / 'Dos')
        self.assertTrue(self.wait(lambda: 'Dos' in shelf.spots))
        self.assertEqual([shelf.spots['Dos'][k] for k in 'pcr'], ['hdmi', 4, 2])
        self.assertIn('Dos', json.loads(E.FILE.read_text())['sitios'])

    def test_lo_que_llega_y_el_color_se_ven_solos(self):
        shelf = E.Estante(self.d)
        QTest.qWait(200)
        (self.d / 'Nueva').mkdir()
        self.assertTrue(self.wait(lambda: [r.name for r in shelf.rows] == ['Nueva']))
        C.paint([str(self.d / 'Nueva')], '#f5b21d')
        self.assertTrue(self.wait(lambda: shelf.rows and shelf.rows[0].color == '#f5b21d'))


class Abierto(unittest.TestCase):
    def test_con_archivos_ya_abierto_se_abre_otra_carpeta(self):
        """En un bus propio y vacío: aquí no arranca ningún servicio de verdad."""
        import subprocess
        code = Path(E.__file__).with_name('archivos.py')
        with tempfile.TemporaryDirectory(dir=Path.home() / '.cache') as box:
            box = Path(box)
            folder = box / '- Sin título - Completo'
            folder.mkdir()
            (box / 'bus.conf').write_text(f'''<!DOCTYPE busconfig PUBLIC "-//freedesktop//DTD D-Bus Bus Configuration 1.0//EN" "http://www.freedesktop.org/standards/dbus/1.0/busconfig.dtd">
<busconfig><type>session</type><listen>unix:path={box}/bus</listen><policy context="default"><allow send_destination="*" eavesdrop="true"/><allow eavesdrop="true"/><allow own="*"/></policy></busconfig>''')
            env = {**os.environ, 'QT_QPA_PLATFORM': 'offscreen', 'XDG_CONFIG_HOME': f'{box}/conf', 'XDG_STATE_HOME': f'{box}/estado', 'DBUS_SESSION_BUS_ADDRESS': f'unix:path={box}/bus', 'QT_NO_XDG_DESKTOP_PORTAL': '1', 'GTK_USE_PORTAL': '0'}
            quiet = {'env': env, 'stdout': subprocess.DEVNULL, 'stderr': subprocess.DEVNULL}
            state = lambda: subprocess.run(['gdbus', 'call', '--session', '-d', 'org.nimbo.Archivos', '-o', '/Archivos', '-m', 'org.nimbo.Archivos.Estado'], env=env, capture_output=True, text=True, timeout=5).stdout
            mine = [subprocess.Popen(['dbus-daemon', '--nofork', f'--config-file={box}/bus.conf'], **quiet)]
            try:
                self.assertTrue(self.wait((box / 'bus').exists))
                mine.append(subprocess.Popen([sys.executable, str(code), str(box)], **quiet))
                self.assertTrue(self.wait(state))
                subprocess.run([sys.executable, str(code), str(folder)], timeout=10, **quiet)
                self.assertTrue(self.wait(lambda: 'Completo' in state()), state())
            finally:
                for p in reversed(mine):
                    p.kill()
                    p.wait()

    wait = Carpeta.wait


if __name__ == '__main__':
    unittest.main()
