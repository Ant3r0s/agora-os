"""El bot contra un Telegram simulado.   python pruebas/test_telegram.py"""
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

TMP = tempfile.mkdtemp(prefix='nimbo-bot-')
os.environ.update(HOME=TMP, XDG_RUNTIME_DIR=TMP)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nimbo_largo as largo              # noqa: E402
import nimbo_permisos as permisos        # noqa: E402
import nimbo_routing as rutas            # noqa: E402
import nimbo_telegram as tg              # noqa: E402
import nimbo_telegram_panel as ui        # noqa: E402

CONFIG = {'enabled': True, 'user_id': 5, 'chat_id': 5}
JOB = 'b' * 16


class Bot(unittest.TestCase):
    def setUp(self):
        self.calls, self.ran, self.agent = [], [], []
        tg.api = lambda token, method, data=None, timeout=0: self.calls.append((method, data or {})) or {'file_path': 'x'}
        tg.upload = lambda token, method, config, field, path, caption='': self.calls.append(('archivo', {'name': path.name}))
        tg.send_agent = self.fake_agent
        tg.download = self.fake_download
        ui.run = self.fake_run
        ui.quiet = lambda *a: 'true' if self.blocked and 'GetActive' in a[-1] else 'false' if 'GetActive' in a[-1] else ''
        self.blocked = False
        ui.transcribe = lambda f: 'estado del wifi'
        tg.NOTICED.clear(); tg.CHATS.clear(); tg.TALK.clear(); tg.SPECIALIST.clear()
        for key in permisos.NAMES:
            permisos.set_permission(key, True)
        rutas.select('codex')
        self.project = largo.PROJECTS / 'Demo'
        self.project.mkdir(parents=True, exist_ok=True)
        (self.project / 'informe.md').write_text('hola')
        self.folder = largo.R / ('nimbo-encargo-' + JOB)
        self.folder.mkdir(exist_ok=True)
        self.job()
        self.bot = tg.Bot('t')

    def fake_run(self, *args, timeout=8):
        self.ran.append(args)
        if 'org.nimbo.Centro.Brain' in args:
            rutas.select(args[-1])
        if 'spectacle' in args:
            Path(args[args.index('-o') + 1]).write_bytes(b'png')
        return ''

    def fake_agent(self, request):
        self.agent.append(request)
        if 'chat' in request:
            return {'handled': True, 'message': 'Tarea 9 · Claude está pensando.'}
        if 'task' in request:
            return {'done': True, 'message': 'respuesta'}
        return {'handled': 'hola' not in request['text'], 'message': '' if 'hola' in request['text'] else 'CÓDIGO recibió la tarea 7.'}

    def fake_download(self, token, file_id, suffix):
        path = tg.R / ('nimbo-telegram-' + '0' * 16 + suffix)
        path.write_bytes(b'x')
        return path

    def job(self, **extra):
        largo.STATE.mkdir(parents=True, exist_ok=True)
        import psutil
        me = psutil.Process()
        data = {'id': JOB, 'task': 7, 'at': time.time(), 'status': 'ejecutando', 'goal': 'Web', 'owner_pid': me.pid, 'owner_start': me.create_time(),
                'project': str(self.project), 'files': [{'path': 'informe.md'}, {'path': '../../../.ssh/id'}], **extra}
        (largo.STATE / (JOB + '.json')).write_text(json.dumps(data))

    def say(self, text='', sender=5, **more):
        self.bot.update({'message': {'chat': {'id': sender, 'type': 'private'}, 'from': {'id': sender}, 'text': text, **more}}, CONFIG, {})

    def tap(self, data, sender=5, kind='private'):
        self.bot.update({'callback_query': {'id': 'q', 'data': data, 'from': {'id': sender}, 'message': {'message_id': 3, 'chat': {'id': 5, 'type': kind}}}}, CONFIG, {})

    def drain(self):
        until = time.time() + 5
        while self.bot.work and time.time() < until:
            time.sleep(.05)
            self.bot.finish_work()

    def texts(self):
        return [d.get('text', '') for _, d in self.calls]

    def test_extranos_no_pueden_nada(self):
        self.say('/panel', sender=6)
        self.tap('m:claude', sender=6)
        self.tap('m:claude', kind='group')
        self.tap('zz:poweroff:%d' % time.time(), sender=6)
        self.assertEqual((self.calls, self.ran, rutas.selected()), ([], [], 'codex'))

    def test_todas_las_tarjetas_y_sus_botones(self):
        seen, todo = set(), ['v:panel']
        while todo:
            data = todo.pop()
            if data in seen or data.startswith(('zz:', 'stop:')):
                continue
            seen.add(data)
            self.assertLessEqual(len(data.encode()), 64)
            note, card = ui.press(data)
            for row in (card.rows if card else ()):
                todo += [d for _, d in row]
            for file in (card.files if card else ()):
                if file.suffix == '.png':
                    file.unlink()
            for key in permisos.NAMES:
                permisos.set_permission(key, True)
        self.assertGreater(len(seen), 70)

    def test_codex_o_claude_en_el_panel(self):
        self.assertEqual([d for _, d in ui.panel().rows[0]], ['b:codex', 'b:claude'])
        self.assertIn('✅', ui.panel().rows[0][0][0])
        self.tap('b:claude')
        self.assertEqual(rutas.selected(), 'claude')
        self.assertIn('✅', ui.panel().rows[0][1][0])
        rutas.select('claude:opus')
        self.tap('b:claude')
        self.assertEqual(rutas.selected(), 'claude:opus')
        self.say('/codex')
        self.assertEqual(rutas.selected(), 'codex')

    def test_cambiar_de_motor_por_boton_y_por_texto(self):
        self.tap('m:claude')
        self.assertEqual(rutas.selected(), 'claude')
        self.assertIn('editMessageText', [m for m, _ in self.calls])
        self.say('/motor codex')
        self.assertEqual(rutas.selected(), 'codex')

    def test_permiso_con_boton_y_boton_caducado(self):
        self.job(ask={'id': 2, 'text': 'pulsar «Enviar»'})
        self.bot.permissions(CONFIG)
        self.bot.permissions(CONFIG)
        asks = [d for _, d in self.calls if 'pide permiso' in d.get('text', '')]
        self.assertEqual(len(asks), 1)
        yes = asks[0]['reply_markup']['inline_keyboard'][0][0]['callback_data']
        self.tap(yes.replace(':2:', ':1:'))
        self.assertFalse(list(self.folder.glob('permiso-*')))
        self.tap(yes)
        self.assertTrue(json.loads((self.folder / 'permiso-2.json').read_text())['ok'])
        (self.folder / 'permiso-2.json').unlink()

    def test_apagar_pide_confirmacion_y_caduca(self):
        self.tap('z:poweroff')
        self.assertFalse(self.ran)
        self.tap(f'zz:poweroff:{int(time.time()) - 61}')
        self.tap('zz:rm:%d' % time.time())
        self.assertFalse(self.ran)
        self.tap(f'zz:poweroff:{int(time.time())}')
        self.assertEqual(self.ran[-1][-2:], ('systemctl', 'poweroff'))

    def test_captura(self):
        self.say('/captura')
        self.drain()
        self.assertEqual([m for m, _ in self.calls if m == 'archivo'], ['archivo'])
        self.assertFalse(list(tg.R.glob('nimbo-telegram-*.png')))
        self.blocked = True
        self.say('/captura')
        self.drain()
        self.assertIn('bloqueado', self.texts()[-1])
        self.blocked = False
        permisos.set_permission('pantalla', False)
        self.say('/captura')
        self.drain()
        self.assertIn('desactivado', self.texts()[-1])

    def test_archivos_solo_del_proyecto(self):
        self.tap('f:' + JOB)
        self.drain()
        self.assertEqual([d['name'] for m, d in self.calls if m == 'archivo'], ['informe.md'])

    def test_permisos_solo_se_quitan(self):
        self.tap('q:pantalla')
        self.assertFalse(permisos.policy()['pantalla'])
        buttons = [d for row in ui.perms().rows for _, d in row]
        self.assertNotIn('q:pantalla', buttons)
        self.assertFalse(any('true' in a for a in self.ran))

    def test_voz_foto_charla_y_especialista(self):
        self.say(voice={'file_id': 'a', 'duration': 4})
        self.drain()
        self.assertEqual(self.agent[-1]['text'], 'estado del wifi')
        self.say(photo=[{'file_id': 'a'}], caption='¿qué es?')
        self.drain()
        self.assertEqual(self.agent[-1]['chat'], '¿qué es?')
        self.bot.results(CONFIG)
        self.assertEqual(self.texts()[-1], 'respuesta')
        self.say('hola')
        self.assertEqual(self.agent[-1]['chat'], 'hola')
        self.tap('e:diseno')
        self.say('una portada')
        self.assertEqual((self.agent[-1]['chat'], self.agent[-1]['slot']), ('una portada', 'diseno'))
        self.say('más grande')                                # sigue dentro de su edificio
        self.assertEqual(self.agent[-1]['slot'], 'diseno')
        self.tap('v:panel')
        self.say('hola')
        self.assertEqual(self.agent[-1]['slot'], 'telegram')
        rutas.select('cloud:auto')                            # sin sesión completa, como siempre
        self.tap('e:diseno')
        self.say('una portada')
        self.assertEqual(self.agent[-1]['text'], 'encargo largo: Con ayuda de DISEÑO: una portada')

    def test_pregunta_de_una_conversacion(self):
        import threading
        import nimbo_agente as agente
        got = []
        worker = threading.Thread(target=lambda: got.append(agente.ask('Ejecutar rm x', 'rm x', [['si', 'Permitir'], ['no', 'No']], 'centro', 'c', wait=8)))
        worker.start()
        time.sleep(.4)
        self.bot.permissions(CONFIG)
        self.assertIn('rm x', self.texts()[-1])
        self.tap('w:' + agente.questions()[0]['id'] + ':no')
        worker.join()
        self.assertEqual(got, ['no'])

    def test_resultado_de_encargo_con_archivos(self):
        self.say('/hermes una web')
        self.job(status='terminado', answer='Lista')
        self.bot.results(CONFIG)
        last = self.calls[-1][1]
        self.assertIn('Lista', last['text'])
        self.assertIn('f:' + JOB, json.dumps(last['reply_markup']))


if __name__ == '__main__':
    unittest.main()
