"""El Museo de los errores: cada aplicación que se cerró de golpe, con marco, título y crítico de arte."""
import math
import random

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPen, QPolygonF

TITLES = {11: ('Puntero hacia ninguna parte', 'La memoria de los otros', 'Allanamiento n.º {n}', 'Quise tocar y no debía'), 6: ('Autorretrato en caída', 'Me voy antes de que me echen', 'Renuncia irrevocable', 'Basta (políptico)'),
          5: ('Pausa para nadie', 'El vigilante vigilado', 'Punto de ruptura'), 8: ('Dividido entre cero', 'El infinito cabe en un recibo'), 4: ('Lengua que nadie habla', 'Instrucción a un sordo'),
          7: ('El autobús que no pasó', 'Página arrancada'), 31: ('Lo prohibido', 'Llamada a cobro revertido')}
MEDIUM = ('Volcado de núcleo sobre lienzo', 'Técnica mixta: pila y sudor', 'Hexadecimal sobre tabla', 'Óleo sobre registro del sistema', 'Señal {sig} sobre papel verjurado')
CRITIC = ('La obra nos interpela: ¿quién no se ha cerrado alguna vez sin guardar?', 'Un silencio de {s} segundos precede al desastre. Magistral.', 'Se aprecia la influencia de {module}. Quizá demasiada.',
          'El artista abandona el proceso para que el proceso no le abandone a él.', 'Donde otros ven un fallo, yo veo un fallo muy bien iluminado.', 'Conmovedora. Mi acompañante preguntó si estaba terminada. Lo estaba, y de qué manera.',
          'Recuerda a su etapa anterior, cuando todavía respondía.')


def piece(case):
    """Título, técnica y crítica. Un mismo cierre es siempre la misma obra."""
    rng = random.Random(case['id'])
    fill = {'n': case.get('times', 1), 'sig': case['sig'], 's': rng.randint(2, 9), 'module': case.get('module') or 'la escuela del pánico'}
    title = rng.choice(TITLES.get(case['sig'], ('Sin título (señal {sig})', 'Final abierto'))).format(**fill)
    critic = rng.choice(CRITIC) if case.get('times', 1) < 3 else 'Tercera versión del mismo tema. O es una obsesión, o hay que actualizar el paquete.'
    return {'titulo': title, 'tecnica': rng.choice(MEDIUM).format(**fill), 'critica': critic.format(**fill)}


def paint(case, w=400, h=250):
    """El cuadro, con su marco."""
    rng = random.Random(case['id'])
    image = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(0)
    p = QPainter(image)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    gold = QLinearGradient(0, 0, w, h)
    for k, c in enumerate(('#f3dc9a', '#b98a35', '#f7e7b4', '#9c7128', '#e8c878')):
        gold.setColorAt(k / 4, QColor(c))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(gold)
    p.drawRoundedRect(QRectF(0, 0, w, h), 6, 6)
    p.setBrush(QColor('#5b421a'))
    p.drawRect(QRectF(13, 13, w - 26, h - 26))
    box = QRectF(16, 16, w - 32, h - 32)
    p.setClipRect(box)
    hue = rng.randint(0, 359)
    tone = lambda turn, light, soft=150: QColor.fromHsl((hue + turn) % 360, soft, light)
    p.fillRect(box, tone(0, rng.choice((36, 226))))
    school = {11: 0, 6: 1, 5: 2, 8: 3}.get(case['sig'], rng.randint(0, 3))
    if school == 0:                                        # expresionismo: esquirlas desde el punto del golpe
        at = QPointF(rng.uniform(.3, .7) * w, rng.uniform(.3, .7) * h)
        edges = sorted(rng.uniform(0, math.tau) for _ in range(22))
        for k, a in enumerate(edges):
            b, far = edges[(k + 1) % len(edges)], rng.uniform(.35, 1) * w
            p.setBrush(tone(rng.choice((0, 30, 180, 205)), rng.randint(70, 200)))
            p.setPen(QPen(QColor(255, 255, 255, 120), 1.4))
            p.drawPolygon(QPolygonF([at, at + QPointF(math.cos(a) * far, math.sin(a) * far), at + QPointF(math.cos(b) * far, math.sin(b) * far)]))
    elif school == 1:                                      # constructivismo: todo se viene abajo
        for k in range(15):
            p.save()
            p.translate(box.x() + (k + .5) / 15 * box.width(), box.bottom() - rng.uniform(0, 70) - k * 5)
            p.rotate(rng.uniform(-8, 8) + k * 3.4)
            p.setBrush(tone(rng.choice((0, 20, 150, 180)), rng.randint(80, 190)))
            p.drawRect(QRectF(-13, -rng.uniform(40, 130), 26, 150))
            p.restore()
    elif school == 2:                                      # minimalismo: una pausa
        p.setBrush(tone(180, 128, 200))
        p.drawEllipse(QPointF(w * rng.uniform(.35, .65), h * .46), h * .24, h * .24)
        p.setBrush(tone(0, 128, 60))
        p.drawRect(QRectF(0, h * rng.uniform(.62, .74), w, 7))
    else:                                                  # cubismo de datos: la pila de llamadas en mosaico
        for x in range(12):
            for y in range(7):
                p.setBrush(tone(rng.choice((0, 0, 24, 180)), rng.randint(60, 215)))
                p.drawRect(QRectF(box.x() + x * box.width() / 12, box.y() + y * box.height() / 7, box.width() / 12 * rng.choice((.6, 1, 1)), box.height() / 7 - 1))
    p.setPen(QColor(255, 255, 255, 150))
    p.drawText(box.adjusted(0, 0, -7, -5), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom, case['name'][:18])
    p.end()
    return image
