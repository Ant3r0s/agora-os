"""El salvapantallas tapa toda la pantalla: tiene que quitarse siempre."""
import re
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

BASE = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(BASE / 'nimbo-centro'), str(BASE / 'taller')]
import dia  # noqa: E402


class Quitarse(unittest.TestCase):
    def back(self):
        with mock.patch.object(dia.os, 'execvp') as run, mock.patch.object(dia, 'settings', lambda: {'activo': True, 'minutos': 3}):
            dia.watch()
        row = run.call_args[0][1]
        return row[row.index('resume') + 1]

    def test_aunque_este_atascado(self):
        for frozen in (False, True):
            with tempfile.TemporaryDirectory() as d:
                code = 'import signal,time\n' + ('signal.signal(15, signal.SIG_IGN)\n' if frozen else '') + 'print(1,flush=True)\ntime.sleep(30)'
                p = subprocess.Popen([sys.executable, '-c', code, 'dia.py'], stdout=subprocess.PIPE)
                p.stdout.readline()
                Path(d, 'nimbo-dia.pid').write_text(f'{p.pid}\n')
                at = time.monotonic()
                subprocess.run(['sh', '-c', self.back()], env={'XDG_RUNTIME_DIR': d, 'PATH': '/usr/bin:/bin'}, timeout=5, check=True)
                self.assertEqual(p.wait(1), -(signal.SIGKILL if frozen else signal.SIGTERM))
                p.stdout.close()
                self.assertLess(time.monotonic() - at, 2)

    def test_no_toca_a_otro(self):
        with tempfile.TemporaryDirectory() as d:
            p = subprocess.Popen(['sleep', '20'])
            Path(d, 'nimbo-dia.pid').write_text(str(p.pid))
            subprocess.run(['sh', '-c', self.back()], env={'XDG_RUNTIME_DIR': d, 'PATH': '/usr/bin:/bin'}, timeout=5, check=True)
            self.assertIsNone(p.poll())
            p.kill()
            p.wait()

    def test_nadie_cierra_gtk_desde_prioridad_alta(self):
        """Gtk.main_quit() llamado desde una fuente PRIORITY_HIGH se queda bloqueado para siempre."""
        for f in (*(BASE / 'nimbo-centro').glob('*.py'), *(BASE / 'taller').glob('*.py')):
            text = f.read_text(errors='ignore')
            if 'Gtk.main_quit' in text and f.name not in ('habitantes.py', 'ojo.py'):      # estos salen luego, desde un reloj normal
                self.assertIsNone(re.search(r'^\s*(?!#).*signal_add\(GLib\.PRIORITY_HIGH', text, re.M), f.name)


if __name__ == '__main__':
    unittest.main()
