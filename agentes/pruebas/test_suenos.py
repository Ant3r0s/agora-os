"""Lo que sueña la ciudad: qué propone, qué no, y que nada cambie sin permiso ni se pierda. Todo en una casa falsa."""
import datetime as dt
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path[:0] = [str(Path.home() / '.local/share/taller'), str(Path.home() / '.local/share/nimbo-centro')]
import nimbo_agente                     # noqa: E402
import nimbo_habilidades                # noqa: E402
import nimbo_memoria as memoria         # noqa: E402
import suenos as s                      # noqa: E402

TODAY = dt.date(2026, 12, 28)


def note(k, text, day=dt.date(2026, 11, 3)):
    return {'id': str(k), 'text': text, 'at': time.mktime(day.timetuple())}


class Reglas(unittest.TestCase):
    def kinds(self, *texts, **k):
        return [r['clase'] for r in s.think([note(n, t) for n, t in enumerate(texts)], today=TODAY, **k)]

    def test_choques(self):
        for a, b in (('Trabajo en Madrid', 'Trabajo en Valencia'), ('Prefiero respuestas cortas', 'Quiero las respuestas largas y con detalle'), ('No me pongas emojis', 'Usa emojis en los mensajes'),
                     ('El cliente Norte paga a 30 días', 'El cliente Norte paga a 60 días'), ('Me gusta el modo oscuro', 'Prefiero el modo claro siempre')):
            self.assertEqual(self.kinds(a, b), ['choque'], (a, b))

    def test_lo_que_cabe_junto_no_se_toca(self):
        for a, b in (('Trabajo en Madrid', 'Vivo en Madrid'), ('Tengo dos gatos', 'Mis gatos comen pienso sin cereales'), ('Mi hermana se llama Ana', 'Mi hermana vive en Lugo'), ('No tengo coche', 'Tengo una moto'),
                     ('Me llamo Ana', 'Me llamo Ana Ruiz'), ('El cliente Sur paga a 30 días', 'El cliente Norte paga a 60 días'), ('Los informes van en PDF', 'Los informes se mandan los viernes')):
            self.assertEqual(self.kinds(a, b), [], (a, b))

    def test_repetido_se_queda_la_completa(self):
        r = s.think([note(1, 'Las facturas van a la carpeta Gastos'), note(2, 'Las facturas van a la carpeta Gastos del Escritorio')], today=TODAY)
        self.assertEqual([(x['clase'], x['notas'][0]['id']) for x in r], [('repetido', '2')])

    def test_pasado(self):
        self.assertEqual(self.kinds('El curso acaba el 12 de noviembre'), ['pasado'])
        self.assertEqual(self.kinds('Mi cumpleaños es el 4 de marzo', 'Prefiero reuniones por la mañana', 'El viaje es el 3 de febrero', 'Trabajo aquí desde el 1 de mayo de 2020'), [])

    def test_lo_oido(self):
        self.assertEqual(self.kinds(said=['Prefiero los informes en una página', 'mi contraseña es: 1234']), ['recordar'])
        self.assertEqual(self.kinds('Prefiero los informes en una página', said=['Prefiero los informes en una sola página']), [])

    def test_cuando(self):
        at = lambda *a: dt.datetime(2026, 12, *a)
        got = {'noche': '2026-12-27', 'at': at(27, 23).timestamp()}
        self.assertFalse(s.due(True, at(28, 3), got))                 # esa noche ya soñó
        self.assertFalse(s.due(False, at(28, 23), got))               # estás delante
        self.assertTrue(s.due(True, at(28, 23), got))
        self.assertTrue(s.due(False, at(29, 8), got))                 # si no pudo de noche, por la mañana
        self.assertFalse(s.due(True, at(29, 8), {**got, 'activo': False}))
        self.assertTrue(s.due(False, at(30, 16), got))


class Decidir(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        home = Path(d.name)
        (home / 'ses').mkdir()
        import ia_local
        for where, name, value in ((ia_local, 'BIG', home / 'no.gguf'), (s, 'FILE', home / 's.json'), (memoria, 'PATH', home / 'm.json'), (nimbo_agente, 'STATE', home / 'ses'), (nimbo_habilidades, 'ROOT', home / 'hab')):
            p = mock.patch.object(where, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.home = home

    def texts(self):
        return [r['text'] for r in memoria.rows()]

    def test_choque_elegir_y_deshacer(self):
        memoria.add('Trabajo en Madrid')
        memoria.add('Trabajo en Valencia')
        row, = s.dream()
        self.assertEqual(len(self.texts()), 2)                        # soñar no cambia nada
        with self.assertRaises(ValueError):
            s.settle(row['id'])
        s.settle(row['id'], memoria.rows()[1]['id'])
        self.assertEqual(self.texts(), ['Trabajo en Valencia'])
        s.undo(row['id'])
        self.assertEqual(sorted(self.texts()), ['Trabajo en Madrid', 'Trabajo en Valencia'])
        self.assertEqual(s.dream(), [])                               # ya decidido: no insiste

    def test_dejar_y_notas_cambiadas(self):
        memoria.add('Trabajo en Madrid')
        memoria.add('Trabajo en Valencia')
        s.dream()
        memoria.edit(memoria.rows()[0]['id'], 'Vivo en Madrid')
        self.assertEqual(s.pending(), [])                             # la cambiaste tú: la propuesta ya no vale
        memoria.edit(memoria.rows()[0]['id'], 'Trabajo en Madrid')
        s.leave(s.pending()[0]['id'])
        self.assertEqual((s.pending(), s.dream(), len(self.texts())), ([], [], 2))

    def test_recordar_lo_dicho_y_deshacer(self):
        rows = [{'rol': 'tu', 'text': 'Vale, prefiero los informes en una página. ¿Qué hora es?', 'at': time.time()}, {'rol': 'nimbo', 'text': 'Prefiero no decirlo así', 'at': time.time()}]
        (self.home / 'ses/c1.jsonl').write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows))
        row, = s.dream()
        s.settle(row['id'])
        self.assertEqual(self.texts(), ['Prefiero los informes en una página'])
        s.undo(row['id'])
        self.assertEqual(self.texts(), [])

    def test_habilidad_repetida(self):
        for name in ('Informe mensual', 'Informe mensual ventas'):
            nimbo_habilidades.save('datos', name, 'hacer el informe mensual de ventas del cliente', 'Pasos largos para hacer el informe')
        row, = s.dream()
        s.settle(row['id'])
        self.assertEqual(len(nimbo_habilidades.learned('datos')), 1)
        self.assertEqual(len(list((self.home / 'hab/.olvidadas').iterdir())), 1)


class Fina(unittest.TestCase):
    '''Lo que mira la IA grande de casa, con una de mentira.'''
    class Modelo:
        def __init__(self, yes, fits=True):
            self.yes, self.room, self.asked, self.stopped = yes, fits, [], 0

        def fits(self):
            return self.room

        def stop(self):
            self.stopped += 1

        def ask(self, rows, *a):
            text = rows[-1]['content']
            self.asked.append(text)
            return iter([json.dumps({'relacion': 'contradiccion' if self.yes(text) else 'compatibles'})])

    def setUp(self):
        Decidir.setUp(self)
        for t in ('No como carne', 'Los domingos hago chuletón', 'Hablo francés'):
            memoria.add(t)

    def dream(self, model, **k):
        import ia_local
        with mock.patch.object(ia_local, 'sabio', model):
            return s.dream(**k)

    def test_choque_con_otras_palabras_y_no_repite(self):
        m = self.Modelo(lambda t: 'carne' in t and 'chulet' in t)
        row, = self.dream(m)
        self.assertEqual((row['clase'], len(m.asked), m.stopped), ('choque', 4, 1))
        again = self.Modelo(lambda t: True)
        self.assertEqual([r['id'] for r in self.dream(again)], [row['id']])       # sigue pendiente, sin volver a preguntar
        self.assertEqual(again.asked, [])
        s.leave(row['id'])
        self.assertEqual(self.dream(self.Modelo(lambda t: True)), [])

    def test_solo_vale_si_lo_dice_en_los_dos_sentidos(self):
        self.assertEqual(self.dream(self.Modelo(lambda t: t.startswith('A: No como'))), [])

    def test_sin_memoria_si_vuelves_o_de_dia_no_pregunta(self):
        for model, more in ((self.Modelo(lambda t: True, False), {}), (self.Modelo(lambda t: True), {'stop': lambda: True}), (self.Modelo(lambda t: True), {'wise': False})):
            self.assertEqual((self.dream(model, **more), model.asked), ([], []))
        self.assertEqual(s.load()['parejas'], [])

    def test_un_fallo_no_estropea_el_sueno(self):
        def boom(_):
            raise OSError('x')
        memoria.add('Trabajo en Madrid')
        memoria.add('Trabajo en Valencia')
        m = self.Modelo(boom)
        self.assertEqual([r['clase'] for r in self.dream(m)], ['choque'])
        self.assertEqual(m.stopped, 1)


if __name__ == '__main__':
    unittest.main()
