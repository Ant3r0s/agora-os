"""Caja negra, lentitud, partidas, portapapeles, tiempo, proyectos, horas, convertir, pesos y foco.   python pruebas/test_herramientas.py"""
import os
import shutil
import subprocess
import sys
import tempfile
import time
import types
import unittest
import zipfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix='nimbo-util-'))
os.environ.update(HOME=str(TMP), XDG_RUNTIME_DIR=str(TMP), NIMBO_PRUEBAS='1')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nimbo_biblioteca as juegoteca       # noqa: E402
import nimbo_caja as caja                  # noqa: E402
import nimbo_convertir as convertir        # noqa: E402
import nimbo_escenas as escenas            # noqa: E402
import nimbo_foco as foco                  # noqa: E402
import nimbo_horas as horas                # noqa: E402
import nimbo_lento as lento                # noqa: E402
import nimbo_partida as partida            # noqa: E402
import nimbo_pesos as pesos                # noqa: E402
import nimbo_portapapeles as porta         # noqa: E402
import nimbo_tiempo as tiempo              # noqa: E402


def row(at, **more):
    return {'at': at, 'arranque': 'viejo', 'libre': 2500, 'swap': 0, 'carga': 1, 'espera': [0, 0, 0], 'grados': 60, 'kwin': 3, 'ram': [['chrome', 1800]], 'cpu': [['chrome', 20]], **more}


class Caja(unittest.TestCase):
    def test_dice_que_paso(self):
        normal = [row(i * 10) for i in range(10)]
        self.assertIn('normal', caja.before(data=normal, now_boot='nuevo')['frase'])
        end = caja.before(data=normal + [row(100, kwin=-1), row(110, kwin=-1, libre=200)] + [row(500, arranque='nuevo')], now_boot='nuevo')
        self.assertTrue(end['mal'])
        self.assertIn('KWin', end['frase'])
        self.assertIn('200 MB', end['frase'])
        self.assertEqual(caja.before(data=[row(1, arranque='nuevo')], now_boot='nuevo')['cuando'], 0)

    def test_escribe_y_aparta(self):
        done = []
        r = caja.Recorder(lambda *a: done.append(a) or types.SimpleNamespace(stdout='active\n'))
        says = [r.turn(row(i, kwin=-1)) for i in range(4)]
        self.assertEqual(says, ['', '', 'aparta', ''])
        self.assertEqual(done[-1], ('stop', 'nimbo-habitantes'))
        for i in range(20):
            r.turn(row(i))
        self.assertFalse(r.parked)
        with open(caja.PATH, 'a') as f:
            f.write('{"at": 1, "cort')
        self.assertEqual(len(caja.rows()), 24)
        real = caja.sample(lambda: 5)
        self.assertGreater(real['libre'], 0)


class Lento(unittest.TestCase):
    def test_frases(self):
        base = {'filas': [{'nombre': 'Chrome', 'cpu': 10, 'ram': 3000}, {'nombre': 'ffmpeg', 'cpu': 390, 'ram': 100}], 'libre': 3000, 'total': 7000, 'nucleos': 6, 'espera': {'cpu': 0, 'memory': 0, 'io': 0}, 'grados': 60}
        self.assertIn('ffmpeg', lento.explain(base))
        self.assertIn('Chrome', lento.explain({**base, 'libre': 300}))
        self.assertIn('disco', lento.explain({**base, 'espera': {'cpu': 0, 'memory': 0, 'io': 50}}))
        self.assertIn('sobrado', lento.explain({**base, 'filas': [base['filas'][0]]}))

    def test_para_lo_que_debe(self):
        p = subprocess.Popen(['sleep', '60'])
        try:
            m = lento.measure(.2)
            mine = next((r for r in m['filas'] if any(x[0] == p.pid for x in r['pids'])), None) or {'pids': [(p.pid, __import__('psutil').Process(p.pid).create_time())], 'parar': True}
            self.assertEqual(lento.stop({**mine, 'pids': [(p.pid, 1.0)]}), 0)      # otro proceso con el mismo número: no
            self.assertGreaterEqual(lento.stop({**mine, 'parar': True}), 1)
            self.assertNotEqual(p.wait(5), 0)
        finally:
            p.kill()
        with self.assertRaises(ValueError):
            lento.stop({'parar': False, 'pids': []})

    def test_bateria(self):
        bat = TMP / 'ps/BAT0'
        bat.mkdir(parents=True)
        for k, v in {'capacity': '88', 'status': 'Charging', 'energy_full': '38', 'energy_full_design': '50', 'cycle_count': '210'}.items():
            (bat / k).write_text(v)
        b = lento.battery(TMP / 'ps')
        self.assertEqual((b['salud'], b['ciclos']), (76, 210))
        care = lento.Care()
        self.assertIn('88', care.turn(b))
        self.assertEqual(care.turn(b), '')
        self.assertIn('Enchúfalo', care.turn({**b, 'carga': 19, 'estado': 'Discharging'}))
        self.assertEqual(lento.battery(TMP / 'nada'), None)


class Partidas(unittest.TestCase):
    def test_modo_y_copias(self):
        home = TMP / 'Juegos/Uno'
        home.mkdir(parents=True)
        (home / 'uno.exe').write_bytes(b'MZ')
        (home / 'datos.pak').write_bytes(b'x' * 100)
        os.utime(home / 'datos.pak', (1, 1))
        game = juegoteca.add(home / 'uno.exe')
        place = juegoteca.prefix(game['id'])
        (place / 'windows/drive_c/windows/system32').mkdir(parents=True)
        (place / 'windows/drive_c/windows/system32/a.dll').write_text('no')
        (place / 'windows/drive_c/users/yo/Temp').mkdir(parents=True)
        (place / 'windows/drive_c/users/yo/Temp/basura').write_text('no')
        (place / 'windows/system.reg').write_text('no')
        (place / 'Documents/My Games').mkdir(parents=True)
        (place / 'Documents/My Games/save.dat').write_text('nivel 1')
        calls = []

        def run(*a):
            calls.append(a)
            return types.SimpleNamespace(stdout={'get': 'balanced', 'is-active': 'active'}.get(a[1] if a[0] == 'powerprofilesctl' else a[2], ''), returncode=0)
        self.assertEqual(partida.begin('app:steam.desktop', 'Steam', run), {})
        partida.begin('exe:' + game['id'], 'Uno', run)
        self.assertIn(('systemctl', '--user', 'stop', *partida.PARK), calls)
        self.assertEqual(partida.turn(), {})                                      # acaba de arrancar
        (home / 'save.ini').write_text('oro=5')
        partida.files._atomic(partida.STATE, {**partida.state(), 'visto': True})
        real, partida._run = partida._run, run
        partida.finish.__defaults__ = (run,)
        end = partida.turn()
        partida._run = real
        self.assertTrue(end['copia'])
        first = partida.history(game['id'])[0][0]
        with zipfile.ZipFile(first) as z:
            self.assertEqual(sorted(z.namelist()), ['j/save.ini', 'p/Documents/My Games/save.dat'])
        self.assertIsNone(partida.save(game['id'], time.time() + 99))             # nada nuevo
        (place / 'Documents/My Games/save.dat').write_text('nivel 9')
        time.sleep(1.1)
        self.assertTrue(partida.save(game['id'], time.time() + 99))
        self.assertEqual(partida.restore(game['id'], first), 2)
        self.assertEqual((place / 'Documents/My Games/save.dat').read_text(), 'nivel 1')
        with self.assertRaises(ValueError):
            partida.restore(game['id'], TMP / 'otra.zip')
        evil = partida.COPIES / game['id'] / '2020.zip'
        with zipfile.ZipFile(evil, 'w') as z:
            z.writestr('p/../../../fuera.txt', 'x')
        with self.assertRaises(ValueError):
            partida.restore(game['id'], evil)
        self.assertFalse(partida.state())


class Porta(unittest.TestCase):
    def test_no_guarda_secretos(self):
        for bad in ('Tr3s-Tristes!Tigres', 'hunter2024xK', 'sk-ant-api03-abcdefghijklmnopqrstu', 'ghp_abcdefghijklmnopqrstuvwxyz012345', '4111 1111 1111 1111', 'ES91 2100 0418 4502 0005 1332', '483920', 'password: hola', '-----BEGIN OPENSSH PRIVATE KEY-----', '7dK9sQ2mXp', 'a9f8e7d6c5b4a3f2e1d0c9b8a7f6e5d4'):
            self.assertTrue(porta.secret(bad), bad)
        for good in ('Hola, ¿quedamos mañana a las 5?', 'https://example.com/a?b=C1', '/home/david/Descargas/foto.jpg', 'presupuesto', 'david@example.com', 'sudo pacman -Syu', 'Móstoles', '#4881ad', 'index.html', 'BRASA'):
            self.assertFalse(porta.secret(good), good)

    def test_busca(self):
        self.assertTrue(porta.keep('Presupuesto de la carta QR', 1e9 * 1.7))
        now = time.time()
        porta.keep('El camión llega el martes', now)
        porta.keep('100% seguro', now + 1)
        porta.keep('El camión llega el martes', now + 2)
        self.assertEqual([r['texto'] for r in porta.search()], ['El camión llega el martes', '100% seguro'])      # lo de hace meses, fuera
        self.assertEqual(porta.search('CAMION')[0]['veces'], 2)
        self.assertEqual(len(porta.search('%')), 1)
        self.assertEqual(porta.PATH.stat().st_mode & 0o777, 0o600)
        porta.forget(porta.search()[0]['id'])
        porta.forget()
        self.assertEqual(porta.search(), [])


class Tiempo(unittest.TestCase):
    def test_versiones(self):
        repo = TMP / 'web'
        repo.mkdir()
        f = repo / 'a.txt'
        git = lambda *a, at='1700000000': subprocess.run(['git', '-C', str(repo), '-c', 'user.name=x', '-c', 'user.email=x@x', *a], check=True, capture_output=True, env={**os.environ, 'GIT_AUTHOR_DATE': at, 'GIT_COMMITTER_DATE': at})  # noqa: E731
        git('init', '-q')
        f.write_text('uno\n')
        git('add', '.')
        git('commit', '-qm', 'primera')
        f.write_text('dos\n')
        git('commit', '-qam', 'segunda', at='1700009000')
        shot = TMP / '.snapshots/7'
        (shot / 'snapshot/web').mkdir(parents=True)
        (shot / 'snapshot/web/a.txt').write_text('medio\n')
        (shot / 'info.xml').write_text('<snapshot><date>2023-11-15 00:00:00</date></snapshot>')
        tiempo.SHOTS = ((str(TMP), TMP / '.snapshots'),)
        rows = tiempo.versions(f)
        self.assertEqual([r['de'] for r in rows], ['Instantánea', 'Git · primera'])      # la de ahora no sale
        self.assertIn('+dos', tiempo.compare(f, rows[1]))
        a, b = tiempo.bring(f, rows[1]), tiempo.bring(f, rows[1])
        self.assertEqual((a.read_text(), a != b, f.read_text()), ('uno\n', True, 'dos\n'))


class Proyectos(unittest.TestCase):
    def test_guardar(self):
        apps = escenas.snapshot([{'app': 'org.kde.dolphin', 'screen': 'eDP-1', 'space': 1}, {'app': 'org.kde.dolphin', 'screen': 'eDP-1', 'space': 1}, {'app': '../malo', 'screen': 'x'}])
        self.assertEqual(len(apps), 1)
        one = escenas.save('Bar La Plaza', apps, [TMP], escenas.links('github.com/a https://b.es'))
        self.assertEqual(one['webs'], ['https://github.com/a', 'https://b.es'])
        self.assertEqual(escenas.save('bar la plaza', apps)['id'], one['id'])
        for bad in ('javascript:alert(1)', 'https://u:p@x.es', 'hola'):
            with self.assertRaises(ValueError):
                escenas.links(bad)
        with self.assertRaises(ValueError):
            escenas.save('x', [])
        escenas.remove(one['id'])
        self.assertEqual(escenas.load(), [])


class Horas(unittest.TestCase):
    def test_cuentas(self):
        t = time.mktime((2026, 12, 10, 9, 0, 0, 0, 0, -1))
        horas.start('=Bar', t)
        horas.start('Web', t + 5400)                                               # cambiar de proyecto cierra el anterior
        horas.stop(t + 5430)                                                       # medio minuto no cuenta
        horas.price('=Bar', '20,50')
        self.assertEqual(horas.month('2026-12'), [('=Bar', 5400, 20.5, 30.75)])
        self.assertEqual(horas.clock(5400), '1 h 30 min')
        sheet = horas.export('2026-12').read_text('utf-8-sig')
        self.assertIn("'=Bar;09:00;10:30;1,50;20,50;30,75", sheet)
        horas.remove(horas.load()['tramos'][0]['id'])
        self.assertEqual(horas.month('2026-12'), [])


class Convertir(unittest.TestCase):
    def test_opciones(self):
        self.assertIn('pdf', convertir.fits(['a.png', 'b.JPG']))
        self.assertEqual(convertir.fits(['a.png', 'b.mp4']), [])
        self.assertIn('mp3', convertir.fits(['a.mp4', 'b.wav']))

    @unittest.skipUnless(shutil.which('ffmpeg'), 'sin ffmpeg')
    def test_audio(self):
        wav = TMP / 'tono.wav'
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-f', 'lavfi', '-i', 'sine=duration=1', str(wav)], check=True)
        a, b = convertir.convert([wav], 'mp3')[0], convertir.convert([wav], 'mp3')[0]
        self.assertTrue(a.stat().st_size > 500 and a != b and wav.exists())
        (TMP / 'roto.mp4').write_text('no')
        with self.assertRaises(RuntimeError):
            convertir.convert([TMP / 'roto.mp4'], 'mp3')
        self.assertEqual([p.name for p in TMP.iterdir() if p.name.startswith('.roto')], [])

    def test_menu(self):
        jobs = lambda *p: [k for k, _ in convertir.offers(p)]
        self.assertNotIn('jpg', jobs('a.jpg'))                                     # ya lo es
        self.assertIn('jpg', jobs('a.jpg', 'b.png'))
        self.assertEqual(dict(convertir.offers(['a.png', 'b.png']))['pdf'], 'Un PDF con todas')
        self.assertEqual(jobs('a.zip'), [])
        self.assertEqual(jobs('a.docx', 'b.png'), [])

    @unittest.skipUnless(shutil.which('ffmpeg'), 'sin ffmpeg')
    def test_parar_y_contar(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'nimbo-centro'))
        import archivos_motor
        film, seen = TMP / 'largo.mp4', []
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-f', 'lavfi', '-i', 'testsrc=size=1280x720:rate=30:duration=40', '-preset', 'ultrafast', str(film)], check=True)
        paso = archivos_motor.Paso(lambda p: (seen.append(p.done), len(seen) > 4 and setattr(p, 'halt', True)))
        with self.assertRaises(archivos_motor.Parado):
            convertir.convert([film], 'movil', paso)
        self.assertEqual([p.name for p in TMP.iterdir() if 'largo' in p.name], ['largo.mp4'])      # ni medio archivo
        paso = archivos_motor.Paso()
        convertir.convert([film], 'gif', paso)
        self.assertEqual(paso.done, paso.total)

    @unittest.skipUnless(shutil.which('soffice') and shutil.which('pdftotext'), 'sin LibreOffice')
    def test_papeles(self):
        note, made = TMP / 'Carta de ñu.txt', []
        note.write_text('Hola desde Ágora')
        convertir.convert([note], 'papel', None, made)
        self.assertEqual(made[0].name, 'Carta de ñu.pdf')
        self.assertIn('Hola desde Ágora', convertir.convert(made, 'texto')[0].read_text())
        old, sheet = TMP / 'vieja.txt', TMP / 'gastos.csv'
        old.write_bytes('Año nuevo'.encode('cp1252'))
        sheet.write_text('Cosa;Precio\nCafé;1,50\n')
        for path, words in ((old, 'Año nuevo'), (sheet, 'Café')):
            text = convertir.convert(convertir.convert([path], 'papel'), 'texto')[0].read_text()
            self.assertIn(words, text)
            self.assertNotIn(';', text)
        pages = convertir.convert([made[0]], 'paginas')[0]
        self.assertTrue(pages.is_dir() and len(list(pages.glob('*.jpg'))) == 1)
        (TMP / 'malo.pdf').write_text('no')
        with self.assertRaises(RuntimeError):
            convertir.convert([TMP / 'malo.pdf'], 'paginas')


class Pesos(unittest.TestCase):
    def test_repetidos(self):
        root = TMP / 'pesos'
        (root / 'node_modules').mkdir(parents=True)
        for n, data in (('a.bin', b'1' * 3000), ('b.bin', b'1' * 3000), ('c.bin', b'2' * 3000), ('node_modules/d.bin', b'1' * 3000), ('.oculto', b'1' * 3000)):
            (root / n).write_bytes(data)
        os.link(root / 'c.bin', root / 'c2.bin')                                   # el mismo archivo con dos nombres
        os.utime(root / 'a.bin', (1, 1))
        found = pesos.scan(root, floor=1000)
        self.assertEqual(found['repes'], [[3000, str(root / 'a.bin'), [str(root / 'b.bin')]]])
        gone = []
        self.assertEqual(pesos.trash([root / 'b.bin', '/etc/hostname'], lambda a, **k: gone.append(a[-1]) or types.SimpleNamespace(returncode=0)), 1)


class Foco(unittest.TestCase):
    def test_fases(self):
        foco.start(25, 5, 'La carta')
        now = time.time()
        self.assertEqual([foco.state(now + m * 60)['fase'] for m in (1, 26, 31)], ['foco', 'pausa', ''])
        foco.stop()
        self.assertEqual((foco.state()['fase'], foco.done(), foco.done()), ('', 1, 2))


if __name__ == '__main__':
    try:
        unittest.main()
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
