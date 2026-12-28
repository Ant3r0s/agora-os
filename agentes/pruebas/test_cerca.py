"""Compartir cerca: dos puestos hablando de verdad en este equipo, por la dirección local."""
import hashlib
import json
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

HOME = Path.home()
sys.path[:0] = [str(HOME / '.local/share/nimbo-centro')]
import cerca_motor as m  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix='nimbo-cerca-'))
m.CONF = TMP / 'conf'


class Dos(unittest.TestCase):
    def setUp(self):
        self.said, self.yes = [], True
        self.where = Path(tempfile.mkdtemp(dir=TMP))
        self.b = m.Puesto(self.hear, 0, self.where)
        real = m.Puesto.listen
        m.Puesto.listen = lambda _s: None
        try:
            self.b.open()
        finally:
            m.Puesto.listen = real
        self.b.port = self.b.web.server_address[1]
        self.a = m.Puesto()
        self.who = {'nombre': 'B', 'ip': '127.0.0.1', 'puerto': self.b.port, 'https': True, 'huella': self.b.print_}

    def tearDown(self):
        self.b.close()

    def hear(self, what, data):
        self.said.append(what)
        if what == 'pide':
            self.last = data
            threading.Timer(.05, lambda: self.b.reply(self.yes)).start()

    def until(self, what):
        end = time.time() + 4
        while what not in self.said and time.time() < end:
            time.sleep(.02)
        self.assertIn(what, self.said)

    def test_llega_igual(self):
        out = TMP / 'fuera'
        (out / 'dentro').mkdir(parents=True, exist_ok=True)
        (out / 'dentro/año.bin').write_bytes(bytes(range(256)) * 4000)
        (out / 'vacio.txt').write_text('')
        steps = []
        self.assertEqual(self.a.send(self.who, [out], step=lambda *a: steps.append(a)), 2)
        self.until('llegado')
        got = self.where / 'fuera/dentro/año.bin'
        self.assertEqual(hashlib.sha256(got.read_bytes()).digest(), hashlib.sha256((out / 'dentro/año.bin').read_bytes()).digest())
        self.assertTrue((self.where / 'fuera/vacio.txt').exists())
        self.assertEqual(steps[-1][0], steps[-1][1])
        self.assertEqual(self.a.send(self.who, [out / 'vacio.txt']), 1)                  # no pisa nada
        self.assertEqual(self.a.send(self.who, [out / 'vacio.txt']), 1)
        self.assertTrue((self.where / 'vacio (2).txt').exists())
        self.assertEqual(list(self.where.rglob('*.llega')), [])

    def test_decir_que_no(self):
        self.yes = False
        with self.assertRaisesRegex(m.Problema, 'ha dicho que no'):
            self.a.send(self.who, [__file__])
        self.assertEqual(list(self.where.iterdir()), [])

    def test_un_texto(self):
        self.assertEqual(self.a.send(self.who, [], 'hola ñ'), 1)
        self.assertEqual(self.last['texto'], 'hola ñ')
        self.assertEqual(list(self.where.iterdir()), [])

    def test_impostor(self):
        with self.assertRaisesRegex(m.Problema, 'no es el que dice'):
            self.a.send({**self.who, 'huella': 'AB' * 32}, [__file__])
        self.assertNotIn('pide', self.said)

    def raw(self, path, body, headers=None):
        c, _ = m.Puesto.link(self.who, 5)
        c.request('POST', m.API + path, body, headers or {})
        r = c.getresponse()
        data = r.read()
        c.close()
        return r.status, json.loads(data or b'null')

    def ask(self, name='x.txt', size=5):
        return self.raw('prepare-upload', json.dumps({'info': {'alias': 'M', 'fingerprint': 'f'}, 'files': {'1': {'id': '1', 'fileName': name, 'size': size, 'fileType': 'a/b'}}}))

    def test_trampas(self):
        code, said = self.ask('../../../../tmp/malo.sh')
        self.assertEqual(code, 200)
        go = f"upload?sessionId={said['sessionId']}&fileId=1&token="
        self.assertEqual(self.raw(go + 'otro', b'hola!')[0], 403)                          # sin el vale no se entra
        self.assertEqual(self.raw(go + said['files']['1'], b'mucho mas de cinco')[0], 400)  # más de lo que dijo
        self.assertEqual(self.ask()[0], 409)                                               # de uno en uno
        self.assertEqual(self.raw(go + said['files']['1'], b'hola!')[0], 200)
        self.assertEqual([str(p.relative_to(self.where)) for p in self.where.rglob('*') if p.is_file()], ['tmp/malo.sh'])
        self.assertEqual(self.raw(go + said['files']['1'], b'hola!')[0], 403)              # el vale es de un solo uso
        self.assertEqual(self.raw('prepare-upload', b'{"info":1}')[0], 400)
        self.assertEqual(self.raw('prepare-upload', b'[]')[0], 400)

    def test_a_trozos(self):
        _, said = self.ask()
        c, _ = m.Puesto.link(self.who, 5)
        c.request('POST', f"{m.API}upload?sessionId={said['sessionId']}&fileId=1&token={said['files']['1']}", iter([b'ho', b'la!']), encode_chunked=True)
        self.assertEqual(c.getresponse().status, 200)
        c.close()
        self.assertEqual((self.where / 'x.txt').read_bytes(), b'hola!')

    def test_parar(self):
        big = TMP / 'grande.bin'
        big.write_bytes(b'x' * 5_000_000)
        with self.assertRaisesRegex(m.Problema, 'parado'):
            seen = []
            self.a.send(self.who, [big], stop=lambda: len(seen) > 3, step=lambda *a: seen.append(a))
        self.until('parado')
        self.assertEqual(list(self.where.rglob('*')), [])


class Cuentas(unittest.TestCase):
    def test_rutas(self):
        for bad, good in (('/etc/passwd', 'etc/passwd'), ('..\\..\\a.txt', 'a.txt'), ('...', 'archivo'), ('', 'archivo'), ('a\x00\nb.txt', 'ab.txt'), ('./x/./y', 'x/y')):
            self.assertEqual(str(m.safe_path(bad)), good)
        self.assertLessEqual(len(m.safe_path('ñ' * 300 + '.jpg').name.encode()), 200)
        self.assertTrue(m.safe_path('ñ' * 300 + '.jpg').name.endswith('.jpg'))

    def test_solo_cerca(self):
        self.assertTrue(m.near('192.168.1.4') and m.near('::ffff:10.0.0.2') and m.near('127.0.0.1'))
        self.assertFalse(m.near('8.8.8.8') or m.near('0.0.0.0') or m.near('hola'))

    def test_llave_cerrada(self):
        m.identity()
        self.assertEqual((m.CONF / 'llave.pem').stat().st_mode & 0o777, 0o600)

    def test_nombre(self):
        self.assertEqual(m.alias(), 'Ágora')
        m.alias('  El\n salón ')
        self.assertEqual(m.alias(), 'El salón')
        m.alias('Ágora')


if __name__ == '__main__':
    unittest.main()
