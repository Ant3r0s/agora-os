"""Modo Legacy: candado de alcance, laboratorios, auditorías y enganches MCP.   python pruebas/test_legacy.py"""
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix='nimbo-legacy-'))
os.environ.update(HOME=str(TMP), XDG_RUNTIME_DIR=str(TMP), NIMBO_PRUEBAS='1')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nimbo_seguridad as S  # noqa: E402


class Alcance(unittest.TestCase):
    def test_clasifica(self):
        casos = {'localhost': 'lab', '127.0.0.1:3000': 'lab', 'http://192.168.0.5/x': 'mia', '10.1.2.3': 'mia',
                 'scanme.nmap.org': 'autor-scan', 'http://testphp.vulnweb.com/a': 'autor-full', 'https://google.com': 'desconocido', 'mibanco.es': 'desconocido'}
        for t, k in casos.items():
            self.assertEqual(S.classify(t)[0], k, t)

    def test_permisos(self):
        self.assertTrue(S.allowed('http://127.0.0.1:8080', 'exploit')[0])          # tu lab: todo
        self.assertTrue(S.allowed('192.168.1.10', 'exploit')[0])                   # tu red: todo
        self.assertTrue(S.allowed('scanme.nmap.org', 'scan')[0])                   # escaneo sí
        self.assertFalse(S.allowed('scanme.nmap.org', 'exploit')[0])               # exploit no
        self.assertTrue(S.allowed('testphp.vulnweb.com', 'web')[0])                # autorizado web
        self.assertFalse(S.allowed('https://google.com', 'scan')[0])               # desconocido: no
        self.assertFalse(S.allowed('', 'scan')[0])

    def test_host_of(self):
        self.assertEqual(S.host_of('http://user:p@a.b.c:8080/x?y=1'), 'a.b.c')
        self.assertEqual(S.host_of('192.168.1.1/24'), '192.168.1.1/24')
        self.assertEqual(S.host_of('[::1]:80'), '::1')
        self.assertEqual(S.host_of('ejemplo.com/ruta'), 'ejemplo.com')

    def test_objetivo_propio(self):
        host = S.remember_target('mi-servidor.es', 'Es mío')
        self.assertEqual(host, 'mi-servidor.es')
        self.assertEqual(S.classify('https://mi-servidor.es/x')[0], 'propia')
        self.assertTrue(S.allowed('mi-servidor.es', 'exploit')[0])
        self.assertEqual(S.classify('api.mi-servidor.es')[0], 'propia')            # subdominio
        with self.assertRaises(ValueError):
            S.remember_target('127.0.0.1')                                         # ya cubierto
        S.forget_target('mi-servidor.es')
        self.assertEqual(S.classify('mi-servidor.es')[0], 'desconocido')


class Laboratorios(unittest.TestCase):
    def test_orden_atada_a_local(self):
        cmd = S.lab_run_cmd('docker', 'juice-shop')
        self.assertIn('127.0.0.1:3000:3000', cmd)                                  # nunca expuesto a la red
        self.assertEqual(cmd[-1], 'bkimminich/juice-shop')
        self.assertTrue(all('0.0.0.0' not in c for c in cmd))

    def test_sin_motor(self):
        S.engine = lambda: ''
        with self.assertRaises(RuntimeError):
            S.start_lab('juice-shop')


class Herramientas(unittest.TestCase):
    def test_starter_y_preparar(self):
        self.assertEqual(S.starter('sqlmap', 'http://127.0.0.1:8080')[0], 'sqlmap')
        self.assertIn('scanme.nmap.org', ' '.join(S.starter('nmap', 'scanme.nmap.org')))
        S.have = lambda e: True
        bloq = S.prepare('sqlmap', 'https://google.com')
        self.assertFalse(bloq['ok'])
        ok = S.prepare('nmap', 'scanme.nmap.org')
        self.assertTrue(ok['ok'] and ok['argv'][0] == 'konsole')
        gui = S.prepare('wireshark', '')
        self.assertTrue(gui['gui'] and gui['argv'] is None)


class Auditoria(unittest.TestCase):
    def test_bloqueo_y_resumen(self):
        rep = S.audit('puertos', 'https://google.com')
        self.assertFalse(rep['ok'])
        self.assertIn('🔒', rep['resumen'])
        salida = 'PORT   STATE SERVICE\n22/tcp open  ssh\n80/tcp open  http\n443/tcp open  https'
        self.assertIn('3 puertos', S._summary('puertos', salida, ''))
        self.assertIn('débiles', S._summary('tls', 'least strength: C\nTLSv1.0 RC4', ''))

    def test_cabeceras(self):
        import urllib.request
        real = urllib.request.urlopen

        class Fake:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                pass

            def getheaders(self):
                return [('Server', 'nginx'), ('X-Frame-Options', 'DENY')]
        urllib.request.urlopen = lambda *a, **k: Fake()
        try:
            rep = S._headers('http://127.0.0.1:3000', 'ok')
        finally:
            urllib.request.urlopen = real
        self.assertTrue(rep['ok'])
        self.assertIn('Faltan', rep['resumen'])
        self.assertIn('✗ falta content-security-policy', rep['salida'])


class Lecturas(unittest.TestCase):
    def test_parseo(self):
        S._run = lambda *a, **k: types.SimpleNamespace(returncode=0, stdout='tcp LISTEN 0 128 0.0.0.0:22 0.0.0.0:* users:(("sshd",pid=1,fd=3))\ntcp LISTEN 0 10 127.0.0.1:631 0.0.0.0:* users:(("cupsd",pid=2,fd=4))', stderr='')
        ports = S.listening()
        self.assertEqual(ports[0][1], '0.0.0.0:22')
        self.assertEqual(ports[0][2], 'sshd')
        S._run = lambda *a, **k: types.SimpleNamespace(returncode=0, stdout='[{"dst":"192.168.0.1","lladdr":"aa:bb:cc:dd:ee:ff","state":["REACHABLE"]},{"dst":"192.168.0.9","lladdr":"11:22:33:44:55:66","state":["STALE"]}]', stderr='')
        neigh = S.neighbors()
        self.assertEqual(len(neigh), 2)
        self.assertEqual(neigh[0][0], '192.168.0.1')


class MCP(unittest.TestCase):
    def test_enganches(self):
        import nimbo_mcp_servidor as M
        self.assertIn('nimbo_auditar', M.TOOLS)
        self.assertIn('nimbo_seguridad', M.TOOLS)
        estado = M.TOOLS['nimbo_seguridad'][3]({})
        self.assertIn('regla', estado)
        rep = M.TOOLS['nimbo_auditar'][3]({'tipo': 'puertos', 'objetivo': 'https://google.com'})
        self.assertFalse(rep['ok'])
        prep = M.TOOLS['nimbo_preparar_ataque'][3]({'herramienta': 'nmap', 'objetivo': 'https://google.com'})
        self.assertFalse(prep['permitido'])
        labs = M.TOOLS['nimbo_laboratorio'][3]({'op': 'listar'})
        self.assertIn('disponibles', labs)


if __name__ == '__main__':
    try:
        unittest.main(verbosity=1)
    finally:
        import shutil
        shutil.rmtree(TMP, ignore_errors=True)
