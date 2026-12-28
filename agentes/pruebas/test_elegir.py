"""Abrir y guardar archivos: lo que se contesta al programa que pregunta."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ['QT_QPA_PLATFORM'] = 'offscreen'
for d in ('nimbo-centro', 'nimbo-centro-vitral'):
    sys.path.insert(0, str(Path.home() / '.local/share' / d))
import casa
import elegir
import vitral
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
vitral.install(app)


class Shell:
    app_id, name, last = 'x', 'x', None

    class tono:
        rows = []

    @staticmethod
    def closing(_w):
        pass


class Elegir(unittest.TestCase):
    def setUp(self):
        self.box = tempfile.TemporaryDirectory()
        self.addCleanup(self.box.cleanup)
        self.at = Path(self.box.name)
        for n in ('a.png', 'b.PNG', 'c.txt'):
            (self.at / n).write_text('x')
        (self.at / 'dentro').mkdir()
        for p in (mock.patch.object(casa, 'write_json', lambda *a: None), mock.patch.object(casa, 'read_json', lambda _p, base: base), mock.patch.object(elegir, 'minis', elegir.minis or elegir.piezas.Minis()), mock.patch.object(casa, 'hub_call', lambda *a: True)):
            p.start()
            self.addCleanup(p.stop)

    def open(self, what='abrir', **options):
        self.got = []
        w = elegir.Ventana(Shell(), what, 'x', {'current_folder': str(self.at).encode() + b'\0', **options}, lambda *a: self.got.append(a))
        w.show()
        self.addCleanup(w.deleteLater)
        for _ in range(60):
            QTest.qWait(25)
            if w.all:
                break
        return w

    def names(self, w):
        return [r.name for r in w.view.model_.rows]

    def pick(self, w, *names):
        from PyQt6.QtCore import QItemSelectionModel
        for n in names:
            w.view.selectionModel().select(w.view.model_.index(self.names(w).index(n)), QItemSelectionModel.SelectionFlag.Select)

    def test_filtra_y_elige_varios(self):
        w = self.open(multiple=True, filters=[('Imágenes', [(1, 'image/*'), (0, '*.png')]), ('Todo', [(0, '*')])])
        self.assertEqual(self.names(w), ['dentro', 'a.png', 'b.PNG'])
        self.pick(w, 'a.png', 'b.PNG')
        w.accept()
        self.assertEqual(self.got[0][0], [str(self.at / 'a.png'), str(self.at / 'b.PNG')])
        self.assertEqual(self.got[0][1]['filtro'][0], 'Imágenes')

    def test_cerrar_es_que_no_una_sola_vez(self):
        w = self.open()
        w.close()
        w.close()
        self.assertEqual(self.got, [(None, {})])

    def test_guardar_encima_pregunta(self):
        w = self.open('guardar', current_name='c.txt')
        with mock.patch.object(casa, 'ask', lambda *a, **k: 'no'):
            w.accept()
        self.assertEqual(self.got, [])
        with mock.patch.object(casa, 'ask', lambda *a, **k: 'si'):
            w.accept()
        self.assertEqual(self.got[0][0], [str(self.at / 'c.txt')])

    def test_un_nombre_no_sale_de_la_carpeta(self):
        w = self.open('guardar', current_name='../../fuera.txt')
        w.accept()
        self.assertEqual(os.path.dirname(self.got[0][0][0]), str(self.at))

    def test_carpetas(self):
        w = self.open(directory=True)
        self.assertEqual(self.names(w), ['dentro'])
        w.accept()
        self.assertEqual(self.got[0][0], [str(self.at)])

    def test_varios_a_una_carpeta(self):
        w = self.open('varios', files=[b'uno.txt\0', b'dos.txt\0'])
        self.pick(w, 'dentro')
        w.accept()
        self.assertEqual(self.got[0][0], [str(self.at / 'dentro/uno.txt'), str(self.at / 'dentro/dos.txt')])


if __name__ == '__main__':
    unittest.main()
