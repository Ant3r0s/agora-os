"""La tienda: no instala lo que rompería el sistema ni quita lo que usa Ágora. Sin instalar nada: el que instala es de mentira."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

LIVE = Path.home() / '.local/share/nimbo-centro'
sys.path[:0] = [str(LIVE), str(Path(__file__).resolve().parents[1])]
import tienda_motor as m  # noqa: E402


def row(pkg, put=''):
    return {'id': pkg, 'app': pkg, 'nombre': pkg, 'dice': '', 'ramas': set(), 'de': {'sistema': pkg}, 'icono': '', 'puesto': put}


class Ensayar(unittest.TestCase):
    def test_no_mezcla_versiones(self):
        def out(*a, **_k):
            return 'nuevo\t2\t100\nglibc\t9\t50\n' if '-Sp' in a else ''
        with mock.patch.object(m, 'out', out), mock.patch.object(m, 'said', lambda *a, **k: 'glibc 8\n' if a[1] == '-Q' else ''):
            with self.assertRaises(m.No) as no:
                m.plan(row('nuevo'), 'sistema')
        self.assertEqual(no.exception.go, 'actualizar')

    def test_choque(self):
        said = lambda *a, **k: 'viejo 1\n' if a[1] == '-Q' else 'Conflicts With  : viejo\n'  # noqa: E731
        with mock.patch.object(m, 'out', lambda *a, **k: 'nuevo\t2\t100\n'), mock.patch.object(m, 'said', said):
            with self.assertRaisesRegex(m.No, 'viejo'):
                m.plan(row('nuevo'), 'sistema')

    def test_nombres_raros(self):
        for bad in ('--root=/x', 'a b', 'a;b', '', '-S', '../x'):
            with self.assertRaises(m.No):
                m.plan(row(bad), 'sistema')

    def test_suelo_de_agora(self):
        for name in ('kwin', 'plasma-workspace', 'systemd', 'linux-cachyos', 'python-pyqt6', 'krfb', 'spectacle', 'kdeconnect', 'networkmanager', 'polkit-kde-agent', 'pipewire-pulse', 'qt6-webengine', 'sddm'):
            with self.assertRaises(m.No, msg=name):
                m.plan_out(row(name, 'sistema'))
        for name in ('krita', 'steam', 'gimp', 'plasmoide'):
            self.assertFalse(m.floor(name), name)

    def test_no_arrastra_lo_de_agora(self):
        with mock.patch.object(m, 'out', lambda *a, **k: 'cosa\t10\npoppler-glib\t5\nsuelta\t7\n'), mock.patch.object(m, 'needs', lambda: {'poppler-glib'}):
            way = m.plan_out(row('cosa', 'sistema'))
        self.assertEqual((way['orden'], way['con'], way['libera']), ('-R', [], 10))
        with mock.patch.object(m, 'out', lambda *a, **k: 'cosa\t10\nsuelta\t7\n'), mock.patch.object(m, 'needs', set):
            self.assertEqual(m.plan_out(row('cosa', 'sistema'))['orden'], '-Rs')

    def test_sabe_lo_que_usa(self):
        self.assertTrue({'python-pyqt6', 'gtk-layer-shell', 'python-gobject', 'libnotify'} <= m.needs())


class Hacer(unittest.TestCase):
    def go(self, script):
        with tempfile.TemporaryDirectory() as d:
            fake = Path(d) / 'pk'
            fake.write_text('#!/bin/sh\n' + script)
            fake.chmod(0o700)
            got = []
            with mock.patch.object(m, 'STATE', Path(d)), mock.patch.dict(os.environ, {'PATH': d + ':' + os.environ['PATH']}):
                Path(d, 'systemd-inhibit').write_text('#!/bin/sh\nwhile [ "${1#--}" != "$1" ]; do shift; done\nexec "$@"\n')
                Path(d, 'systemd-inhibit').chmod(0o700)
                m.run_pacman(['-S', '--', 'x'], ['a', 'b'], lambda part, what: got.append((round(part, 2), what)), (str(fake),))
            return got

    def test_avance(self):
        got = self.go('echo " a-1 downloading..."; sleep .5; echo " b-1 downloading..."; sleep .5; echo "installing a..."; sleep .5; echo "installing b..."\nsleep .5\n')
        self.assertEqual([w for _p, w in got][0], 'Esperando tu permiso')
        self.assertIn('Descargando', [w for _p, w in got])
        self.assertEqual(got[-1][1], 'Colocándolo')
        self.assertEqual([p for p, _w in got], sorted(p for p, _w in got))

    def test_fallos_en_cristiano(self):
        for script, said in (('exit 126', 'contraseña'), ('echo "error: failed retrieving file x : 404"; exit 1', 'al día'), ('echo "error: unable to lock database"; exit 1', 'Otro programa'), ('echo "error: x: signature is invalid"; exit 1', 'firma')):
            with self.assertRaisesRegex(m.No, said):
                self.go(script + '\n')


class Enlaces(unittest.TestCase):
    def test_solo_flathub(self):
        cat = m.Catalogo()
        cat.by = {'org.uno.app': row('uno')}
        cat.rows = list(cat.by.values())
        self.assertIsNotNone(m.asked('appstream:org.uno.App', cat))
        self.assertIsNotNone(m.asked('appstream://org.uno.App.desktop', cat))
        with tempfile.TemporaryDirectory() as d:
            for url, ok in (('https://dl.flathub.org/repo/', True), ('https://otro.sitio/repo/', False)):
                path = Path(d) / 'x.flatpakref'
                path.write_text(f'[Flatpak Ref]\nName=org.uno.App\nUrl={url}\n')
                self.assertEqual(m.asked(str(path), cat) is not None, ok)

    def test_permisos_en_cristiano(self):
        self.assertEqual(m.allowed('[Context]\nshared=network;ipc;\nfilesystems=host;\ndevices=all;\n[X]\n'), ['tus archivos', 'internet', 'cámara y aparatos conectados'])
        self.assertEqual(m.allowed('[Context]\nfilesystems=home:ro;\n'), ['tus archivos, solo leerlos'])
        self.assertEqual(m.allowed('[Application]\n'), [])


if __name__ == '__main__':
    unittest.main()
