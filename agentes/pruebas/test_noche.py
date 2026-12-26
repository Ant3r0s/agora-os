"""El antideslumbrante: solo cuentas."""
import sys
import tempfile
import unittest
from pathlib import Path

HOME = Path.home()
sys.path[:0] = [str(HOME / '.local/share/nimbo-centro')]
import antideslumbra as a  # noqa: E402
import cerca_motor  # noqa: E402,F401
import lupa_motor as lupa  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix='nimbo-noche-'))
a.CONF, a.TRYING = TMP / 'c.json', TMP / 't.json'


class Noche(unittest.TestCase):
    def test_si_kwin_se_cae_no_se_repite(self):
        mark = {'kwin': 10, 'at': 100, 'boot': 'x'}
        self.assertEqual(a.verdict({}, 10, 0, 'x'), 'bien')
        self.assertEqual(a.verdict(mark, 10, 150, 'x'), 'espera')
        self.assertEqual(a.verdict(mark, 10, 200, 'x'), 'bien')
        self.assertEqual(a.verdict(mark, 11, 120, 'x'), 'cayo')
        self.assertEqual(a.verdict(mark, 11, 120, 'y'), 'bien')

    def test_horas(self):
        self.assertEqual([h for h in range(24) if a.night(h)], [0, 1, 2, 3, 4, 5, 6, 7, 21, 22, 23])

    def test_interruptor(self):
        self.assertTrue(a.settings()['activo'])
        a.settings(activo=False)
        self.assertFalse(a.settings()['activo'])
        a.TRYING.write_text('{}')
        a.settings(activo=True)
        self.assertFalse(a.TRYING.exists())

    def test_piezas_del_efecto(self):
        for f in ('metadata.json', 'contents/code/main.js', 'contents/shaders/noche.frag', 'contents/shaders/noche_core.frag'):
            self.assertTrue((a.SOURCE / f).is_file(), f)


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
