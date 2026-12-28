"""Cada versión de una pieza de KWin va en su propia carpeta: KWin no relee un .qml con el mismo nombre."""
import hashlib
import os
import sys
import tempfile
from pathlib import Path

os.environ['XDG_RUNTIME_DIR'] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import workspace  # noqa: E402

piece, asked, loaded = Path(tempfile.mkdtemp()) / 'una.qml', [], [False]


class Said:
    returncode = 0

    def __init__(self, out):
        self.stdout = out


def scripting(method, *args, **_):
    if method == 'unloadScript':
        loaded[0] = False
    return Said(str(loaded[0]).lower())


workspace._scripting = scripting
workspace._start = lambda file, name, how: (asked.append((file, how)), loaded.__setitem__(0, True))
for text in ('uno', 'uno', 'dos', 'uno'):
    piece.write_text(text)
    workspace.register('una', piece, declarative=True)
    assert Path(asked[-1][0]).read_text() == text and asked[-1][1] == 'loadDeclarativeScript'
paths = [a[0] for a in asked]
assert len(paths) == 3 and paths[0] == paths[2] and len({Path(p).parent for p in paths[:2]}) == 2, paths
assert hashlib.sha256(b'uno').hexdigest().startswith(Path(paths[0]).parent.name)
assert len(list(Path(paths[0]).parents[1].iterdir())) == 1, 'las versiones de antes se recogen'
workspace.register('dos', piece)
assert asked[-1] == (str(piece), 'loadScript'), 'los guiones .js KWin sí los relee'
print('OK')
