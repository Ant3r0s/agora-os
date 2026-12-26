"""La red de la terminal: qué entiende de una orden, qué guarda y si lo devuelve igual. Todo en una casa falsa."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path.home() / '.local/share/taller'))
import nimbo_red as red


class Red(unittest.TestCase):
    def setUp(self):
        base = Path.home() / '.cache'
        base.mkdir(exist_ok=True)
        self.dir = tempfile.TemporaryDirectory(dir=base)
        self.addCleanup(self.dir.cleanup)
        self.home = Path(self.dir.name).resolve()
        for name, value in (('HOME', self.home), ('STORE', self.home / '.red'), ('CONF', self.home / 'red.json')):
            p = mock.patch.object(red, name, value)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.dict(os.environ, {'HOME': str(self.home)})
        p.start()
        self.addCleanup(p.stop)
        self.w = self.home / 'w'
        (self.w / 'fotos/dentro').mkdir(parents=True)
        for n, t in (('a.txt', 'uno'), ('b.txt', 'dos'), ('con espacio.txt', 'tres'), ('fotos/1.jpg', 'x' * 5000), ('fotos/dentro/2.jpg', 'y')):
            (self.w / n).write_text(t)

    def names(self, order):
        keep, fresh, why = red.targets(order, str(self.w))
        return sorted(os.path.relpath(k, self.w) for k in keep), sorted(os.path.relpath(k, self.w) for k in fresh), why

    def run_it(self, order):
        note = red.before(order, str(self.w), 7)
        subprocess.run(['bash', '-c', order], cwd=self.w, check=True, env={**os.environ, 'HOME': str(self.home)})
        return note

    def state(self):
        return {str(p.relative_to(self.w)): (os.readlink(p) if p.is_symlink() else p.read_text() if p.is_file() else None) for p in sorted(self.w.rglob('*'))}

    def test_lo_que_entiende(self):
        for order, keep in (('rm a.txt', ['a.txt']), ('rm -rf -- fotos "con espacio.txt"', ['con espacio.txt', 'fotos']), ('rm *.txt', ['a.txt', 'b.txt', 'con espacio.txt']), ('ls; cd fotos && rm 1.jpg', ['fotos/1.jpg']), ('echo hola > a.txt', ['a.txt']),
                            ('echo hola >> a.txt', []), ('cat a.txt 2>/dev/null', []), ('make 2>&1 | tee b.txt', ['b.txt']), ("sed -i 's/a/b/' a.txt", ['a.txt']), ("sed -i -e 's/a/b/' a.txt b.txt", ['a.txt', 'b.txt']), ("sed 's/a/b/' a.txt", []),
                            ('find . -name "*.jpg" -delete', ['.']), ('truncate -s 0 a.txt', ['a.txt']), ('cp a.txt b.txt', ['b.txt']), ('rm {a,b}.txt', ['a.txt', 'b.txt']), ('ls -la', []), ('echo "rm a.txt"', []), ('grep rm a.txt', []), ('dd if=a.txt of=b.txt', ['b.txt']),
                            ('FOO=1 command rm a.txt', ['a.txt']), ('\\rm a.txt', ['a.txt'])):
            with self.subTest(order):
                self.assertEqual(self.names(order)[0], keep)

    def test_lo_que_no_promete(self):
        for order in ('rm $(cat lista)', 'sudo rm -rf fotos', 'rsync -a --delete fotos/ otro:/copia', 'shred a.txt'):
            with self.subTest(order):
                self.assertTrue(red.before(order, str(self.w))['por'])
        self.assertIn('fuera', red.before('rm /etc/hostname', str(self.w))['por'])
        self.assertIn('entera', red.before('rm -rf ~', str(self.w))['por'])
        self.assertIsNone(red.before('ls', str(self.w)))

    def test_nunca_ejecuta(self):
        red.before('rm `touch malo` $(touch peor) a.txt; touch otro', str(self.w))
        self.assertFalse(any((self.w / n).exists() for n in ('malo', 'peor', 'otro')))

    def test_ida_y_vuelta(self):
        os.symlink('a.txt', self.w / 'enlace')
        was = self.state()
        for order in ('rm -rf fotos', 'rm *.txt', 'rm enlace', 'mv a.txt b.txt', 'mv a.txt fotos/', 'mv fotos otras', 'mv a.txt nuevo.txt', "sed -i 's/uno/OTRO/' a.txt", 'echo x > a.txt', 'cp b.txt a.txt', 'find fotos -type f -delete', 'rm -r fotos; mkdir fotos; echo z > fotos/z'):
            with self.subTest(order):
                note = self.run_it(order)
                self.assertNotEqual(self.state(), was)
                self.assertTrue(red.tell(note))
                red.undo(note['id'])
                self.assertEqual(self.state(), was)

    def test_lo_de_ahora_no_se_pierde(self):
        note = self.run_it('rm a.txt')
        (self.w / 'a.txt').write_text('escrito después')
        red.undo(note['id'])
        self.assertEqual((self.w / 'a.txt').read_text(), 'uno')
        self.assertIn('escrito después', [p.read_text() for p in red.STORE.rglob('*a.txt') if p.is_file()])

    def test_git(self):
        git = lambda *a: subprocess.run(['git', '-c', 'user.name=x', '-c', 'user.email=x@x', *a], cwd=self.w, check=True, capture_output=True)
        git('init')
        git('add', '-A')
        git('commit', '-m', 'x')
        (self.w / 'a.txt').write_text('sin guardar')
        note = self.run_it('git checkout -- a.txt')
        self.assertEqual((self.w / 'a.txt').read_text(), 'uno')
        red.undo(note['id'])
        self.assertEqual((self.w / 'a.txt').read_text(), 'sin guardar')

    def test_limites_y_limpieza(self):
        with mock.patch.object(red, 'FILES', 1):
            self.assertIn('grande', red.before('rm -rf fotos', str(self.w))['por'])
        self.assertEqual([p.name for p in red.STORE.glob('*')] if red.STORE.exists() else [], [])
        note = self.run_it('rm a.txt')
        self.assertEqual(oct(red.STORE.stat().st_mode & 0o77), '0o0')
        self.assertEqual(red.last(7, 0)['id'], note['id'])
        self.assertIsNone(red.last(8, 0))
        with mock.patch.object(red, 'DAYS', 0):
            red.tidy()
        self.assertEqual(red.notes(), [])
        red.configure(False)
        self.assertIsNone(red.before('rm b.txt', str(self.w)))


if __name__ == '__main__':
    unittest.main()
