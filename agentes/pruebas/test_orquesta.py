"""Cables, modo reserva, llaves y concierto. En una casa de mentira: no toca nada tuyo ni llama a ninguna IA."""
from unittest import mock
import os, sys, tempfile, time, unittest
from pathlib import Path
REAL = Path(os.environ['HOME'])
os.environ['HOME'] = tempfile.mkdtemp(prefix='orquesta-')
sys.path[:0] = [str(REAL / '.local/share/nimbo-centro'), str(REAL / '.local/share/taller')]
HOME = Path(os.environ['HOME'])
for d in ('Descargas', 'Documents', '.config/nimbo', '.local/state/nimbo'):
    (HOME / d).mkdir(parents=True, exist_ok=True)
import cables, concierto, ia_local, nimbo_llaves, nimbo_routing, reserva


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


class Local(unittest.TestCase):
    def test_las_horas(self):
        import datetime
        now = datetime.datetime(2026, 12, 25, 13, 0)
        for ask, at in (('en 20 minutos', '25 13:20'), ('en una hora y media', '25 14:30'), ('a las seis', '25 18:00'), ('mañana a las 9', '26 09:00'), ('a las 9 de la noche', '25 21:00'), ('mañana por la tarde a las cinco y cuarto', '26 17:15'), ('pasado mañana a las 10', '27 10:00')):
            self.assertEqual(ia_local.when(ask, now).strftime('%d %H:%M'), at, ask)
        self.assertIsNone(ia_local.when('algún día'))

    def test_lo_delicado_no_lo_decide_el_modelo(self):
        ia_local.motor.ask = lambda *a, **k: self.fail('No debía preguntar')
        for ask in ('Borra los duplicados', 'mueve las fotos a Imágenes', 'hazme una web', 'instala blender', 'quiero que ordenes mi escritorio', 'publica esto en Instagram', 'elimina la carpeta Pruebas'):
            self.assertEqual(ia_local.choose(ask)[0], 'grande', ask)
        self.assertEqual(ia_local.choose('Avísame a las 6')[0], 'aviso')

    def test_hablar_no_se_rechaza(self):
        old = ia_local.motor.ask
        ia_local.motor.ask = lambda *a, **k: iter(['grande'])       # el modelo pequeño, en su peor día
        try:
            for ask in ('Gracias', '¿Funcionas sin internet?', 'Estoy cansado hoy', 'Vale, perfecto', '¿Sabes programar?', '¿Puedes hablar?', 'Háblame de Roma', '¿Qué opinas de los coches eléctricos?'):
                self.assertEqual(ia_local.choose(ask)[0], 'hablar', ask)
            for ask in ('Qué puedes hacer?', '¿Qué sabes hacer?', '¿Para qué sirves?', 'ayuda', '¿Quién eres?', '¿Me ayudas?', '¿En qué me puedes ayudar?', 'hola, ¿qué puedes hacer por mí?'):
                self.assertEqual(ia_local.choose(ask)[0], 'ayuda', ask)
            for ask in ('borra la carpeta de fotos viejas', 'hazme una web para mi peluquería', 'quiero una aplicación para apuntar gastos', '¿puedes borrar los duplicados?', 'sube el proyecto a github', 'escríbele a Marta que llego tarde'):
                self.assertEqual(ia_local.choose(ask)[0], 'grande', ask)
        finally:
            ia_local.motor.ask = old

    def test_tu_dia_llega_a_todo(self):
        old = ia_local.motor.ask
        ia_local.motor.ask = lambda *a, **k: self.fail('No debía preguntar')
        try:
            for ask, action in (('Organízame el día', 'organiza'), ('¿Tengo correos sin leer?', 'correos'), ('Léeme los correos nuevos', 'correos'), ('Búscame el correo de la factura', 'buscar_todo'), ('Apunta cena con Ana el viernes a las 21', 'cita'),
                                ('¿Qué tiempo hace?', 'clima'), ('¿Va a llover mañana?', 'clima'), ('Resúmeme mis notas de esta semana', 'notas'), ('¿Hay actualizaciones?', 'novedades'), ('¿En qué estoy trabajando?', 'marcha'), ('¿Qué tengo pendiente?', 'hoy')):
                self.assertEqual(ia_local.choose(ask)[0], action, ask)
            for ask in ('Ordena mi carpeta de descargas', 'Organiza las fotos por fecha'):
                self.assertEqual(ia_local.choose(ask)[0], 'grande', ask)
        finally:
            ia_local.motor.ask = old

    def test_pasarselo_a_otro(self):
        for ask, who in (('pásaselo a Claude', 'claude'), ('Claude', 'claude'), ('sí, a chatgpt', 'chatgpt'), ('¿Eres Claude?', None), ('Claude es mejor que tú', None)):
            m = reserva.PASS.search(reserva.pedidos.plain(ask))
            self.assertEqual(m and (m[1] or m[2]), who, ask)

    def test_lo_que_elige_el_modelo(self):
        old = ia_local.motor.ask
        try:
            for ask, said, want in (('sáltate esta canción', 'musica: siguiente', ('musica', 'siguiente')), ('necesito el navegador', 'abrir: navegador', ('abrir', 'navegador')), ('para que lo sepas: soy zurdo', 'recordar: es zurdo', ('recordar', 'es zurdo')),
                                    ('mi hermano abrió un bar el mes pasado', 'mi_dia: el mes pasado', ('hablar', '')), ('mi primo vive en una nave', 'abrir: nave', ('hablar', '')), ('cualquier cosa', 'mus', ('hablar', ''))):
                ia_local.motor.ask = lambda *a, said=said, **k: iter([said])
                self.assertEqual(ia_local.choose(ask), want, ask)
        finally:
            ia_local.motor.ask = old
        self.assertIn('"musica"', ia_local.only_these(ia_local.ACTIONS))
        self.assertTrue(all(action in ia_local.ACTIONS for _s, action, _d in ia_local.SHOTS))

    def test_las_cuentas_van_paso_a_paso(self):
        for ask in ('¿Cuántos me quedan?', '¿Cuánto es el 15 % de 240?', 'Calcula la propina', '¿A qué hora llego?'):
            self.assertTrue(ia_local.careful(ask), ask)
        for ask in ('Cuéntame un chiste', '¿Quién falta?', '¿A qué huele?'):
            self.assertFalse(ia_local.careful(ask), ask)

    def test_con_el_nuevo_lo_lleva_todo_uno(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            here = Path(d) / 'nuevo.gguf'
            with mock.patch.object(ia_local, 'BOLT', here):
                self.assertEqual((ia_local.motor.file(), ia_local.motor.need()), (ia_local.FILE, ia_local.NEED))
                here.touch()
                self.assertEqual((ia_local.motor.file(), ia_local.motor.need()), (here, ia_local.NEED_BOLT))
                self.assertIs(ia_local.reader('corto'), ia_local.motor)
                self.assertIs(ia_local.talker('una pregunta bastante larga de verdad'), ia_local.motor)

    def test_quien_lee_un_documento(self):
        fuera = mock.patch.object(ia_local, 'BOLT', ia_local.FILE.with_name('no-esta'))
        fuera.start()
        self.addCleanup(fuera.stop)
        class Sabio:
            here, room = True, True
            ready = lambda self: self.here
            fits = lambda self: self.room
        old, ia_local.sabio = ia_local.sabio, Sabio()
        try:
            self.assertIs(ia_local.reader('corto'), ia_local.sabio)
            self.assertIs(ia_local.reader('x' * (ia_local.PIECE + 1)), ia_local.motor)
            ia_local.sabio.room = False                  # no cabe: la rápida
            self.assertIs(ia_local.reader('corto'), ia_local.motor)
            ia_local.sabio.here = False
            self.assertIs(ia_local.reader('corto'), ia_local.motor)
        finally:
            ia_local.sabio = old

    def test_no_guarda_si_no_se_lo_piden(self):
        old, ia_local.motor.ask = ia_local.motor.ask, lambda *a, **k: iter(['crear_', 'nota: cena'])
        try:
            self.assertEqual(ia_local.choose('Dame tres ideas para una cena')[0], 'hablar')
            self.assertEqual(ia_local.choose('Dame tres ideas para una cena y guárdalas')[0], 'crear_nota')
        finally:
            ia_local.motor.ask = old

    def test_ninguna_accion_destruye(self):
        path = ia_local.write(HOME / 'Documents/Notas', 'Compra', 'uno')
        other = ia_local.write(HOME / 'Documents/Notas', 'Compra', 'dos')
        self.assertNotEqual(path, other)
        self.assertEqual(path.read_text(), 'uno\n')
        self.assertTrue(str(ia_local.write(HOME / 'Documents/Notas', '../../fuera', 'x')).startswith(str(HOME / 'Documents/Notas')))

    def test_solo_manda_en_el_escritorio(self):
        nimbo_routing.select('claude')
        nimbo_routing.select('local')
        self.assertEqual((nimbo_routing.desk(), nimbo_routing.selected(), nimbo_routing.heavy('local')), ('local', 'claude', 'claude'))
        nimbo_routing.select('codex')
        self.assertEqual(nimbo_routing.desk(), 'codex')


class Vecinos(unittest.TestCase):
    AREA, PLACES = (0, 0, 1366, 768), [(0, 1366, 768, -1), (285, 1080, 704, 0)]

    def test_salen_por_su_puerta_y_vuelven(self):
        import habitantes_mundo as mundo
        import random
        who = mundo.Dweller('vecino', 'pluma', self.AREA, random.Random(2))          # sin volteretas por sorpresa al medirlo
        who.door = (680, 300)
        who.come_out(who.door, self.PLACES[1])
        self.assertEqual((who.x, who.y, who.state), (680, 300, 'vuela'))
        self.assertLess(who.size, .3)
        for _ in range(80):
            who.step(.05, self.PLACES, self.AREA)
        self.assertEqual((who.y, who.size), (704, 1.0))
        who.leaving = True
        for _ in range(200):
            who.step(.05, self.PLACES, self.AREA)
        self.assertTrue(who.gone)
        self.assertLess(abs(who.x - 680) + abs(who.y - 300), 2)

    def test_sin_ciudad_a_la_vista_se_van_andando(self):
        import habitantes_mundo as mundo
        who = mundo.Dweller('vecino', 'gato', self.AREA)
        for _ in range(60):
            who.step(.05, self.PLACES, self.AREA)
        who.leaving = True
        for _ in range(900):
            who.step(.05, self.PLACES, self.AREA)
        self.assertTrue(who.gone)

    def test_los_que_corren_son_los_que_estan(self):
        import habitantes_mundo as mundo
        import nimbo_juegos as juegos
        for engine in ('claude', 'codex', 'local'):
            out = {p['name'] for p in mundo.cast([], [], engine).values()}
            self.assertLessEqual(set(juegos.racers(engine)), out)

    def test_vestuario(self):
        import nimbo_juegos as juegos
        import nimbo_vestuario as vestuario
        juegos.STATE.unlink(missing_ok=True)
        vestuario.PATH.unlink(missing_ok=True)
        self.assertEqual(vestuario.owned(), {'vidriera'})
        with self.assertRaises(ValueError):
            vestuario.wear('Noa', 'oro')
        with self.assertRaises(ValueError):
            vestuario.buy('oro')                         # 260 monedas y tienes 100
        vestuario.buy('hielo')
        vestuario.wear('Noa', 'hielo')
        self.assertEqual((vestuario.wearing('Noa'), juegos.state()['monedas']), ('hielo', 40))

    def test_todos_se_dibujan(self):
        import habitantes_vidrio as vidrio
        import nimbo_vestuario as vestuario
        for skin in vestuario.SKINS:
            for kind, color, home in vestuario.PEOPLE.values():
                self.assertTrue(any(vidrio.portrait(kind, color, skin, home, 48)[0]))
        for home, (_, color) in vidrio.HOMES.items():
            self.assertTrue(any(vidrio.portrait('robot', color, 'vidriera', home, 48, dark=True)[0]))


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
