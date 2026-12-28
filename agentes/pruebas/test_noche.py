"""Traducir encima de la pantalla, y que lo retirado siga retirado: solo cuentas."""
import sys
import unittest
from pathlib import Path

HOME = Path.home()
sys.path[:0] = [str(HOME / '.local/share/nimbo-centro')]
import cerca_motor  # noqa: E402,F401
import lupa_motor as lupa  # noqa: E402

CENTRO = HOME / '.local/share/nimbo-centro'


class Retirado(unittest.TestCase):
    """27-12-2026: el filtro de KWin dejaba cada ventana congelada en su primera imagen, con el marco de KDE, y no se podía pulsar nada."""

    def test_sin_filtros_puestos_para_siempre_en_kwin(self):
        for f in [*CENTRO.glob('*.py'), *CENTRO.rglob('main.js')]:
            text = f.read_text()
            self.assertNotIn('addFragmentShader', text, f.name)
            self.assertNotIn('antideslumbra', text, f.name)

    def test_los_interruptores_avisan_por_un_camino_que_existe(self):
        self.assertNotIn('hub.notice.', (CENTRO / 'centro.py').read_text())


class Encima(unittest.TestCase):
    """Traducir encima: qué trozos hay y en qué idioma."""

    @staticmethod
    def row(text, x, y, line, high=20):
        out = []
        for w in text.split():
            out.append((w, x, y, len(w) * 10, high, (1, 1, line)))
            x += len(w) * 10 + 8
        return out

    def test_parrafos_y_columnas(self):
        rows = self.row('The big title', 50, 20, 1, 40) + self.row('first line of a long text', 50, 100, 2) + self.row('and its second line', 50, 126, 3)
        rows += self.row('Another idea here', 50, 200, 4) + self.row('Home', 50, 300, 5) + self.row('Contact us', 400, 300, 5)
        self.assertEqual([b[0] for b in lupa.blocks(rows)], ['The big title', 'first line of a long text and its second line', 'Another idea here', 'Home', 'Contact us'])
        self.assertEqual(lupa.blocks([]), [])

    def test_idioma(self):
        self.assertTrue(lupa.spanish('La casa de mi abuela está en el pueblo'))
        self.assertFalse(lupa.spanish('Every evening the old man climbed the stairs'))
        self.assertFalse(lupa.spanish(''))

    def test_numeros(self):
        self.assertEqual(lupa.numbered('1| Hola\n 2 | Qué | tal\nnada\n3|\n'), {1: 'Hola', 2: 'Qué | tal'})


if __name__ == '__main__':
    unittest.main()
