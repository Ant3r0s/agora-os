"""Alarmas y temporizadores: cuándo toca, que suene una vez, y lo que se le pide a systemd."""
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

for d in ('nimbo-centro', 'nimbo-centro-vitral'):
    sys.path.insert(0, str(Path.home() / '.local/share' / d))
import reloj_motor as r


class Reloj(unittest.TestCase):
    def setUp(self):
        self.box = tempfile.TemporaryDirectory()
        root, self.calls = Path(self.box.name), []
        for name in ('FILE', 'UNIT', 'SOUND'):
            p = mock.patch.object(r, name, root / name.lower())
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.object(r.subprocess, 'run', lambda *a, **k: self.calls.append(a[0]))
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(self.box.cleanup)

    def test_la_proxima_vez(self):
        now = datetime(2026, 12, 26, 9, 0).timestamp()   # sábado
        a = {'on': True, 'hora': '08:00', 'dias': []}
        self.assertEqual(datetime.fromtimestamp(r.next_ring(a, now)), datetime(2026, 12, 27, 8, 0))
        self.assertEqual(datetime.fromtimestamp(r.next_ring({**a, 'dias': [0]}, now)), datetime(2026, 12, 28, 8, 0))
        self.assertEqual(datetime.fromtimestamp(r.next_ring({**a, 'dias': [5]}, now)), datetime(2027, 1, 2, 8, 0))
        self.assertIsNone(r.next_ring({**a, 'on': False}, now))

    def test_una_alarma_suena_una_vez_y_se_apaga(self):
        r.alarm(8, 0, (), 'Arriba')
        at = r.coming()[0][0]
        self.assertEqual(r.due(at - 60), [])
        self.assertEqual([x[0::2] for x in r.due(at)], [('alarma', 'Arriba')])
        self.assertEqual(r.due(at + 2), [])
        self.assertFalse(r.load()['alarmas'][0]['on'])

    def test_la_de_cada_dia_sigue(self):
        r.alarm(8, 0, range(7))
        at = r.coming()[0][0]
        self.assertEqual(len(r.due(at + 1)), 1)
        self.assertEqual(r.due(at + 30), [])
        self.assertEqual(len(r.due(at + 86400)), 1)
        self.assertTrue(r.load()['alarmas'][0]['on'])

    def test_si_estaba_dormido_mucho_no_molesta(self):
        r.alarm(8, 0)
        at = r.coming()[0][0]
        self.assertEqual(r.due(at + r.LATE + 60), [])

    def test_un_rato_mas(self):
        ident = r.alarm(8, 0)
        r.due(r.coming()[0][0])
        r.snooze('alarma', ident)
        at = r.coming()[0][0]
        self.assertAlmostEqual(at, time.time() + 540, delta=3)
        self.assertEqual(len(r.due(at)), 1)
        self.assertEqual(r.due(at + 5), [])

    def test_cuenta_atras(self):
        ident = r.count(90, 'Pasta')
        end = r.load()['cuentas'][0]['fin']
        r.count_hold(ident)
        self.assertEqual(r.coming(), [])
        r.count_hold(ident)
        self.assertAlmostEqual(r.coming()[0][0], end, delta=2)
        self.assertEqual(r.due(end + 2)[0][2:], ('Pasta', '1 min 30 s'))
        self.assertEqual(r.due(end + 3), [])

    def test_lo_que_se_pide_a_systemd_vale(self):
        r.alarm(7, 30, (0, 2, 4))
        r.count(45)
        lines = [x.split('=', 1)[1] for x in r.UNIT.read_text().splitlines() if x.startswith('OnCalendar')]
        self.assertIn('Mon,Wed,Fri *-*-* 07:30:00', lines)
        mock.patch.stopall()
        for x in lines:
            self.assertEqual(subprocess.run(['systemd-analyze', 'calendar', x], capture_output=True).returncode, 0, x)

    def test_sin_nada_se_apaga(self):
        ident = r.count(45)
        r.count_drop(ident)
        self.assertFalse(r.UNIT.exists())
        self.assertIn('disable', self.calls[-1])

    def test_se_dice_bien(self):
        self.assertEqual((r.face(65), r.face(3661), r.said(3600), r.days_said([0, 1, 2, 3, 4]), r.days_said([0, 2])), ('01:05', '1:01:01', '1 h', 'De lunes a viernes', 'Los lunes y miércoles'))

    def test_campana(self):
        self.assertGreater(Path(r.bell()).stat().st_size, 100000)


    def test_se_pide_con_palabras(self):
        now = datetime(2026, 12, 26, 19, 0).timestamp()      # sábado
        for text, want in (('temporizador de una hora y media para la pasta', {'cuenta': 5400, 'nombre': 'la pasta'}), ('avísame en 5 minutos', {'cuenta': 300, 'nombre': ''}),
                           ('alarma a las siete y media de lunes a viernes', {'alarma': '07:30', 'dias': [0, 1, 2, 3, 4], 'nombre': ''}), ('despiértame a las 8 menos cuarto', {'alarma': '07:45', 'dias': [], 'nombre': ''}),
                           ('alarma mañana a las 9 de la noche', {'alarma': '21:00', 'dias': [], 'nombre': '', 'dia': '2026-12-27'}), ('alarma a las 7 de la mañana', {'alarma': '07:00', 'dias': [], 'nombre': ''}),
                           ('alarma el lunes a las 7', {'alarma': '07:00', 'dias': [], 'nombre': '', 'dia': '2026-12-28'}), ('alarma los lunes a las 7', {'alarma': '07:00', 'dias': [0], 'nombre': ''}),
                           ('alarma a las 30', None), ('qué es una alarma', None), ('cena con ana a las 9', None)):
            self.assertEqual(r.understand(text, now), want, text)

    def test_manana_no_es_esta_noche(self):
        now = datetime(2026, 12, 26, 19, 0).timestamp()
        self.assertEqual(r.next_ring({'on': True, 'hora': '21:00', 'dias': [], 'dia': '2026-12-27'}, now), datetime(2026, 12, 27, 21, 0).timestamp())


if __name__ == '__main__':
    unittest.main()
