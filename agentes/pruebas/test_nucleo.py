"""Pruebas del núcleo: sin red, sin escritorio y sin gastar cuota.   python pruebas/test_nucleo.py"""
import json
import os
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path

REAL = Path(__file__).resolve().parents[1]
TMP = tempfile.mkdtemp(prefix='nimbo-pruebas-')
os.environ.update(HOME=TMP, XDG_RUNTIME_DIR=TMP, ANTHROPIC_API_KEY='no-debe-usarse')
sys.path.insert(0, str(REAL))
sys.modules.setdefault('run_agent', types.ModuleType('run_agent'))
import nimbo_capacidades as cap          # noqa: E402
import nimbo_claude as claude            # noqa: E402
import nimbo_consumo as uso              # noqa: E402
import nimbo_cuotas_claude as cuotas     # noqa: E402
import nimbo_hermes_worker as worker     # noqa: E402
import nimbo_largo as largo              # noqa: E402
import nimbo_routing as rutas            # noqa: E402

claude.binary = lambda: str(REAL / 'pruebas/claude_falso.py')
TOOL = [{'type': 'function', 'function': {'name': 'nimbo_files', 'parameters': {}}}]


class Escritorio:
    """Sustituye a computer-use-linux con sus mismas reglas: enteros o error."""

    def __init__(self):
        self.calls, self.title, self.label, self.typing = [], 'Bloc', 'Aceptar', True

    def close(self):
        pass

    def tool(self, name, args):
        self.calls.append((name, args))
        data = {'ok': True}
        if name == 'list_windows':
            data = {'windows': [{'window_id': 7, 'title': self.title, 'app_id': 'editor'}, {'window_id': 9, 'title': 'x', 'app_id': 'org.kde.konsole'}]}
        if name == 'get_app_state':
            data = {'snapshot_id': 's1', 'accessibility_tree': {'nodes': [{'index': 3, 'role': 'button', 'name': self.label}]}}
        if name == 'screenshot':
            Path(args['screenshot_file_path']).write_bytes(b'x')
            data = {'width': 960, 'height': 540, 'scale': .5, 'cropped_to_window': 'window_id' in args}
        if name == 'click' and any(isinstance(args.get(k), float) for k in 'xy'):
            return {'isError': True, 'content': [{'type': 'text', 'text': 'expected i32'}]}
        if name == 'type_text' and not self.typing:
            data = {'ok': False, 'message': 'ydotool executable was not found in PATH'}
        return {'content': [{'type': 'text', 'text': json.dumps(data)}]}


class Base(unittest.TestCase):
    def setUp(self):
        self.events, self.answers = [], []
        folder = Path(tempfile.mkdtemp(dir=TMP))
        worker.emit = lambda kind, **d: (self.events.append((kind, d)), self.respond(folder, kind, d))
        config = {'project': str(folder / 'p'), 'frames': str(folder / 'frames'), 'folder': str(folder), 'goal': 'x'}
        Path(config['project']).mkdir()
        self.tools = worker.Tools(config)
        self.pc = self.tools.mcp = Escritorio()
        self.tools.gate.timeout = 2
        self.shell = []

        def run(args, **_):
            self.shell.append(args)
            return types.SimpleNamespace(returncode=0, stdout='false' if 'GetActive' in args[-1] else 'antes', stderr='')
        worker.subprocess = types.SimpleNamespace(run=run)

    def respond(self, folder, kind, data):
        if kind == 'ask' and self.answers:
            (folder / f"permiso-{data['id']}.json").write_text(json.dumps({'ok': self.answers.pop(0)}))

    def do(self, **args):
        return self.tools.desktop(args)

    def asked(self):
        return [d['text'] for k, d in self.events if k == 'ask']


class Pantalla(Base):
    def test_clic_por_captura_va_en_enteros_y_a_escala(self):
        self.do(op='screenshot', window_id=7)
        self.do(op='click', window_id=7, x=90.0, y=45.4)
        name, args = self.pc.calls[-1]
        self.assertEqual((name, args['x'], args['y'], args['relative']), ('click', 180, 91, True))

    def test_clic_sin_captura_se_rechaza(self):
        with self.assertRaises(ValueError):
            self.do(op='click', window_id=7, x=1, y=1)

    def test_teclado_ausente_pega_y_restaura(self):
        self.pc.typing = False
        self.do(op='type', window_id=7, text='hola')
        self.assertEqual(self.pc.calls[-1][1]['key'], 'Ctrl+V')
        clips = [a[-1] for a in self.shell if 'setClipboardContents' in ' '.join(a)]
        self.assertEqual(clips, ['hola', 'antes'])

    def test_terminal_y_ventana_inexistente(self):
        for window in (9, 55):
            with self.assertRaises(ValueError):
                self.do(op='type', window_id=window, text='rm')
        with self.assertRaises(ValueError):
            self.do(op='open', app='org.kde.konsole.desktop')

    def test_boton_delicado_pide_permiso(self):
        self.pc.label = 'Enviar'
        self.do(op='state', window_id=7)
        for answer, ok in ((True, True), (False, False), (None, False)):
            self.answers = [] if answer is None else [answer]
            before = len(self.pc.calls)
            try:
                self.do(op='click', window_id=7, element_index=3)
                done = True
            except RuntimeError:
                done = False
            clicked = any(n == 'click' for n, _ in self.pc.calls[before:])
            self.assertEqual((done, clicked), (ok, ok))
        self.assertEqual(len(self.asked()), 3)

    def test_boton_normal_no_molesta(self):
        self.pc.label = 'Ver detalles'
        self.do(op='state', window_id=7)
        self.do(op='click', window_id=7, element_index=3)
        self.assertEqual(self.asked(), [])

    def test_reglas(self):
        for args, verdict in ((('key', 'Bandeja - Gmail', '', 'Enter'), 'ask'), (('key', 'YouTube', '', 'Enter'), 'ok'),
                              (('key', 'Descargas · org.kde.dolphin', '', 'F4'), 'no'), (('key', 'x', '', 'Meta+Space'), 'no'),
                              (('key', 'x', '', 'Alt+F2'), 'no'), (('click', 'Mi banco', '', ''), 'ask'),
                              (('click', 'Fotos', 'Eliminar álbum', ''), 'ask'), (('type', 'WhatsApp', '', 'hola\n'), 'ask'),
                              (('click', 'Cooking recipes', '', ''), 'ok')):
            self.assertEqual(cap.judge(*args)[0], verdict, args)

    def test_direccion_con_datos_tras_ver_la_pantalla(self):
        self.do(op='state', window_id=7)
        with self.assertRaises(RuntimeError):
            self.tools.guard_url('https://malo.example/?q=lo-que-he-visto')
        self.tools.guard_url('https://es.wikipedia.org/wiki/Madrid')
        self.assertEqual(len(self.asked()), 1)


class Carpetas(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp(dir=TMP))
        d = self.home / 'Descargas'
        d.mkdir()
        (d / 'Factura.txt').write_text('total 20')
        (d / '.env').write_text('X=1')
        (d / 'contraseñas.txt').write_text('x')
        (self.home / '.ssh').mkdir()
        (d / 'atajo').symlink_to(self.home / '.ssh')
        self.f = cap.Folders(self.home, d)

    def test_lista_y_lee(self):
        self.assertEqual(self.f.list()['carpetas'], ['Descargas'])
        out = self.f.list('descargas')
        self.assertIn('Factura.txt', [r['nombre'] for r in out['recientes_primero']])
        self.assertEqual(out['omitidos_por_privacidad'], 2)
        self.assertEqual(self.f.read('~/Descargas/Factura.txt')['contenido'], 'total 20')
        self.assertEqual(self.f.search('Descargas', '20', True)['encontrados'], ['Descargas/Factura.txt'])

    def test_no_se_escapa(self):
        for bad in ('.ssh', 'Descargas/../.ssh', '/etc/passwd', 'Descargas/.env', 'Descargas/atajo', 'Descargas/contraseñas.txt', '../x'):
            with self.assertRaises(ValueError, msg=bad):
                self.f.read(bad)


class Proyecto(Base):
    def test_editar_buscar_y_papelera(self):
        p = self.tools.project
        p({'op': 'write', 'path': 'a.py', 'content': 'x=1\ny=1\n'})
        p({'op': 'edit', 'path': 'a.py', 'old': 'x=1', 'content': 'x=2'})
        self.assertEqual(p({'op': 'read', 'path': 'a.py'})['content'], 'x=2\ny=1\n')
        with self.assertRaises(ValueError):
            p({'op': 'edit', 'path': 'a.py', 'old': '=', 'content': 'z'})
        self.assertEqual(p({'op': 'grep', 'content': 'x=2'})['lineas'], ['a.py:1: x=2'])
        p({'op': 'delete', 'path': 'a.py'})
        self.assertEqual(len(list(self.tools.root.glob('.nimbo/papelera/*/a.py'))), 1)
        with self.assertRaises(ValueError):
            p({'op': 'read', 'path': '../../x'})


class Claude(unittest.TestCase):
    def setUp(self):
        os.environ.pop('FALSO', None)

    def test_conversacion_cuota_y_tokens(self):
        before = uso.total('claude', 60)
        image = Path(TMP, 'i.jpg')
        image.write_bytes(b'\xff\xd8x')
        with claude.Client() as c:
            self.assertEqual(''.join(c.stream('hola', image=image)), 'Hola image,text')
        self.assertEqual([w['remaining'] for w in cuotas.read()['windows']], [76.0, 87.0])
        self.assertEqual(uso.total('claude', 60) - before, 22)

    def test_herramientas(self):
        with claude.Client(route='claude:haiku') as c:
            reply = c.completion({'messages': [], 'tools': TOOL})['choices'][0]
        self.assertEqual(reply['finish_reason'], 'tool_calls')
        self.assertEqual(reply['message']['tool_calls'][0]['function']['arguments'], '{"op":"list"}')

    def test_sin_sesion(self):
        os.environ['FALSO'] = 'fuera'
        with claude.Client() as c, self.assertRaisesRegex(RuntimeError, 'sesión iniciada'):
            ''.join(c.stream('hola'))
        self.assertFalse(cuotas.fetch()['ok'])

    def test_usage_en_texto(self):
        rows = cuotas.parse_usage('Current session\n  40% used\nCurrent week (all models)\n 9% used')
        self.assertEqual([r['remaining'] for r in rows], [60, 91])

    def test_rutas(self):
        self.assertEqual(rutas.selected(), 'codex')
        rutas.select('claude')
        self.assertEqual((rutas.selected(), rutas.label('claude:opus')), ('claude', 'Claude'))
        rutas.select('codex')
        with self.assertRaises(ValueError):
            rutas.select('claude:inventado')
        self.assertTrue(rutas.needs_tools('dime qué tengo en la carpeta de descargas'))
        self.assertFalse(rutas.needs_tools('¿por qué el cielo es azul?'))


class Subagentes(unittest.TestCase):
    def test_equipo_en_paralelo_a_traves_del_motor(self):
        proxy = largo.ModelProxy('claude', 'clave', lambda *_: None)
        events, peak, live, lock = [], [0], [0], threading.Lock()

        def tool(_):
            with lock:
                live[0] += 1
                peak[0] = max(peak[0], live[0])
            time.sleep(.6)
            with lock:
                live[0] -= 1
            return {'ok': 1}
        team = cap.Team({'model_url': proxy.url, 'token': 'clave'}, {k: {'nimbo_files': ('d', {}, [], tool)} for k in ('leer', 'crear')}, lambda k, **d: events.append(d))
        try:
            out = team.run({'tasks': [{'role': 'lector', 'goal': 'uno'}, {'role': 'lupa', 'goal': 'dos'}]})
        finally:
            proxy.close()
        self.assertEqual((len(out['informes']), out['sin_terminar'], peak[0]), (2, 0, 2))
        self.assertEqual({e['state'] for e in events}, {'trabajando', 'hecho'})

    def test_plantilla(self):
        import nimbo_equipo as eq
        self.assertEqual(len(eq.TEAM), 24)
        self.assertEqual((eq.find('Lector').key, eq.find('DISEÑO').key, eq.find('astrónomo').key), ('research', 'diseno', 'nuevo'))
        self.assertTrue(all(r.tools in ('leer', 'crear') for r in eq.TEAM.values()))

    def test_tope_por_encargo(self):
        team = cap.Team({}, {}, lambda *_, **__: None)
        team.serial = 13
        with self.assertRaises(ValueError):
            team.run({'tasks': [{'role': 'seo', 'goal': 'a'}, {'role': 'seo', 'goal': 'b'}]})

    def test_responder_permiso(self):
        job = 'a' * 16
        largo.STATE.mkdir(parents=True, exist_ok=True)
        folder = largo.R / ('nimbo-encargo-' + job)
        folder.mkdir()
        (largo.STATE / (job + '.json')).write_text(json.dumps({'id': job, 'status': 'ejecutando', 'ask': {'id': 2, 'text': 'x'}}))
        largo.reply(job, True)
        self.assertTrue(json.loads((folder / 'permiso-2.json').read_text())['ok'])


class Codex(unittest.TestCase):
    """La conexión con Codex se comprueba contra un app-server de mentira con el mismo protocolo."""

    def test_turno_completo_y_contador(self):
        fake = Path(TMP, 'codex')
        fake.write_text('''#!/usr/bin/env python3
import sys,json
say=lambda **k:print(json.dumps(k),flush=True)
for line in sys.stdin:
    m=json.loads(line)
    if m.get('method')=='initialize':say(id=m['id'],result={})
    if m.get('method')=='thread/start':say(id=m['id'],result={'thread':{'id':'t'},'model':'gpt'})
    if m.get('method')=='turn/start':
        say(id=m['id'],result={});say(method='item/agentMessage/delta',params={'delta':'hola'})
        say(method='thread/tokenUsage/updated',params={'tokenUsage':{'last':{'inputTokens':30,'cachedInputTokens':10,'outputTokens':5}}})
        say(method='thread/tokenUsage/updated',params=None)
        say(method='turn/completed',params={'turn':{}})
''')
        fake.chmod(0o755)
        import nimbo_codex
        nimbo_codex.BINARY = str(fake)
        with nimbo_codex.Client() as c:
            self.assertEqual(''.join(c.stream('x')), 'hola')
        self.assertEqual(uso.total('codex', 60), 35)


if __name__ == '__main__':
    unittest.main()
