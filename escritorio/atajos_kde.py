#!/usr/bin/python3
"""Los atajos de colocar ventanas pasan de KDE a Ágora, que sabe dónde está el marco de vidrio.   --deshacer se los devuelve.

Se reparten en kglobalaccel, como la tecla Windows (tecla_windows.py). Solo se quita la tecla que toma Ágora: si a esa acción le has puesto otra, se queda."""
import json
import sys
from pathlib import Path

from gi.repository import Gio, GLib

from tecla_windows import give, keys

META, CTRL, SHIFT, ALT = 0x10000000, 0x04000000, 0x02000000, 0x08000000
PRINT, SHOT = 0x01000009, 'org.kde.spectacle.desktop/'
ESC, F1, SEARCH, TOOLS, SCREENS = 0x01000000, 0x01000030, 0x01000092, 0x010000f1, 0x010000d1
LEFT, UP, RIGHT, DOWN = 0x01000012, 0x01000013, 0x01000014, 0x01000015
FILE = Path.home() / '.config/nimbo/atajos-kde.json'
# (nombre en atajos.js, lo que dice, tecla o teclas, las acciones que las tenían)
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
        # lo que abría una ventana de KDE, o compartía la tecla con ella
        ('NimboVentanas', 'Nimbo · Ventanas abiertas', META | ord('W'), ('Overview',)),
        ('NimboAplicaciones', 'Nimbo · Aplicaciones', (META | ord('A'), ALT | F1), ('plasmashell/next activity', 'plasmashell/activate application launcher')),
        ('NimboEspacios', 'Nimbo · Espacios de aplicaciones', (META | ord('E'), META | ord('G')), ('org.kde.dolphin.desktop/_launch', 'Grid View')),
        ('NimboRescate', 'Nimbo · Rescate: apartar Nimbo y recuperar las ventanas', META | SHIFT | ESC, ('disableInputCapture',)),
        ('NimboPregunta', 'Ágora · Buscar y hacer, desde donde estaba KRunner', (ALT | ord(' '), SEARCH, ALT | F1 + 1), ('org.kde.krunner.desktop/_launch',)),
        ('NimboTerminal', 'Ágora · Terminal', CTRL | ALT | ord('T'), ('org.kde.konsole.desktop/_launch',)),
        ('NimboBaja', 'Ágora · La terminal que baja', F1 + 11, ('yakuake/toggle-window-state',)),
        ('NimboMonitor', 'Ágora · Monitor', META | ESC, ('org.kde.plasma-systemmonitor.desktop/_launch',)),
        ('NimboAjustes', 'Ágora · Ajustes', (META | ord('I'), TOOLS), ('systemsettings.desktop/_launch',)),
        ('NimboPantallas', 'Ágora · Pantallas', (META | ord('P'), SCREENS), ('org.kde.kscreen.desktop/ShowOSD',)),
        ('NimboEmojis', 'Ágora · Emojis', (META | ord('.'), META | CTRL | ALT | SHIFT | ord(' ')), ('org.kde.plasma.emojier.desktop/_launch',)),
        ('NimboMenu', 'Ágora · El menú de la ventana', ALT | F1 + 2, ('Window Operations Menu',)),
        ('NimboGrabar', 'Ágora · Grabar una zona, y parar', (META | ord('R'), META | SHIFT | ord('R')), (SHOT + 'RecordRegion',)),
        ('NimboGrabarPantalla', 'Ágora · Grabar la pantalla, y parar', META | ALT | ord('R'), (SHOT + 'RecordScreen',)),
        ('NimboGrabarVentana', 'Ágora · Grabar la ventana de delante, y parar', META | CTRL | ord('R'), (SHOT + 'RecordWindow',)),
        *((f'NimboBarra{n}', f'Ágora · El programa {n} de la barra', META | ord(str(n)), (f'plasmashell/activate task manager entry {n}',)) for n in range(1, 10)))
# Estas ya eran de Ágora: al deshacer recuperan la suya en vez de quedarse sin ninguna
HERS = ('NimboCaptura', 'NimboVentanas', 'NimboAplicaciones', 'NimboEspacios', 'NimboRescate')
# Sin nadie detrás desde que Plasma no está, o para escritorios virtuales que Ágora no usa. Se sueltan y las recibe el programa que tengas delante.
LOOSE = ('org.kde.krunner.desktop/RunClipboard', 'Expose', 'ExposeAll', 'ExposeClass', 'Switch One Desktop Up', 'Switch One Desktop Down', *(f'Window One Desktop {x}' for x in ('Up', 'Down', 'to the Left', 'to the Right')),
         *(f'{x} Desktop {n}' for x in ('Switch to', 'Window to') for n in range(1, 5)),
         *('plasmashell/' + x for x in ('previous activity', 'manage activities', 'show dashboard', 'cycle-panels', 'activate next task manager entry', 'activate previous task manager entry', 'move active task to left', 'move active task to right')))


MINE = Path.home() / '.config/nimbo/atajos-mios.json'     # las que has cambiado tú en Ajustes: mandan sobre las de aquí
ACCEL = ('org.kde.kglobalaccel', '/kglobalaccel', 'org.kde.KGlobalAccel')
# De KWin y del sistema, que siguen siendo suyas pero también se pueden cambiar
SYSTEM = (('kwin', 'Walk Through Windows', 'Pasar de una ventana a otra'), ('kwin', 'Window Close', 'Cerrar la ventana'), ('kwin', 'Window Maximize', 'Ventana lo más grande posible'), ('kwin', 'Window Minimize', 'Quitar la ventana de en medio'),
          ('kwin', 'Window to Next Screen', 'La ventana, a la otra pantalla'), ('kwin', 'view_zoom_in', 'Acercar la pantalla'), ('kwin', 'view_zoom_out', 'Alejar la pantalla'), ('kwin', 'Kill Window', 'Matar un programa colgado'),
          ('ksmserver', 'Lock Session', 'Bloquear'), ('ksmserver', 'Log Out', 'Salir o apagar'))


def chosen():
    try:
        return {k: [int(x) for x in v] for k, v in json.loads(MINE.read_text()).items()}
    except (OSError, ValueError, AttributeError, TypeError):
        return {}


def listed(bus):
    """[{'accion', 'nombre', 'teclas', 'de'}] De Ágora primero, y luego las del sistema."""
    rows, seen = [], set()
    infos = bus.call_sync(ACCEL[0], '/component/kwin', 'org.kde.kglobalaccel.Component', 'allShortcutInfos', None, None, 0, 4000, None).unpack()[0]
    for r in infos:
        name = r[1].replace('Ágora · ', '').replace('Nimbo · ', '').replace('Nimbo: ', '')
        if r[0].startswith(('Nimbo', 'Taller')) and not r[0].startswith('NimboBarra') and any(r[6]) and (name, tuple(r[6])) not in seen:
            seen.add((name, tuple(r[6])))
            rows.append({'accion': ['kwin', r[0], 'KWin', r[1]], 'nombre': name[:1].upper() + name[1:], 'teclas': [k for k in r[6] if k], 'de': 'Ágora'})
    rows.sort(key=lambda r: r['nombre'].casefold())
    for part, action, name in SYSTEM:
        rows.append({'accion': [part, action, part, action], 'nombre': name, 'teclas': [k for k in keys(bus, [part, action, part, action]) if k], 'de': 'sistema'})
    return rows


def owners(bus, key):
    """Quién tiene ya esa tecla. [(acción, cómo se llama)]"""
    from gi.repository import GLib as G
    found = bus.call_sync(*ACCEL, 'getGlobalShortcutsByKey', G.Variant('(i)', (key,)), None, 0, 4000, None).unpack()[0]
    return [([r[2], r[0], r[3], r[1]], r[1] or r[0]) for r in found]


def change(bus, action, key):
    """Pone esa tecla a esa acción y se la quita a quien la tuviera."""
    mine = chosen()
    for other, _name in owners(bus, key):
        if other[:2] != action[:2]:
            left = [k for k in keys(bus, other) if k and k != key]
            give(bus, other, left)
            if other[1].startswith('Nimbo'):
                mine[other[1]] = left
    give(bus, action, [key])
    if action[1].startswith('Nimbo'):
        mine[action[1]] = [key]
    MINE.parent.mkdir(parents=True, exist_ok=True)
    MINE.write_text(json.dumps(mine))


def hush(bus, on):
    """Mientras se elige una tecla, ninguna hace lo suyo."""
    from gi.repository import GLib as G
    bus.call_sync(*ACCEL, 'blockGlobalShortcuts', G.Variant('(b)', (on,)), None, 0, 2000, None)


def many(key):
    return list(key) if isinstance(key, tuple) else [key]


def theirs(name):
    part, _, action = name.rpartition('/')
    return [part or 'kwin', action, part or 'KWin', action]


def saved():
    try:
        return json.loads(FILE.read_text())
    except (OSError, ValueError):
        return {}


def take(bus):
    was, mine_ = saved(), chosen()
    for name, said, key, old in ROWS:
        new = many(key)
        for action in old:
            have = [k for k in keys(bus, theirs(action)) if k]
            if set(new) & set(have):
                was.setdefault(action, have)
                give(bus, theirs(action), [k for k in have if k not in new])
        mine = ['kwin', name, 'KWin', said]
        want = mine_.get(name, new)                      # la que elegiste tú, si la cambiaste
        if not set(want) <= set(keys(bus, mine)) or name in mine_:
            give(bus, mine, want)
    for action in LOOSE:
        have = [k for k in keys(bus, theirs(action)) if k]
        if have:
            was.setdefault(action, have)
            give(bus, theirs(action), [])
    if was:
        FILE.parent.mkdir(parents=True, exist_ok=True)
        FILE.write_text(json.dumps(was))


def back(bus):
    for name, said, key, _old in ROWS:
        give(bus, ['kwin', name, 'KWin', said], many(key)[:1] if name in HERS else [])
    for action, have in saved().items():
        give(bus, theirs(action), have)
    FILE.unlink(missing_ok=True)


if __name__ == '__main__':
    try:
        (back if '--deshacer' in sys.argv else take)(Gio.bus_get_sync(Gio.BusType.SESSION))
    except GLib.Error as error:
        sys.exit('Atajos: ' + error.message[:200])
