"""Lo que está en marcha, micrófono limpio, código de la wifi, ecualizador y tercera pantalla. Sin pantalla, D-Bus ni sonido."""
import os
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace as N

os.environ['HOME'] = tempfile.mkdtemp()
LIVE = Path(__file__).resolve().parents[2] / 'nimbo-centro'
sys.path[:0] = [str(LIVE), str(LIVE.parent / 'taller')]
import isla_tareas as T  # noqa: E402

# ---- progreso
assert T.size(4_200_000_000) == '4,2 GB' and T.size(999) == '999 B'
assert T.face(252) == '4:12' and T.face(3725) == '1:02:05' and T.lasts(30) == '30 s'
assert T.part('x') is None and T.part(float('nan')) is None and T.part(7) == 1
said = []
bus = N(emit_signal=lambda *a: said.append(a), unregister_object=lambda n: None)
rows = []
book = N(locked=False, add=lambda app, title, body, keys=(), **k: (rows.append((title, body)) or {}, True))
t = T.Tareas.__new__(T.Tareas)
t.isla = N(book=book, bus=bus, app_info=lambda a: None, w=N(queue_draw=lambda: None), wake=lambda: None, full=False, over=None)
t.bus, t.rows, t.paths, t.badges, t.said, t.later, t.wide, t.turned, t.count = bus, {}, {}, {}, '', 1, False, -9, 0
r = t.row('p', 'org.kde.dolphin.desktop', ':1', 'kde', para=True)
t.update(r, {'totalBytes': 100, 'processedBytes': 40, 'descriptionValue1': '/a/b/foto.jpg'})
assert r['parte'] == .4 and r['detalle'] == 'foto.jpg' and r['app'] == 'org.kde.dolphin'
assert not t.shown(), 'lo recién nacido aún no se enseña'
r['nace'] -= 2
assert t.shown() == [r]
t.do('para|p')
assert said[-1][3] == 'cancelRequested' and said[-1][0] == ':1'
t.end(r, 1, 'cancelado')
assert not rows and not t.rows, 'si lo has parado tú, no se avisa'
r = t.row('q', 'x', ':1', 'kde')
t.end(r, 5, '<b>Sin</b> sitio')
assert rows[-1][1] == 'Sin sitio'
t.mine(':2', '{"id": "1", "app": "a", "titulo": "Hola", "total": 10, "hecho": 5}')
t.mine(':9', '{"id": "1", "titulo": "intruso"}')
t.mine(':2', 'no es json')
assert t.rows['a:1']['titulo'] == 'Hola' and t.rows['a:1']['parte'] == .5
t.unity(':3', 'application://chat.desktop', {'count': 4, 'count-visible': True})
t.gone(':2')
t.gone(':3')
assert not t.rows and not t.badges, 'quien se va se lleva lo suyo'
del time

# ---- micrófono limpio
import limpio  # noqa: E402
text = limpio.recipe('mi "micro"')
assert 'target.object = "mi \\"micro\\""' in text and 'noise_suppression = true' in text and text.count('{') == text.count('}')
assert 'target.object' not in limpio.recipe('')
import avisos  # noqa: E402
heard = avisos.mic_users([{'source': 1, 'properties': {'node.name': limpio.EAR}}, {'source': 1, 'properties': {'application.name': 'Zoom'}}], [{'index': 1, 'name': 'm'}])
assert heard == ['Zoom'], heard

# ---- wifi por código
import codigo_qr as qr  # noqa: E402
assert qr.wifi('A;b', 'x:"\\') == 'WIFI:T:WPA;S:A\\;b;P:x\\:\\"\\\\;;' and qr.wifi('Bar', '') == 'WIFI:T:nopass;S:Bar;;'
grid = qr.cells(qr.wifi('Casa', 'secreta123'))
assert len({len(r) for r in grid}) == 1 and len(grid) == len(grid[0]) and grid[0][:8] == [True] * 7 + [False]

# ---- ecualizador
import ecualizador as eq  # noqa: E402
assert eq.chain([0] * 10) == '' and 'volume=-8dB' in eq.chain(eq.WAYS[1][1]) and eq.tidy(None) == [0] * 10 and eq.tidy([99] * 10) == [12] * 10
assert all(len(g) == 10 for _n, g in eq.WAYS)

# ---- tercera pantalla
import tercera  # noqa: E402
assert tercera.fit('Physical size: 1600x2560') == (1920, 1200) and tercera.fit('') == (1280, 800)
was = [{'id': 'A', 'x': 1366, 'y': 0, 'w': 1920, 'h': 1080, 'principal': False}, {'id': 'B', 'x': 0, 'y': 457, 'w': 1366, 'h': 768, 'principal': True}]
now = [{**was[0], 'x': 0}, {**was[1], 'x': 1920, 'principal': False}, {'id': 'C', 'x': 0, 'y': 0, 'w': 1200, 'h': 750, 'principal': True}]
put = []
tercera.equipo = N(places=lambda: now, places_set=lambda rows, main: put.append(({r['id']: (r['x'], r['y']) for r in rows}, main)))
tercera.settle(was, 'C')
assert put == [({'A': (1366, 0), 'B': (0, 457), 'C': (3286, 0)}, 'B')], put
tercera.settle([], 'C')
assert len(put) == 1
print('OK')
