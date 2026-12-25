"""Cables, modo reserva, llaves y concierto. En una casa de mentira: no toca nada tuyo ni llama a ninguna IA."""
import os, sys, tempfile, time, unittest
from pathlib import Path
REAL = Path(os.environ['HOME'])
os.environ['HOME'] = tempfile.mkdtemp(prefix='orquesta-')
sys.path[:0] = [str(REAL / '.local/share/nimbo-centro'), str(REAL / '.local/share/taller')]
HOME = Path(os.environ['HOME'])
for d in ('Descargas', 'Documents', '.config/nimbo', '.local/state/nimbo'):
    (HOME / d).mkdir(parents=True, exist_ok=True)
import cables, concierto, nimbo_llaves, reserva


class Cables(unittest.TestCase):
    def test_factura_se_apunta_y_se_archiva(self):
        inbox, out = cables.downloads(), HOME / 'Documents/Facturas'
        cables.put({**cables.draft('web', 'cuentas'), 'when': 'archivo', 'has': 'factura', 'do': 'apuntar', 'file': str(out / 'gastos.csv')})
        cables.put({**cables.draft('cuentas', 'files'), 'when': 'cable', 'do': 'guardar', 'to': str(out), 'mes': False})
        (inbox / 'luz.txt').write_text('FACTURA\nTotal 1.061,20 €')
        done = cables.turn(time.time() + 10)
        self.assertEqual([r['ok'] for r in done], [True, True])
        self.assertIn('1061,20', (out / 'gastos.csv').read_text())
        self.assertTrue((out / 'luz.txt').exists())
        self.assertEqual(cables.turn(time.time() + 20), [])

    def test_no_vigila_la_casa_entera(self):
        with self.assertRaises(ValueError):
            cables.put({**cables.draft('web', 'files'), 'when': 'archivo', 'folder': str(HOME)})

    def test_importes(self):
        for text, value in (('Total: 1.234,56 €', 1234.56), ('TOTAL 1,234.56', 1234.56), ('Subtotal 100,00\nTotal a pagar 121,00 €', 121.0)):
            self.assertEqual(cables.amount(text), value)


class Reserva(unittest.TestCase):
    def test_cuentas(self):
        for ask, said in (('¿Cuánto es 15 % de 80?', '**12**'), ('(12,5 + 3) x 4', '**62**'), ('3/0', 'No se puede dividir entre cero.'), ('24-12-2026', None), ('9**9**9', None)):
            self.assertEqual(reserva.local(ask), said)

    def test_la_cola_respeta_la_hora(self):
        reserva.add('centro', 'x', 'de noche', after=time.time() + 99)
        self.assertIsNone(reserva.due())
        reserva.add('centro', 'x', 'ya')
        self.assertEqual(reserva.due()['text'], 'ya')


class Llaves(unittest.TestCase):
    def test_sin_llave_no_cambia_nada(self):
        turn = type('T', (), {'conv': {'slot': 'forge', 'cwd': str(HOME)}, 'context': '', 'spawn': print, 'files': []})()
        self.assertIs(nimbo_llaves.guard(turn).spawn, print)

    def test_solo_monta_lo_permitido(self):
        ok = HOME / 'Documents/Si'
        ok.mkdir(exist_ok=True)
        args = nimbo_llaves.wrap(['true'], str(ok), [str(ok)], [])
        self.assertIn(str(ok), args)
        self.assertNotIn(str(HOME / 'Descargas'), args)


class Concierto(unittest.TestCase):
    def test_dura_lo_que_dura_el_dia(self):
        import datetime
        day = {'day': datetime.date(2026, 12, 25), 'until': 12, 'files': [(10, 'a')], 'rows': [{'kind': 'pedido', 'h': 9, 'end': 9.5, 'team': ['forge'], 'motor': 'claude', 'files': [], 'text': '', 'ok': True, 'at': 0}]}
        path = concierto.save(day, HOME / 'dia.wav', 8)
        import wave
        with wave.open(str(path)) as w:
            self.assertAlmostEqual(w.getnframes() / w.getframerate(), 4 * concierto.BAR + 4, delta=.1)


if __name__ == '__main__':
    unittest.main()
