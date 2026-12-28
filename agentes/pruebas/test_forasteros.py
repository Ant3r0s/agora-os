"""Los agentes de fuera: qué se entiende de cada registro, sin guardar lo que se habla. Todo en una casa falsa."""
import json
import sys
import tempfile
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

sys.path[:0] = [str(Path.home() / '.local/share/taller'), str(Path.home() / '.local/share/nimbo-centro')]
import forasteros as f                  # noqa: E402

NOW = time.time()
SID = '01a2b263-d4d8-7a82-a6b9-583b7c48e145'


def iso(back):
    return datetime.fromtimestamp(NOW - back, timezone.utc).isoformat().replace('+00:00', 'Z')


def user(back, body='secreto mío', door='cli', **k):
    return {'type': 'user', 'timestamp': iso(back), 'entrypoint': door, 'cwd': '/w/tienda', 'message': {'role': 'user', 'content': body}, **k}


def said(back, stop='tool_use', door='cli', tool=None, ident='t1'):
    body = [{'type': 'tool_use', 'id': ident, 'name': tool, 'input': {'x': 'secreto mío'}}] if tool else [{'type': 'text', 'text': 'secreto mío'}]
    return {'type': 'assistant', 'timestamp': iso(back), 'entrypoint': door, 'cwd': '/w/tienda', 'message': {'role': 'assistant', 'stop_reason': stop, 'content': body}}


def back_with(back, ident='t1'):
    return user(back, [{'type': 'tool_result', 'tool_use_id': ident, 'content': 'secreto mío'}])


class Forasteros(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.home = Path(d.name)
        for name, value in (('CLAUDE', self.home / 'c'), ('CODEX', self.home / 'x'), ('CONF', self.home / 'f.json')):
            p = mock.patch.object(f, name, value)
            p.start()
            self.addCleanup(p.stop)
        f._books.clear()

    def claude(self, *rows, name='s1', mode='w', sub=''):
        path = self.home / 'c/-w-tienda' / (f'{name}/subagents/agent-{sub}.jsonl' if sub else name + '.jsonl')
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, mode) as file:
            file.writelines(json.dumps(r, separators=(',', ':')) + '\n' for r in rows)
        return path

    def codex(self, *rows, ident=SID, **meta):
        path = self.home / 'x' / f'{datetime.now():%Y/%m/%d}' / f'rollout-2026-12-26T13-46-56-{ident}.jsonl'
        path.parent.mkdir(parents=True, exist_ok=True)
        first = {'type': 'session_meta', 'payload': {'id': ident, 'cwd': '/w/web', 'originator': 'Codex Desktop', 'source': 'vscode', **meta}}
        path.write_text(''.join(json.dumps(r) + '\n' for r in (first, *rows)))

    def one(self):
        rows = f.look(NOW)
        self.assertEqual(len(rows), 1)
        return rows[0]

    def test_trabaja_y_termina(self):
        self.claude(user(30), said(20, tool='WebSearch'))
        r = self.one()
        self.assertEqual((r['estado'], r['sitio'], r['desde'], r['proyecto']), ('trabaja', 'web', 'terminal', 'tienda'))
        self.claude(back_with(10), said(5, 'end_turn'), mode='a')
        self.assertEqual(self.one()['estado'], 'acabado')
        self.claude(user(1), mode='a')
        self.assertEqual(self.one()['estado'], 'trabaja')

    def test_no_se_queda_con_nada_de_lo_hablado(self):
        self.claude(user(30), said(20, tool='Bash'), back_with(10))
        self.assertNotIn('secreto', repr(f.look(NOW)) + repr([vars(b) for b in f._books.values()]))

    def test_pregunta_y_permiso(self):
        self.claude(user(90), said(80, tool='AskUserQuestion'))
        self.assertEqual(self.one()['estado'], 'pregunta')
        f._books.clear()
        ran = {'type': 'call-started', 'toolUseId': 't0', 'name': 'Bash', 'timestamp': iso(85)}
        self.claude(user(90), said(86, tool='Bash', ident='t0'), ran, back_with(84, 't0'), said(80, tool='Bash'))
        self.assertEqual(self.one()['estado'], 'permiso')
        self.claude({**ran, 'toolUseId': 't1'}, mode='a')
        self.assertEqual(self.one()['estado'], 'trabaja')

    def test_sin_esa_marca_no_se_inventa_un_permiso(self):
        self.claude(user(300), said(290, tool='Bash'))
        self.assertEqual(self.one()['estado'], 'trabaja')

    def test_los_de_nimbo_no_son_de_fuera(self):
        self.claude(user(9, door='sdk-cli'), said(5, door='sdk-cli'))
        self.codex({'type': 'event_msg', 'timestamp': iso(5), 'payload': {'type': 'task_started'}}, originator='nimbo')
        self.codex({'type': 'event_msg', 'timestamp': iso(5), 'payload': {'type': 'task_started'}}, ident=SID[:-1] + '9', source={'subagent': {'other': 'guardian'}})
        self.assertEqual(f.look(NOW), [])

    def test_codex_con_ayudante(self):
        start = {'type': 'event_msg', 'timestamp': iso(9), 'payload': {'type': 'task_started'}}
        self.codex(start, {'type': 'response_item', 'timestamp': iso(5), 'payload': {'type': 'custom_tool_call', 'name': 'exec', 'call_id': 'c1', 'input': 'secreto'}})
        self.codex(start, ident=SID[:-1] + '9', source={'subagent': {'thread_spawn': {'parent_thread_id': SID}}})
        r = self.one()
        self.assertEqual((r['motor'], r['estado'], r['sitio'], len(r['equipo'])), ('codex', 'trabaja', 'system', 1))

    def test_subagente_de_claude(self):
        self.claude(user(30), said(20, tool='Agent'))
        path = self.claude(user(15), said(10, tool='Grep'), sub='a1')
        path.with_suffix('.meta.json').write_text('{"agentType":"Explore"}')
        r = self.one()
        self.assertEqual((r['equipo'], r['dice']), ([('a1', 'files')], 'Tiene gente trabajando'))
        self.claude(back_with(3), said(2, 'end_turn'), sub='a1', mode='a')
        self.assertEqual(self.one()['equipo'], [])

    def test_interrumpido_viejo_y_a_medias(self):
        path = self.claude(user(30), said(20, tool='Bash'), user(5, [{'type': 'text', 'text': '[Request interrupted by user]'}]))
        self.assertEqual(self.one()['estado'], 'acabado')
        with open(path, 'a') as file:
            file.write('{"type":"user","timest')                 # una línea a medio escribir
        f.look(NOW)
        with open(path, 'a') as file:
            file.write('amp":"' + iso(1) + '","entrypoint":"cli","message":{"content":"hola"}}\n')
        self.assertEqual(self.one()['estado'], 'trabaja')
        self.claude(user(5000), said(4000))
        f._books.clear()
        self.assertEqual(f.look(NOW), [])

    def test_registro_enorme_se_lee_por_el_final(self):
        path = self.claude(user(30))
        with open(path, 'a') as file:
            file.write(('{"type":"system","relleno":"' + 'x' * 100000 + '"}\n') * 60)
        self.claude(user(6), said(5, tool='Edit'), mode='a')
        start = time.perf_counter()
        self.assertEqual(self.one()['sitio'], 'forge')
        self.assertLess(time.perf_counter() - start, .5)


if __name__ == '__main__':
    unittest.main()
