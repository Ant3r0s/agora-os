"""El motor de Archivos: nada se pisa, nada se pierde y todo vuelve."""
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path[:0] = [os.environ.get('AGORA', str(Path.home() / '.local/share/nimbo-centro')), str(Path.home() / '.local/share/taller')]
import archivos_motor as A  # noqa: E402
import nimbo_marea as M  # noqa: E402


(Path.home() / '.cache').mkdir(exist_ok=True)              # una casa recién estrenada aún no la tiene


class Motor(unittest.TestCase):
    def setUp(self):
        self.box = tempfile.TemporaryDirectory(dir=Path.home() / '.cache')
        self.old = A.HOME, A.STATE
        A.HOME = Path(self.box.name) / 'casa'
        A.STATE = A.HOME / '.local/state/nimbo/archivos'
        self.d = A.HOME / 'docs'
        self.e = A.HOME / 'otra'
        self.d.mkdir(parents=True)
        self.e.mkdir()
        (self.d / 'a.txt').write_text('uno')

    def tearDown(self):
        A.HOME, A.STATE = self.old
        self.box.cleanup()

    def test_copiar_no_pisa_y_se_deshace(self):
        (self.e / 'a.txt').write_text('otro')
        r = A.carry([self.d / 'a.txt'], self.e)
        self.assertEqual((self.e / 'a.txt').read_text(), 'otro')
        self.assertEqual((self.e / 'a (2).txt').read_text(), 'uno')
        self.assertEqual(r['puestos'], [str(self.e / 'a (2).txt')])
        A.undo()
        self.assertEqual(os.listdir(self.e), ['a.txt'])

    def test_cambiar_guarda_lo_de_antes(self):
        (self.e / 'a.txt').write_text('otro')
        A.carry([self.d / 'a.txt'], self.e, moving=True, policy='cambiar')
        self.assertEqual((self.e / 'a.txt').read_text(), 'uno')
        self.assertFalse((self.d / 'a.txt').exists())
        self.assertEqual(A.undo()[1], [])
        self.assertEqual((self.e / 'a.txt').read_text(), 'otro')
        self.assertEqual((self.d / 'a.txt').read_text(), 'uno')

    def test_juntar_carpetas(self):
        for base, name, text in ((self.d, 'x', '1'), (self.d, 'y', '2'), (self.e, 'x', '3'), (self.e, 'z', '4')):
            (base / 'c').mkdir(exist_ok=True)
            (base / 'c' / name).write_text(text)
        A.carry([self.d / 'c'], self.e, moving=True, policy='saltar')
        self.assertEqual(sorted(os.listdir(self.e / 'c')), ['x', 'y', 'z'])
        self.assertEqual((self.e / 'c/x').read_text(), '3')
        self.assertEqual(os.listdir(self.d / 'c'), ['x'])                    # lo saltado se queda en su sitio
        A.carry([self.d / 'c'], self.e, moving=True, policy='cambiar')
        self.assertEqual((self.e / 'c/x').read_text(), '1')
        self.assertFalse((self.d / 'c').exists())
        self.assertEqual(A.undo()[1], [])
        self.assertEqual(((self.e / 'c/x').read_text(), (self.d / 'c/x').read_text()), ('3', '1'))

    def test_papelera_ida_y_vuelta(self):
        (self.d / 'ñu %20 raro.txt').write_text('z')
        r = A.discard([self.d / 'ñu %20 raro.txt', self.d / 'a.txt'])
        self.assertEqual(r['hechos'], 2)
        self.assertEqual({A.origin(p)[0] for p in A.in_trash()}, {str(self.d / 'ñu %20 raro.txt'), str(self.d / 'a.txt')})
        (self.d / 'a.txt').write_text('nuevo')
        _what, failed = A.undo()
        self.assertEqual(len(failed), 1)                                     # su sitio está ocupado: se dice y no se pisa
        self.assertEqual((self.d / 'a.txt').read_text(), 'nuevo')
        (self.d / 'a.txt').unlink()
        self.assertEqual(A.undo()[1], [])                                    # y se puede volver a intentar
        self.assertEqual((self.d / 'a.txt').read_text(), 'uno')

    def test_tirar_dos_veces_el_mismo_nombre(self):
        A.discard([self.d / 'a.txt'])
        (self.d / 'a.txt').write_text('dos')
        A.discard([self.d / 'a.txt'])
        self.assertEqual(len(A.in_trash()), 2)
        self.assertEqual(Path(A.restore(next(p for p in A.in_trash() if Path(p).read_text() == 'uno'))).read_text(), 'uno')

    def test_protecciones(self):
        for bad in (A.HOME, A.HOME.parent, A.HOME / '.local'):
            self.assertRaises(ValueError, A.trash, bad)
        (self.d / 'c').mkdir()
        self.assertRaises(ValueError, A.carry, [self.d], self.d / 'c')
        self.assertRaises(ValueError, A.purge, self.d / 'a.txt')
        self.assertTrue((self.d / 'a.txt').exists())
        os.symlink(A.HOME, self.d / 'casa')                                  # tirar un enlace no toca a dónde apunta
        A.trash(self.d / 'casa')
        self.assertTrue(self.d.exists())

    def test_nombres(self):
        self.assertRaises(ValueError, A.call_it, self.d / 'a.txt', 'x/y')
        (self.d / 'b.txt').write_text('dos')
        self.assertRaises(ValueError, A.call_it, self.d / 'a.txt', 'b.txt')
        A.call_them([(str(self.d / 'a.txt'), 'b.txt'), (str(self.d / 'b.txt'), 'a.txt')])
        self.assertEqual((self.d / 'a.txt').read_text(), 'dos')
        self.assertEqual(A.undo()[1], [])
        self.assertEqual((self.d / 'a.txt').read_text(), 'uno')
        rows = A.names_for([self.d / 'a.txt', self.d / 'b.txt'], 'Foto {n}')
        self.assertEqual([n for _, n in rows], ['Foto 01.txt', 'Foto 02.txt'])
        self.assertRaises(ValueError, A.call_them, A.names_for([self.d / 'a.txt', self.d / 'b.txt'], 'Igual'))

    def test_parar_no_deja_restos(self):
        (self.d / 'c').mkdir()
        for k in range(5):
            (self.d / 'c' / f'{k}').write_bytes(b'x' * 1000)
        paso = A.Paso()
        n = [0]

        def stop():
            n[0] += 1
            if n[0] > 3:
                raise A.Parado
        paso.check = stop
        self.assertTrue(A.carry([self.d / 'c'], self.e, paso=paso)['parado'])
        self.assertEqual(os.listdir(self.e), [])

    def test_origen_sin_permiso(self):
        (self.d / 'c').mkdir()
        (self.d / 'c/no').write_text('x')
        os.chmod(self.d / 'c/no', 0)
        r = A.carry([self.d / 'c', self.d / 'a.txt'], self.e)
        self.assertEqual((r['hechos'], len(r['fallos'])), (1, 1))
        self.assertIn('permiso', r['fallos'][0])
        self.assertEqual(os.listdir(self.e), ['a.txt'])

    def test_comprimir_y_extraer(self):
        (self.d / 'c').mkdir()
        (self.d / 'c/x').write_text('hola')
        z = A.pack([str(self.d / 'c'), str(self.d / 'a.txt')])
        out = Path(A.unpack(z))
        self.assertEqual((out / 'c/x').read_text(), 'hola')
        import zipfile
        with zipfile.ZipFile(self.e / 'malo.zip', 'w') as f:
            f.writestr('../fuera.txt', 'x')
        try:
            A.unpack(self.e / 'malo.zip')
        except ValueError:
            pass
        self.assertFalse((A.HOME / 'fuera.txt').exists())
        self.assertFalse([n for n in os.listdir(self.e) if n.startswith('.agora')])

    def test_orden_y_tamanos(self):
        self.assertEqual(sorted(['b10', 'B2', 'á1'], key=A.natural), ['á1', 'B2', 'b10'])
        self.assertEqual(A.size(1234567), '1,2 MB')
        self.assertEqual(A.free_name(self.d / 'a.txt').name, 'a (2).txt')


class Marea(unittest.TestCase):
    def setUp(self):
        self.box = tempfile.TemporaryDirectory(dir=Path.home() / '.cache')
        self.old = M.HOME, M.STORE, M.SETTINGS
        M.HOME = Path(self.box.name)
        M.STORE, M.SETTINGS, self.d = M.HOME / 'marea', M.HOME / 'marea.json', M.HOME / 'docs'
        (self.d / 'sub').mkdir(parents=True)
        M.configure(carpetas=[str(self.d)])
        (self.d / 'a.txt').write_text('uno')
        (self.d / 'sub/b.txt').write_text('be')
        (self.d / '.oculto').write_text('no')

    def tearDown(self):
        M.HOME, M.STORE, M.SETTINGS = self.old
        self.box.cleanup()

    def test_ver_y_traer_lo_de_entonces(self):
        T = 1_800_000_000
        self.assertEqual(M.scan(T), 2)
        self.assertEqual(M.scan(T + 600), 0)
        (self.d / 'a.txt').write_text('dos!')
        (self.d / 'sub/b.txt').unlink()
        (self.d / 'c.txt').write_text('ce')
        self.assertEqual(M.scan(T + 1200), 3)
        files, folders = M.then(self.d, T + 700)
        self.assertEqual(([Path(f['path']).name for f in files], folders), (['a.txt'], {'sub': 1}))
        self.assertEqual(Path(files[0]['archivo']).read_text(), 'uno')
        files, folders = M.then(self.d, T + 1300)
        self.assertEqual((sorted(Path(f['path']).name for f in files), folders), (['a.txt', 'c.txt'], {}))
        self.assertEqual(M.changes(self.d, T - 1, T + 2000), [(T + 1200, 2, 1)])
        self.assertEqual({(Path(p).name, k) for p, k, _ in M.what_changed(self.d, T, T + 2000)}, {('a.txt', 'cambiado'), ('c.txt', 'nuevo'), ('b.txt', 'borrado')})
        old = M.versions(self.d / 'a.txt')
        self.assertEqual(len(old), 1)
        beside = Path(M.bring(old[0]))
        self.assertEqual((beside.read_text(), (self.d / 'a.txt').read_text()), ('uno', 'dos!'))
        gone = M.versions(self.d / 'sub/b.txt')
        self.assertEqual(M.bring(gone[0]), str(self.d / 'sub/b.txt'))        # su sitio estaba libre
        self.assertEqual(M.forget(self.d / 'a.txt'), 2)
        self.assertEqual(M.versions(self.d / 'a.txt'), [])

    def test_caduca_y_no_crece_sin_fin(self):
        T = 1_800_000_000
        M.scan(T)
        for k in range(1, 6):
            (self.d / 'a.txt').write_text('x' * 1000 * k)
            M.scan(T + k)
        with M.contextlib.closing(M.connect()) as db:
            M.prune(db, T + 6, 7500)
        self.assertEqual([r['size'] for r in M.versions(self.d / 'a.txt')], [4000, 3000])
        with M.contextlib.closing(M.connect()) as db:
            M.prune(db, T + 40 * 86400)
        self.assertEqual(M.versions(self.d / 'a.txt'), [])
        self.assertEqual(len(M.then(self.d, T + 100)[0]), 1)                 # lo de ahora se queda
        M.configure(carpetas=[])
        with M.contextlib.closing(M.connect()) as db:
            M.prune(db, T + 7)
        self.assertEqual(M.weight(), (0, 0))
        self.assertFalse([p for p in (M.STORE / 'piezas').rglob('*') if p.is_file()])

    def test_carpetas_permitidas(self):
        for bad in (M.HOME, M.HOME / '.config', '/etc'):
            self.assertRaises(ValueError, M.add_root, bad)
        shutil.move(self.d, M.HOME / 'lejos')                                # un disco que no está no es un borrado
        M.scan(1_800_000_000)
        self.assertEqual(M.weight()[0], 0)


if __name__ == '__main__':
    unittest.main()
