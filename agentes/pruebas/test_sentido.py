"""Buscar por lo que recuerdas: qué se lee, qué no, y qué se encuentra. Con papeles inventados; el modelo de verdad, solo si está descargado."""
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path[:0] = [str(Path.home() / '.local/share/taller'), str(Path.home() / '.local/share/nimbo-centro')]
import numpy as np                      # noqa: E402
import sentido as s                     # noqa: E402

PAPERS = {'scan_0043.txt': 'Póliza número 88213. Tomador del vehículo Seat León. Cobertura a terceros ampliado con lunas y robo.',
          'doc_final_v3.txt': 'Contrato de arrendamiento de vivienda. La arrendataria abonará 850 euros mensuales y una fianza de dos mensualidades.',
          'x1.md': 'Sofreír la cebolla, añadir el arroz bomba, el caldo de pescado y el azafrán. Reposar cinco minutos tapado.',
          'gato.txt': 'Vacuna trivalente felina administrada. Próxima dosis en doce meses. Clínica El Roble.'}


class Falso:
    """Un modelo de mentira: cuenta letras."""
    calls = 0

    def place(self, texts):
        self.calls += 1
        got = np.array([[t.lower().count(c) + .01 for c in 'abcdefghijklmnopqrstuvwxyz'] for t in texts], np.float32)
        return got / np.linalg.norm(got, axis=1, keepdims=True)

    def stop(self):
        pass


class Sentido(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.home = Path(d.name)
        self.docs = self.home / 'Documentos'
        self.docs.mkdir()
        for name, value in (('BOOK', self.home / 'b/s.db'), ('CONF', self.home / 'c.json'), ('folders', lambda: [self.docs])):
            p = mock.patch.object(s, name, value)
            p.start()
            self.addCleanup(p.stop)
        for name, text in PAPERS.items():
            (self.docs / name).write_text(text)

    def source(self):
        for path, at, big in s.paths():
            yield 'archivo', path, os.path.basename(path), at, f'{at}/{big}', lambda p=path: s.read(p)

    def test_que_no_se_lee(self):
        (self.docs / 'mis contraseñas.txt').write_text('x' * 90)
        (self.docs / '.oculto.txt').write_text('x' * 90)
        code = self.docs / 'proyecto/.git'
        code.mkdir(parents=True)
        (code.parent / 'leeme.md').write_text('x' * 90)
        (self.docs / 'claves').mkdir()
        (self.docs / 'claves/banco.txt').write_text('x' * 90)
        (self.docs / 'enlace.txt').symlink_to('/etc/passwd')
        self.assertEqual({os.path.basename(p) for p, *_ in s.paths()}, set(PAPERS))

    def test_repaso(self):
        model = Falso()
        self.assertEqual(s.tidy(9, source=self.source, model=model), (4, 0))
        self.assertEqual(s.BOOK.stat().st_mode & 0o77, 0)
        self.assertEqual(s.tidy(9, source=self.source, model=model), (0, 0))         # lo leído no se vuelve a leer
        (self.docs / 'gato.txt').unlink()
        s.tidy(9, source=self.source, model=model)
        self.assertEqual(s.count(), 3)
        self.assertEqual(s.tidy(9, stop=lambda: True, source=self.source, model=model), (0, 0))

    def test_vacio_no_insiste(self):
        (self.docs / 'nada.txt').write_text(' ')
        model = Falso()
        s.tidy(9, source=self.source, model=model)
        self.assertEqual(s.count(), 4)
        n = model.calls
        s.tidy(9, source=self.source, model=model)
        self.assertEqual(model.calls, n)

    def test_trozos(self):
        parts = s.cut('Una frase cualquiera que se repite. ' * 400)
        self.assertEqual(len(parts), s.PIECES)
        self.assertTrue(all(len(p) <= s.PIECE for p in parts))
        self.assertEqual(s.cut('corto'), [])

    def test_olvidar(self):
        s.tidy(9, source=self.source, model=Falso())
        s.forget_all()
        self.assertFalse(s.BOOK.exists())
        self.assertEqual(s.count(), 0)

    @unittest.skipUnless((Path('/home') / os.environ.get('USER', 'x') / '.local/share/nimbo/modelos/buscar').is_dir() and shutil.which('llama-server'), 'sin el modelo')
    def test_de_verdad(self):
        with mock.patch.object(s.modelos, 'HOME', Path('/home') / os.environ['USER'] / '.local/share/nimbo/modelos'):
            s.tidy(30, source=self.source)
            index = s.Indice()
            self.addCleanup(index.model.stop)
            for ask, name in (('aquel papel del seguro del coche', 'scan_0043.txt'), ('el alquiler del piso', 'doc_final_v3.txt'), ('cómo se hacía la paella', 'x1.md'), ('lo del veterinario', 'gato.txt')):
                self.assertEqual(index.search(ask)[0]['titulo'], name, ask)


if __name__ == '__main__':
    unittest.main()
