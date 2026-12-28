"""Traducir y hablar dentro del PC: lo que no necesita los modelos se prueba siempre; lo demás, si están puestos."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path.home() / '.local/share/nimbo-centro')]
import modelos
import traductor
import voz_natural as voz


class Lectura(unittest.TestCase):
    def test_numeros(self):
        for n, t in ((0, 'cero'), (21, 'veintiuno'), (100, 'cien'), (101, 'ciento uno'), (1000, 'mil'), (21000, 'veintiún mil'), (2026, 'dos mil veintiséis'), (1000000, 'un millón')):
            self.assertEqual(voz.number(n), t)

    def test_se_lee_como_se_dice(self):
        for a, b in (('Son las 10:30', 'Son las diez y media'), ('Cuesta 1.250,50 €', 'Cuesta mil doscientos cincuenta euros con cincuenta'), ('hace 21 °C', 'hace veintiún grados'),
                     ('21 canciones', 'veintiuna canciones'), ('31 días', 'treinta y un días'), ('El 28/12/2026', 'El veintiocho de diciembre de dos mil veintiséis')):
            self.assertEqual(voz.said(a), b)

    def test_un_telefono_va_cifra_a_cifra(self):
        self.assertEqual(voz.said('600123123'), 'seis cero cero, uno dos tres, uno dos tres')

    def test_sin_archivos_no_dice_que_puede(self):
        old = voz.HOME
        with tempfile.TemporaryDirectory() as d:
            voz.HOME = Path(d)
            try:
                self.assertFalse(voz.ready('lola'))
            finally:
                voz.HOME = old


class Traductor(unittest.TestCase):
    def test_reconoce_el_idioma(self):
        self.assertEqual(traductor.language('The house is on the hill and it was very old'), 'en')
        self.assertEqual(traductor.language('La casa está en la colina y era muy vieja'), 'es')

    @unittest.skipUnless(traductor.ready(), 'sin el modelo de traducir')
    def test_ida_y_vuelta(self):
        try:
            self.assertIn('casa', traductor.say('The house is red.', 'es').lower())
            self.assertIn('house', traductor.say('La casa es roja.', 'en').lower())
        finally:
            traductor.stop()


class Modelos(unittest.TestCase):
    def test_todo_lleva_origen_tamano_y_huella(self):
        for name, row in modelos.SETS.items():
            self.assertTrue(row['titulo'] and row['para'] and row['de'], name)
            self.assertGreater(modelos.size(name), 0)


if __name__ == '__main__':
    unittest.main()
