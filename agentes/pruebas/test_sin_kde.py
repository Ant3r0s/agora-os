"""Lo que aún abría KDE: teclas, grabar la pantalla, los ajustes raros y los lanzadores repetidos. Sin pantalla."""
import os
import sys
import tempfile
from pathlib import Path

HOME = Path(os.environ.setdefault('AGORA_CASA', os.environ['HOME']))
os.environ['HOME'] = tempfile.mkdtemp()
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
LIVE = Path(__file__).resolve().parents[2] / 'nimbo-centro'
sys.path[:0] = [str(LIVE), str(LIVE.parent / 'taller')]
import atajos_kde  # noqa: E402

# ---- teclas: cada una pasa a Ágora, las sueltas se liberan y todo vuelve
F12, META, W = 0x01000030 + 11, 0x10000000, ord('W')
start = {'kwin/Overview': [META | W], 'yakuake/toggle-window-state': [F12], 'org.kde.krunner.desktop/_launch': [0x08000020, 0x01000092, 0x09000031], 'kwin/Switch to Desktop 1': [7, 8], 'plasmashell/next activity': [META | 65, 99], 'kwin/NimboVentanas': [META | W]}
held = {k: list(v) for k, v in start.items()}
atajos_kde.keys = lambda bus, a: held.get(a[0] + '/' + a[1], [])
atajos_kde.give = lambda bus, a, k: held.__setitem__(a[0] + '/' + a[1], list(k))
atajos_kde.owners = lambda bus, key: [([*k.split('/', 1), '', ''], k) for k, v in held.items() if key in v]
atajos_kde.take(None)
assert held['kwin/Overview'] == [] and held['kwin/NimboBaja'] == [F12] and held['yakuake/toggle-window-state'] == [] and held['kwin/Switch to Desktop 1'] == []
assert set(held['kwin/NimboPregunta']) == {0x08000020, 0x01000092, 0x09000031} and held['plasmashell/next activity'] == [99], 'si le pusiste otra, se queda'
atajos_kde.change(None, ['kwin', 'NimboBaja', '', ''], META | W)
assert held['kwin/NimboBaja'] == [META | W] and held['kwin/NimboVentanas'] == []
atajos_kde.take(None)
assert held['kwin/NimboBaja'] == [META | W] and held['kwin/NimboVentanas'] == [], 'lo que cambias tú manda sobre el reparto'
atajos_kde.back(None)
assert all(held[k] == v for k, v in start.items()), {k: held[k] for k in start}

# ---- grabar: qué trozo de qué pantalla, y medidas pares
import grabar  # noqa: E402
rooms = [(1366, 0, 1920, 1080), (0, 457, 1366, 768)]
assert grabar.within((100, 500, 400, 300), rooms) == (1, (100, 43, 400, 300))
assert grabar.within((1300, 500, 400, 300), rooms) == (0, (0, 500, 334, 300)), 'a caballo: la pantalla donde hay más'
assert grabar.within((9000, 0, 5, 5), rooms) is None
assert grabar.crop((101, 43, 401, 301), rooms[1], 1366, 768) == {'left': 101, 'top': 43, 'right': 1366 - 101 - 400, 'bottom': 768 - 43 - 300}
twice = grabar.crop((10, 10, 100, 50), (0, 0, 960, 540), 1920, 1080)
assert twice == {'left': 20, 'top': 20, 'right': 1700, 'bottom': 960}, 'con la pantalla ampliada, puntos de verdad'
assert grabar.lasted(5) == '0:05' and grabar.lasted(3725) == '1:02:05'
assert grabar.choices() == {'sonido': True, 'micro': False, 'permiso': ''} and grabar.choices(micro=True)['micro'] and grabar.choices()['micro'], 'el micrófono, solo si lo pides'
for said in ({'sonido': True, 'micro': True}, {'sonido': False, 'micro': False}):
    one = object.__new__(grabar.Grabar)
    one.want, one.fd, one.node = said, 5, 7
    assert ('DEFAULT_SOURCE' in one.text('x264enc')) == said['micro'] and ('audiomixer' in one.text('x264enc')) == any(said.values())

# ---- ajustes: todo tiene sitio en Ágora salvo la pantalla de entrada
import ajustes_partes  # noqa: E402
import ajustes_resto  # noqa: E402
import control_pc  # noqa: E402
import propios  # noqa: E402
assert {r['id'] for r in control_pc.rest()} <= {'kcm_sddm'}, [r['id'] for r in control_pc.rest()]
assert set(propios.KCM.values()) <= {p[0] for p in ajustes_partes.PARTS} and not set(propios.KCM) & propios.GONE
try:
    ajustes_resto.folder_set('PICTURES', os.environ['HOME'])
    raise SystemExit('la carpeta personal no vale')
except ValueError:
    pass

# ---- la wifi de empresa: con servidor se comprueba el certificado, y la contraseña no va en ninguna orden
import ajustes_motor  # noqa: E402
seen = []
ajustes_motor._wifi_new = lambda name, lock: seen.append((name, {k: {a: b.unpack() for a, b in v.items()} for k, v in lock.items()}))
ajustes_motor.wifi_company('Uni', 'ana', 'secreta', 'uni.es')
ajustes_motor.wifi_company('Uni', 'ana', 'secreta', '', 'ttls')
assert seen[0][1]['802-1x'] == {'eap': ['peap'], 'identity': 'ana', 'password': 'secreta', 'phase2-auth': 'mschapv2', 'system-ca-certs': True, 'domain-suffix-match': 'uni.es'}
assert seen[1][1]['802-1x']['phase2-auth'] == 'pap' and 'system-ca-certs' not in seen[1][1]['802-1x'] and seen[0][1]['802-11-wireless-security'] == {'key-mgmt': 'wpa-eap'}

# ---- teclas dichas
from PyQt6.QtWidgets import QApplication  # noqa: E402
app = QApplication.instance() or QApplication([])
import ajustes_mas  # noqa: E402
assert ajustes_mas.spoken(F12) == 'F12' and ajustes_mas.spoken(META | 0x02000000 | ord('S')) in ('Meta + Mayús + S', 'Mayús + Meta + S') and ajustes_mas.spoken(META | ord('+')) == 'Meta + ＋'

# ---- los repetidos: fuera del menú y Yakuake sin arrancar, y vuelta exacta
propios.HOME = Path(os.environ['HOME'])
apps, auto = propios.HOME / '.local/share/applications', propios.HOME / '.config/autostart/yakuake.desktop'
apps.mkdir(parents=True)
auto.parent.mkdir(parents=True)
auto.write_text('[Desktop Entry]\nExec=yakuake\n')
(apps / 'org.kde.dolphin.desktop').write_text('[Desktop Entry]\nName = Dolphin\nExec=dolphin\n')
propios.twice(True)
propios.twice(True)
assert auto.read_text().count('Hidden=true') == 1 and (apps / 'org.kde.dolphin.desktop').read_text().count('NoDisplay=true') == 1
assert not {'org.kde.kdenlive', 'org.kde.krita', 'org.kde.krfb.virtualmonitor'} & set(propios.TWICE), 'los programas de verdad, y la pieza de la tableta, no se esconden'
half = propios.HOME / '.local/share/applications/prueba.desktop'
half.parent.mkdir(parents=True, exist_ok=True)
half.write_text('[Desktop Entry]\nName=X\nNoDisplay = false\n')
propios.shade('prueba', True)
assert half.read_text().count('NoDisplay') == 1 and 'NoDisplay=true' in half.read_text(), 'un «false» de más abajo no lo vuelve a enseñar'
propios.shade('prueba', False)
assert 'NoDisplay' not in half.read_text()
assert {'org.kde.discover', 'org.kde.krfb'} <= set(propios.TWICE), 'la Tienda es de Ágora'
propios.twice(False)
assert auto.read_text() == '[Desktop Entry]\nExec=yakuake\n' and (apps / 'org.kde.dolphin.desktop').read_text() == '[Desktop Entry]\nName = Dolphin\nExec=dolphin\n'

# ---- emparejar un móvil desde Ágora
import azul  # noqa: E402
assert azul.new_phones() == [] or isinstance(azul.new_phones(), list)
print('OK')
