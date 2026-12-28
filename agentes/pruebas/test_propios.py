"""La gota, la terminal vitral y los programas propios: lo que se puede comprobar sin abrir ventanas."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path[:0] = [str(Path.home() / '.local/share/taller'), str(Path.home() / '.local/share/nimbo-centro')]
import avisos
import gota_motor as motor
import propios


class Propios(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.state = Path(self.dir.name) / 'propios.json'
        patch = mock.patch.object(propios, 'STATE', self.state)
        patch.start()
        self.addCleanup(patch.stop)

    def set(self, value):
        self.state.write_text(json.dumps({'puestos': value, 'antes': {}}))

    def test_quitados_no_cambian_nada(self):
        app = {'id': 'org.kde.dolphin.desktop', 'argv': ['dolphin', '/tmp']}
        self.assertIs(propios.ours(app), app)
        self.assertEqual(propios.pins(['org.nimbo.Archivos', 'x']), ['org.kde.dolphin', 'x'])

    def test_carpetas(self):
        self.set(True)
        got = propios.ours({'id': 'org.kde.dolphin.desktop', 'argv': ['dolphin', '--new-window', '/tmp/a b']})
        self.assertEqual(got['id'], 'org.nimbo.Archivos.desktop')
        self.assertEqual(got['argv'][1:], [str(propios.HERE / 'archivos.py'), '/tmp/a b'])
        red = {'id': 'org.kde.dolphin.desktop', 'argv': ['dolphin', 'smb://casa/disco']}
        self.assertEqual(propios.ours(red)['argv'][-1], 'smb://casa/disco')      # los sitios de red también, montados por el sistema

    def test_ordenes_de_terminal(self):
        self.set(True)
        got = propios.ours({'id': 'k', 'argv': ['konsole', '--hold', '-p', 'colors=Linux', '-e', 'bash', '-lc', 'a; b']})
        self.assertEqual(got['argv'][2:], [str(Path.home()), '-e', 'bash', '-lc', 'a; b'])
        self.assertEqual(propios.ours({'id': 'k', 'argv': ['konsole', '--workdir', '/tmp']})['argv'][2:], ['/tmp'])
        self.assertEqual(propios.ours({'id': 'x', 'argv': ['kate', 'a']})['argv'], ['kate', 'a'])

    def test_anclados(self):
        self.set(True)
        self.assertEqual(propios.pins(['org.kde.dolphin', 'google-chrome', 'org.nimbo.Archivos']), ['org.nimbo.Archivos', 'google-chrome'])


class Gota(unittest.TestCase):
    def test_no_sale_donde_no_debe(self):
        text = 'una frase normal para probar'
        self.assertTrue(motor.welcome(text, {'app': 'firefox', 'title': 'x'}))
        self.assertFalse(motor.welcome(text, {'app': 'org.nimbo.Terminal', 'title': 'x'}))
        self.assertFalse(motor.welcome(text, {'app': 'org.keepassxc.KeePassXC', 'title': 'x'}))
        self.assertFalse(motor.welcome('sk-ant-api03-abcdefghijklmnopqrstuvwxyz0123456789', {'app': 'firefox', 'title': 'x'}))

    def test_cuentas(self):
        self.assertIsNotNone(motor.sum_up('12 + 30'))
        self.assertIsNone(motor.sum_up('2026-12-26'))


class Repetidos(unittest.TestCase):
    def test_una_avalancha_es_un_aviso(self):
        now = [0]
        book = avisos.Book(lambda: now[0])
        for k in range(61):
            now[0] = k * .3
            row, _ = book.add('Fallos', 'Fallo', 'portal')
            for old in book.due():
                book.drop(old['id'])
        self.assertEqual((len(book.history), row['title']), (1, 'Fallo (×61)'))
        self.assertTrue(book.add('Chat', 'Ana', 'hola')[1])
        self.assertTrue(book.add('Chat', 'Ana', '¿vienes?')[1])

    def test_lo_que_llego_en_silencio_no_cuenta_como_visto(self):
        now = [0]
        book = avisos.Book(lambda: now[0])
        book.quiet_until = 10
        self.assertFalse(book.add('A', 'T', 'x')[1])
        self.assertTrue(book.add('A', 'T', 'x', urgency=2)[1])
        now[0] = 11
        self.assertTrue(book.add('A', 'T', 'x')[1])


if __name__ == '__main__':
    unittest.main()
