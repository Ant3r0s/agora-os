"""Utilidades y juegos de la última tanda.   python pruebas/test_cosas.py"""
import json
import os
import random
import sys
import tempfile
import time
import unittest
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix='nimbo-cosas-'))
os.environ.update(HOME=str(TMP), XDG_RUNTIME_DIR=str(TMP))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import habitantes_mundo as mundo       # noqa: E402
import habitantes_vida as vida          # noqa: E402
import nimbo_actualizar as act          # noqa: E402
import nimbo_anual as anual             # noqa: E402
import nimbo_juegos as juegos           # noqa: E402
import nimbo_orden as orden             # noqa: E402
import nimbo_radio as radio             # noqa: E402
import nimbo_seguir as seguir           # noqa: E402
import nimbo_texto as texto             # noqa: E402
import nimbo_tickets as tickets         # noqa: E402
import nimbo_vigia as vigia             # noqa: E402

HOY = time.strptime('2026-12-23', '%Y-%m-%d')


class Tickets(unittest.TestCase):
    def test_leer(self):
        t = tickets.parse('MERCADONA S.A.\nC/ MAYOR 3 MOSTOLES\nCIF A46103834\n22/12/2026 19:04\nLECHE 1,20\nPAN 0,95\nSUBTOTAL 40,00\nTOTAL (€) 42,15\nTARJETA BANCARIA 42,15', HOY)
        self.assertEqual((t['fecha'], t['sitio'], t['importe'], t['categoria'], t['seguro']), ('2026-12-22', 'Mercadona S.A.', 42.15, 'Comida', True))
        t = tickets.parse('Repsol\n3 de nov. de 2026\nTotal\n1.050,30 €\nEntregado 1.100,00', HOY)
        self.assertEqual((t['fecha'], t['importe'], t['categoria']), ('2026-11-03', 1050.30, 'Transporte'))
        self.assertFalse(tickets.parse('Bar Pepe\n2 cañas 5,00\nEfectivo 10,00', HOY)['seguro'])
        self.assertEqual(tickets.parse('31/02/2026 y 05/06/2031', HOY)['fecha'], '')

    def test_hoja(self):
        row = tickets.add('2026-12-22', '=HYPERLINK("x")', '12,50', 'Comida')
        tickets.add('2026-11-02', 'Bar', 3, 'Raro')
        self.assertIn("'=HYPERLINK", (tickets.FOLDER / 'gastos.csv').read_text('utf-8-sig'))
        self.assertEqual(tickets.months(), {'2026-12': {'Comida': 12.5}, '2026-11': {'Otros': 3.0}})
        tickets.remove(row['id'])
        self.assertEqual(len(tickets.rows()), 1)
        for bad in (('2026-13-01', 'x', 1), ('2026-01-01', 'x', 'nada'), ('2026-01-01', '', 5), ('2026-01-01', 'x', -5)):
            with self.assertRaises(ValueError):
                tickets.add(*bad)


class Orden(unittest.TestCase):
    def test_mover_y_deshacer(self):
        d = TMP / 'Descargas'
        (d / 'proyecto').mkdir(parents=True)
        old = time.time() - 9999
        for name, data in (('a.pdf', b'uno'), ('copia.pdf', b'uno'), ('foto.JPG', b'2'), ('x.crdownload', b'3'), ('.oculto', b'4'), ('raro.zzz', b'5')):
            (d / name).write_bytes(data)
            os.utime(d / name, (old, old))
        (d / 'nuevo.pdf').write_bytes(b'6')
        rows = {r['archivo']: r['destino'] for r in orden.propose(d)}
        self.assertEqual(set(rows), {'a.pdf', 'copia.pdf', 'foto.JPG', 'raro.zzz'})
        self.assertEqual(sorted(rows.values()), ['Documentos', 'Imágenes', 'Otros', 'Repetidos'])
        (d / 'Imágenes').mkdir()
        (d / 'Imágenes/foto.JPG').write_bytes(b'otra')
        self.assertEqual(orden.move([*orden.propose(d), {'archivo': '../../x', 'destino': 'Otros'}, {'archivo': 'nuevo.pdf', 'destino': '../..'}], d), 4)
        self.assertEqual((d / 'Imágenes/foto.JPG').read_bytes(), b'otra')
        self.assertTrue((d / 'nuevo.pdf').exists())
        self.assertEqual(orden.undo(), 4)
        self.assertEqual((d / 'foto.JPG').read_bytes(), b'2')
        self.assertFalse((d / 'Otros').exists())
        self.assertTrue((d / 'proyecto').exists())


def page(price, stock='InStock', extra=''):
    return '<title>Teclado bueno</title><script type="application/ld+json">' + json.dumps({'@graph': [{'@type': 'Product', 'offers': {'price': price, 'availability': 'https://schema.org/' + stock}}]}) + '</script><p>' + 'texto ' * 60 + extra + '</p>'


class Vigia(unittest.TestCase):
    def test_precio(self):
        now, told = {'p': '1299.90'}, []
        row = vigia.add('https://tienda.es/t', 'precio', 1200, 1, get=lambda u: page(now['p']))
        self.assertEqual(row['visto']['precio'], 1299.9)
        later = lambda h: vigia.round_(lambda u: page(now['p']), lambda *a: told.append(a), time.time() + h * 3600)           # noqa: E731
        self.assertEqual(later(.5), '')
        now['p'] = '1250'
        later(2)
        self.assertEqual(told, [])                                   # baja, pero no hasta tu tope
        now['p'] = '1.150,00'
        self.assertIn('Baja de 1 250,00 € a 1 150,00 €', later(4))
        self.assertEqual(len(told), 1)
        self.assertEqual(later(6), '')
        vigia.remove(row['id'])

    def test_stock_texto_y_fallos(self):
        self.assertFalse(vigia.look('<p>' + 'hola ' * 60 + 'Producto agotado, 25,99 €</p>')['hay'])
        self.assertEqual(vigia.look('<p>Ahora 1.299 € </p>')['precio'], 1299)
        a, b = vigia.look(page(1, extra='Visitas: 10')), vigia.look(page(1, extra='Visitas: 11'))
        self.assertEqual(a['huella'], b['huella'])
        self.assertEqual(vigia.judge({'tipo': 'stock', 'visto': {'hay': False}}, {'hay': True}), 'Vuelve a haber')
        with self.assertRaises(RuntimeError):
            vigia.add('https://x.es', get=lambda u: '<p>vacía</p>')
        with self.assertRaises(ValueError):
            vigia.add('file:///etc/passwd', get=lambda u: '')
        row = vigia.add('https://x.es', 'texto', hours=1, get=lambda u: page(1))

        def broken(_):
            raise OSError
        vigia.round_(broken, lambda *a: self.fail(), time.time() + 7200)
        self.assertEqual(vigia.load()[0]['fallos'], 1)
        vigia.remove(row['id'])


class Resto(unittest.TestCase):
    def test_actualizar(self):
        rows = act.parse('firefox 1.0-1 -> 1.1-1\nlinux 6.17-1 -> 6.18-1\npython 3.14.1-1 -> 4.0-1\nbasura')
        self.assertEqual([r['nombre'] for r in rows], ['python', 'linux', 'firefox'])
        self.assertTrue(rows[0]['salto'])
        feed = '<rss><channel><item><title>x requires manual intervention</title><link>https://archlinux.org/n</link><pubDate>Mon, 21 Dec 2026 10:00:00 +0000</pubDate><description>&lt;p&gt;Hola&lt;/p&gt;</description></item><item><title>viejo</title><pubDate>Mon, 01 Jan 2024 10:00:00 +0000</pubDate></item></channel></rss>'
        news = act.news(feed, now=time.mktime(HOY))
        self.assertEqual([(n['titulo'][:1], n['manual'], n['texto']) for n in news], [('x', True, 'Hola')])
        self.assertIsNone(act.news('<roto'))
        cache = TMP / 'cache'
        cache.mkdir()
        (cache / 'a-1-1-x86_64.pkg.tar.zst').touch()
        self.assertTrue(act.back({'a': ('1-1', '2-1')}, cache).endswith('a-1-1-x86_64.pkg.tar.zst'))
        self.assertEqual(act.back({'a': ('1-1', '2-1'), 'b': ('1-1', '2-1')}, cache), '')

    def test_ventanas_de_ayer(self):
        a, b = {'ventanas': [{'app': 'kate', 'pantalla': 'eDP-1', 'espacio': 0}]}, {'ventanas': [{'app': 'gimp', 'pantalla': 'eDP-1', 'espacio': 1}]}
        real = seguir.boot
        try:
            seguir.boot = lambda: 'uno'
            self.assertIsNone(seguir.before())
            self.assertTrue(seguir.keep_photo(a))
            self.assertFalse(seguir.keep_photo(a))                  # igual: ni se toca el disco
            self.assertFalse(seguir.keep_photo({'ventanas': []}))   # al apagar se cierran antes
            self.assertIsNone(seguir.before())                      # en el mismo arranque no hay «ayer»
            seguir.boot = lambda: 'dos'
            self.assertEqual(seguir.before()['foto'], a)            # vale antes de la primera foto nueva
            self.assertTrue(seguir.keep_photo(b))
            self.assertEqual(seguir.before()['foto'], a)
            seguir.boot = lambda: 'tres'
            self.assertEqual(seguir.before()['foto'], b)
            seguir.keep_photo({})
            self.assertEqual(seguir.before()['foto'], b)
            seguir.boot = lambda: 'cuatro'                          # un arranque sin abrir nada no borra lo que había
            self.assertEqual(seguir.before()['foto'], b)
            self.assertEqual(seguir.PHOTO.stat().st_mode & 0o777, 0o600)
        finally:
            seguir.boot = real

    def test_seguir(self):
        seguir.remember([{'app': 'google-chrome'}, {'app': 'kate'}, {'app': 'kate'}], ident='uno')
        seguir.remember([], ident='uno')                            # al apagar se cierran antes
        self.assertEqual(seguir.read()['apps'], ['google-chrome', 'kate'])
        seguir.remember([], ident='dos')
        self.assertEqual(seguir.read()['anterior'], ['google-chrome', 'kate'])
        seguir.seen()
        seguir.remember([{'app': 'kate'}], ident='dos')
        self.assertTrue(seguir.read()['visto'])
        doc = TMP / 'nota ñ.txt'
        doc.touch()
        x = TMP / 'r.xbel'
        x.write_text(f'<xbel><bookmark href="{doc.as_uri()}" modified="2026-12-01"/><bookmark href="file:///no/existe" modified="2026-12-02"/></xbel>')
        self.assertEqual(seguir.documents(path=x), [] if str(TMP).startswith('/tmp') else [str(doc)])

    def test_texto(self):
        self.assertEqual(texto.tidy('Esta es una frase bastante larga que se corta\npor la mitad.\n\n- uno\n- dos'), 'Esta es una frase bastante larga que se corta por la mitad.\n\n- uno\n- dos')

    def test_radio(self):
        self.assertEqual(radio.clean('Tema (Official Video) [4K] 🎵 #pop'), 'Tema')
        said = []
        r = radio.Radio(said.append, random.Random(1))
        song = {'title': 'Grupo · Tema', 'status': 'Playing'}
        self.assertEqual(r.hear(song, now=0), '')
        self.assertIn('Grupo', r.hear(song, now=5))
        self.assertEqual(r.hear(song, now=10), '')
        r.hear({**song, 'title': 'Otro · Dos'}, now=20)
        self.assertEqual(r.hear({**song, 'title': 'Otro · Dos'}, now=30), '')      # demasiado pronto
        time.sleep(.1)
        r.hear({**song, 'title': 'C · Tres'}, now=300)
        self.assertTrue(r.hear({**song, 'title': 'C · Tres'}, now=305))
        self.assertEqual(radio.Radio(said.append).hear({'title': 'x', 'status': 'Paused'}), '')

    def test_carrera(self):
        names = juegos.racers('claude')
        with self.assertRaises(ValueError):
            juegos.bet('Noa', 500, names)
        juegos.bet('Noa', 40, names)
        self.assertEqual(juegos.state()['monedas'], 60)
        with self.assertRaises(ValueError):
            juegos.bet('Teo', 1, names)
        area, rng = (0, 0, 1366, 768), random.Random(5)
        life, people, places = vida.Life(rng), [mundo.Dweller(n, 'robot', area, rng, name=n) for n in names], mundo.ledges([[200, 300, 700, 300, False]], area)
        scene = life.start(vida.Race(life, people, area, juegos.finish))
        for _ in range(2000):
            for w in people:
                w.step(.04, places, area)
            life.step(.04, people, lambda _: places)
        self.assertTrue(scene.over)
        race = juegos.read(juegos.RACE)
        self.assertEqual((race['estado'], sorted(race['podio'])), ('acabada', sorted(names)))
        self.assertEqual(juegos.state()['monedas'], 180 if race['podio'][0] == 'Noa' else 60)
        self.assertEqual(juegos.finish(names), 0)                    # no se cobra dos veces
        before = juegos.state()['monedas']
        juegos.bet('Teo', 10, names)
        juegos.finish([])
        self.assertEqual(juegos.state()['monedas'], before)          # anulada: se devuelve

    def test_pesca_y_fuga(self):
        rng, now = random.Random(2), time.mktime(HOY)
        got = [juegos.fish('Noa', rng, now) for _ in range(900)]
        self.assertLessEqual(got.count('ballena'), 1)
        self.assertGreater(len(set(got)), 9)
        self.assertFalse(juegos.escape('vecino2', 'Noa', 'robot', '#c4608f'))      # sin móvil no hay fuga
        juegos.files._atomic(juegos.PHONE, {'at': time.time()})
        self.assertTrue(juegos.escape('vecino2', 'Noa', 'robot', '#c4608f'))
        self.assertEqual(juegos.away()['nombre'], 'Noa')
        juegos.come_back()
        self.assertEqual(juegos.away(), {})

    def test_anual(self):
        self.assertEqual(anual.season(time.strptime('2027-01-02', '%Y-%m-%d')), 2026)
        self.assertEqual(anual.season(time.strptime('2026-07-02', '%Y-%m-%d')), 0)
        at = time.mktime(HOY) + 40000
        rows = [{'rol': 'tu', 'at': at, 'slot': 'seo'}] * 3 + [{'rol': 'nimbo', 'motor': 'claude', 'at': at, 'slot': 'seo'}, {'rol': 'cambios', 'at': at, 'slot': 'seo', 'archivos': [{'path': 'a'}, {'path': 'a'}]}, {'rol': 'tu', 'at': 5, 'slot': 'x'}]
        out = {a: b for a, b, _ in anual.gather(2026, rows, [])}
        self.assertEqual((out['Mensajes'], out['Archivos'], out['El día más loco'], out['Codex y Claude']), (3, 1, '23 de diciembre', '0 a 1'))
        self.assertNotIn('Encargos', out)


class Biblioteca(unittest.TestCase):
    def test_anadir_y_burbuja(self):
        import nimbo_biblioteca as b
        folder = TMP / 'Descargas/The.Best.Game.Rebirth.v1.9.7.15-x/The.Best.Game.Rebirth.v1.9.7.15-x'
        folder.mkdir(parents=True)
        exe = folder / 'best-ng.exe'
        exe.write_bytes(b'MZ')
        (TMP / 'Descargas/suelto.exe').write_bytes(b'MZ')
        for bad in (TMP / 'Descargas/suelto.exe', folder / 'no.exe', '/etc/fstab'):
            with self.assertRaises(ValueError):
                b.add(bad)
        row = b.add(exe)
        self.assertEqual(row['nombre'], 'The Best Game Rebirth')
        self.assertEqual(b.add(exe)['id'], row['id'])
        self.assertEqual(b.load()['fijos'], ['exe:' + row['id']])
        argv = b.command(row, {'WAYLAND_DISPLAY': 'wayland-0', 'XAUTHORITY': str(TMP / 'xauth_x')})
        self.assertIn('--unshare-net', argv)
        self.assertEqual(argv[-2:], ['wine', str(exe)])
        shared = [argv[i + 1] for i, a in enumerate(argv) if a == '--bind']
        self.assertEqual(shared, [str(folder), str(b.prefix(row['id']))])          # solo su carpeta y sus partidas
        self.assertLess(argv.index('/home'), argv.index(str(folder)))
        b.change(row['id'], red=True, ruta='/etc')
        self.assertEqual((b.load()['exes'][0]['red'], b.load()['exes'][0]['ruta']), (True, str(exe)))
        self.assertNotIn('--unshare-net', b.command(b.load()['exes'][0]))
        b.remove(row['id'])
        self.assertTrue(exe.exists())
        self.assertEqual(b.load(), {'exes': [], 'fijos': []})


if __name__ == '__main__':
    unittest.main()
