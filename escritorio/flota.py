"""Una ventana de cristal pequeña, por encima de todo, para el vídeo flotante. Se mueve arrastrándola y se agranda por la esquina."""
from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF
from PyQt6.QtWidgets import QApplication, QHBoxLayout, QVBoxLayout, QWidget

import asoma
import vitral
from casa import button, label


class Flota(QWidget):
    back = pyqtSignal()                                  # volver a su sitio
    gone = pyqtSignal()                                  # cerrar

    def __init__(self, title, inside, parent=None, size=(420, 270), keyboard=0):
        super().__init__(flags=Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setStyleSheet(vitral.sheet())
        self.setWindowTitle(title)
        self.inside, self.grip, self.layer, self.off = inside, None, None, [26, 90]
        box = QVBoxLayout(self)
        box.setContentsMargins(8, 4, 8, 10)
        box.setSpacing(3)
        head = QHBoxLayout()
        self.name = label(title, 'tejaTexto')
        self.name.setMinimumWidth(10)
        head.addWidget(self.name, 1)
        head.addWidget(button('Volver', self.back.emit, 'A su ventana'))
        head.addWidget(button('✕', self.gone.emit, 'Cerrar'))
        box.addLayout(head)
        box.addWidget(inside, 1)
        self.resize(*size)
        self.setMinimumSize(240, 160)
        self.setMouseTracking(True)
        where = parent.window().screen() if parent else QApplication.primaryScreen()
        try:
            self.layer = asoma.float_over(self, where, 'nimbo-flota', 2 | 8, keyboard)
            self.put()
        except (OSError, AttributeError, RuntimeError):
            self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)
        inside.show()
        self.show()

    def put(self):
        room = self.screen().geometry()
        self.off = [max(0, min(room.width() - self.width(), self.off[0])), max(0, min(room.height() - self.height(), self.off[1]))]
        if self.layer:
            asoma.margins(self.layer, right=self.off[0], bottom=self.off[1])
            self.update()

    def corner(self, pos):
        """Se agranda por arriba a la izquierda: está pegada abajo a la derecha."""
        return pos.x() < 22 and pos.y() < 22

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.grip = (event.position(), self.corner(event.position()))

    def mouseMoveEvent(self, event):
        self.setCursor(Qt.CursorShape.SizeFDiagCursor if self.corner(event.position()) else Qt.CursorShape.SizeAllCursor)
        if not self.grip:
            return
        move = event.position() - self.grip[0]
        if self.grip[1]:
            room = self.screen().geometry()
            self.resize(max(240, min(room.width() * 2 // 3, round(self.width() - move.x()))), max(160, min(room.height() * 2 // 3, round(self.height() - move.y()))))
        else:
            self.off = [round(self.off[0] - move.x()), round(self.off[1] - move.y())]
        self.put()

    def mouseReleaseEvent(self, _event):
        self.grip = None

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r, night = QRectF(self.rect()).adjusted(1, 1, -1, -1), vitral.dark()
        path = QPainterPath()
        path.addRoundedRect(r, 18, 18)
        p.setClipPath(path)
        p.fillPath(path, QColor('#143645' if night else '#f6faf7'))
        p.setPen(QPen(QColor(255, 255, 255, 60), 1))
        for color, tri in (('#ff8f6b', ((0, 0), (r.width() * .5, 0), (0, 44))), ('#9b6be0', ((r.width() * .5, 0), (r.width(), 0), (r.width(), 60))), ('#25c0c8', ((r.width(), r.height()), (r.width() * .6, r.height()), (r.width(), r.height() - 40)))):
            c = QColor(color)
            c.setAlpha(90)
            p.setBrush(c)
            p.drawPolygon(QPolygonF([QPointF(*q) for q in tri]))
        p.setClipping(False)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor('#3d6474' if night else '#b9cdcb'), 1.4))
        p.drawPath(path)
