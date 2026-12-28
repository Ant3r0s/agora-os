"""El taller aparte de los agentes, visto desde Ágora: la lámina con su pantalla en directo, la línea de «Tu día» y la miniatura que cuelga sobre su edificio."""
import time

from PyQt6.QtCore import QPointF, QRectF, Qt, QUrl
from PyQt6.QtGui import QColor, QDesktopServices, QFontMetricsF, QImage, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import QHBoxLayout, QWidget

import obrador
import vitral
from maravillas_vista import Lamina, size
from orquesta_vista import mini
from pedidos_vista import label
from vitral_piezas import Placa, button

COLOR = '#25c0c8'


def name_of(slot):
    from nimbo_equipo import TEAM
    return TEAM[slot].title.capitalize() if slot in TEAM else 'Ágora'


class Pantalla(QWidget):
    """Lo que ve el agente, al ancho que haya y con las esquinas de vidrio."""

    def __init__(self, wide):
        super().__init__()
        self.image = None
        self.setFixedSize(wide, round(wide * obrador.SIZE[1] / obrador.SIZE[0]))
        self.setAccessibleName('La pantalla del taller, en directo')

    def put(self, image):
        self.image = QPixmap.fromImage(image) if image is not None and not image.isNull() else None
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        shape = QPainterPath()
        shape.addRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 14, 14)
        p.setClipPath(shape)
        p.fillRect(self.rect(), QColor('#0d3140'))
        if self.image:
            p.drawPixmap(QRectF(self.rect()), self.image, QRectF(self.image.rect()))
        p.setClipping(False)
        p.setPen(QPen(QColor(COLOR), 2))
        p.drawPath(shape)


class Obrador(Lamina):
    def __init__(self, screen):
        super().__init__(screen, 'obrador', 'El taller aparte', COLOR, 'Un escritorio invisible donde la IA abre programas y pulsa. Tu ratón y tus ventanas no se mueven.')
        self.glass = Pantalla(self.width() - 40)
        self.root.insertWidget(3, self.glass)
        self.says = label('', 'pedidoTexto')
        self.root.insertWidget(4, self.says)
        self.look()

    def look(self):
        shop, image = self.hub.shop, self.hub.shop_photo
        self.glass.setVisible(bool(shop))
        self.says.setVisible(bool(shop))
        if shop:
            self.glass.put(image)
            n = int((time.time() - shop.get('desde', time.time())) // 60)
            self.says.setText(f"{name_of(shop.get('quien'))}: {shop.get('dice', '')}" + (f' · lleva {n} min' if n else ''))

    def mark(self):
        self.look()
        return bool(self.hub.shop), [(str(p), p.stat().st_mtime) for p in obrador.made()]

    def paint(self):
        self.empty()
        if self.hub.shop:
            self.box.addWidget(button('Parar', self.halt, True, 'Cierra el taller y la IA deja lo que estaba haciendo'), 0, Qt.AlignmentFlag.AlignLeft)
        else:
            self.box.addWidget(label('Ahora está vacío. Pídele algo a un agente y dile «hazlo en tu taller»: buscar en webs, rellenar un documento, probar un programa…' if obrador.able() else 'En este equipo faltan piezas para el taller.'))
        files = obrador.made()
        if files:
            self.head('Lo que hay en su mesa')
            for p in files[:12]:
                v = self.card(p.name, size(p.stat().st_size))
                self.foot(v, mini('Quedármelo', lambda p=p: self.take([p])))
            if len(files) > 1:
                self.box.addWidget(mini('Quedármelo todo', self.take))
        self.head('Qué puede y qué no')
        self.box.addWidget(label('Tiene los programas instalados e internet. No ve tus archivos, tus cuentas, tus contraseñas, tu red ni tu micrófono. Para llevarse un archivo tuyo, o para enviar, comprar o borrar algo, te pregunta. '
                                 'Empieza limpio cada vez y se apaga solo a los diez minutos sin uso. Ocupa entre 1 y 2 GB mientras está abierto.', 'muted'))
        self.box.addStretch()

    def halt(self):
        obrador.halt()
        self.toast('Parado.')

    def take(self, paths=None):
        try:
            out, n = obrador.take(paths)
        except (OSError, ValueError) as error:
            return self.toast(str(error))
        self.toast(f"{'Copiado' if n == 1 else f'Copiados {n} archivos'} en Descargas, Del taller.")
        return QDesktopServices.openUrl(QUrl.fromLocalFile(str(out)))


class Linea(Placa):
    """En Tu día, solo mientras un agente trabaja en su taller."""

    def __init__(self, screen):
        super().__init__('', COLOR, 31, pad=(12, 8, 12, 8))
        row = QHBoxLayout()
        row.setSpacing(10)
        self.glass = Pantalla(96)
        row.addWidget(self.glass)
        self.text = label('')
        row.addWidget(self.text, 1)
        row.addWidget(vitral.small_button('Verlo', lambda: screen.open_compa('obrador'), 'Ver lo que hace en su taller'))
        self.box.addLayout(row)
        self.put({}, None)

    def put(self, shop, image):
        self.setVisible(bool(shop))
        if shop:
            self.glass.put(image)
            self.text.setText(f"{name_of(shop.get('quien'))} trabaja en su taller\n{shop.get('dice', '')}")


def read_photo():
    image = QImage(str(obrador.photo()))
    return image if not image.isNull() else None


def paint_city(p, box, image, says, hot, clock):
    """La miniatura que cuelga sobre el edificio: una vidriera con su pantalla dentro."""
    import vitral_ciudad as ciudad
    p.save()
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    lead = QColor(8, 28, 38, 235)
    frame = QPainterPath()
    frame.addRoundedRect(box.adjusted(-6, -6, 6, 34), 14, 14)
    p.setPen(QPen(QColor('#ffd75e' if hot else COLOR), 3 if hot else 2))
    p.setBrush(lead)
    p.drawPath(frame)
    glass = QPainterPath()
    glass.addRoundedRect(box, 9, 9)
    p.setClipPath(glass)
    if image is not None:
        p.drawPixmap(box, image, QRectF(image.rect()))
    else:
        p.fillRect(box, QColor('#0d3140'))
    p.setClipping(False)
    p.setPen(QColor('#f3fbfd'))
    font = ciudad.font(16, 600)
    p.setFont(font)
    room = QRectF(box.left() + 4, box.bottom() + 2, box.width() - 26, 28)
    p.drawText(room, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, QFontMetricsF(font).elidedText(says, Qt.TextElideMode.ElideRight, room.width()))
    import math
    dot = QColor('#2fd3a0')
    dot.setAlpha(round(130 + 120 * math.sin(clock * 3)))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(dot)
    p.drawEllipse(QPointF(box.right() - 10, box.bottom() + 16), 5, 5)
    p.restore()


SHEETS = {'obrador': Obrador}
