#!/usr/bin/python3
"""Los atajos de colocar ventanas pasan de KDE a Ágora, que sabe dónde está el marco de vidrio.   --deshacer se los devuelve.

Se reparten en kglobalaccel, como la tecla Windows (tecla_windows.py). Solo se quita la tecla que toma Ágora: si a esa acción le has puesto otra, se queda."""
import json
import sys
from pathlib import Path

from gi.repository import Gio, GLib

from tecla_windows import give, keys

META, CTRL, SHIFT = 0x10000000, 0x04000000, 0x02000000
PRINT, SHOT = 0x01000009, 'org.kde.spectacle.desktop/'
LEFT, UP, RIGHT, DOWN = 0x01000012, 0x01000013, 0x01000014, 0x01000015
FILE = Path.home() / '.config/nimbo/atajos-kde.json'
# (nombre en atajos.js, lo que dice, tecla, las acciones de KWin que la tenían)
ROWS = (('NimboLadoIzquierda', 'Ágora · La ventana, a la izquierda', META | LEFT, ('Window Quick Tile Left',)),
        ('NimboLadoDerecha', 'Ágora · La ventana, a la derecha', META | RIGHT, ('Window Quick Tile Right',)),
        ('NimboLadoArriba', 'Ágora · La ventana, arriba o entera', META | UP, ('Window Quick Tile Top',)),
        ('NimboLadoAbajo', 'Ágora · La ventana, abajo', META | DOWN, ('Window Quick Tile Bottom',)),
        ('NimboEscritorio', 'Ágora · Enseñar el escritorio, y vuelta', META | ord('D'), ('Show Desktop',)),
        ('NimboReparto', 'Ágora · Zonas, desde donde estaba el mosaico', META | ord('T'), ('Edit Tiles',)),
        ('NimboEspacioAntes', 'Ágora · Al espacio anterior', META | CTRL | LEFT, ('Switch One Desktop to the Left',)),
        ('NimboEspacioDespues', 'Ágora · Al espacio siguiente', META | CTRL | RIGHT, ('Switch One Desktop to the Right',)),
        ('NimboCopiado', 'Ágora · Lo que has copiado', META | ord('V'), ('plasmashell/show-on-mouse-pos',)),
        # las capturas: Spectacle tenía estas teclas, también la de Ágora
        ('NimboCaptura', 'Ágora · Capturar una zona', META | SHIFT | ord('S'), (SHOT + '_launch',)),
        ('NimboFoto', 'Ágora · Capturar, con Impr Pant', PRINT, (SHOT + '_launch',)),
        ('NimboFotoZona', 'Ágora · Capturar una zona, con Impr Pant', META | SHIFT | PRINT, (SHOT + 'RectangularRegionScreenShot',)),
        ('NimboFotoToca', 'Ágora · Capturar la ventana que toques', META | CTRL | PRINT, (SHOT + 'WindowUnderCursorScreenShot',)),
        ('NimboFotoPantalla', 'Ágora · Capturar la pantalla entera', SHIFT | PRINT, (SHOT + 'FullScreenScreenShot',)),
        ('NimboFotoVentana', 'Ágora · Capturar la ventana de delante', META | PRINT, (SHOT + 'ActiveWindowScreenShot',)),
        *((f'NimboBarra{n}', f'Ágora · El programa {n} de la barra', META | ord(str(n)), (f'plasmashell/activate task manager entry {n}',)) for n in range(1, 10)))


def theirs(name):
    part, _, action = name.rpartition('/')
    return [part or 'kwin', action, part or 'KWin', action]


def saved():
    try:
        return json.loads(FILE.read_text())
    except (OSError, ValueError):
        return {}


def take(bus):
    was = saved()
    for name, said, key, old in ROWS:
        for action in old:
            have = [k for k in keys(bus, theirs(action)) if k]
            if key in have:
                was.setdefault(action, have)
                give(bus, theirs(action), [k for k in have if k != key])
        mine = ['kwin', name, 'KWin', said]
        if key not in keys(bus, mine):
            give(bus, mine, [key])
    if was:
        FILE.parent.mkdir(parents=True, exist_ok=True)
        FILE.write_text(json.dumps(was))


def back(bus):
    for name, said, _key, _old in ROWS:
        give(bus, ['kwin', name, 'KWin', said], [])
    for action, have in saved().items():
        give(bus, theirs(action), have)
    FILE.unlink(missing_ok=True)


if __name__ == '__main__':
    try:
        (back if '--deshacer' in sys.argv else take)(Gio.bus_get_sync(Gio.BusType.SESSION))
    except GLib.Error as error:
        sys.exit('Atajos: ' + error.message[:200])
