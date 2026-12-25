"""Paleta, identidad y núcleo visual de Ágora OS."""
import math
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen, QPixmap, QRadialGradient

LIGHT = {
    '#243d55':'#193131', '#edf4fa':'#f2f5ef', '#d5e4ee':'#d4dfd6',
    '#597e99':'#526b68', '#23455f':'#24483e', '#657f94':'#526b68',
    '#307ba9':'#285e53', '#c8dce9':'#c8d8ca', '#365b77':'#31594e',
    '#e8f4ff':'#eaf1e6', '#174e77':'#24483e', '#76acd1':'#799d88',
    '#d5e9f8':'#d8e6d9', '#dceffc':'#dceadc', '#77afd6':'#85a58e',
    '#184d74':'#224f42', '#28465e':'#254a41', '#ccdfe9':'#c8d8ca',
    '#35566e':'#31594e', '#5f7e95':'#526b68', '#477899':'#285e53',
    '#dceeff':'#dbeadf', '#a0c3dc':'#abc6b1', '#eef6fc':'#eff4eb',
    '#cfe2ef':'#cfdfd1', '#fbfdff':'#fbfcf8'
}
# Legacy = el lado malo de la peli: rojo frío y duro sobre negro, nada de brasa acogedora.
DARK = {'#0a0e13':'#05070b','#30202a':'#3a0d18','#d0414f':'#ff2740',
        '#6d7d8c':'#808d9b','#c23b4a':'#ff2238','#ff3b3b':'#ff2d46',
        '#ff7373':'#ff6b7e','#2a1017':'#2a0610','#131b24':'#0b0f16'}


def palette(style, dark=False):
    for before, after in (DARK if dark else LIGHT).items():
        style = style.replace(before, after)
    return style


def background(size, dark=False):
    canvas = QPixmap(size)
    canvas.fill(QColor('#06080c' if dark else '#eff3eb'))
    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    colors = [(0.5, -0.08, '#520b18'), (0.93, 0.08, '#2a0612'), (0.06, 0.97, '#0a1017')] if dark else [
        (0.85, 0.16, '#c2d6c6'), (0.05, 0.94, '#dec8a3'), (0.52, 0.08, '#fcfcf6')]
    for x, y, color in colors:
        gradient = QRadialGradient(size.width()*x, size.height()*y, max(1, size.width()*.64))
        gradient.setColorAt(0, QColor(color))
        gradient.setColorAt(1, QColor(color[:1]+'00'+color[1:]))
        painter.fillRect(canvas.rect(), gradient)
    if dark:
        # sala de guerra: scanlines + rejilla tenue, como un CRT viejo
        painter.setPen(QPen(QColor(255, 40, 60, 12), 1))
        for yy in range(0, size.height(), 3):
            painter.drawLine(0, yy, size.width(), yy)
        painter.setPen(QPen(QColor(120, 160, 190, 8), 1))
        step = max(44, size.width() // 36)
        for xx in range(0, size.width(), step):
            painter.drawLine(xx, 0, xx, size.height())
        for yy in range(0, size.height(), step):
            painter.drawLine(0, yy, size.width(), yy)
    painter.end()
    return canvas


def atom(painter, center, radius, phase=0, dark=False, energy=0):
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.translate(center)
    radius *= 1 + .12*energy
    glow = QRadialGradient(QPointF(-radius*.27, -radius*.31), radius*1.35)
    glow.setColorAt(0, QColor('#8a0f1e' if dark else '#ffffff'))
    glow.setColorAt(.74, QColor('#2e0912' if dark else '#c1d5c1'))
    glow.setColorAt(1, QColor('#06060a' if dark else '#7e9c88'))
    painter.setPen(QPen(QColor('#ff4d63' if dark else '#f7fff0'), 1))
    painter.setBrush(glow)
    painter.drawEllipse(QPointF(), radius*.74, radius*.74)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    for index, tilt in enumerate((-39, 20, 77)):
        painter.save()
        painter.rotate(tilt + 8*math.sin(phase*.2 + index))
        ink = QColor(('#ff3348','#c01828','#ff5e74')[index] if dark else ('#3b7464','#ae844d','#719986')[index])
        painter.setPen(QPen(ink, 1.2))
        painter.drawEllipse(QRectF(-radius*1.18, -radius*.43, radius*2.36, radius*.86))
        t = phase*(.82 + index*.16) + index*2
        painter.setBrush(ink)
        painter.drawEllipse(QPointF(radius*1.18*math.cos(t), radius*.43*math.sin(t)), max(2, radius*.055), max(2, radius*.055))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.restore()
    painter.setPen(QPen(QColor('#ffd9dc' if dark else '#214e43'), max(1.3, radius*.028), cap=Qt.PenCapStyle.RoundCap))
    painter.drawPolyline(QPointF(-radius*.19, radius*.24), QPointF(0,-radius*.24), QPointF(radius*.19,radius*.24))
    painter.drawLine(QPointF(-radius*.11,radius*.082),QPointF(radius*.11,radius*.082))
    painter.restore()


def wallpaper(path, size, title=True, atom_mark=True):
    canvas = background(size)
    painter = QPainter(canvas)
    if atom_mark:
        atom(painter, QPointF(size.width()*.22, size.height()*.40), size.height()*.135)
    if title:
        painter.setPen(QColor('#285e53'))
        painter.setFont(QFont('Noto Sans', max(18,size.height()//27), QFont.Weight.DemiBold))
        painter.drawText(QPointF(size.width()*.086,size.height()*.75),'Ágora OS')
    painter.end()
    if not canvas.save(str(path)):
        raise OSError(f'No se pudo guardar {path}')
