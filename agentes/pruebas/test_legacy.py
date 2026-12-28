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

    def test_basura_no_cuela_como_privada(self):
        # texto con forma de "truco" que antes colaba como .local/.home por un simple endswith
        for basura in ('evil.com?.local', '-iL.local', '--datadir=.home', '0.0.0.0/0'):
            self.assertEqual(S.classify(basura)[0], 'desconocido', basura)

    def test_no_se_puede_adoptar_un_tld_entero(self):
        with self.assertRaises(ValueError):
            S.remember_target('es')                                                # un TLD, no un dominio
        with self.assertRaises(ValueError):
            S.remember_target('10.0.0.0/8')                                        # un rango, no un host tuyo
        self.assertEqual(S.classify('mibanco.es')[0], 'desconocido')               # sigue sin ser tuyo

    def test_action_for_cierra_el_hueco_de_scan_only(self):
        # estas herramientas atacan de verdad: no deben colar como "solo escaneo" en scanme.nmap.org
        for exe in ('commix', 'medusa', 'nikto', 'gobuster', 'ffuf', 'wpscan', 'sqlmap', 'hydra'):
            self.assertEqual(S.action_for(exe), 'exploit', exe)
            self.assertFalse(S.allowed('scanme.nmap.org', S.action_for(exe))[0], exe)
        for exe in ('nmap', 'rustscan', 'whois', 'dnsrecon'):
            self.assertEqual(S.action_for(exe), 'scan', exe)
            self.assertTrue(S.allowed('scanme.nmap.org', S.action_for(exe))[0], exe)


class MapaLAN(unittest.TestCase):
    def test_recuerda_y_avisa_de_lo_nuevo(self):
        S.forget_device('192.168.1.5')
        S.forget_device('192.168.1.9')
        S.sweep = lambda timeout=40: ([('192.168.1.5', 'aa:bb', 'router'), ('192.168.1.9', '', '')], '2 equipos vivos.')
        encontrados, motivo, nuevos = S.sweep_y_recordar()
        self.assertEqual(set(nuevos), {'192.168.1.5', '192.168.1.9'})                # primera vez: las dos son nuevas
        self.assertIn('192.168.1.5', S.known_devices())
        encontrados2, motivo2, nuevos2 = S.sweep_y_recordar()
        self.assertEqual(nuevos2, [])                                               # segunda vez: ya las conocía
        S.forget_device('192.168.1.5')
        self.assertNotIn('192.168.1.5', S.known_devices())
        self.assertIn('192.168.1.9', S.known_devices())                             # solo se olvida la que pedí


class Defensa(unittest.TestCase):
    """Monta defensa() sobre _run (no sobre listening()) para no dejar un listening() de pega
    pisando otras pruebas: _run ya se restaura solo al final de cada prueba de este fichero."""

    def _con_ss(self, linea):
        S._run = lambda *a, **k: (types.SimpleNamespace(returncode=0, stdout=linea, stderr='')
                                   if a[0][0] == 'ss' else types.SimpleNamespace(returncode=1, stdout='', stderr=''))

    def test_puerto_solo_local_es_riesgo_bajo(self):
        self._con_ss('tcp   LISTEN 0 128  127.0.0.1:5432  0.0.0.0:*  users:(("postgres",pid=1,fd=3))')
        rep = S.defensa()
        self.assertEqual(rep['filas'][0]['riesgo'], 'bajo')
        self.assertIn('no se ve desde tu red', rep['filas'][0]['alcance'])
        self.assertEqual(rep['alto'], 0)

    def test_puerto_expuesto_de_riesgo_alto(self):
        self._con_ss('tcp   LISTEN 0 128  0.0.0.0:6379  0.0.0.0:*  users:(("redis-server",pid=1,fd=3))')
        rep = S.defensa()
        self.assertEqual(rep['filas'][0]['riesgo'], 'alto')
        self.assertIn('requirepass', rep['filas'][0]['arreglo'])
        self.assertEqual(rep['alto'], 1)
        self.assertIn('riesgo alto', rep['resumen'])

    def test_puerto_desconocido_no_revienta(self):
        self._con_ss('tcp   LISTEN 0 128  0.0.0.0:54321  0.0.0.0:*  users:(("mi-programa",pid=1,fd=3))')
        rep = S.defensa()
        self.assertEqual(rep['filas'][0]['riesgo'], 'info')

    def test_nada_escuchando(self):
        self._con_ss('')
        rep = S.defensa()
        self.assertEqual(rep['filas'], [])
        self.assertIn('No tienes nada', rep['resumen'])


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

    def test_descarga_de_imagen(self):
        S.engine = lambda: 'docker'
        S._run = lambda args, timeout=6, **kw: types.SimpleNamespace(returncode=0, stdout='sha256:abc\n', stderr='')
        self.assertTrue(S.image_present('juice-shop'))
        S._run = lambda args, timeout=6, **kw: types.SimpleNamespace(returncode=0, stdout='', stderr='')
        self.assertFalse(S.image_present('juice-shop'))
        self.assertEqual(S.pull_argv('juice-shop'), ['docker', 'pull', S.LABS['juice-shop']['imagen']])
        S.engine = lambda: ''
        self.assertEqual(S.pull_argv('juice-shop'), [])

    def test_progreso_de_descarga(self):
        self.assertIsNone(S.pull_progreso(''))
        self.assertEqual(S.pull_progreso('5e8117c87663: Pull complete'), {'capa': '5e8117c87663', 'estado': 'Pull complete'})
        self.assertEqual(S.pull_progreso('Trying to pull docker.io/x')['capa'], '')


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


class Hallazgos(unittest.TestCase):
    def test_cabeceras_faltantes(self):
        out = S.hallazgos_de('cabeceras', '✓ x-content-type-options: nosniff\n✗ falta content-security-policy — CSP')
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]['gravedad'], 'alta')
        self.assertIn('Content-Security-Policy', out[0]['solucion'])

    def test_vuln_saca_el_script_no_el_marcador_generico(self):
        txt = '| http-slowloris-check: \n|   VULNERABLE:\n|   Slowloris DOS attack\n|_    State: LIKELY VULNERABLE\n'
        out = S.hallazgos_de('vuln', txt)
        self.assertEqual(out, [{'titulo': 'http-slowloris-check', 'gravedad': 'alta',
                                 'solucion': 'Actualiza el servicio o aplica el parche de seguridad correspondiente a este fallo conocido.'}])

    def test_tls_debiles(self):
        out = S.hallazgos_de('tls', 'least strength: C\nTLSv1.0\nRC4')
        self.assertEqual(len(out), 1)
        self.assertIn('RC4', out[0]['titulo'])
        self.assertIn('TLSv1.0', out[0]['titulo'])

    def test_web_nikto(self):
        out = S.hallazgos_de('web', '+ OSVDB-3092: /admin/: interesante\n- esto no cuenta')
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]['gravedad'], 'media')

    def test_sin_hallazgos(self):
        self.assertEqual(S.hallazgos_de('puertos', '22/tcp open ssh'), [])


class PuertosAmpliados(unittest.TestCase):
    def test_corte_por_tiempo_se_distingue_de_sin_resultados(self):
        import types as T
        S._run = lambda *a, **k: T.SimpleNamespace(returncode=1, stdout='', stderr='', timed_out=True)
        rep = S.audit('puertos_todos', '127.0.0.1')
        self.assertFalse(rep['ok'])
        self.assertIn('cortado', rep['resumen'])
        self.assertNotIn('No veo puertos', rep['resumen'])                          # no confundir corte con "nada abierto"
        S._run = lambda *a, **k: T.SimpleNamespace(returncode=0, stdout='', stderr='')

    def test_mas_tipos(self):
        for k in ('puertos', 'puertos_todos', 'puertos_rango', 'puertos_udp', 'servicios', 'os', 'agresivo', 'vuln', 'web', 'cabeceras', 'tls'):
            self.assertIn(k, S.AUDITS)
        self.assertIn('-p-', S.audit_cmd('puertos_todos', 'localhost'))
        self.assertIn('1-500', S.audit_cmd('puertos_rango', 'localhost', '1-500'))
        self.assertEqual(S.audit_cmd('puertos_rango', 'localhost')[-2], '1-1024')    # rango por defecto

    def test_root_se_abre_en_terminal(self):
        for k in ('puertos_udp', 'os', 'agresivo'):
            self.assertIn(k, S.NEEDS_ROOT)
            rep = S.audit(k, '127.0.0.1')
            self.assertTrue(rep['ok'] and rep['root'])
            self.assertEqual(rep['argv'][0], 'konsole')
        normal = S.audit('puertos', 'https://google.com')
        self.assertFalse(normal.get('root'))

    def test_resumenes_nuevos(self):
        self.assertIn('Parece ser', S._summary('os', 'Running: Linux 5.X\n', ''))
        self.assertIn('posibles', S._summary('vuln', 'VULNERABLE:\nState: VULNERABLE\n', ''))


class Instalacion(unittest.TestCase):
    def test_sin_ayudante_usa_pacman(self):
        S.shutil.which = lambda e: None
        cmd = S.install_argv('nmap')
        self.assertEqual(cmd, ['sudo', 'pacman', '-S', '--needed', '--noconfirm', 'nmap'])

    def test_con_ayudante_aur(self):
        S.shutil.which = lambda e: '/usr/bin/yay' if e == 'yay' else None
        cmd = S.install_argv('wpscan')
        self.assertEqual(cmd, ['yay', '-S', '--needed', '--noconfirm', 'wpscan'])
        S.shutil.which = lambda e: None


class EntrarSalirLegacy(unittest.TestCase):
    def test_apaga_y_enciende_habitantes(self):
        visto = []
        S._run = lambda *a, **k: (visto.append(a), types.SimpleNamespace(returncode=0, stdout='', stderr=''))[1]
        S.enter_legacy()
        self.assertIn('stop', visto[-1][0])
        self.assertIn('nimbo-habitantes', visto[-1][0])
        import nimbo_extras
        nimbo_extras.on = lambda name: True
        visto.clear()
        S.leave_legacy()
        self.assertIn('start', visto[-1][0])


class Sandbox(unittest.TestCase):
    def test_estilos_y_lista(self):
        import nimbo_simulacro as SIM
        for exe in SIM.SANDBOX_TOOLS:
            self.assertIn(exe, SIM.STYLE)
        self.assertEqual(SIM.STYLE['nmap'], 'radar')
        self.assertEqual(SIM.STYLE['gobuster'], 'arana')
        self.assertEqual(SIM.STYLE['hydra'], 'ejercito')

    def test_eventos(self):
        import nimbo_simulacro as SIM
        self.assertEqual(SIM.events('nmap', 'Discovered open port 80/tcp on 1.2.3.4')['kind'], 'hit')
        self.assertEqual(SIM.events('gobuster', '/admin (Status: 200)')['kind'], 'hit')
        self.assertEqual(SIM.events('nikto', '+ Server leaks inodes')['kind'], 'hit')
        self.assertEqual(SIM.events('hydra', '[80][http-get-form] login: admin   password: dvwa')['kind'], 'success')
        self.assertIsNone(SIM.events('nmap', '   '))

    def test_plan_respeta_candado(self):
        import nimbo_simulacro as SIM
        S.have = lambda e: True
        plan = SIM.plan('nmap', 'https://google.com')
        self.assertFalse(plan['ok'])
        self.assertIn('🔒', plan['motivo'])
        ok = SIM.plan('nmap', 'scanme.nmap.org')
        self.assertTrue(ok['ok'])
        self.assertEqual(ok['style'], 'radar')

    def test_raw_rechaza_sudo_y_gui(self):
        S.have = lambda e: True
        self.assertFalse(S.raw('masscan', '127.0.0.1')['ok'])                       # necesita sudo
        self.assertFalse(S.raw('wireshark', '')['ok'])                              # gui

    def test_hydra_dvwa_entra_primero_y_usa_el_mensaje_real(self):
        import nimbo_simulacro as SIM
        S.have = lambda e: True
        SIM._dvwa_login = lambda base_url, timeout=8: 'PHPSESSID=abc; security=low'
        plan = SIM.plan('hydra', '127.0.0.1:8080')
        self.assertTrue(plan['ok'])
        form = plan['argv'][-1]
        self.assertIn('H=Cookie: PHPSESSID=abc; security=low', form)
        self.assertIn('Username and/or password incorrect.', form)
        self.assertNotIn('Login failed', form)                                      # ese mensaje no existe en DVWA
        SIM._dvwa_login = lambda base_url, timeout=8: None                          # no se pudo entrar (DVWA caído)
        bloq = SIM.plan('hydra', '127.0.0.1:8080')
        self.assertFalse(bloq['ok'])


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


class Campanas(unittest.TestCase):
    def setUp(self):
        import importlib
        import nimbo_campana
        importlib.reload(nimbo_campana)
        self.c = nimbo_campana

    def test_crear_activar_y_eventos(self):
        slug = self.c.crear('Auditoría del router', 'http://192.168.1.1')
        self.assertEqual(self.c.activa(), slug)
        self.assertEqual(self.c.meta(slug)['objetivo'], 'http://192.168.1.1')
        slug2 = self.c.crear('Otra')
        self.assertEqual(self.c.activa(), slug2)                                    # la nueva pasa a activa
        self.c.set_activa(slug)
        self.c.anotar(slug, 'hallazgo', 'Puerto 22 abierto', 'SSH expuesto')
        self.c.anotar(slug, 'nota', 'Revisar luego')
        evs = self.c.eventos(slug)
        self.assertEqual(len(evs), 2)
        self.assertEqual(evs[0]['titulo'], 'Puerto 22 abierto')
        filas = {r['slug']: r for r in self.c.lista()}
        self.assertEqual(filas[slug]['eventos'], 2)

    def test_slug_unico(self):
        a = self.c.crear('misma')
        b = self.c.crear('misma')
        self.assertNotEqual(a, b)

    def test_guardar_escaneo_y_diff(self):
        slug = self.c.crear('diff')
        self.c.guardar_escaneo(slug, {'tipo': 'puertos', 'objetivo': '127.0.0.1', 'resumen': 'ok',
                                      'orden': 'nmap', 'salida': '22/tcp open ssh\n80/tcp open http'})
        d = self.c.diff_escaneos(slug, 'puertos')
        self.assertFalse(d['ok'])                                                   # solo un escaneo
        self.c.guardar_escaneo(slug, {'tipo': 'puertos', 'objetivo': '127.0.0.1', 'resumen': 'ok',
                                      'orden': 'nmap', 'salida': '22/tcp open ssh\n443/tcp open https'})
        d = self.c.diff_escaneos(slug, 'puertos')
        self.assertTrue(d['ok'])
        self.assertEqual(d['nuevos'], ['443/tcp'])
        self.assertEqual(d['cerrados'], ['80/tcp'])

    def test_informe_y_borrar(self):
        slug = self.c.crear('informe', 'ejemplo.com')
        self.c.anotar(slug, 'hallazgo', 'Fallo X', 'detalle del fallo', 'nmap -sV')
        self.c.guardar_escaneo(slug, {'tipo': 'puertos', 'objetivo': 'ejemplo.com', 'resumen': 'r', 'orden': 'nmap', 'salida': '80/tcp open http'})
        ruta, texto = self.c.informe(slug)
        self.assertTrue(ruta.exists())
        self.assertIn('Fallo X', texto)
        self.assertIn('80/tcp', texto)
        self.assertIn('Línea de tiempo', texto)
        self.c.borrar(slug)
        self.assertEqual(self.c.activa(), '')
        self.assertNotIn(slug, [r['slug'] for r in self.c.lista()])

    def test_guardar_escaneo_saca_hallazgos_con_gravedad(self):
        slug = self.c.crear('cabeceras', 'ejemplo.com')
        self.c.guardar_escaneo(slug, {'tipo': 'cabeceras', 'objetivo': 'ejemplo.com', 'resumen': 'r', 'orden': '',
                                      'salida': '✗ falta content-security-policy — CSP\n✗ falta x-frame-options — clickjacking'})
        hallazgos = [e for e in self.c.eventos(slug) if e['tipo'] == 'hallazgo']
        self.assertEqual(len(hallazgos), 2)
        gravedades = {e['datos']['gravedad'] for e in hallazgos}
        self.assertEqual(gravedades, {'alta', 'media'})
        _, texto = self.c.informe(slug)
        self.assertIn('gravedad alta', texto)
        self.assertIn('Cómo arreglarlo', texto)
        self.assertIn('alta, 1 media', texto)                                       # resumen con el recuento


class Retos(unittest.TestCase):
    def setUp(self):
        import importlib
        import nimbo_retos
        importlib.reload(nimbo_retos)
        self.r = nimbo_retos

    def test_lab_y_marcar(self):
        retos = self.r.para_lab('dvwa')
        self.assertTrue(retos)
        self.assertTrue(all('pistas' in x and 'solucion' in x for x in retos))
        self.assertFalse(retos[0]['hecho'])
        rid = retos[0]['id']
        self.assertTrue(self.r.marcar(rid))
        self.assertTrue(self.r.para_lab('dvwa')[0]['hecho'])
        hechos, total = self.r.progreso()
        self.assertEqual(hechos, 1)
        self.assertGreater(total, 1)
        self.assertFalse(self.r.marcar(rid, False))                                 # desmarcar
        self.assertEqual(self.r.progreso()[0], 0)

    def test_buscar(self):
        self.assertIsNone(self.r.buscar('no-existe'))
        self.assertEqual(self.r.buscar('dvwa-sqli')['herramienta'], 'sqlmap')

    def test_auto_check_juice_shop(self):
        import json as J
        import io as IOm

        class FalsoResp(IOm.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        datos = J.dumps({'data': [{'name': 'Score Board', 'solved': True}, {'name': 'Login Admin', 'solved': False}]}).encode()
        self.r.urllib.request.urlopen = lambda url, timeout=5: FalsoResp(datos)
        nuevos = self.r.auto_check('juice-shop', 'http://127.0.0.1:3000')
        self.assertEqual(nuevos, ['juice-scoreboard'])
        self.assertTrue(self.r.para_lab('juice-shop')[0]['hecho'])
        self.assertEqual(self.r.auto_check('juice-shop', 'http://127.0.0.1:3000'), [])     # ya marcado: no se repite
        self.assertEqual(self.r.auto_check('dvwa', 'http://127.0.0.1:8080'), [])           # dvwa no tiene marcador propio
        self.r.marcar('juice-scoreboard', False)                                           # no contaminar otras pruebas de la clase

    def test_auto_check_sin_conexion_no_revienta(self):
        self.r.urllib.request.urlopen = lambda url, timeout=5: (_ for _ in ()).throw(OSError('sin red'))
        self.assertEqual(self.r.auto_check('juice-shop', 'http://127.0.0.1:3000'), [])


class Chuleta(unittest.TestCase):
    def test_contenido(self):
        import nimbo_chuleta as ch
        self.assertIn('nmap', ch.herramientas())
        self.assertTrue(ch.para('nmap')['lineas'])
        self.assertIsNone(ch.para('no-existe'))
        self.assertIn('Inyección SQL', ch.PAYLOADS)
        for fam, items in ch.PAYLOADS.items():
            self.assertTrue(all(len(x) == 2 for x in items), fam)


class Diccionarios(unittest.TestCase):
    def setUp(self):
        import importlib
        import nimbo_diccionarios
        importlib.reload(nimbo_diccionarios)
        self.d = nimbo_diccionarios

    def test_catalogo_y_descarga(self):
        cat = self.d.catalogo()
        self.assertTrue(cat)
        self.assertTrue(all(not c['instalado'] for c in cat))                       # nada bajado en el test
        self.assertEqual(self.d.count(), 0)
        argv = self.d.download_argv('rockyou')
        self.assertEqual(argv[0], 'bash')
        self.assertIn('curl', argv[-1])
        self.assertEqual(self.d.download_argv('no-existe'), [])

    def test_have_tras_crear(self):
        it = self.d.LISTAS['dirb-common']
        path = self.d.local(it['destino'])
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('admin\nlogin\n')
        self.assertTrue(self.d.have('dirb-common'))
        self.assertEqual(self.d.best_path('rutas web'), str(path))


class ReconYSimulacro(unittest.TestCase):
    def test_recon_candado(self):
        rep = S.recon('https://google.com')
        self.assertFalse(rep['ok'])
        self.assertIn('🔒', rep['resumen'])

    def test_recon_propio(self):
        import types as T
        S.have = lambda e: e == 'whois'
        S._run = lambda *a, **k: T.SimpleNamespace(returncode=0, stdout='Registrar: Ejemplo SL\nName Server: ns1.ejemplo.com', stderr='')
        rep = S.recon('http://127.0.0.1')
        self.assertTrue(rep['ok'])
        self.assertTrue(any(b[0] == 'whois' for b in rep['bloques']))

    def test_shodan_sin_clave(self):
        self.assertFalse(S.shodan('1.1.1.1', '')['ok'])

    def test_guardar_clave_shodan(self):
        self.assertEqual(S.shodan_key(), '')
        S.set_shodan_key('  una-clave-de-prueba  ')
        self.assertEqual(S.shodan_key(), 'una-clave-de-prueba')
        S.set_shodan_key('')
        self.assertEqual(S.shodan_key(), '')

    def test_explica(self):
        import nimbo_simulacro as sim
        self.assertIn('puerto', sim.explica('nmap', 3, '22/tcp').lower())
        self.assertIn('diccionario', sim.explica('gobuster', 0).lower())
        self.assertTrue(sim.explica('hydra', 1, 'admin password'))
        self.assertIn('tor', sim.explica('torsocks', 1, 'Anónimo').lower())

    def test_tor_demo(self):
        import nimbo_simulacro as sim
        S.have = lambda e: False
        rep = sim.plan('torsocks', '')
        self.assertFalse(rep['ok'])                                                 # sin tor instalado
        self.assertEqual(rep['style'], 'cebolla')
        S.have = lambda e: True
        rep = sim.plan('torsocks', '')
        self.assertTrue(rep['ok'])
        self.assertIn('torsocks', rep['argv'])
        # eventos: detecta anonimato confirmado y expuesto
        self.assertEqual(sim.events('torsocks', '{"IsTor":true,"IP":"1.2.3.4"}')['kind'], 'success')
        self.assertEqual(sim.events('torsocks', '{"IsTor":false,"IP":"5.6.7.8"}')['kind'], 'fail')


class Masivo(unittest.TestCase):
    def test_instalar_todas(self):
        S.have = lambda e: e == 'nmap'                                              # solo nmap instalado
        faltan = S.missing_packages()
        self.assertIn('tor', faltan)
        self.assertIn('rustscan', faltan)
        self.assertEqual(len(faltan), len(set(faltan)))                             # sin paquetes repetidos
        self.assertNotIn('dnsrecon', faltan)                                        # ese va por pipx, no pacman
        argv = S.install_all_argv()
        self.assertEqual(argv[0], 'bash')                                           # script resiliente
        script = argv[-1]
        self.assertIn('--noconfirm', script)
        self.assertIn('tor', script)
        self.assertIn('fallos', script)                                             # acumula lo que no entró
        self.assertIn('pipx', script)                                              # instala los de Python
        S.have = lambda e: True                                                     # todo instalado
        self.assertEqual(S.missing_packages(), [])
        self.assertEqual(S.install_all_argv(), [])

    def test_rutas_de_instalacion(self):
        # pipx para los que no están en pacman/AUR
        self.assertIsNotNone(S.install_one_argv('theHarvester', 'theharvester'))
        self.assertIn('pipx', S.install_one_argv('dnsrecon', 'dnsrecon')[-1])
        # theHarvester y recon-ng NO desde su nombre en PyPI (ahí hay un paquete ajeno, versión 0.0.1):
        # directo del repo real, y «pipx upgrade» con el nombre del ejecutable, no con la URL de git
        th = S.install_one_argv('theHarvester', 'theharvester')[-1]
        self.assertIn('git+https://github.com/laramies/theHarvester.git', th)
        self.assertNotIn('pipx install theHarvester ', th)
        self.assertIn('pipx upgrade theHarvester', th)
        rn = S.install_one_argv('recon-ng', 'recon-ng')[-1]
        self.assertIn('git+https://github.com/lanmaster53/recon-ng.git', rn)
        self.assertIn('pipx upgrade recon-ng', rn)
        # web para cyberchef: no se instala
        self.assertIsNone(S.install_one_argv('cyberchef', 'cyberchef'))
        # normal por pacman/AUR
        self.assertIn('--noconfirm', S.install_one_argv('nikto', 'nikto'))

    def test_blackarch(self):
        import types as T
        S._run = lambda *a, **k: T.SimpleNamespace(returncode=0, stdout='core extra blackarch', stderr='')
        S._blackarch_cache[0] = 0                                                   # saltar caché
        self.assertTrue(S.blackarch_ready())
        setup = S.blackarch_setup_argv()
        self.assertEqual(setup[0], 'bash')
        self.assertIn('strap.sh', setup[-1])
        self.assertIn('sha1sum', setup[-1])                                         # verificación de seguridad
        self.assertTrue(S.BLACKARCH_GROUPS)
        self.assertIn('--noconfirm', S.blackarch_group_argv('blackarch-webapp'))

    def test_mas_labs(self):
        for lab in ('dvga', 'mutillidae', 'securedojo'):
            self.assertIn(lab, S.LABS)
            self.assertTrue(S.lab_help(lab)['credenciales'])

    def test_nuevas_herramientas_y_tor(self):
        self.assertIn('Anonimato · Tor · Deep Web', S.TOOLS)
        exes = [e for g in S.TOOLS.values() for e, *_ in g]
        for nueva in ('rustscan', 'feroxbuster', 'medusa', 'tor', 'torsocks', 'proxychains', 'onionshare'):
            self.assertIn(nueva, exes, nueva)

    def test_descargar_todos_diccionarios(self):
        import importlib
        import nimbo_diccionarios
        importlib.reload(nimbo_diccionarios)
        argv = nimbo_diccionarios.download_all_argv()
        self.assertEqual(argv[0], 'bash')
        self.assertIn('curl', argv[-1])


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
        self.assertFalse(M.TOOLS['nimbo_recon'][3]({'objetivo': 'https://google.com'})['ok'])
        c = M.TOOLS['nimbo_campana'][3]({'op': 'crear', 'nombre': 'MCP test', 'objetivo': '127.0.0.1'})
        self.assertIn('creada', c)
        M.TOOLS['nimbo_campana'][3]({'op': 'anotar', 'tipo': 'nota', 'titulo': 'desde mcp'})
        self.assertTrue(M.TOOLS['nimbo_campana'][3]({'op': 'listar'})['campanas'])


if __name__ == '__main__':
    try:
        unittest.main(verbosity=1)
    finally:
        import shutil
        shutil.rmtree(TMP, ignore_errors=True)
