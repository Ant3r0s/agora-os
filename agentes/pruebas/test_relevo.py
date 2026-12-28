"""Lo que Ágora ha tomado del escritorio de KDE: teclas, portapapeles, cierres de golpe, mensajes e imprimir. Sin pantalla ni D-Bus."""
import json
import os
import sys
import time
from pathlib import Path

LIVE = Path(__file__).resolve().parents[2] / 'nimbo-centro'
sys.path[:0] = [str(LIVE), str(LIVE.parent / 'taller')]
import atajos_kde  # noqa: E402
import golpes  # noqa: E402
import isla_niveles as niveles  # noqa: E402
import mensajes_motor as mensajes  # noqa: E402
import portapapeles  # noqa: E402

# ---- volumen y brillo
assert niveles.read('volumeChanged', (60,))['level'] == .6 and niveles.read('volumeChanged', (130, 150))['most'] == 1.5
assert niveles.read('screenBrightnessChanged', (45, 'eDP-1', 'Portátil', 0, (0, 0, 1, 1)))['text'] == 'Portátil'
assert niveles.read('hide', ()) is None and niveles.read('wifiEnabledChanged', (False,))['text'] == 'Wifi: no'
n = niveles.Nivel()
assert not n.alive()
n.hear('volumeChanged', (50,))
born = n.born
n.hear('volumeChanged', (55,))
assert n.alive() and n.born == born, 'con la tecla pulsada no debe volver a nacer'
n.hear('hide', ())
assert not n.alive(time.monotonic() + .3)
assert niveles.xml().count('<method') == len(niveles.SAID)

# ---- portapapeles
assert portapapeles.kind(['text/html', 'text/plain', 'UTF8_STRING']) == 'text/plain;charset=utf-8'
assert portapapeles.kind(['text/uri-list', 'text/plain']) == 'text/uri-list' and portapapeles.kind(['image/png']) == 'image/png' and not portapapeles.kind(['application/x-raro'])
told, gave = [], []
clip = portapapeles.Portapapeles(lambda: told.append(1))
clip.offer = lambda data, what: gave.append(data)
clip.take = lambda: (setattr(clip, 'data', b'hola'), setattr(clip, 'type', 'text/plain;charset=utf-8'))
clip.changed('data')
clip.changed('nil')
assert told and gave == [b'hola'] and clip.text() == 'hola'
clip.changed('sensitive')
clip.changed('nil')
assert gave == [b'hola'] and clip.text() == '' and not clip.data, 'lo secreto ni se guarda ni se devuelve'
clip.changed('data')
clip.changed('clear')
clip.changed('nil')
assert gave == [b'hola'], 'si lo has vaciado tú, no vuelve'

# ---- cierres de golpe
g, heard = golpes.Golpes.__new__(golpes.Golpes), []
g.tell, g.last = lambda *a: heard.append(a), {}
row = lambda **k: json.dumps({'COREDUMP_COMM': 'gimp', 'COREDUMP_UID': str(os.getuid()), 'COREDUMP_USER_UNIT': 'app-org.gimp.GIMP-12.scope', **k})      # noqa: E731
assert g.heard(row(), 1000) and heard == [('org.gimp.GIMP', 'gimp')]
assert not g.heard(row(), 1050) and g.heard(row(), 1200), 'si se cae sin parar, una vez cada dos minutos'
assert not g.heard(row(COREDUMP_UID='0'), 5000) and not g.heard('roto', 5000)
assert not g.heard(row(COREDUMP_COMM='python3', COREDUMP_USER_UNIT='nimbo-x.service'), 9000)

# ---- mensajes
raw = (1, 'Hola', [('+34 600 11 22 33',)], 1700000000000, 1, 0, 7, 9, 1, [])
m = mensajes.read(raw)
assert m['texto'] == 'Hola' and not m['mio'] and not m['leido'] and m['hilo'] == 7 and m['fecha'] == 1700000000
assert mensajes.read((1, 2)) is None and mensajes.digits('+34 600 11 22 33') == mensajes.digits('600112233')
assert mensajes.called(['+34600112233', 'BANCO'], {'600112233': 'Lucía'}) == 'Lucía, BANCO'

# ---- atajos: cada tecla, una vez, y cada nombre existe en atajos.js
script = (LIVE / 'atajos.js').read_text()
every = [k for r in atajos_kde.ROWS for k in atajos_kde.many(r[2])]
assert len(set(every)) == len(every) and all(f"'{r[0]}'" in script for r in atajos_kde.ROWS if 'Barra' not in r[0]) and "'NimboBarra'+n" in script

# ---- imprimir
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import imprimir  # noqa: E402
assert imprimir.pages(' 1-3, 5 ') == '1-3,5' and imprimir.pages('') == '' and imprimir.pages('3-1') is None and imprimir.pages('a;rm') is None
line = imprimir.order('-raro.pdf', 'Casa', 200, '1-2', True, True)
assert line[line.index('-n') + 1] == '99' and line[-2:] == ['--', '-raro.pdf'] and 'sides=two-sided-long-edge' in line
print('relevo: bien')
