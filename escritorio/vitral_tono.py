"""Avisa cuando cambian los colores de la música. Vale para el escritorio y para cada programa."""
import math

from PyQt6.QtCore import QFileSystemWatcher, QObject, QPointF, QSettings, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QRadialGradient

import tono


def wanted():
    return QSettings('Ágora', 'Apariencia').value('color_musica', True, type=bool)


def choose(on):
    settings = QSettings('Ágora', 'Apariencia')
    settings.setValue('color_musica', bool(on))
    settings.sync()
    tono.FOLDER.mkdir(mode=0o700, exist_ok=True)
    mark = tono.FOLDER / 'cambio'                        # que se enteren también los programas abiertos
    mark.unlink(missing_ok=True) if mark.exists() else mark.touch()


class Tono(QObject):
    changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        tono.FOLDER.mkdir(mode=0o700, exist_ok=True)
        self.rows, self.playing = [], False
        self.calm = QTimer(self, singleShot=True, interval=60)
        self.calm.timeout.connect(self.look)
        self.watch = QFileSystemWatcher([str(tono.FOLDER)], self)
        self.watch.directoryChanged.connect(lambda _: self.calm.start())
        self.look()

    def look(self):
        row = tono.read()
        rows, playing = (tono.four(row['colores']), row['suena']) if wanted() else ([], False)
        if (rows, playing) != (self.rows, self.playing):
            self.rows, self.playing = rows, playing
            self.changed.emit()


_one = None


def shared():
    """El mismo para todo el programa: al cambiar de canción repinta sus ventanas."""
    global _one
    if _one is None:
        from PyQt6.QtWidgets import QApplication
        _one = Tono()
        _one.changed.connect(lambda: [w.update() for w in QApplication.topLevelWidgets() if w.isVisible()])
    return _one


def spots(phase):
    """Dónde anda cada mancha, en tantos por uno de la pantalla."""
    return [(x + .17 * math.sin(phase * a + k * 1.9), y + .2 * math.cos(phase * b + k * 2.3)) for k, (x, y, a, b) in enumerate(((.2, .28, .61, .47), (.8, .3, .43, .59), (.3, .82, .53, .39), (.78, .78, .37, .67)))]


def backdrop(p, rect, rows, night, phase=0.0):
    """El mismo fondo de color para una ventana normal."""
    for (color, share), (x, y) in zip(rows, spots(phase)):
        c = QPointF(rect.x() + rect.width() * x, rect.y() + rect.height() * y)
        glow = QRadialGradient(c, max(rect.width(), rect.height()) * (.42 + .2 * min(1, share)))
        for at, alpha in ((0, 105 if night else 120), (.5, 52 if night else 62), (1, 0)):
            shade = QColor(color)
            shade.setAlpha(alpha)
            glow.setColorAt(at, shade)
        p.fillRect(rect, glow)
