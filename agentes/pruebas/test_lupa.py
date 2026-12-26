"""La lupa: qué reconoce en imágenes de verdad, dibujadas aquí."""
import os
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
BASE = Path.home() / '.local/share'
sys.path[:0] = [str(BASE / 'taller'), str(Path(os.environ.get('NIMBO_CENTRO', BASE / 'nimbo-centro')))]
import lupa_motor as M
from PyQt6.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter

app = QGuiApplication.instance() or QGuiApplication([])
NOW = datetime(2026, 12, 26, 12)


def drawn(rows, wide=1100, dark=False):
    """rows: [(texto, x, y, tamaño)] → ruta de una imagen."""
    image = QImage(wide, max(r[2] for r in rows) + 60, QImage.Format.Format_RGB32)
    image.fill(QColor('#17303b' if dark else 'white'))
    p = QPainter(image)
    p.setPen(QColor('white' if dark else 'black'))
    for text, x, y, size in rows:
        font = QFont('Noto Sans')
        font.setPixelSize(size)
        p.setFont(font)
        p.drawText(x, y, text)
    p.end()
    path = Path(tempfile.mkstemp(suffix='.png')[1])
    image.save(str(path))
    return path


def seen(rows, **k):
    path = drawn(rows, **k)
    try:
        return M.kinds(M.words(path), M.codes(path), NOW)
    finally:
        path.unlink()


class Lupa(unittest.TestCase):
    def test_tabla(self):
        data = [('Producto', 'Unidades', 'Precio'), ('Tomate rama', '12', '3,40'), ('Aceite', '4', '28,90'), ('Harina de trigo', '30', '0,85'), ('Sal', '2', '0,50')]
        for dark in (False, True):
            found = seen([(c, 40 + 380 * k, 60 + 50 * n, 30) for n, row in enumerate(data) for k, c in enumerate(row)], dark=dark)
            self.assertEqual(found[0][0], 'tabla')
            self.assertEqual([tuple(r) for r in found[0][1]], data)

    def test_cita(self):
        found = seen([('Noche de Jazz', 60, 120, 80), ('Sábado 9 de enero, 21:30', 60, 200, 36), ('Teatro Principal', 60, 260, 36)])
        self.assertEqual(found[0][0], 'cita')
        e = found[0][1]
        self.assertEqual((e['titulo'], e['at'], e['hora'], e['sitio']), ('Noche de Jazz', datetime(2027, 1, 9, 21, 30), True, 'Teatro Principal'))

    def test_error_ticket_y_texto(self):
        self.assertEqual(seen([('Error: no se ha podido abrir el archivo', 40, 60, 32), ('Código 404', 40, 110, 32)])[0][0], 'error')
        found = seen([('BAR MANOLO', 40, 60, 40), ('26/12/2026 14:20', 40, 110, 30), ('Menú del día 12,50', 40, 160, 30), ('IVA 10% 1,14', 40, 210, 30), ('TOTAL 12,50 €', 40, 270, 36)])
        self.assertEqual(found[0][0], 'ticket')
        self.assertEqual(found[0][1]['importe'], 12.5)
        kinds = [k for k, _ in seen([('Esta es una frase normal y corriente que ocupa', 40, 60, 30), ('dos o tres renglones seguidos sin nada especial,', 40, 105, 30), ('como la de cualquier página que estés leyendo.', 40, 150, 30)])]
        self.assertEqual(kinds, ['texto'])

    def test_fechas(self):
        for text, at in (('mañana a las 10', (datetime(2026, 12, 27, 10), True)), ('El 3/2/2027', (datetime(2027, 2, 3), False)), ('12 de marzo 20h', (datetime(2027, 3, 12, 20), True)), ('por la mañana', None), ('versión 6.12', None), ('hace 3 marcas', None), ('5 de enero de 2020', None), ('8 feb a las 9 de la noche', (datetime(2027, 2, 8, 21), True))):
            with self.subTest(text):
                self.assertEqual(M.when(text, NOW), at)

    def test_guardar(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(M, 'DOCS', Path(d)):
            text = M.save_table([['=HYPERLINK("x")', '-3,5'], ['a;b', '+34 cmd']]).read_text('utf-8-sig')
            self.assertIn("'=HYPERLINK", text)
            self.assertIn(';-3,5', text)
            e = {'titulo': 'Cena, con; todos', 'at': datetime(2027, 1, 9, 21, 30), 'hora': True, 'sitio': 'Casa'}
            one, two = M.save_event(e), M.save_event(e)
            self.assertNotEqual(one, two)
            self.assertIn('SUMMARY:Cena\\, con\\; todos\r\n', one.read_bytes().decode())
            self.assertTrue(M.google(e).startswith('https://calendar.google.com/calendar/render?action=TEMPLATE&text=Cena'))


if __name__ == '__main__':
    unittest.main()
