"""El selector de capturas de vidrio y quién se queda con las teclas. Sin pantalla."""
import os
import sys
import tempfile
from pathlib import Path

os.environ['HOME'] = tempfile.mkdtemp()
LIVE = Path(__file__).resolve().parents[2] / 'nimbo-centro'
sys.path[:0] = [str(LIVE), str(LIVE.parent / 'taller')]
import recorte  # noqa: E402

assert recorte.tidy((50, 80), (10, 20), 100, 100) == (10, 20, 40, 60)
assert recorte.tidy((-5, 20), (300, 90), 100, 80) == (0, 20, 100, 60)
rows = [[0, 0, 100, 100], [40, 40, 100, 100]]
assert recorte.under(rows, 50, 50) == rows[1] and recorte.under(rows, 5, 5) == rows[0] and recorte.under(rows, 500, 5) is None

import atajos_kde  # noqa: E402
asked, held = {}, {'org.kde.spectacle.desktop/_launch': [301989971, 16777225]}
atajos_kde.keys = lambda bus, a: held.get(a[0] + '/' + a[1], [])
atajos_kde.give = lambda bus, a, k: held.__setitem__(a[0] + '/' + a[1], list(k))
atajos_kde.take(None)
assert held['org.kde.spectacle.desktop/_launch'] == [] and held['kwin/NimboCaptura'] == [301989971] and held['kwin/NimboFoto'] == [16777225]
atajos_kde.back(None)
assert held['org.kde.spectacle.desktop/_launch'] == [301989971, 16777225] and held['kwin/NimboFoto'] == []
code = (LIVE / 'atajos.js').read_text()
assert all(f"registerShortcut('{name}'" in code for name, *_ in atajos_kde.ROWS if 'Barra' not in name), 'cada tecla, con quien la atiende'

import propios  # noqa: E402
propios.on = lambda: True
assert propios.ours({'id': 'x', 'argv': ['spectacle']})['id'] == 'org.nimbo.Capturas.desktop'
propios.HOME = Path(os.environ['HOME'])
place = propios.HOME / '.local/share/applications/org.kde.spectacle.desktop'
place.parent.mkdir(parents=True)
place.write_text('[Desktop Entry]\nExec=/usr/bin/spectacle\n')
propios.shade("org.kde.spectacle", True)
propios.shade("org.kde.spectacle", True)
assert place.read_text().count('NoDisplay=true') == 1 and 'Exec=/usr/bin/spectacle' in place.read_text()
propios.shade("org.kde.spectacle", False)
assert place.read_text() == '[Desktop Entry]\nExec=/usr/bin/spectacle\n'
print('OK')
