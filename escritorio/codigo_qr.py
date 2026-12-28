"""Un código para la cámara del móvil, en cristales. El texto no sale del equipo ni queda en ningún archivo."""
import re
import subprocess

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import QWidget

import casa


def wifi(name, key, hidden=False):
    """Lo que entienden las cámaras: WIFI:T:WPA;S:nombre;P:clave;;"""
    safe = lambda text: re.sub(r'([\\;,:"])', r'\\\1', text)
    return f"WIFI:T:{'WPA' if key else 'nopass'};S:{safe(name)};" + (f'P:{safe(key)};' if key else '') + ('H:true;' if hidden else '') + ';'


def cells(text):
    """Las casillas, por filas. El texto va por la entrada, no por la orden: así no se ve en la lista de procesos."""
    got = subprocess.run(['qrencode', '-t', 'ASCIIi', '-m', '0', '-l', 'M', '-o', '-'], input=text.encode(), capture_output=True, timeout=8, check=False)
    if got.returncode:
        raise ValueError('No he podido hacer el código.')
    rows = [line for line in got.stdout.decode().split('\n') if line]
    return [[line[k:k + 2] != '##' for k in range(0, len(line), 2)] for line in rows]


class Codigo(QWidget):
    TONES = ('#0d3a4a', '#123f66', '#3a2a78', '#0f4f5a', '#4a1f66', '#143a7a')   # oscuros los seis: si no, la cámara no lo lee

    def __init__(self, text, side=300):
        super().__init__()
        self.rows = cells(text)
        self.setFixedSize(side, side)
        self.setAccessibleName('Código QR')

    def paintEvent(self, _event):
        p = QPainter(self)
        n = len(self.rows)
        unit = int(self.width() / (n + 8))
        gap = (self.width() - unit * n) // 2
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor(120, 170, 190, 120), 1))
        p.setBrush(QColor('#ffffff'))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(.5, .5, -.5, -.5), 18, 18)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        p.setPen(Qt.PenStyle.NoPen)
        for j, row in enumerate(self.rows):
            for i, on in enumerate(row):
                if on:
                    p.setBrush(QColor(self.TONES[(i // 3 * 2 + j // 3 * 5) % 6]))
                    p.drawRect(gap + i * unit, gap + j * unit, unit, unit)


def show(parent, title, words, text):
    box = casa.Ask(parent, title, words, buttons=(('no', 'Cerrar', 'primary'),))
    box.layout().insertWidget(box.layout().count() - 1, Codigo(text), 0, Qt.AlignmentFlag.AlignHCenter)
    box.exec()
