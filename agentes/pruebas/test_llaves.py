"""Llaves, con una cartera de mentira en memoria."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

for d in ('nimbo-centro', 'nimbo-centro-vitral'):
    sys.path.insert(0, str(Path.home() / '.local/share' / d))
import llaves_motor as k


class Falsa:
    def __init__(self):
        self.d = {}

    def all(self):
        yield from list(self.d.items())

    def put(self, i, t):
        self.d[i] = t

    def get(self, i):
        return self.d.get(i)

    def drop(self, i):
        self.d.pop(i)


class Llaves(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(k, 'store', Falsa())
        p.start()
        self.addCleanup(p.stop)

    def test_guardar_cambiar_y_quitar(self):
        i = k.save(web='https://www.ejemplo.test/entrar', usuario='yo', clave='una')
        self.assertEqual(k.rows()[0]['titulo'], 'ejemplo.test')
        self.assertNotIn('clave', k.rows()[0])
        k.save(i, clave='dos')
        self.assertEqual((k.full(i)['clave'], k.full(i)['antes'], k.full(i)['usuario']), ('dos', ['una'], 'yo'))
        k.back(k.drop(i))
        self.assertEqual(len(k.rows()), 1)

    def test_repetidas_y_flojas(self):
        for t in 'ab':
            k.save(titulo=t, clave='hola1234')
        k.save(titulo='c', clave=k.make())
        self.assertEqual([(r['repetida'], r['floja']) for r in k.rows()], [(True, True), (True, True), (False, False)])

    def test_hacer(self):
        self.assertEqual(len(k.make(24)), 24)
        self.assertGreaterEqual(k.strength(k.make(16))[0], 3)
        self.assertGreaterEqual(k.strength(k.make(words=True))[0], 3)
        self.assertNotEqual(k.make(), k.make())

    def test_dos_pasos_como_dice_la_norma(self):
        s = k.seed('GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ')   # la semilla de ejemplo del RFC 6238
        self.assertEqual((k.code(s, 59)[0], k.code(s, 1111111109)[0], k.code(s, 59)[1]), ('287082', '081804', 1))
        self.assertEqual(k.seed('otpauth://totp/x?secret=gezd%20gnbv&issuer=y'), 'GEZDGNBV')
        for bad in ('1890', 'otpauth://totp/x?secret=GEZDGNBV&digits=8'):
            with self.assertRaises(ValueError):
                k.seed(bad)

    def test_traer(self):
        with tempfile.NamedTemporaryFile('w', suffix='.csv') as f:
            f.write('name,url,username,password,note\nUno,https://uno.test,a,"x,1",\nDos,https://dos.test,b,,\nTres,https://tres.test,c,"con ""comillas""",ñ\n')
            f.flush()
            self.assertEqual(k.bring(f.name), (2, 0))
            self.assertEqual(k.bring(f.name), (0, 2))
        self.assertEqual({json.loads(t)['clave'] for _i, t in k.store.all()}, {'x,1', 'con "comillas"'})

    def test_lo_que_no_es_se_dice(self):
        with tempfile.NamedTemporaryFile('w', suffix='.csv') as f:
            f.write('a,b\n1,2\n')
            f.flush()
            with self.assertRaises(ValueError):
                k.bring(f.name)


if __name__ == '__main__':
    unittest.main()
