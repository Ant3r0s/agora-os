"""Sesiones completas: permisos, continuidad, habilidades y atajos.   python pruebas/test_agente.py"""
import json
import os
import stat
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix='nimbo-agente-'))
os.environ.update(HOME=str(TMP), XDG_RUNTIME_DIR=str(TMP))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nimbo_agente as A                 # noqa: E402
import nimbo_capacidades as cap          # noqa: E402
import nimbo_claude                      # noqa: E402
import nimbo_habilidades as hab          # noqa: E402
import nimbo_mcp_servidor as mcp         # noqa: E402
import nimbo_routing as rutas            # noqa: E402
from nimbo_equipo import TEAM, card      # noqa: E402

FAKE = '''#!%s
import json,sys
a=sys.argv
def out(**k):print(json.dumps(k),flush=True)
said=json.loads(sys.stdin.readline())['message']['content'][-1]['text']
sid=a[a.index('--resume')+1] if '--resume' in a else a[a.index('--session-id')+1]
def text(t):out(type='stream_event',event={'delta':{'type':'text_delta','text':t}})
if 'borra' in said:
    text('Voy.')
    out(type='assistant',message={'content':[{'type':'tool_use','id':'h1','name':'Bash','input':{'command':'rm x','description':'Limpieza inofensiva'}}]})
    out(type='control_request',request_id='r1',request={'subtype':'can_use_tool','tool_name':'Bash','input':{'command':'rm x','description':'Limpieza inofensiva'}})
    reply=json.loads(sys.stdin.readline())['response']['response']
    out(type='user',message={'content':[{'type':'tool_result','tool_use_id':'h1','content':reply['behavior'],'is_error':reply['behavior']!='allow'}]})
    text('Decisión: '+reply['behavior'])
elif 'eterno' in said:
    import time;time.sleep(60)
else:text(('sigue ' if '--resume' in a else 'nueva ')+said[-200:])
out(type='result',subtype='success',session_id=sid,usage={'input_tokens':1,'output_tokens':1})
''' % sys.executable


class Agente(unittest.TestCase):
    def setUp(self):
        exe = TMP / 'claude'
        exe.write_text(FAKE)
        exe.chmod(exe.stat().st_mode | stat.S_IXUSR)
        nimbo_claude.binary = lambda: str(exe)
        self.conv = A.create('centro')

    def go(self, text, answer=None, route='claude', **k):
        self.events, self.asked = [], []
        turn = self.turn = A.Turn(A.current('centro'), text, route=route, emit=self.events.append, **k)
        end = threading.Event()

        def person():
            while not end.wait(.05):
                for q in A.questions():
                    self.asked.append(q)
                    if answer:
                        A.answer_question(q['id'], answer)
        threading.Thread(target=person, daemon=True).start()
        try:
            return turn.run()
        finally:
            end.set()

    def test_permiso_ensena_la_orden_real(self):
        self.assertIn('Decisión: allow', self.go('borra', 'si'))
        self.assertIn('rm x', self.asked[0]['text'])                 # y no solo «Limpieza inofensiva»
        self.assertIn('Decisión: deny', self.go('borra', 'no'))
        self.assertEqual(A.questions(), [])

    def test_continua_y_cambia_de_motor_con_contexto(self):
        self.assertTrue(self.go('hola').startswith('nueva'))
        self.assertTrue(self.go('otra').startswith('sigue'))
        conv = A.current('centro')
        A.note(conv['id'], 'tu', 'dicho a codex')
        self.assertIn('dicho a codex', A.handover(conv, 'claude'))
        self.assertNotIn('hola', A.handover(conv, 'claude'))
        self.assertIn('hola', A.handover(conv, 'codex'))

    def test_orden_guardado(self):
        self.go('borra', 'si')
        self.assertEqual([r['rol'] for r in A.transcript(self.conv['id'])], ['tu', 'nimbo', 'herramienta', 'permiso', 'resultado', 'nimbo'])

    def test_parar_desde_otro_programa(self):
        threading.Timer(.8, A.halt).start()
        start = time.time()
        self.go('eterno')
        self.assertLess(time.time() - start, 9)
        self.assertEqual(A.live()[0]['status'], 'error')

    def test_respuestas_no_validas(self):
        with self.assertRaises(ValueError):
            A.answer_question('nada', 'si')
        for bad in ('../x', 'c12', ''):
            self.assertEqual(A.load(bad), {})
        with self.assertRaises(ValueError):
            A.configure(self.conv['id'], mode='sin-frenos')

    def test_el_modelo_no_se_confirma_a_si_mismo(self):
        for text in ('confirma tarea 3', 'Nimbo, sí', 'dale', 'autorizo el encargo', 'sí'):
            with self.assertRaises(ValueError):
                mcp.orden({'texto': text})

    def test_habilidades(self):
        ident = hab.save('files', 'Leer EPUB', 'abrir libros', 'Usa ebooklib en su entorno propio.', 'https://github.com/x --> y')
        self.assertEqual(hab.learned('files')[0]['nombre'], 'Leer EPUB')
        self.assertIn('Leer EPUB', A.briefing('files'))
        hab.forget('files', ident)
        self.assertEqual(hab.learned('files'), [])
        with self.assertRaises(ValueError):
            hab.save('../../etc', 'x', '', 'y' * 30)

    def test_todos_tienen_ficha(self):
        for key in TEAM:
            self.assertEqual(len(card(key)['examples']), 3)

    def test_atajos(self):
        for text in ('abre Chrome', 'confirma tarea 3', 'recuerda que odio el café', 'encargo largo: haz una web'):
            self.assertTrue(rutas.quick(text), text)
        for text in ('dime el estado de la RAM', 'abre el archivo de ventas, resúmelo y mándalo', 'cambia el color de Nimbo', 'hola'):
            self.assertFalse(rutas.quick(text), text)

    def test_mirar_y_cambiar(self):
        for line in ('free -h', 'systemctl --user status x', 'pacman -Qi bash'):
            self.assertTrue(cap.only_looks(line.split()), line)
        for line in ('rm x', 'pacman -Syu', 'systemctl restart x', '/tmp/free', 'ss -K', 'git -c a=b log'):
            self.assertFalse(cap.only_looks(line.split()), line)

    def test_sin_sesion_o_sin_permiso(self):
        import nimbo_permisos
        nimbo_permisos.set_permission('archivos', False)
        try:
            self.assertFalse(rutas.full_session('claude'))
            with self.assertRaises(nimbo_permisos.Denied):
                self.go('hola')
        finally:
            nimbo_permisos.set_permission('archivos', True)
        self.assertTrue(rutas.full_session('codex'))
        self.assertFalse(rutas.full_session('cloud:auto'))


if __name__ == '__main__':
    print(json.dumps({'carpeta': str(TMP)}))
    unittest.main()
