#!/usr/bin/python
"""Buenos días: la primera ventana del día. Qué tienes hoy, qué quedó a medias, quién espera, y un recuerdo.

    hoy.py                          la abre
    hoy.py --orden '{"alba": true}' la abre como al encender: se cierra sola si no la tocas en cinco minutos
"""
import contextlib
import json
import sys
from datetime import datetime

from PyQt6.QtCore import QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPixmap
from PyQt6.QtWidgets import QCheckBox, QHBoxLayout, QPushButton, QSizePolicy, QVBoxLayout, QWidget

import casa
import hoy_motor as motor
import lazos
from archivos_piezas import behind
from casa import button, label
from piezas_vida import Losa, empty
from vitral_dia import DAYS, MONTHS, Banda
from vitral_piezas import column

APP = 'org.nimbo.Hoy'
LOOK = {'cita': ('#5a8df0', 'agenda'), 'persona': ('#ee4f9b', 'contactos'), 'correo': ('#5a8df0', 'correo'), 'borrador': ('#ff8f6b', 'correo'), 'nota': ('#f5b21d', 'notas')}


class Recuerdo(QPushButton):
    """Una foto de este día, otro año."""

    def __init__(self, row):
        super().__init__()
        self.pix, self.text_ = QPixmap(), row['titulo']
        self.setFixedHeight(112)
        self.setMinimumWidth(80)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName('Foto de ' + row['titulo'].lower())
        self.clicked.connect(lambda _=False: lazos.abre('foto', row['ref']))

    def put(self, path):
        self.pix = QPixmap(path or '')
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        box, path = QRectF(self.rect()).adjusted(1, 1, -1, -1), QPainterPath()
        path.addRoundedRect(box, 13, 13)
        p.setClipPath(path)
        p.fillRect(self.rect(), QColor(80, 120, 140, 90))
        if not self.pix.isNull():
            k = max(box.width() / self.pix.width(), box.height() / self.pix.height())
            w, h = box.width() / k, box.height() / k
            p.drawPixmap(box, self.pix, QRectF((self.pix.width() - w) / 2, (self.pix.height() - h) / 2, w, h))
        foot = QRectF(box.x(), box.bottom() - 24, box.width(), 24)
        p.fillRect(foot, QColor(6, 26, 36, 190))
        p.setPen(QColor('#f2fbff'))
        p.drawText(foot, Qt.AlignmentFlag.AlignCenter, self.text_)
        p.setClipping(False)
        p.setPen(QColor(255, 255, 255, 255 if self.underMouse() or self.hasFocus() else 130))
        p.drawPath(path)


class Ventana(casa.Ventana):
    least = (420, 380)

    def __init__(self, shell):
        super().__init__(shell, 'Hoy', (980, 720))
        self.got, self.touched = None, False
        box = QVBoxLayout(self)
        box.setContentsMargins(24, 18, 24, 16)
        box.setSpacing(10)
        now = datetime.now()
        self.hello = label(motor.greeting(now), 'habitatGreeting')
        self.hello.setStyleSheet('font-size:30px;font-weight:750;')
        box.addWidget(self.hello)
        self.said = label(f'{DAYS[now.weekday()].capitalize()}, {now.day} de {MONTHS[now.month - 1]}.', '', True)
        box.addWidget(self.said)
        self.band = Banda(True)
        self.band.opened.connect(lambda: lazos.orden('agenda.py', {}))
        box.addWidget(self.band)
        self.area, body = column((0, 0, 6, 0), 0)
        self.two = QWidget()
        self.pair = QHBoxLayout(self.two)
        self.pair.setContentsMargins(0, 0, 0, 0)
        self.pair.setSpacing(16)
        self.left, self.right = QVBoxLayout(), QVBoxLayout()
        for lay in (self.left, self.right):
            lay.setSpacing(7)
            self.pair.addLayout(lay, 1)
        body.addWidget(self.two)
        body.addStretch()
        box.addWidget(self.area, 1)
        foot = QHBoxLayout()
        self.each = QCheckBox('Cada mañana')
        self.each.setToolTip('Se abre sola la primera vez que te sientas cada día')
        self.each.setChecked(motor.load().get('cada_dia', True))
        self.each.toggled.connect(lambda on: motor.save(cada_dia=on))
        foot.addWidget(self.each)
        foot.addStretch()
        self.b_tell = button('Organizarlo con la IA', self.plan, 'Lleva esta lista a la conversación. No se envía hasta que tú quieras')
        foot.addWidget(self.b_tell)
        foot.addWidget(button('Empezar el día', self.close, 'Esc', 'primary'))
        box.addLayout(foot)
        self.keys([(['Esc', 'Ctrl+W'], self.close), ('F5', self.look)])
        self.look()

    def hands(self):
        return {'palma': ('Cerrar', self.close)}

    def enterEvent(self, event):
        self.touched = True
        super().enterEvent(event)

    def look(self):
        behind(self, motor.everything, self.show_all, 'hoy')
        behind(self, self.weather, self.show_sky, 'hoy-cielo')

    @staticmethod
    def weather():
        import datos
        return datos.hourly()

    def show_sky(self, rows):
        if isinstance(rows, list) and rows:
            self.sky = rows
            self.paint_band()
            wet = next((h for h in rows if (h.get('pop') or 0) >= 55), None)
            temps = [round(h['temp']) for h in rows]
            self.sky_said = f'Entre {min(temps)} y {max(temps)} grados' + (f', y es probable que llueva hacia las {datetime.fromtimestamp(wet["t"]):%H}.' if wet else ', sin lluvia a la vista.')
            self.speak()

    sky, sky_said = [], ''

    def paint_band(self):
        self.band.show_data(None, self.sky, [{'start': r['de'].isoformat(timespec='minutes'), 'title': r['titulo']} for r in (self.got or {}).get('citas', []) if not r['todo'] and not r.get('luego')])

    def speak(self):
        now = datetime.now()
        self.said.setText(f'{DAYS[now.weekday()].capitalize()}, {now.day} de {MONTHS[now.month - 1]}. ' + (motor.sentence(self.got, now) + ' ' if self.got else '') + self.sky_said)

    def head(self, lay, text):
        name = label(text)
        name.setStyleSheet('font-weight:700;font-size:15px;padding-top:4px;')
        lay.addWidget(name)

    def rows(self, lay, title, rows):
        if rows:
            self.head(lay, title)
            for r in rows:
                b = Losa(r['titulo'], r['detalle'], *self.look_of(r)[:1], lambda r=r: self.go(r), LOOK[r['clase']][1])
                lay.addWidget(b)

    @staticmethod
    def look_of(r):
        return ('#7d93a0',) if r.get('pasada') else LOOK[r['clase']]

    def go(self, r):
        if r['clase'] == 'borrador':
            lazos.orden('correo.py', {'borrador': r['ref']})
        else:
            lazos.abre(r['clase'], r['ref'])

    def show_all(self, got):
        if isinstance(got, Exception):
            return self.say('No he podido reunir el día. Pulsa F5 para volver a probar.')
        self.got = got
        for lay in (self.left, self.right):
            empty(lay)
        self.speak()
        self.paint_band()
        self.rows(self.left, 'Lo próximo' if all(r.get('luego') for r in got['citas']) else 'Hoy', got['citas'])
        if not got['citas']:
            self.head(self.left, 'Hoy')
            self.left.addWidget(Losa('Un día en blanco', 'Apuntar algo en la Agenda', LOOK['cita'][0], lambda: lazos.nueva('cita', {'frase': ''}), 'agenda'))
        self.rows(self.left, 'A medias', got['medias'])
        self.rows(self.right, 'Te han escrito', got['correos'])
        if got['fotos']:
            self.head(self.right, 'Tal día como hoy')
            strip = QHBoxLayout()
            strip.setSpacing(8)
            frames = [Recuerdo(r) for r in got['fotos'][:3]]
            for f in frames:
                strip.addWidget(f)
            holder = QWidget()
            holder.setLayout(strip)
            strip.setContentsMargins(0, 0, 0, 0)
            self.right.addWidget(holder)

            def thumbs():
                import fotos_motor
                return [fotos_motor.thumb(r) for r in got['fotos'][:3]]
            behind(self, thumbs, lambda paths: [f.put(p) for f, p in zip(frames, paths) if casa.alive(f)] if isinstance(paths, list) else None, 'hoy-fotos')
        if got['cancion']:
            self.head(self.right, 'Seguir escuchando')
            s = got['cancion']
            self.right.addWidget(Losa(s.get('titulo') or 'Tu música', s.get('autor') or 'Donde lo dejaste', '#ee4f9b', lambda: lazos.orden('melodia.py', {'accion': 'sigue'}), 'musica'))
        if not (got['correos'] or got['fotos'] or got['cancion']):
            self.head(self.right, 'Sin prisas')
            self.right.addWidget(Losa('Nadie espera respuesta', 'Buen momento para descubrir algo de Ágora', '#25c0c8', lambda: casa.hub_call('Ir', 'descubre:'), 'ciudad'))
        for lay in (self.left, self.right):
            lay.addStretch()
        self.fold()
        return None

    def fold(self):
        """Estrecha, una columna debajo de otra."""
        self.pair.setDirection(QHBoxLayout.Direction.LeftToRight if self.width() > 680 else QHBoxLayout.Direction.TopToBottom)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fold()

    def plan(self):
        got = self.got or motor.everything()
        rows = ['Ayúdame a organizar el día con esto:'] + [f"- {r['titulo']} ({r['detalle']})" for r in got['citas'] + got['medias']] + [f"- Correo de {r['titulo']}: {r['detalle']}" for r in got['correos']]
        if casa.hub_call('Contar', '\n'.join(rows), ''):
            self.close()
        else:
            self.say('Ágora no contesta ahora mismo.')


class Programa(casa.Programa):
    app_id, key, name = APP, 'hoy', 'Hoy'

    def open(self, what=()):
        w = self.windows[0] if self.windows else self.add(Ventana(self))
        w.activateWindow()
        return w

    def order(self, text):
        w = self.open()
        with contextlib.suppress(ValueError, AttributeError):
            if json.loads(text).get('alba'):
                QTimer.singleShot(300_000, lambda: w.close() if casa.alive(w) and not w.touched else None)

    def restore(self, _rows):
        self.open()


if __name__ == '__main__':
    sys.exit(casa.start(Programa))
