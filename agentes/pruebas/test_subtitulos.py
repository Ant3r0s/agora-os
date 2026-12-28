"""Subtítulos: por dónde se parte el sonido y qué se descarta. Sin sonido real ni modelo."""
import array
import math
import os
import sys
import unittest
from pathlib import Path

sys.path[:0] = [str(Path.home() / '.local/share/nimbo-centro')]
import subtitulos_motor as m  # noqa: E402


def tone(seconds, high=6000):
    return array.array('h', (int(high * math.sin(k * .2)) for k in range(int(seconds * m.RATE))))


class Trozos(unittest.TestCase):
    def test_espera_y_parte_en_la_pausa(self):
        self.assertIsNone(m.cut(tone(1.5)))
        self.assertIsNone(m.cut(tone(3)))
        talk = tone(3) + tone(.5, 0)
        self.assertEqual(m.cut(talk), len(talk))

    def test_sin_pausa_busca_el_hueco(self):
        at = m.cut(tone(4.4) + tone(.16, 300) + tone(1.2))
        self.assertAlmostEqual(at / m.RATE, 4.48, delta=.1)

    def test_silencio(self):
        self.assertFalse(m.anything(tone(3, 0)))
        self.assertTrue(m.anything(tone(1)))
        self.assertEqual(m.Oreja.write(m.Oreja(), tone(3, 0)), '')


class Texto(unittest.TestCase):
    def test_fuera_inventos_y_repeticiones(self):
        self.assertEqual(m.tidy(' [Música]\n Hola,  qué tal. '), 'Hola, qué tal.')
        for junk in ('Subtítulos realizados por la comunidad de Amara.org', '(risas)', '♪ la la', 'Thanks for watching!', '.', 'no ' * 20):
            self.assertEqual(m.tidy(junk), '', junk)
        self.assertEqual(m.tidy('Igual.', 'igual.'), '')
        self.assertEqual(m.tidy('Sus arcos se levantaron. ' * 3), 'Sus arcos se levantaron.')

    def test_el_trozo_se_borra(self):
        with m.as_wav(tone(.1)) as path:
            self.assertEqual(os.stat(path).st_mode & 0o777, 0o600)
            self.assertTrue(path.startswith(('/run/', '/dev/shm')))
        self.assertFalse(os.path.exists(path))


if __name__ == '__main__':
    unittest.main()
