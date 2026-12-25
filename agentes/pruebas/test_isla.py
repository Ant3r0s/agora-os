"""La isla de los avisos, el chivato y el Bluetooth. Sin pantalla, sin buses y sin tocar ningún aparato."""
import os, sys, tempfile, unittest
from pathlib import Path
REAL = Path(os.environ['HOME'])
sys.path[:0] = [str(REAL / '.local/share/nimbo-centro')]
os.environ['HOME'] = tempfile.mkdtemp(prefix='isla-')
import azul, avisos as isla


class Avisos(unittest.TestCase):
    def setUp(self):
        self.now = 100.0
        self.b = isla.Book(lambda: self.now)

    def add(self, title='Hola', **k):
        return self.b.add('Telegram', title, 'cuerpo', **k)

    def test_se_van_solos_menos_lo_urgente(self):
        a, _ = self.add()
        u, _ = self.add('Batería', urgency=2)
        self.now += 6
        self.assertEqual([r['id'] for r in self.b.due()], [a['id']])
        self.now += 999
        self.assertNotIn(u['id'], [r['id'] for r in self.b.due()])

    def test_con_el_raton_encima_no_se_va(self):
        self.add()
        self.now += 6
        self.assertEqual(self.b.due(held=True), [])
        self.assertEqual(self.b.due(), [])
        self.now += 1.3
        self.assertEqual(len(self.b.due()), 1)

    def test_cuarto_espera_su_turno_entero(self):
        rows = [self.add(str(k))[0] for k in range(4)]
        self.now += 5
        self.b.due()
        self.now += 1
        for r in self.b.due():
            self.b.drop(r['id'])
        self.assertEqual([r['id'] for r in self.b.visible()], [rows[3]['id']])
        self.assertEqual(self.b.due(), [])

    def test_reemplazar_y_numeros(self):
        a, _ = self.add('10 %')
        b, _ = self.add('20 %', replaces=a['id'])
        self.assertEqual((b['id'], len(self.b.live), len(self.b.history)), (a['id'], 1, 1))
        self.assertNotEqual(self.add(replaces=4000)[0]['id'], 4000)

    def test_bloqueado_y_en_silencio(self):
        self.b.lock(True)
        self.assertFalse(self.add()[1])
        self.b.add('Chrome', 'x', 'y')
        self.add()
        self.assertEqual(self.b.live, [])
        self.assertEqual(isla.summary(self.b.lock(False)), '2 de Telegram y 1 de Chrome')
        self.assertEqual(self.b.missed, [])
        self.b.holds[1] = ':1.5'
        self.assertFalse(self.add()[1])
        self.assertTrue(self.add(urgency=2)[1])
        self.assertEqual(len(self.b.history), 5)

    def test_agora_lo_dice_una_vez_aunque_haya_dos_pantallas(self):
        self.assertTrue(self.b.say('Cola', 'Listo')[1])
        self.assertFalse(self.b.say('Cola', 'Listo')[1])
        self.now += 2
        self.assertTrue(self.b.say('Cola', 'Listo')[1])
        self.assertEqual(len(self.b.history), 0)

    def test_texto(self):
        self.assertEqual(isla.plain('<b>Ana</b> &amp; Luis<br/>hola <a href="x">ya</a>'), 'Ana & Luis\nhola ya')
        self.assertEqual(isla.plain('2 < 3 y 5 > 4'), '2 < 3 y 5 > 4')
        self.assertLessEqual(len(isla.plain('a' * 9000)), 600)


class Chivato(unittest.TestCase):
    def test_camara(self):
        root = Path(tempfile.mkdtemp())
        for name, state in (('video0', 'suspended'), ('video2', 'active')):
            (root / 'usb' / name / 'power').mkdir(parents=True)
            (root / 'usb' / name / 'power/runtime_status').write_text(state + '\n')
            (root / 'usb' / name / 'if').mkdir()
            (root / name).mkdir()
            (root / name / 'device').symlink_to(root / 'usb' / name / 'if')
        nodes = isla.camera_nodes(root)
        self.assertIn('/dev/video2', nodes)
        self.assertNotIn('/dev/video0', nodes)
        proc = Path(tempfile.mkdtemp())
        for pid, comm, target in ((10, 'chrome', '/dev/video2'), (11, 'wireplumber', '/dev/video2'), (12, 'kate', '/dev/null')):
            (proc / str(pid) / 'fd').mkdir(parents=True)
            (proc / str(pid) / 'comm').write_text(comm + '\n')
            (proc / str(pid) / 'fd/3').symlink_to(target)
        self.assertEqual(isla.camera_users(['/dev/video2'], proc), ['Chrome'])
        self.assertEqual(isla.camera_users([], proc), [])

    def test_microfono_no_es_escuchar_lo_que_suena(self):
        sources = [{'index': 1, 'name': 'alsa_output.x.monitor'}, {'index': 2, 'name': 'alsa_input.x'}]
        def row(source, corked=False):
            return {'source': source, 'corked': corked, 'properties': {'application.name': 'Meet', 'application.process.binary': 'chrome'}}
        self.assertEqual(isla.mic_users([row(1)], sources), [])
        self.assertEqual(isla.mic_users([row(2, True)], sources), [])
        self.assertEqual(isla.mic_users([row(2)], sources), ['Chrome'])


    def test_grabar_a_trozos_no_parpadea(self):
        now = [0.0]
        o = isla.Oido(lambda: now[0])
        said = []
        for k in range(8):
            o.hear(['Ágora'] if k % 2 == 0 else [])
            self.assertEqual(o.now(), ['Ágora'])
            said += o.fresh(o.now())
            now[0] += 3
        self.assertEqual(said, ['Ágora'])
        now[0] += 5
        self.assertEqual(o.now(), [])
        now[0] += 100
        self.assertEqual(o.fresh(['Ágora']), ['Ágora'])


    def test_de_quien_es_la_grabadora(self):
        import pathlib, tempfile
        with tempfile.TemporaryDirectory() as folder:
            proc = pathlib.Path(folder)

            def put(pid, comm, parent, words):
                (proc / str(pid)).mkdir()
                (proc / str(pid) / 'comm').write_text(comm + '\n')
                (proc / str(pid) / 'stat').write_text(f'{pid} ({comm}) S {parent} 1')
                (proc / str(pid) / 'cmdline').write_text(words)
            self.assertEqual(isla.recorder(proc), '')
            put(5, 'python', 1, 'python\0/home/x/.local/share/taller/oido.py')
            put(6, 'pw-record', 5, 'pw-record')
            self.assertEqual(isla.recorder(proc), isla.WAITING)
            put(7, 'python', 1, 'python\0/home/x/.local/share/taller/voz_mascota.py')
            put(8, 'pw-record', 7, 'pw-record')
            self.assertEqual(isla.recorder(proc), 'Ágora')
            put(9, 'zsh', 1, 'zsh')
            put(10, 'pw-record', 9, 'pw-record')
            self.assertEqual(isla.recorder(proc), 'pw-record')


class Azul(unittest.TestCase):
    def test_orden_y_nombres(self):
        dev = lambda **k: {azul.DEVICE: k}
        s = azul.read({'/a': {azul.ADAPTER: {'Powered': True, 'Discovering': False}}, '/a/1': dev(Name='Lejos', Alias='Lejos', RSSI=-90), '/a/2': dev(Alias='AA-BB'), '/a/3': dev(Name='Cascos', Alias='Cascos', Paired=True, Icon='audio-headset'),
                       '/a/4': {**dev(Name='Ratón', Alias='Ratón', Paired=True, Connected=True), 'org.bluez.Battery1': {'Percentage': 80}}})
        self.assertEqual([r['name'] for r in s['rows']], ['Ratón', 'Cascos', 'Lejos'])
        self.assertEqual((s['unnamed'], s['rows'][0]['battery'], s['on']), (1, 80, True))
        self.assertEqual(azul.read({})['path'], '')

    def test_controlador_colgado(self):
        born, dead = 'xhci_hcd 0000:03:00.3: new USB bus registered, assigned bus number 1', 'xhci_hcd 0000:03:00.3: HC died; cleaning up'
        self.assertFalse(azul.died([born]))
        self.assertTrue(azul.died([born, dead, born.replace('.3', '.4')]))
        self.assertFalse(azul.died([born, dead, born]))

    def test_lo_que_se_dice_al_fallar(self):
        self.assertIn('modo de emparejar', azul.why('org.bluez.Error.Failed: br-connection-refused'))
        self.assertIn('No ha podido ser', azul.why('algo raro'))


if __name__ == '__main__':
    unittest.main(verbosity=1)
