"""La actualización: la consola va aparte, la contraseña no se repite y se sabe qué pregunta y si hay que reiniciar."""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace as N
from unittest import mock

AGORA = os.environ.get('AGORA') or str(Path.home() / '.local/share/nimbo-centro')
sys.path[:0] = [AGORA, os.environ.get('TALLER_NUEVO') or str(Path.home() / '.local/share/taller'), str(Path.home() / '.local/share/taller')]
import actualizar_vista as vista
import nimbo_actualizar as motor
from terminales_estancia import ScreenBuffer, pyte


class Consola(unittest.TestCase):
    def hear(self, s, until):
        got, end = b'', time.time() + 5
        while until not in got and time.time() < end:
            try:
                piece = s.recv(9999)
            except TimeoutError:
                continue
            if not piece:
                break
            got += piece
        return got

    def test_sigue_aunque_se_cierre_la_ventana(self):
        with tempfile.TemporaryDirectory() as hold:
            plug = Path(hold, 'nimbo-actualizar.sock')
            job = subprocess.Popen([sys.executable, AGORA + '/actualizar_obra.py', '/usr/bin/bash', '-c', 'read -rsp "clave: " a; echo; read -rp "[S/n] " b; echo "${#a} $b"; exit 3'], env={**os.environ, 'XDG_RUNTIME_DIR': hold})
            self.addCleanup(lambda: job.poll() is None and job.kill())
            for _ in range(100):
                if plug.exists():
                    break
                time.sleep(.05)
            self.assertEqual(plug.stat().st_mode & 0o077, 0)

            def enter():
                s = socket.socket(socket.AF_UNIX)
                s.settimeout(.3)
                time.sleep(.05)
                s.connect(str(plug))
                self.addCleanup(s.close)
                return s
            one = enter()
            self.hear(one, b'clave: ')
            one.sendall(json.dumps({'tecla': 'secreto\r'}).encode() + b'\n')
            self.hear(one, b'[S/n] ')
            one.close()
            two = enter()
            seen = self.hear(two, b'[S/n] ')
            self.assertNotIn(b'secreto', seen)
            two.sendall(b'basura\n' + json.dumps({'tecla': 's\r'}).encode() + b'\n')
            self.assertIn(b'7 s', self.hear(two, b'7 s\r\n'))
            self.assertEqual(job.wait(5), 3)
            self.assertFalse(plug.exists())

    def test_que_pregunta(self):
        self.assertEqual(vista.asks('[sudo] contraseña para x: '), ('clave',))
        self.assertEqual(vista.asks(':: ¿Continuar con la instalación? [S/n] '), ('sino', 'S', 'n'))
        self.assertEqual(vista.asks('Introduzca un número (por omisión=1): '), ('texto',))
        self.assertIsNone(vista.asks('(3/12) actualizando firefox  [###---]  40%'))
        self.assertEqual(vista.steps(b'\x1b[1m(3/12)\x1b[0m actualizando'), (3, 12))
        self.assertEqual(vista.last_line(b'uno\r\n\x1b[32mdos: \x1b[0m'), 'dos: ')

    def test_encoger_no_descoloca(self):
        b = ScreenBuffer(40, 24, history=50)
        s = pyte.Stream(b)
        s.feed('uno\r\ndos\r\ntres ')
        b.resize(20, 40)
        s.feed('si')
        self.assertEqual([x.strip() for x in b.display if x.strip()], ['uno', 'dos', 'tres si'])
        b.resize(2, 40)
        self.assertEqual([x.strip() for x in b.display], ['dos', 'tres si'])


class Motor(unittest.TestCase):
    def setUp(self):
        hold = tempfile.TemporaryDirectory()
        self.addCleanup(hold.cleanup)
        self.dir = Path(hold.name)

    def test_por_que_no_se_puede_mirar(self):
        said = lambda text: motor.why(lambda *a, **k: N(stdout='', stderr=text))
        self.assertIn('a medio renovarse', said('error: x: signature from "A" is invalid'))
        self.assertIn('red', said('error: failed retrieving file: Could not resolve host'))
        self.assertIn('Prueba', said(''))

    def test_antes_de_empezar(self):
        for name, file, value in (('AC', 'online', '0'), ('BAT0', 'capacity', '23')):
            (self.dir / name).mkdir()
            (self.dir / name / file).write_text(value)
        lock = self.dir / 'lck'
        self.assertIn('23 %', motor.hurdle(self.dir, lock))
        (self.dir / 'AC/online').write_text('1')
        self.assertEqual(motor.hurdle(self.dir, lock), '')
        lock.touch()
        self.assertIn('Otro programa', motor.hurdle(self.dir, lock))

    def test_reiniciar_se_olvida_al_arrancar(self):
        before, now = {'linux-cachyos': '1', 'gimp': '1'}, {'linux-cachyos': '2', 'gimp': '2'}
        with mock.patch.object(motor, 'STATE', self.dir), mock.patch.object(motor, 'failing', lambda: []), mock.patch.object(motor, 'versions', lambda: before):
            script = Path(motor.prepare()[1]).read_text()
            self.assertIn('sudo pacman -Syu', script)
            self.assertEqual(subprocess.run(['bash', '-n'], input=script, text=True).returncode, 0)
            (self.dir / 'fin').write_text('0')
            with mock.patch.object(motor, 'versions', lambda: now):
                r = motor.review()
            self.assertEqual((r['cambios'], r['reiniciar'], r['por']), (2, True, ['el núcleo']))
            self.assertTrue(motor.result(**r)['reiniciar'])
            with mock.patch.object(motor, 'boot', lambda: 'otro'):
                self.assertFalse(motor.result()['reiniciar'])


if __name__ == '__main__':
    unittest.main()
