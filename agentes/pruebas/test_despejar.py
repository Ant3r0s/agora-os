"""La pantalla que no usas se despeja; la del ratón, nunca."""
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as N
from unittest import mock

sys.path[:0] = [os.environ.get('AGORA') or str(Path.home() / '.local/share/nimbo-centro'), str(Path.home() / '.local/share/taller')]
import despejar


class Falsa:
    def __init__(self, name):
        self.output_name, self.out, self.free = name, False, True

    def can_clear(self):
        return self.free

    def clear_out(self, on):
        self.out = on


class Despejar(unittest.TestCase):
    def setUp(self):
        self.a, self.b = Falsa('A'), Falsa('B')
        self.hub = N(windows=[self.a, self.b], locked=False)
        self.v, self.now, self.conf = despejar.Vigia(self.hub), 1000.0, {'activo': True, 'segundos': 30}
        for p in (mock.patch.object(despejar.time, 'monotonic', lambda: self.now), mock.patch.object(despejar, 'settings', lambda: self.conf)):
            p.start()
            self.addCleanup(p.stop)

    def wait(self, seconds):
        self.v.look()
        self.now += seconds
        self.v.look()
        return self.a.out, self.b.out

    def test_solo_la_otra_y_a_su_hora(self):
        self.v.tread('A')
        self.assertEqual(self.wait(29), (False, False))
        self.assertEqual(self.wait(2), (False, True))
        self.v.tread('B')
        self.assertFalse(self.b.out)
        self.assertEqual(self.wait(31), (True, False))

    def test_sin_saber_del_raton_o_con_una_pantalla_nada(self):
        self.assertEqual(self.wait(99), (False, False))
        self.v.tread('A')
        self.hub.windows = [self.b]
        self.assertFalse(self.wait(99)[1])

    def test_al_enchufar_se_cuenta_de_cero(self):
        self.v.tread('A')
        self.wait(5)
        self.hub.windows = [self.a]
        self.wait(500)
        self.hub.windows = [self.a, self.b]
        self.v.tread('A')
        self.assertEqual(self.wait(10), (False, False))
        self.assertEqual(self.wait(25), (False, True))

    def test_ocupada_bloqueada_o_apagado(self):
        self.v.tread('A')
        self.b.free = False
        self.assertFalse(self.wait(60)[1])
        self.b.free = True
        self.assertTrue(self.wait(1)[1])
        self.hub.locked = True
        self.assertFalse(self.wait(1)[1])
        self.hub.locked = False
        self.assertTrue(self.wait(40)[1])
        self.conf['activo'] = False
        self.assertFalse(self.wait(1)[1])


if __name__ == '__main__':
    unittest.main()
