"""Mapa de conocimiento, volumen de la radio y mudanzas.   python pruebas/test_mapa.py"""
import os
import random
import sys
import tempfile
import time
import unittest
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix='nimbo-mapa-'))
os.environ.update(HOME=str(TMP), XDG_RUNTIME_DIR=str(TMP))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import habitantes_mundo as mundo        # noqa: E402
import nimbo_mapa as mapa                # noqa: E402
import nimbo_memoria as notas            # noqa: E402
import nimbo_radio as radio              # noqa: E402

NOW = time.time()


def source(**more):
    web = str(TMP / 'Proyectos/web-bar')
    talk = lambda i, title, said, slot='centro', files=(): {'id': i, 'slot': slot, 'at': NOW - 9000, 'last': NOW, 'title': title, 'cwd': web if files else str(TMP), 'rows': [{'rol': 'tu', 'text': said, 'at': NOW}, {'rol': 'nimbo', 'text': 'Mira https://www.w3.org/x y http://10.0.0.1/', 'at': NOW}] + ([{'rol': 'cambios', 'at': NOW, 'archivos': [{'path': f} for f in files]}] if files else [])}       # noqa: E731
    base = {'talks': [talk('c1', 'Carta QR del bar', 'Hazme la carta QR con precios', 'seo', (web + '/index.html', web + '/css/a.css')), talk('c2', 'Precios de la carta', 'Cambia los precios de las cartas'), talk('c3', 'Mi clave sk-abcdefghijklmnopqrst', 'nada')],
            'notes': [{'id': 'n1', 'text': 'Prefiero respuestas cortas sobre la carta', 'at': NOW}], 'team': {'seo': ('SEO', 'Buscadores'), 'forge': ('CÓDIGO', 'Programar')}, 'skills': [('seo', {'id': 's', 'nombre': 'Ficha local', 'at': NOW, 'para': 'negocios'})],
            'jobs': [{'id': 'j1', 'goal': 'Publicar la carta', 'status': 'terminado', 'at': NOW, 'project': web, 'agents': {'a': {'role': 'forge'}}}], 'duels': [], 'meetings': [], 'timed': [], 'watch': [], 'games': {}}
    return {**base, **more}


class Mapa(unittest.TestCase):
    def setUp(self):
        mapa.PATH.unlink(missing_ok=True)

    def test_une_lo_que_debe(self):
        mapa.update(source())
        data = mapa.read()
        kinds = {n['id']: n['tipo'] for n in data['nodos']}
        names = {n['nombre'] for n in data['nodos']}
        self.assertIn('carta', names)                                             # «carta» y «cartas» son un tema
        self.assertIn('web-bar', names)
        self.assertIn('w3.org', names)
        self.assertNotIn('10.0.0.1', names)
        self.assertFalse(any('sk-abc' in n for n in names))                        # nunca claves
        links = {frozenset(x[:2]) for x in data['lazos']}
        project = next(i for i, k in kinds.items() if k == 'proyecto')
        for a, b in (('charla:c1', project), ('charla:c1', 'especialista:seo'), ('trabajo:j1', project), ('trabajo:j1', 'especialista:forge'), ('tema:carta', 'nota:n1'), ('tema:carta', 'charla:c2')):
            self.assertIn(frozenset((a, b)), links)
        joined = {i for x in data['lazos'] for i in x[:2]}
        self.assertEqual(set(kinds) - joined, set())                                # nada suelto

    def test_lo_borrado_se_va_y_lo_ocurrido_se_queda(self):
        mapa.update(source())
        mapa.event('Resuelto: systemd', about=['web-bar'])
        mapa.update(source(talks=[], notes=[], jobs=[]))
        ids = {n['id'].split(':')[0] for n in mapa.read()['nodos']}
        self.assertNotIn('charla', ids)
        self.assertNotIn('nota', ids)
        self.assertLessEqual({'trabajo', 'suceso', 'proyecto'}, ids)

    def test_quitar_no_vuelve_y_olvida_la_nota(self):
        notas.add('Trabajo en Madrid')
        ident = notas.rows()[0]['id']
        src = source(notes=notas.rows())
        mapa.update(src)
        mapa.forget('nota:' + ident)
        mapa.forget('trabajo:j1')
        self.assertEqual(notas.rows(), [])
        mapa.update(source(notes=notas.rows()))
        self.assertFalse({'nota:' + ident, 'trabajo:j1'} & {n['id'] for n in mapa.read()['nodos']})

    def test_la_ia_une_y_pregunta(self):
        mapa.update(source())
        mapa.join('web-bar', 'Bar La Plaza', 'es la web de')
        mapa.update(source())
        got = mapa.ask('bar plaza')
        self.assertTrue(any('es la web de: web-bar' in r['relacionado'] for r in got))
        for bad in (('a', 'contraseña: hola1234', 'x y z'), ('web-bar', 'web-bar', 'igual que')):
            with self.assertRaises(ValueError):
                mapa.join(*bad)
        self.assertIsInstance(mapa.ask('zzzz'), str)

    def test_proyectos(self):
        self.assertEqual(mapa.project_of(TMP / 'Documents/Codex/tienda/src/a.py').name, 'tienda')
        self.assertEqual(mapa.project_of(TMP / '.local/share/nimbo-centro/centro.py').name, 'nimbo-centro')
        for nothing in (TMP, TMP / 'Descargas/foto.png', TMP / '.config/x/y', Path('/etc/fstab')):
            self.assertIsNone(mapa.project_of(nothing))


class Volumen(unittest.TestCase):
    def setUp(self):
        self.live = {'5': ['Chrome|9', 65536]}
        radio.streams = lambda: [(i, w, v) for i, (w, v) in self.live.items()]
        radio._set = lambda i, v: self.live[i].__setitem__(1, v)

    def test_dos_a_la_vez_no_lo_dejan_bajo(self):
        a = radio.quieter()
        self.assertLess(self.live['5'][1], 65536)
        b = radio.quieter()
        a()
        b()
        self.assertEqual(self.live['5'][1], 65536)

    def test_canal_nuevo_y_cambio_a_mano(self):
        radio.quieter()
        self.live = {'8': ['Chrome|9', self.live['5'][1]]}
        self.assertTrue(radio.repair())
        self.assertEqual(self.live['8'][1], 65536)
        radio.quieter()
        self.live['8'][1] = 20000
        radio.repair()
        self.assertEqual(self.live['8'][1], 20000)


class Mudanza(unittest.TestCase):
    def test_llega_al_borde_desde_cualquier_sitio(self):
        area = (0, 0, 1366, 768)
        for seed in range(30):
            rng = random.Random(seed)
            who, places = mundo.Dweller('a', 'robot', area, rng), mundo.ledges([[200, 300, 600, 300, False], [700, 150, 400, 300, False]], area)
            for _ in range(80):
                who.step(.04, places, area)
            who.trek = side = rng.choice((-1, 1))
            for _ in range(700):
                who.step(.04, places, area)
                if who.cross:
                    break
            self.assertEqual(who.cross, side, seed)


if __name__ == '__main__':
    unittest.main()
