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
import nimbo_copias as cop               # noqa: E402
import nimbo_equipo as equipo            # noqa: E402
import nimbo_habilidades as hab          # noqa: E402
import nimbo_memoria as mem              # noqa: E402
import nimbo_programadas as prog         # noqa: E402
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
if 'limite' in said and 'Continúa' not in said:
    out(type='result',subtype='error',is_error=True,session_id=sid,result="Claude usage limit reached");sys.exit()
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
        rutas.select('claude')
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
        for text in ('abre Chrome', 'confirma tarea 3', 'encargo largo: haz una web'):
            self.assertTrue(rutas.quick(text), text)
        for text in ('dime el estado de la RAM', 'abre el archivo de ventas, resúmelo y mándalo', 'cambia el color de Nimbo', 'hola', 'recuerda que odio el café'):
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

    # ----- lo nuevo -----
    def test_relevo(self):
        def codex(turn, text, images):
            turn.delta('sigo yo: ' + text)
        old, A.Turn.codex = A.Turn.codex, codex
        try:
            answer = self.go('tarea limite')
        finally:
            A.Turn.codex = old
        self.assertIn('sigo yo', answer)
        self.assertIn('tarea limite', answer)                # lleva el hilo
        self.assertIn('relevo', [e['t'] for e in self.events])

    def test_no_releva_por_otros_errores(self):
        self.assertFalse(A.limit_reached('Claude no tiene la sesión iniciada'))
        self.assertFalse(A.limit_reached('Codex: error de red'))
        self.assertTrue(A.limit_reached('Codex: You have reached your usage limit'))

    def test_leer_correo_si_enviar_no(self):
        for name in ('mcp__claude_ai_Gmail__search_threads', 'mcp__claude_ai_Google_Calendar__list_events'):
            self.assertTrue(A.READS.match(name))
        for name in ('mcp__claude_ai_Gmail__send_message', 'mcp__claude_ai_Gmail__reply', 'mcp__claude_ai_Gmail__trash_thread', 'mcp__otro__get_x', 'mcp__claude_ai_Gmail__create_draft'):
            self.assertFalse(A.READS.match(name), name)

    def test_deshacer_y_rehacer(self):
        conv, turn = self.conv['id'], cop.stamp()
        a, b = TMP / 'a.txt', TMP / 'b.txt'
        a.write_text('uno')
        b.unlink(missing_ok=True)
        cop.keep(conv, turn, a); cop.keep(conv, turn, b)
        a.write_text('dos'); cop.keep(conv, turn, a); a.write_text('tres'); b.write_text('nuevo')
        self.assertEqual([r['tipo'] for r in cop.close(conv, turn)], ['cambiado', 'nuevo'])
        cop.undo(conv, turn)
        self.assertEqual((a.read_text(), b.exists()), ('uno', False))
        cop.undo(conv, turn)
        self.assertEqual((a.read_text(), b.read_text()), ('tres', 'nuevo'))
        a.write_text('mío')
        self.assertIn('No toco', cop.undo(conv, turn))
        self.assertEqual(a.read_text(), 'mío')
        with self.assertRaises(ValueError):
            cop.undo('../..', turn)

    def test_parche_al_reves(self):
        import difflib
        old, new = 'a\nb\nc\nd\ne\nf\ng\nh\ni\nj\n', 'a\nB\nc\nd\ne\nf\ng\nh\nI\nj\nk\n'
        diff = ''.join(list(difflib.unified_diff(old.splitlines(1), new.splitlines(1), n=1))[2:])
        self.assertEqual(cop.reverse(new, diff), old)
        self.assertIsNone(cop.reverse('otra cosa\n', diff))

    def test_memoria(self):
        self.assertEqual(mem.add('Prefiero respuestas cortas'), 'Lo recordaré.')
        self.assertIn('respuestas cortas', A.briefing('centro'))
        self.assertIn('respuestas cortas', A.briefing('files'))
        for bad in ('mi contraseña es pepe123', 'tarjeta 4111 1111 1111 1111', 'x'):
            with self.assertRaises(ValueError):
                mem.add(bad)
        mem.forget(mem.rows()[0]['id'])
        self.assertEqual(mem.briefing(), '')

    def test_programadas(self):
        import datetime as dt
        for bad in ({'hora': '25:00'}, {'fecha': '2020-01-01T10:00'}, {'hora': '9:00', 'dias': [9]}, {'hora': '10:00', 'especialista': 'nadie'}):
            with self.assertRaises(ValueError):
                prog.make('resume algo', **bad)
        row = prog.add(prog.make('resume las facturas', '9:30', [4], especialista='files'))
        self.assertEqual(prog.when(row), 'cada viernes a las 09:30')
        prog.mark(row['id'], creada=0)
        friday = dt.datetime(2026, 12, 25, 9, 31).timestamp()
        self.assertEqual([r['id'] for r in prog.take(friday)], [row['id']])
        self.assertEqual(prog.take(friday + 60), [])                                     # no se repite
        self.assertEqual(prog.take(friday + 7 * 86400 + 8 * 3600), [])                   # demasiado tarde
        self.assertIn('omitida', prog.rows()[0]['estado'])
        self.assertEqual(len(prog.take(friday + 14 * 86400 + 3600)), 1)                  # con una hora de retraso, sí
        old, prog.tell = prog.tell, lambda *a: None
        try:
            prog.run(row, manual=True)
        finally:
            prog.tell = old
        self.assertIn('hecha', prog.rows()[0]['estado'])
        self.assertNotEqual(A._slots().get('files'), prog.rows()[0]['conv'])
        prog.remove(row['id'])

    def test_especialista_propio(self):
        row = equipo.make_own('Barista Pro', 'Café de especialidad', 'Preciso y práctico', ['¿Qué molienda uso?'])
        self.assertEqual(row['key'], 'propio_barista_pro')
        equipo.add_own(row)
        self.assertEqual(len(equipo.own_rows()), 1)
        with self.assertRaises(ValueError):
            equipo.make_own('Barista Pro', 'x', 'y')
        import subprocess
        out = subprocess.run([sys.executable, '-c', "import nimbo_equipo as e;c=e.card('propio_barista_pro');print(c['title'],len(c['examples']),e.ORDER[-1])"],
                             capture_output=True, text=True, cwd=Path(A.__file__).parent).stdout
        self.assertEqual(out.split(), ['BARISTA', 'PRO', '3', 'propio_barista_pro'])
        equipo.remove_own('propio_barista_pro')

    def test_edificio_crece(self):
        for _ in range(5):
            hab.used('seo')
        self.assertEqual(hab.level('seo'), (1, 5))
        self.assertEqual(hab.level('redes')[0], 0)

    def test_red_de_seguridad(self):
        import guardian as g
        import subprocess
        g.CODE, g.tell = TMP / 'codigo', lambda text: text
        for repo in g.REPOS:
            (g.CODE / repo).mkdir(parents=True, exist_ok=True)
            subprocess.run(['git', 'init', '-q', str(g.CODE / repo)], check=True)
            (g.CODE / repo / 'x.py').write_text('bien')
            g.git(repo, 'add', '-A'); g.git(repo, 'commit', '-qm', 'bien')
        self.assertIn('todavía no hay', g.rescue(False))
        (g.STATE / 'rescate.json').unlink()
        g.start(); g.good()
        (g.CODE / 'taller/x.py').write_text('roto'); g.git('taller', 'commit', '-qam', 'roto')
        (g.CODE / 'nimbo-centro/x.py').write_text('sin guardar')
        self.assertIn('fallo-', g.rescue(False))
        self.assertEqual([(g.CODE / r / 'x.py').read_text() for r in g.REPOS], ['bien'] * 3)
        branch = g.git('nimbo-centro', 'branch', '--list', 'fallo-*').strip()
        self.assertEqual(g.git('nimbo-centro', 'show', branch + ':x.py'), 'sin guardar')
        self.assertIn('Ya no lo reintento', g.rescue(False))                              # sin bucles


class Recados(unittest.TestCase):
    def test_solo_lee_los_suyos_y_no_acepta_desconocidos(self):
        import nimbo_recados as r
        r.leave('cprueba', 'datos', 'diseno', 'La tabla tiene 4 columnas')
        r.leave('cprueba', 'datos', 'todos', 'Acabo ya')
        r.leave('cprueba', 'LUPA', 'jefe', 'Falta una fuente')
        self.assertEqual([x['de'] for x in r.mine(r.rows('cprueba'), 'diseno')], ['datos', 'datos'])
        self.assertEqual([x['de'] for x in r.mine(r.rows('cprueba'), 'datos')], [])
        self.assertEqual([x['texto'] for x in r.mine(r.rows('cprueba'), 'jefe')], ['Acabo ya', 'Falta una fuente'])
        for bad in (('datos', 'nadie', 'x'), ('datos', 'datos', 'x'), ('datos', 'audit', '  ')):
            with self.assertRaises(ValueError):
                r.leave('cprueba', *bad)
        with self.assertRaises(ValueError):
            r.rows('../fuera')
        r.clear('cprueba')
        self.assertEqual(r.rows('cprueba'), [])

    def test_la_ciudad_se_entera_por_el_motor(self):
        turn = object.__new__(A.Turn)
        turn.board = A.Board({'id': 'cx', 'slot': 'centro'}, 'algo', 'claude')
        turn.board.agent('t1', role='datos', goal='g', text='Empieza')
        out = turn.note_left('mcp__nimbo__nimbo_recado', {'op': 'dejar', 'soy': 'audit', 'para': 'diseno', 'texto': 'hola'}, 't1')
        self.assertEqual(out, {'recado': ['datos', 'diseno']})             # manda quién lo ha llamado, no lo que diga
        self.assertEqual(turn.board.row['recados'][0]['de'], 'datos')
        self.assertEqual(turn.note_left('mcp__nimbo__nimbo_recado', {'op': 'leer'}, 't1'), {})
        turn.board.path.unlink()

    def test_los_lazos_salen_de_lo_que_ha_pasado(self):
        import nimbo_recados as r
        r.STATE.mkdir(parents=True, exist_ok=True)
        (r.STATE / 'clazos.json').write_text(json.dumps({'id': 'clazos', 'slot': 'centro'}))
        now = time.time()
        rows = [{'rol': 'agente', 'role': 'datos', 'text': '', 'at': now}, {'rol': 'agente', 'role': 'diseno', 'text': '', 'at': now},
                {'rol': 'herramienta', 'recado': ['datos', 'diseno'], 'text': '', 'at': now}, {'rol': 'agente', 'role': 'seo', 'text': '', 'at': 5}]
        (r.STATE / 'clazos.jsonl').write_text('\n'.join(map(json.dumps, rows)))
        found = {(x['de'], x['a']): (x['encargo'], x['recado']) for x in r.ties()}
        self.assertEqual((found['plaza', 'datos'], found['datos', 'diseno']), ((1, 0), (0, 1)))
        self.assertNotIn(('plaza', 'seo'), found)



if __name__ == '__main__':
    print(json.dumps({'carpeta': str(TMP)}))
    unittest.main()
