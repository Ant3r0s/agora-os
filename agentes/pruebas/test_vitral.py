"""Mando, Telegram en vidrio, aduana, paloma, juzgado, sindicato y catedral. En una casa de mentira y sin red."""
import datetime, os, sys, tempfile, time, types, unittest, zipfile
from pathlib import Path
REAL = Path(os.environ['HOME'])
TMP = tempfile.mkdtemp(prefix='vitral-')
os.environ.update(HOME=TMP, XDG_RUNTIME_DIR=TMP, QT_QPA_PLATFORM='offscreen')
sys.path[:0] = [str(REAL / '.local/share/nimbo-centro'), str(REAL / '.local/share/taller')]
HOME = Path(TMP)
from PyQt6.QtWidgets import QApplication
APP = QApplication([])
import aduana, barrio, catedral, movil, museo, paloma, postal
import nimbo_juegos as juegos, nimbo_telegram_panel as ui, nimbo_telegram_vitral as vidrio


def row(text='Haz algo', at=0, end=0, busy=False, fail='', team=('cuentas',), motor=('claude',)):
    return dict(text=text, at=at, end=end or at, busy=busy, fail=fail, team=list(team), motor=list(motor))


class Aduana(unittest.TestCase):
    def test_encuentra_lo_delicado_y_no_inventa(self):
        found = {r['que']: r for r in aduana.search('DNI 12345678Z, ES91 2100 0418 4502 0005 1332, 4111 1111 1111 1111, tel 612 345 678. ana@x.es password=hola1234')}
        self.assertEqual(set(found), {'Contraseñas o llaves', 'Número de cuenta (IBAN)', 'Tarjeta', 'DNI o NIE', 'Correos', 'Teléfonos'})
        self.assertNotIn('12345678Z', str(found)), self.assertNotIn('hola1234', str(found))
        self.assertEqual(aduana.search('Pedido 1234567890123456, ref 12345678A, total 1.234,56 el 25/12/2026, versión 6.12.345.678'), [])

    def test_foto_limpia_y_original_intacto(self):
        from PIL import Image
        for name, turn in (('playa.jpg', 1), ('girada.jpg', 6)):
            path, exif = HOME / name, Image.Exif()
            exif[0x0112] = turn
            gps = exif.get_ifd(0x8825)
            gps.update({1: 'N', 2: (40.0, 25.0, 1.0), 3: 'W', 4: (3.0, 42.0, 9.0)})
            Image.new('RGB', (60, 40), '#48a').save(path, exif=exif)
            before = path.read_bytes()
            seen = aduana.inspect(path)
            self.assertIn('-3.7', seen['rows'][0]['muestra'])
            self.assertTrue(seen['limpia'])
            made = aduana.clean(path)
            self.assertEqual(aduana.inspect(made)['rows'], [])
            self.assertEqual(path.read_bytes(), before)
            self.assertEqual(Image.open(made).size, (60, 40) if turn == 1 else (40, 60))
            self.assertNotEqual(aduana.clean(path), made)

    def test_documento_con_comentarios(self):
        path = HOME / 'contrato.docx'
        with zipfile.ZipFile(path, 'w') as z:
            z.writestr('docProps/core.xml', '<p><dc:creator>Ana</dc:creator><cp:lastModifiedBy>Luis</cp:lastModifiedBy></p>')
            z.writestr('word/document.xml', '<w:p>Hola</w:p><w:del >viejo</w:del>')
            z.writestr('word/comments.xml', '<w:comment >ojo</w:comment>')
        self.assertEqual({r['que'] for r in aduana.inspect(path)['rows']}, {'Comentarios olvidados', 'Cambios sin aceptar', 'Quién lo escribió'})
        self.assertNotIn('Quién lo escribió', {r['que'] for r in aduana.inspect(aduana.clean(path))['rows']})


class Paloma(unittest.TestCase):
    def test_lleva_el_archivo_entero(self):
        path, data = HOME / 'video.bin', os.urandom(paloma.PIECE + 500)
        path.write_bytes(data)
        r = paloma.offer(path)
        self.assertEqual(paloma.piece(r['id'], 0) + paloma.piece(r['id'], paloma.PIECE), data)
        self.assertTrue(paloma.waiting()[0]['hecho'])
        self.assertEqual(paloma.flight()[0], 1)
        path.write_bytes(b'otra cosa')
        for bad in (lambda: paloma.piece(r['id'], 0), lambda: paloma.piece('../../etc/passwd', 0), lambda: paloma.offer(HOME)):
            self.assertRaises(ValueError, bad)

    def test_caduca(self):
        path = HOME / 'a.txt'
        path.write_text('a')
        r = paloma.offer(path)
        self.assertFalse([x for x in paloma.waiting(time.time() + paloma.LIFE + 1) if x['id'] == r['id']])


class Barrio(unittest.TestCase):
    def test_por_donde_iba(self):
        now = time.time()
        said = barrio.where([row('Suma las facturas', now - 900, now - 300), row('Escribe la web', now - 800, busy=True)], now - 1500, now=now)
        self.assertEqual(said, 'Ha terminado «Suma las facturas». Sigue en marcha «Escribe la web».')
        self.assertEqual(barrio.where([], now - 1500, 'Kate', [('informe.odt', now - 1600)], now), 'Ibas por «informe.odt», con Kate delante.')
        self.assertEqual(barrio.where([], now), '')

    def test_juzgado(self):
        now = time.time()
        barrio.watch({'a': {}, 'b': {}}, {'a'}, now - 9 * 86400)
        barrio.watch({'a': {}, 'b': {}}, {'a'}, now)
        self.assertEqual([r[0] for r in barrio.accused({'a': {}, 'b': {}}, now)], ['b'])
        self.assertIn('9 días', barrio.trial('Chrome', 9 * 86400, 9 * 86400)['fiscal'])
        barrio.pardon('b', now=now)
        self.assertEqual(barrio.accused({'a': {}, 'b': {}}, now), [])
        self.assertEqual(barrio.watch({'a': {}}, set(), now).keys(), {'a'})

    def test_sindicato(self):
        t = time.localtime()
        night = time.mktime((t.tm_year, t.tm_mon, t.tm_mday, 2, 30, 0, 0, 0, -1))
        self.assertTrue(barrio.strike(night - 7200, night - 60, night))
        self.assertFalse(barrio.strike(night - 600, night - 60, night), 'recién llegado')
        self.assertFalse(barrio.strike(night - 7200, night - 3600, night), 'no hay nadie')
        self.assertFalse(barrio.strike(night, night + 43200, night + 43200), 'de día')
        barrio.deal('descanso', night)
        self.assertFalse(barrio.strike(night - 7200, night, night + 60))
        self.assertFalse(barrio.rested(night + 60))
        self.assertTrue(barrio.rested(night + 601))
        self.assertFalse(barrio.rested(night + 602))
        self.assertTrue(barrio.strike(night - 7200, night + 600, night + 700))
        barrio.deal('nada', night)
        self.assertFalse(barrio.strike(night - 7200, night + 7100, night + 7200))


class Dibujos(unittest.TestCase):
    def test_catedral(self):
        now = time.time()
        rows = [row(at=now - k) for k in range(30)] + [row(at=now, fail='x'), row(at=now, busy=True)]
        self.assertEqual(sum(len(v) for v in catedral.days(rows).values()), 30)
        self.assertEqual(len(catedral.shards(40, (0, 0, 100, 200), 'x')), 40)
        self.assertEqual(catedral.today(rows), catedral.today(rows))
        self.assertFalse(catedral.cathedral([], datetime.date.today().year, (400, 300)).isNull())

    def test_museo(self):
        for sig in (4, 5, 6, 7, 8, 11, 31, 99):
            case = {'id': f'a{sig}', 'sig': sig, 'name': 'x', 'times': 1}
            self.assertNotIn('{', ''.join(museo.piece(case).values()))
            self.assertFalse(museo.paint(case).isNull())

    def test_postal(self):
        self.assertTrue(postal.jpeg(postal.card('noche', 'Ágora', 'x', [('Claude', None, '#ff0000')], ['cuentas'], 'forge')).startswith(b'\xff\xd8'))


class Vecinos(unittest.TestCase):
    def test_llamar_y_recado_una_vez(self):
        self.assertFalse(juegos.called())
        juegos.call()
        self.assertEqual((juegos.called(), juegos.called()), (True, False))
        juegos.files._atomic(juegos.TOLD, {'texto': 'hola', 'at': time.time()})
        self.assertEqual((juegos.message(), juegos.message()), ('hola', ''))


class Mando(unittest.TestCase):
    def test_pagina_sin_nada_de_fuera(self):
        page = movil.page().decode()
        self.assertNotIn('<!--icono:', page), self.assertNotIn('https://', page.replace('placeholder="https://…"', ''))
        self.assertIn('NIMBO' if False else 'Ágora', page)

    def test_adonde_cae_cada_cosa(self):
        self.assertEqual([movil.building(n) for n in ('a.JPG', 'b.pdf', 'c.xlsx', 'd.raro')], ['ilustrador', 'research', 'datos', 'files'])
        self.assertTrue(all(k in movil.vidrio.BY_ID for k, _ in movil.KINDS))


class Telegram(unittest.TestCase):
    def setUp(self):
        self.calls, self.fail = [], ''
        vidrio.PHOTOS.clear()
        vidrio.picture = lambda name: self.photo()
        vidrio.post = lambda token, method, fields, photo: self.call(method, fields)
        self.bot, self.config = types.SimpleNamespace(token='t'), {'chat_id': 5, 'enabled': True}

    def photo(self):
        path = HOME / 'nimbo-postal-1.jpg'
        path.write_bytes(b'foto')
        return path

    def call(self, method, data, *_):
        if self.fail:
            raise RuntimeError(self.fail)
        self.calls.append((method, data))
        return {'message_id': 7}

    def api(self, token, method, data=None, timeout=0):
        return self.call(method, data)

    def show(self, card, edit=None, view='panel'):
        return vidrio.show(self.bot, self.api, self.config, card, edit, view, ui.keyboard)

    def test_tarjeta_con_foto_y_vuelta_a_texto(self):
        self.assertTrue(self.show(ui.Card('Hola', [[('■ Detener', 'halt'), ('✅ Sí', 'b:x')]])))
        self.assertEqual(self.calls[0][0], 'sendPhoto')
        self.assertEqual([b.get('style') for b in self.calls[0][1]['reply_markup']['inline_keyboard'][0]], ['danger', 'success'])
        self.assertTrue(self.show(ui.Card('Sonido'), 7, 'media'))
        self.assertTrue(self.show(ui.Card('Sonido 2'), 7, 'media'))
        self.assertEqual([c[0] for c in self.calls[1:]], ['editMessageMedia', 'editMessageCaption'])
        self.assertIsNone(self.show(ui.Card('x' * 2000), 7, 'jobs'))
        self.assertEqual(self.calls[-1][0], 'deleteMessage')
        self.assertFalse((HOME / 'nimbo-postal-1.jpg').exists())

    def test_sin_agora_todo_sigue_en_texto(self):
        vidrio.picture = lambda name: None
        self.assertFalse(self.show(ui.Card('Hola')))
        self.assertFalse(self.show(ui.Card('Permiso'), view=''))
        self.assertEqual(self.calls, [])

    def test_en_directo(self):
        live = [{'id': 'c1', 'slot': 'telegram-claude', 'status': 'ejecutando', 'at': time.time(), 'dice': 'Hol'}, {'id': 'c2', 'slot': 'centro', 'status': 'ejecutando', 'at': time.time(), 'dice': 'privado del PC'}]
        stopped, pending = [], {9: time.time()}
        s = vidrio.Stream(self.api, 't', pending, lambda: live, lambda i: stopped.append(i) or 1)
        self.assertEqual((s.turn(5, set()), s.turn(5, set())), (1, 0))
        live[0]['dice'] = 'Hola'
        s.turn(5, set())
        self.assertEqual([c[1]['text'] for c in self.calls], ['Hol', 'Hola'])
        self.assertEqual(len({c[1]['draft_id'] for c in self.calls}), 1)
        draft = self.calls[0][1]['draft_id']
        self.assertFalse(s.stop({'chat': {'id': 6, 'type': 'private'}, 'draft_id': draft}, self.config))
        self.assertTrue(s.stop({'chat': {'id': 5, 'type': 'private'}, 'draft_id': draft}, self.config))
        self.assertEqual(stopped, ['c1'])
        pending.clear()
        live[0]['dice'] = 'tarde'
        self.assertEqual(s.turn(5, set()), 0)

    def test_si_telegram_no_lo_admite_se_calla(self):
        self.fail = 'Telegram · HTTP 400'
        s = vidrio.Stream(self.api, 't', {9: time.time()}, lambda: [{'id': 'c', 'slot': 'telegram', 'status': 'ejecutando', 'at': time.time(), 'dice': 'x'}], None)
        s.PACE = 0
        s.run(5, set())
        self.assertTrue(s.off)


class Vecindad(unittest.TestCase):
    def test_un_recado_se_ve_como_hilo_con_texto(self):
        import vitral_vida as v
        job = {'status': 'ejecutando', 'route': 'claude', 'place': 'hq', 'agents': {k: {'role': r, 'state': 'trabajando', 'text': 'x'} for k, r in (('a', 'datos'), ('b', 'diseno'), ('c', 'audit'))},
               'recados': [{'de': 'datos', 'para': 'diseno', 'texto': 'cuatro columnas'}, {'de': 'audit', 'para': 'jefe', 'texto': 'falta'}, {'de': 'nadie', 'para': 'datos', 'texto': 'no'}]}
        links = v.network([job])
        self.assertIn(('datos', 'diseno', 'claude', 'cuatro columnas'), links)
        self.assertIn(('audit', 'plaza', 'claude', 'falta'), links)
        self.assertEqual([k for k in links if not k[3]], [('diseno', 'audit', 'claude', '')])     # compartir encargo no es hablar
        self.assertFalse([k for k in links if 'nadie' in k])

    def test_los_hilos_se_encienden_con_el_raton(self):
        import vitral_vida as v
        life = v.Life('ciudad')
        life.set_ties([('plaza', 'forge', 3), ('datos', 'diseno', 1), ('plaza', 'desconocido', 2)])
        self.assertEqual(len(life.ties), 2)
        calm = len(life.areas())
        self.assertFalse(life.lit('plaza', 'forge'))
        life.focus = 'forge'
        self.assertTrue(life.lit('plaza', 'forge') and not life.lit('datos', 'diseno'))
        self.assertEqual(len(life.areas()), calm + 1)

    def test_colores(self):
        import colores as c
        from types import SimpleNamespace as N
        import nimbo_permisos
        keep, nimbo_permisos.require = nimbo_permisos.require, lambda *a: None
        try:
            self.assertEqual(c.pick(lambda *a, **k: N(returncode=0, stdout='(u) 4280270723\n', stderr='')), '#1fbf83')
            self.assertEqual(c.pick(lambda *a, **k: N(returncode=1, stdout='', stderr='Color picking got cancelled')), '')
            with self.assertRaises(RuntimeError):
                c.pick(lambda *a, **k: N(returncode=1, stdout='', stderr='otra cosa'))
        finally:
            nimbo_permisos.require = keep
        self.assertAlmostEqual(c.contrast('#000000', '#ffffff'), 21)
        self.assertEqual(c.name('#1fbf83'), 'esmeralda')
        self.assertEqual(c.forms('#ff0000')[1:], ('rgb(255, 0, 0)', 'hsl(0, 100%, 50%)'))
        with self.assertRaises(ValueError):
            c.rgb('rojo')


if __name__ == '__main__':
    unittest.main(verbosity=1)
