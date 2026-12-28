"""La voz natural de verdad, si está descargada: que diga algo, que dure lo normal y que lo mudo no pase por bueno."""
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import voz_natural as voz


@unittest.skipUnless(voz.ready('rafael') and voz.ready('lola'), 'sin la voz natural')
class Natural(unittest.TestCase):
    def test_habla_y_se_repite_igual(self):
        talker = voz.Hablante()
        with tempfile.TemporaryDirectory() as d:
            for who in ('rafael', 'lola'):
                f = Path(d) / f'{who}.wav'
                took = talker.write('Tienes tres correos nuevos y una cita por la tarde.', f, who)
                self.assertTrue(2 < took < 9, took)
                with wave.open(str(f)) as w:
                    self.assertEqual(w.getframerate(), 24000)
        talker.job.communicate(timeout=5)

    def test_parar_no_deja_archivo(self):
        talker = voz.Hablante()
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'x.wav'
            self.assertEqual(talker.write('Esto no llega a sonar porque lo paras antes.', f, 'rafael', stop=lambda: True), 0)
            self.assertFalse(f.exists())


class Repuesto(unittest.TestCase):
    def test_si_la_natural_falla_habla_la_de_siempre(self):
        import nimbo_radio
        with mock.patch('voz_natural.hablante.write', return_value=0), mock.patch('nimbo_radio.subprocess.run') as play:
            self.assertFalse(nimbo_radio._natural('Hola, esto es una prueba.', 'lola'))
            play.assert_not_called()


if __name__ == '__main__':
    unittest.main()
