"""El taller aparte de los agentes: qué deja pasar, qué pregunta y qué enseña. Sin encender ningún escritorio."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path[:0] = [str(Path.home() / '.local/share/taller'), str(Path.home() / '.local/share/nimbo-centro')]
import obrador as o                     # noqa: E402
from nimbo_capacidades import judge     # noqa: E402


class Fake(o.Obrador):
    """Sin KWin: contesta lo que diga el guion."""
    piece, window, secret = '', 'Ventana', False

    def start(self):
        self.sent = getattr(self, 'sent', [])

    def told(self, text):
        self.said = text

    def ask(self, what, count=True, wait=25):
        if what['op'] == 'cual':
            return {'pieza': self.piece, 'ventana': self.window, 'secreto': self.secret}
        self.sent.append(what)
        return {'texto': 'Hecho.'}


class Taller(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.home = Path(d.name)
        for name, value in (('HOME', self.home / 'o'), ('TABLE', self.home / 'o/mesa'), ('RUN', self.home / 'run')):
            p = mock.patch.object(o, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.asked, self.shop = [], Fake('web', 'c1')

    def do(self, say=True, **args):
        def need(text):
            self.asked.append(text)
            if not say:
                raise RuntimeError('NO')
        return self.shop.do(args, need, judge)

    def test_web_solo_de_fuera(self):
        for url in ('http://127.0.0.1:8090/', 'http://localhost/', 'file:///etc/passwd', 'http://192.168.1.1/', 'http://u:p@example.com/', 'http://[::1]/', 'chrome://settings'):
            with self.assertRaises(ValueError, msg=url):
                self.do(op='web', url=url)

    def test_traer_pregunta_y_nombra(self):
        mine = self.home / 'nómina.pdf'
        mine.write_text('x')
        with self.assertRaises(RuntimeError):
            self.do(False, op='traer', archivos=[str(mine)])
        self.assertFalse((o.TABLE / 'nómina.pdf').exists())
        self.assertIn(str(mine), self.asked[0])
        self.do(op='traer', archivos=[str(mine)])
        self.assertTrue((o.TABLE / 'nómina.pdf').exists())
        link = self.home / 'enlace'
        link.symlink_to(mine)
        with self.assertRaises(ValueError):
            self.do(op='traer', archivos=[str(link)])

    def test_abrir_solo_de_la_mesa(self):
        with self.assertRaises(ValueError):
            self.do(op='abrir', programa='writer', archivos=['../../../etc/passwd'])

    def test_contrasenas_no(self):
        self.shop.secret = True
        with self.assertRaises(ValueError):
            self.do(op='escribir', texto='hola')
        self.assertEqual(self.shop.sent, [])

    def test_lo_delicado_se_pregunta(self):
        self.shop.piece = 'Comprar ahora'
        with self.assertRaises(RuntimeError):
            self.do(False, op='pulsar', n=3)
        self.assertEqual(self.shop.sent, [])
        self.shop.piece = 'Siguiente'
        self.do(op='pulsar', n=3)
        self.assertEqual(len(self.asked), 1)
        self.assertEqual(self.shop.said, 'Pulsa: Siguiente')

    def test_llevar_sin_pisar(self):
        o.TABLE.mkdir(parents=True)
        (o.TABLE / 'a.txt').write_text('nuevo')
        (o.TABLE / '.oculto').write_text('no')
        (o.TABLE / 'fuera').symlink_to('/etc/passwd')
        out = self.home / 'Descargas'
        with mock.patch('casa.special', return_value=out):
            o.take()
            o.take()
        self.assertEqual(sorted(p.name for p in (out / 'Del taller').iterdir()), ['a (2).txt', 'a.txt'])
        with self.assertRaises(ValueError):
            o.take(['/etc/passwd'])

    def test_parado_no_vuelve(self):
        shop = o.Obrador('web')
        shop.halted = True
        with self.assertRaisesRegex(RuntimeError, 'Parar'):
            shop.start()

    def test_estado_de_uno_muerto(self):
        o.RUN.mkdir(parents=True)
        (o.RUN / 'estado.json').write_text('{"pid": 999999999}')
        self.assertEqual(o.state(), {})
        o.halt()
        self.assertFalse((o.RUN / 'parar').exists())

    def test_recinto(self):
        """Ni tu casa, ni tus buses, ni tu pantalla."""
        house, tools = o.lay()
        row = o.command(house, tools)
        text = ' '.join(row)
        self.assertIn('--clearenv', row)
        for d in ('/run', '/tmp', '/home'):
            self.assertIn(f'--tmpfs {d}', text)
        for bad in ('DBUS_SESSION_BUS_ADDRESS', 'WAYLAND_DISPLAY ', '/run/user/%d/bus' % os.getuid(), 'SSH_AUTH_SOCK'):
            self.assertNotIn(bad, text)
        (house / 'resto').write_text('sesión')
        o.lay()
        self.assertFalse((house / 'resto').exists())

    def test_vista(self):
        from PyQt6.QtCore import QRectF
        from PyQt6.QtGui import QImage, QPainter
        from PyQt6.QtWidgets import QApplication
        self.app = QApplication.instance() or QApplication([])
        import obrador_vista as v
        image = QImage(300, 220, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(0)
        p = QPainter(image)
        v.paint_city(p, QRectF(20, 20, 230, 144), None, 'Abre una página: ejemplo.com', True, 1.0)
        p.end()
        self.assertNotEqual(image.pixel(100, 100), 0)
        self.assertEqual(v.name_of('nada'), 'Ágora')


if __name__ == '__main__':
    unittest.main()
