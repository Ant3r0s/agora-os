"""La Calculadora: cuentas como en papel, unidades y lo que no se puede hacer."""
import sys
import unittest
from pathlib import Path

for d in ('nimbo-centro', 'nimbo-centro-vitral'):
    sys.path.insert(0, str(Path.home() / '.local/share' / d))
import calculo as c


class Cuentas(unittest.TestCase):
    def test_cuentas(self):
        for text, want in (('2+2', '4'), ('0,1+0,2', '0,3'), ('200+10%', '220'), ('50-20%', '40'), ('20% de 50', '10'), ('100*5%', '5'), ('2(3+4)', '14'), ('√16+1', '5'), ('5!', '120'), ('(3+2)!', '120'),
                           ('2^10', '1024'), ('sen(30)', '0,5'), ('cos 90'.replace(' ', '(') + ')', '0'), ('1.234,5+0,5', '1235'), ('3 x 4', '12'), ('(2+3', '5'), ('-5+2', '−3'), ('7/2', '3,5'), ('2π', '6,283185307'), ('ln(e)', '1'),
                           ('100000*10', '1\u202f000\u202f000'), ('3²', '9'), ('100+50+10%', '165'), ('10%', '0,1')):
            self.assertEqual(c.answer(text)[1], want, text)

    def test_sigue_con_lo_anterior(self):
        self.assertEqual(c.answer('ans*2', 21)[0], 42)

    def test_unidades(self):
        for text, want in (('12 km en millas', '7,456454307 millas'), ('30 °C a °F', '86 °F'), ('1 h en minutos', '60 minutos'), ('2 kg en libras', '4,409245244 libras'), ('100 km/h en m/s', '27,77777778 m/s'), ('1,5 litros en ml', '1500 ml'),
                           ('10 m2 en pies²', '107,6391042 pies²')):
            self.assertEqual(c.answer(text)[1], want, text)

    def test_lo_imposible_se_dice(self):
        for text, want in (('1/0', 'cero'), ('√(0-4)', 'existe'), ('9^9^9', 'grande'), ('hola', 'entiendo'), ('__import__("os")', 'entiendo'), ('2 km en kg', None), ('200!', 'factorial'), ('tan(90)', 'existe')):
            with self.assertRaises(ValueError, msg=text) as got:
                c.answer(text)
            if want:
                self.assertIn(want, str(got.exception), text)


if __name__ == '__main__':
    unittest.main()
