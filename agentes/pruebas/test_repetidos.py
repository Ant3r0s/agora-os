"""Una función con el mismo nombre dos veces en una clase borra la primera sin avisar. Así se cayó la cámara de los gestos."""
import ast
import os
import unittest
from pathlib import Path

HERE = [Path(os.environ.get('NIMBO_CENTRO') or Path.home() / '.local/share/nimbo-centro'), Path(__file__).resolve().parents[1]]


class Repetidos(unittest.TestCase):
    def test_nadie_pisa_a_nadie(self):
        bad = []
        for path in [p for folder in HERE for p in sorted(folder.glob('*.py'))]:
            for node in ast.walk(ast.parse(path.read_text(encoding='utf-8'))):
                if isinstance(node, (ast.ClassDef, ast.Module)):
                    seen = {}
                    for f in node.body:
                        if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            if f.name in seen and not any(isinstance(d, ast.Attribute) and d.attr in ('setter', 'getter', 'deleter') for d in f.decorator_list):
                                bad.append(f'{path.name}:{f.lineno} {f.name} (ya estaba en {seen[f.name]})')
                            seen[f.name] = f.lineno
        self.assertEqual(bad, [])


if __name__ == '__main__':
    unittest.main()
