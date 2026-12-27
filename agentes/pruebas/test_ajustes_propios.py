"""Lo que antes abría una ventana de KDE y ahora vive en Ajustes. Aquí no se cambia nada del equipo: las órdenes se apuntan, no se dan."""
import ast
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

HOME = Path.home()
CENTRO = HOME / '.local/share/nimbo-centro'
sys.path[:0] = [str(CENTRO)]
import ajustes_partes as partes  # noqa: E402
import equipo_motor as equipo  # noqa: E402
import propios  # noqa: E402

CASA = {'id': 'eDP-1', 'x': 0, 'y': 457, 'w': 1366, 'h': 768}
FUERA = {'id': 'HDMI-A-1', 'x': 1366, 'y': 0, 'w': 1920, 'h': 1080}


class Ordenes(unittest.TestCase):
    """Cada ajuste, mirando qué orden daría."""

    def setUp(self):
        self.given = []
        for name, value in (('out', lambda *a, **k: self.given.append(a) or ''), ('kwin', lambda *a: self.given.append(('kwin',)))):
            patch = mock.patch.object(equipo, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def test_la_luz_nocturna_a_tus_horas(self):
        equipo.night_set(cuando='horas', desde='21:30', hasta='07:00')
        text = [' '.join(map(str, a)) for a in self.given]
        self.assertTrue(any('SunsetStart 21:30:00' in t for t in text))
        self.assertTrue(any('Source Times' in t for t in text))

    def test_una_hora_que_no_existe_no_se_guarda(self):
        with self.assertRaises(ValueError):
            equipo.night_set(desde='25:00')
        self.assertEqual(self.given, [])

    def test_el_calor_no_se_sale(self):
        equipo.night_set(calor=99999)
        self.assertEqual(self.given[0][-1], 6500)

    def test_un_proxy_a_medias_no_toca_nada(self):
        for host, port in (('', '80'), ('casa.example', ''), ('casa.example', '70000'), ('casa;rm', '80')):
            with self.assertRaises(ValueError):
                equipo.proxy_set(True, host, port)
        self.assertEqual(self.given, [])

    def test_solo_impresoras(self):
        for uri in ('file:///etc/passwd', '/dev/sda', 'http://x'):
            with self.assertRaises(ValueError):
                equipo.printer_add(uri, 'x')
        equipo.printer_add('ipp://casa/x', 'HP; rara')
        self.assertEqual(self.given[0][:3], ('lpadmin', '-p', 'HP_rara'))

    def test_las_pantallas_solo_se_mueven_si_siguen_ahi(self):
        with mock.patch.object(equipo, 'places', lambda: [CASA, FUERA]):
            with self.assertRaises(ValueError):
                equipo.places_set([CASA])
            self.assertEqual(self.given, [])
            self.assertEqual(equipo.places_set([CASA, FUERA], 'eDP-1'), [CASA, FUERA])
        self.assertIn('output.eDP-1.priority.1', self.given[0])
        self.assertIn('output.HDMI-A-1.position.1366,0', self.given[0])


class Pantallas(unittest.TestCase):
    def test_nunca_quedan_encima_ni_separadas(self):
        for x in range(-2000, 4001, 500):
            for y in range(-1500, 2001, 500):
                a, b = equipo.snap([{**CASA, 'x': x, 'y': y}, FUERA], 'eDP-1')
                self.assertEqual((min(a['x'], b['x']), min(a['y'], b['y'])), (0, 0))
                wide = min(a['x'] + a['w'], b['x'] + b['w']) - max(a['x'], b['x'])
                tall = min(a['y'] + a['h'], b['y'] + b['h']) - max(a['y'], b['y'])
                self.assertEqual(min(wide, tall), 0, (x, y))         # se tocan
                self.assertGreater(max(wide, tall), 0, (x, y))       # por un lado, no por la esquina


class Puertas(unittest.TestCase):
    """Quien pida la ventana de KDE acaba en la de Ágora."""

    def setUp(self):
        patch = mock.patch.object(propios, 'on', lambda: True)
        patch.start()
        self.addCleanup(patch.stop)

    def ask(self, *argv):
        return propios.ours({'id': 'x', 'argv': list(argv)})['argv'][1:]

    def test_los_ajustes(self):
        self.assertEqual(self.ask('systemsettings'), [str(CENTRO / 'ajustes.py')])
        self.assertEqual(self.ask('kcmshell6', 'kcm_mouse'), [str(CENTRO / 'ajustes.py'), 'aparatos'])
        self.assertEqual(self.ask('plasma-systemmonitor'), [str(CENTRO / 'monitor.py')])

    def test_lo_que_no_tenemos_sigue_abriendose(self):
        self.assertEqual(self.ask('kcmshell6', 'kcm_screenlocker'), ['kcm_screenlocker'])

    def test_cada_puerta_da_a_una_seccion_que_existe(self):
        self.assertLessEqual(set(propios.KCM.values()), {p[0] for p in partes.PARTS})


class Limpio(unittest.TestCase):
    def test_la_interfaz_no_nombra_la_distribucion_ni_konsole(self):
        for f in CENTRO.glob('*_vista.py'):
            for node in ast.walk(ast.parse(f.read_text())):
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    self.assertIsNone(re.search(r'CachyOS|en Konsole|DE ARCH|En Arch', node.value), f'{f.name}:{node.lineno}')

    def test_los_cuadros_no_traen_el_fondo_viejo(self):
        for f in CENTRO.glob('*.py'):
            if f.name not in ('tema.py', 'habitat.py'):
                self.assertNotIn('QDialog{background:#edf4fa', f.read_text(), f.name)


if __name__ == '__main__':
    unittest.main()
