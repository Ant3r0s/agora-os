"""El instalador, en una casa inventada y sin tocar systemd, KWin ni tus archivos."""
import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def tree(home):
    return {str(p.relative_to(home)): p.read_bytes() for p in home.rglob('*') if p.is_file() and '.git' not in p.parts}


class Instalar(unittest.TestCase):
    def setUp(self):
        self.box = tempfile.TemporaryDirectory()
        self.home = Path(self.box.name)
        with mock.patch.dict(os.environ, HOME=str(self.home)):
            sys.modules.pop('instalar', None)
            import instalar
        self.it, self.calls = instalar, []
        real = instalar.do

        def do(*args, quiet=False):
            if str(args[0]) == 'git':
                return real(*args, quiet=quiet)
            self.calls.append(' '.join(Path(str(a)).name if '/' in str(a) else str(a) for a in args))
            return True
        for name, fake in (('do', do), ('wait_for', lambda *_: True), ('check', lambda *_: True)):
            patch = mock.patch.object(instalar, name, fake)
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(self.box.cleanup)

    def run_it(self, job, **more):
        with contextlib.redirect_stdout(io.StringIO()):
            return job(**more)

    def test_ida_y_vuelta_deja_la_casa_igual(self):
        mine = self.home / '.local/share/applications/nimbo-centro.desktop'      # algo que ya estaba con ese nombre
        mine.parent.mkdir(parents=True)
        mine.write_text('lo mío')
        settings = self.home / '.config/nimbo/permisos.json'
        settings.parent.mkdir(parents=True)
        settings.write_text('{}')
        before = tree(self.home)
        self.run_it(self.it.install)
        self.assertNotEqual(mine.read_text(), 'lo mío')
        self.assertTrue((self.home / '.local/share/nimbo-centro/centro.py').is_file())
        self.run_it(self.it.remove)
        after = {k: v for k, v in tree(self.home).items() if not k.startswith('.local/share/nimbo/')}
        self.assertEqual(before, after)

    def test_orden_de_arranque(self):
        self.run_it(self.it.install)
        steps = [next(i for i, c in enumerate(self.calls) if word in c) for word in ('daemon-reload', 'restart taller-agentes', 'propios.py --poner', 'atajos_kde.py', 'concha.py --poner')]
        self.assertEqual(steps, sorted(steps))

    def test_si_no_arranca_kde_se_queda(self):
        with mock.patch.object(self.it, 'wait_for', lambda *_: False), self.assertRaises(SystemExit):
            self.run_it(self.it.install)
        self.assertFalse([c for c in self.calls if 'concha' in c or 'propios' in c])

    def test_no_pisa_una_agora_ajena_ni_cambios_sin_guardar(self):
        other = self.home / '.local/share/taller'
        other.mkdir(parents=True)
        (other / 'suyo.py').write_text('x')
        with self.assertRaises(SystemExit):
            self.run_it(self.it.install)
        self.assertEqual((other / 'suyo.py').read_text(), 'x')
        (other / 'suyo.py').unlink()
        self.run_it(self.it.install)
        change = self.home / '.local/share/nimbo-centro/centro.py'
        change.write_text('mi cambio')
        for job in (self.it.install, self.it.remove):
            with self.assertRaises(SystemExit):
                self.run_it(job)
        self.assertEqual(change.read_text(), 'mi cambio')

    def test_actualizar_quita_lo_viejo_y_guarda_version(self):
        self.run_it(self.it.install)
        place = self.home / '.local/share/taller'
        git = ('git', '-C', str(place), '-c', 'user.name=x', '-c', 'user.email=x@x')
        (place / 'viejo.py').write_text('x')
        subprocess.run([*git, 'add', '-A'], check=True)
        subprocess.run([*git, 'commit', '-qm', 'viejo'], check=True)
        self.run_it(self.it.install)
        self.assertFalse((place / 'viejo.py').exists())
        self.assertFalse(self.it.dirty(place))

    def test_nada_apunta_a_la_carpeta_de_nadie(self):
        files = [*(ROOT / 'piezas').rglob('*'), ROOT / 'probar.sh', *(ROOT / 'escritorio').glob('*.py'), *(ROOT / 'agentes').glob('*')]
        self.assertEqual([str(f) for f in files if f.is_file() and '/home/david' in f.read_text(errors='ignore')], [])
        self.assertTrue(all('@CASA@' not in text for text in self.it.loose().values()))


if __name__ == '__main__':
    unittest.main()
