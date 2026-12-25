#!/usr/bin/python3
"""La tecla Windows abre las aplicaciones de Ágora.   --deshacer se la devuelve al menú de Plasma.

Plasma guarda sus atajos en kglobalaccel; aquí solo se reparten, y Alt+F1 se queda siempre en Plasma.
"""
import sys

import gi
gi.require_version('Gio', '2.0')
from gi.repository import Gio, GLib

META, ALT_F1 = 0x01000022, 0x08000000 | 0x01000030
PLASMA = ['plasmashell', 'activate application launcher', 'plasmashell', 'Activar el lanzador de aplicaciones']
AGORA = ['kwin', 'NimboCajon', 'KWin', 'Ágora · Aplicaciones con la tecla Windows']


def give(bus, action, keys):
    bus.call_sync('org.kde.kglobalaccel', '/kglobalaccel', 'org.kde.KGlobalAccel', 'setForeignShortcut',
                  GLib.Variant('(asai)', (action, keys)), None, Gio.DBusCallFlags.NONE, 4000, None)


def keys(bus, action):
    return bus.call_sync('org.kde.kglobalaccel', '/kglobalaccel', 'org.kde.KGlobalAccel', 'shortcut',
                         GLib.Variant('(as)', (action,)), GLib.VariantType('(ai)'), Gio.DBusCallFlags.NONE, 4000, None).unpack()[0]


if __name__ == '__main__':
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    if '--deshacer' in sys.argv:
        give(bus, AGORA, [])
        give(bus, PLASMA, [META, ALT_F1])
    else:
        give(bus, PLASMA, [ALT_F1])
        give(bus, AGORA, [META])
    print('Ágora', keys(bus, AGORA), '· Plasma', keys(bus, PLASMA))
