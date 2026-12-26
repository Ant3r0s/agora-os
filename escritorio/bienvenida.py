#!/usr/bin/env python3
"""La bienvenida: la primera vez que entras en Ágora, un paseo por la ciudad en el que lo dejas todo a tu gusto.

    bienvenida.py              la abre
    bienvenida.py --orden '{"primera": true}'   solo si nunca la has visto (la llama nimbo-bienvenida.service al entrar)
"""
import json
import os
import pwd
import sys

from PyQt6.QtCore import QEasingCurve, QPointF, QRectF, Qt, QTimer, QVariantAnimation
from PyQt6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

import ajustes_motor as motor
import casa
import vitral
import vitral_ciudad as ciudad
from ajustes import act, choice, line, switch
from archivos_piezas import behind
from casa import button, label
from piezas_vida import empty
from vitral_piezas import PALETTE, Losa, column

APP = 'org.nimbo.Bienvenida'
FILE = casa.CONF / 'bienvenida.json'
# paso, edificio en el que se para la cámara (vacío: la ciudad entera), cuánto se acerca
STEPS = (('hola', '', 1.0), ('luz', 'ilustrador', 1.55), ('red', 'redes', 1.7), ('cuentas', 'cuentas', 1.7), ('casa', 'seguridad', 1.75), ('facil', 'profe', 1.6), ('moverse', 'arquitecto', 1.4), ('fin', '', 1.08))


class Paso(QWidget):
    """Por dónde vas: un vidrio por paso."""

    def __init__(self, pick):
        super().__init__()
        self.k, self.pick = 0, pick
        self.setFixedSize(len(STEPS) * 26, 16)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, event):
        self.pick(min(len(STEPS) - 1, int(event.position().x() // 26)))

    def show_of(self, k):
        self.k = k
        self.setAccessibleName(f'Paso {k + 1} de {len(STEPS)}')
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for k in range(len(STEPS)):
            c = QColor(PALETTE[k % len(PALETTE)])
            c.setAlpha(255 if k <= self.k else 60)
            p.setPen(QPen(QColor(255, 255, 255, 230 if k == self.k else 90), 1.4 if k == self.k else .8))
            p.setBrush(c)
            x = k * 26
            p.drawPolygon(QPolygonF([QPointF(x + 7, 2), QPointF(x + 25, 2), QPointF(x + 19, 14), QPointF(x + 1, 14)]))


class Ventana(casa.Ventana):
    least = (480, 440)

    def __init__(self, shell):
        super().__init__(shell, 'Bienvenida', (1180, 760))
        self.k, self.skies = -1, {}
        self.spot = self.goal = self.start = (.5, .5, 1.0)
        self.sky, self.before, self.mix = vitral.hour(), '', 1.0
        self.panel = QWidget(self)
        box = QVBoxLayout(self.panel)
        box.setContentsMargins(30, 26, 30, 22)
        box.setSpacing(10)
        self.head = label('', '', True)
        self.words = label('', '', True)
        self.words.setStyleSheet('font-size:15px;')
        box.addWidget(self.head)
        box.addWidget(self.words)
        self.area, self.body = column((0, 6, 8, 0), 8)
        box.addWidget(self.area, 1)
        foot = QHBoxLayout()
        self.steps = Paso(self.go)
        foot.addWidget(self.steps)
        foot.addStretch()
        self.b_back = button('Atrás', lambda: self.go(self.k - 1), 'Flecha izquierda')
        self.b_next = button('Seguir', self.next, 'Intro o flecha derecha', 'primary')
        self.b_next.setMinimumSize(120, 38)
        foot.addWidget(self.b_back)
        foot.addWidget(self.b_next)
        box.addLayout(foot)
        self.fly = QVariantAnimation(self, duration=1500, startValue=0.0, endValue=1.0)
        self.fly.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self.fly.valueChanged.connect(self.moved)
        self.keys([('Esc', self.close), ('Ctrl+W', self.close), ('Right', self.next), ('Left', lambda: self.go(self.k - 1))])
        self.go(0)
        self.b_next.setFocus()

    # ---------- la ciudad ----------
    def picture(self, hour):
        """La ciudad a esa hora, a la medida justa: dos como mucho en memoria."""
        if hour not in self.skies:
            self.skies = {k: v for k, v in self.skies.items() if k in (self.sky, self.before)}
            self.skies[hour] = QPixmap.fromImage(ciudad.city(hour))
        return self.skies[hour]

    def moved(self, v):
        if self.fly.state() == QVariantAnimation.State.Running or v == 1.0:
            self.spot = tuple(a + (b - a) * v for a, b in zip(self.start, self.goal))
            self.mix = v if self.before else 1.0
            if v == 1.0:
                self.before = ''
            self.update()

    def glide(self, goal):
        self.fly.stop()
        self.start, self.goal = self.spot, goal
        if motor.config('kdeglobals', 'KDE', 'AnimationDurationFactor', '1') in ('0', '0.0'):      # «menos movimiento»: de golpe
            self.spot, self.mix, self.before = goal, 1.0, ''
            self.update()
        else:
            self.fly.start()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        w, h, (x, y, zoom) = self.width(), self.height(), self.spot
        side = min(ciudad.WW / w, ciudad.WH / h) / zoom
        wide, tall = w * side, h * side
        free = 0 if self.narrow() else .17 * wide * (1 - 1 / max(1.0001, zoom)) * 2          # el edificio, en el hueco que deja el panel
        left = min(max(0, x * ciudad.WW - wide / 2 - free), ciudad.WW - wide)
        top = min(max(0, y * ciudad.WH - tall / 2), ciudad.WH - tall)
        area = QRectF(left, top, wide, tall)
        if self.before and self.mix < 1:
            p.drawPixmap(QRectF(0, 0, w, h), self.picture(self.before), area)
            p.setOpacity(self.mix)
        p.drawPixmap(QRectF(0, 0, w, h), self.picture(self.sky), area)
        p.setOpacity(1)
        box, night = QRectF(self.panel.geometry()), vitral.HOURS[self.sky]['dark']
        shape = QPainterPath()
        shape.addRoundedRect(box, 26, 26)
        p.save()
        p.setClipPath(shape)
        p.fillPath(shape, QColor(9, 34, 46, 226) if night else QColor(250, 252, 250, 232))
        shine = QLinearGradient(box.topLeft(), box.bottomRight())
        shine.setColorAt(0, QColor(255, 255, 255, 46 if night else 130))
        shine.setColorAt(.35, QColor(255, 255, 255, 0))
        p.fillPath(shape, shine)
        color = QColor(PALETTE[max(0, self.k) % len(PALETTE)])
        at = [QPointF(box.right(), box.top()), QPointF(box.right() - 190, box.top()), QPointF(box.right() - 96, box.top() + 66), QPointF(box.right(), box.top() + 128), QPointF(box.right() - 290, box.top()), QPointF(box.right() - 178, box.top() + 44)]
        p.setPen(QPen(QColor(255, 255, 255, 50 if night else 140), .9))
        for k, tri in enumerate(((0, 1, 2), (0, 2, 3), (1, 4, 5), (1, 5, 2))):
            c = QColor(color).lighter((122, 96, 108, 86)[k])
            c.setAlpha((120, 100, 54, 74)[k])
            p.setBrush(c)
            p.drawPolygon(QPolygonF([at[i] for i in tri]))
        p.restore()
        p.setPen(QPen(QColor(255, 255, 255, 120), 1.2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(shape)

    def narrow(self):
        return self.width() < 820

    def resizeEvent(self, event):
        super().resizeEvent(event)
        w, h = self.width(), self.height()
        wide = w - 40 if self.narrow() else min(520, int(w * .46))
        tall = min(h - 40, 560)
        self.panel.setGeometry(20 if self.narrow() else 44, (h - tall) // 2, wide, tall)

    # ---------- los pasos ----------
    def go(self, k):
        if not 0 <= k < len(STEPS) or k == self.k:
            return
        self.k = k
        key, ident, zoom = STEPS[k]
        a = ciudad.BY_ID.get(ident)
        self.glide((a['x'] / ciudad.WW, a['y'] / ciudad.WH - .03, zoom) if a else (.5, .5, zoom))
        self.steps.show_of(k)
        self.b_back.setVisible(k > 0)
        self.b_next.setText('Empezar' if not k else 'Entrar en Ágora' if k == len(STEPS) - 1 else 'Seguir')
        self.head.setStyleSheet(f"font-size:{52 if key == 'hola' else 34}px;font-weight:800;")
        self.fresh()
        getattr(self, 'do_' + key)()
        self.body.addStretch()

    def fresh(self):
        empty(self.body)
        while self.body.count():
            self.body.takeAt(0)
        self.area.verticalScrollBar().setValue(0)

    def next(self):
        if self.k == len(STEPS) - 1:
            self.close()
        else:
            self.go(self.k + 1)

    def tell(self, title, words):
        self.head.setText(title)
        self.words.setText(words)

    def load(self, fn, done):
        """Lee por detrás; si ya has pasado de página, se olvida."""
        k = self.k
        behind(self, fn, lambda v: done(v) if casa.alive(self) and k == self.k and not isinstance(v, Exception) else None, 'bienvenida')

    def act(self, fn, *args):
        behind(self, lambda: fn(*args), lambda v: self.say(str(v) if isinstance(v, ValueError) else 'No se ha podido cambiar.') if isinstance(v, Exception) else None, 'bienvenida-cambia', 1)

    def tile(self, title, detail, color, fn, icon):
        self.body.insertWidget(self.body.count() - (1 if self.body.count() and self.body.itemAt(self.body.count() - 1).spacerItem() else 0), Losa(title, detail, color, fn, icon))

    @staticmethod
    def own(script, *args):
        casa.run(['/usr/bin/python', casa.HERE / script, *args])

    def do_hola(self):
        who = pwd.getpwuid(os.getuid())
        name = (who.pw_gecos.split(',')[0].split() or [who.pw_name])[0]
        self.tell('Ágora', f'Hola, {name[:1].upper() + name[1:]}. Esta es tu ciudad: cada edificio sabe hacer algo, y todos trabajan para ti.')
        self.body.addWidget(label('Vamos a dejarla a tu gusto. Son dos minutos, y lo que no te apetezca ahora lo cambias luego en Ajustes.', '', True))

    def do_luz(self):
        self.tell('¿Qué luz te gusta?', 'Toca una y mira la ciudad.')
        for key, name, detail, icon, color in (('dia', 'Día', 'Vidrio claro, para mucha luz', 'dia', '#8cc8ff'), ('tarde', 'Tarde', 'Cálido', 'tarde', '#ff8f6b'), ('noche', 'Noche', 'Oscuro, descansa la vista', 'noche', '#9b6be0'), ('auto', 'Que cambie con la hora', 'De día clara, de noche oscura', 'agora', '#f5b21d')):
            b = Losa(name, detail, color, lambda k=key: self.light(k), icon, True)
            b.setCheckable(True)
            b.setChecked(vitral.chosen() == key)
            self.body.addWidget(b)

    def light(self, key):
        if not casa.hub_call('Ir', 'hora:' + key):
            vitral.choose(key)
        QTimer.singleShot(250, lambda: casa.alive(self) and self.shell.beat())

    def dressed(self):
        super().dressed()
        new = vitral.hour()
        if new != self.sky:
            self.before, self.sky, self.mix = self.sky, new, 0.0
            self.glide(self.goal)
        if STEPS[self.k][0] == 'luz':
            self.fresh()
            self.do_luz()
            self.body.addStretch()

    def do_red(self):
        self.tell('Internet', 'Para el correo, la música y las IA. Lo demás funciona sin conexión.')

        def came(got):
            now = next((r for r in got['redes'] if r['ahora']), None)
            self.tile(f"Ya estás en {now['nombre']}" if now else 'Elegir una red', 'Cambiar de red' if now else 'Se abre Ajustes y vuelves aquí', '#25c0c8', lambda: self.own('ajustes.py', 'red'), 'web')
        self.tile('Bluetooth', 'Auriculares, ratón, mandos', '#5a8df0', lambda: casa.hub_call('Control', 'bluetooth'), 'conexiones')
        self.load(motor.wifi, came)

    def do_cuentas(self):
        self.tell('Tus cosas', 'Conecta solo lo que uses. Las contraseñas se escriben en cada servicio, no aquí.')
        self.tile('Claude y ChatGPT', 'Con tu cuenta, para que te ayuden en cada ventana', '#ff8a63', lambda: casa.hub_call('Ir', 'pagina:settings'), 'claude')
        self.tile('Correo', 'Gmail, Outlook o cualquier otro', '#5a8df0', lambda: self.own('correo.py'), 'correo')
        self.tile('Música', 'YouTube, radios y tus discos, sin cuenta', '#ee4f9b', lambda: self.own('melodia.py'), 'musica')
        self.tile('Agenda', 'Añade el calendario que ya usas', '#5a8df0', lambda: self.own('agenda.py'), 'agenda')
        self.tile('El móvil', 'Archivos, avisos y mando a distancia', '#2fd3a0', lambda: casa.hub_call('Ir', 'lamina:telefono'), 'conexiones')

    def do_casa(self):
        self.tell('Tu casa, cerrada', 'Que nadie mire cuando te levantas.')

        def came(minutes):
            times = [(3, 'A los 3 minutos'), (5, 'A los 5 minutos'), (10, 'A los 10 minutos'), (15, 'A los 15 minutos'), (30, 'A la media hora'), (0, 'Nunca')]
            times = times if minutes in dict(times) else [(minutes, f'A los {minutes} minutos'), *times]
            self.body.insertWidget(0, line('Bloquear solo', 'Al volver pide tu contraseña', choice(times, minutes, lambda v: self.act(motor.lock_set, v))))
        self.load(motor.lock, came)
        self.tile('Llaves', 'Tus contraseñas, cifradas y a un toque', '#f5b21d', lambda: self.own('llaves.py'), 'llaves')
        self.tile('Impresora y escáner', 'Si tienes, se añaden aquí', '#2f7de0', lambda: self.own('ajustes.py', 'imprimir'), 'archivos')

    def do_facil(self):
        self.tell('Que te sea cómodo', 'Ver, oír y manejarlo a tu manera.')

        def came(got):
            for w in (line('Cursor', '', choice([(24, 'Normal'), (36, 'Grande'), (48, 'Muy grande')], got['cursor'], lambda v: self.act(motor.cursor, v))),
                      line('Menos movimiento', 'Sin animaciones', switch(got['quieto'], lambda on: self.act(motor.still, on))),
                      line('Ampliar la pantalla', 'Meta y + acerca, Meta y − aleja', switch(got['lupa'], lambda on: self.act(motor.magnifier, on))),
                      line('Letra más grande, teclado en pantalla, lector', '', act('Ver todo', lambda: self.own('ajustes.py', 'facil')))):
                self.body.insertWidget(self.body.count() - 1, w)
        self.load(motor.ease, came)

    def do_moverse(self):
        self.tell('Cómo se vive aquí', 'Cuatro cosas y ya te mueves.')
        self.tile('La tecla Windows', 'Todas tus aplicaciones', '#4f7fd6', lambda: casa.hub_call('Ir', 'pagina:apps'), 'apps')
        self.tile('La cápsula de arriba', 'Acerca el ratón al borde: busca, apunta, pone música', '#25c0c8', lambda: casa.hub_call('Palette'), 'capturas')
        self.tile('Los edificios', 'Toca uno y pídele algo', '#ff8f6b', lambda: casa.hub_call('Ir', 'pagina:agents'), 'ciudad')
        self.tile('«Pedir», en cada ventana', 'La IA ve esa ventana y te echa una mano', '#9b6be0', lambda: casa.hub_call('Ir', 'descubre:ventanas'), 'claude')

    def do_fin(self):
        self.tell('La ciudad es tuya', 'Esto vuelve a salir cuando quieras desde Ajustes, en «Tu cuenta».')
        self.tile('Descubre Ágora', 'Todo lo que sabe hacer, con fotos y un botón para probarlo', '#ffd38a', lambda: (casa.hub_call('Ir', 'descubre:'), self.close()), 'agora')

    def leaving(self):
        casa.write_json(FILE, {'vista': True})
        return True


class Programa(casa.Programa):
    app_id, key, name = APP, 'agora', 'Bienvenida'

    def open(self, what=()):
        w = self.windows[0] if self.windows else self.add(Ventana(self))
        w.show()
        w.activateWindow()
        return w

    def order(self, text):
        try:
            first = bool(json.loads(text).get('primera'))
        except (ValueError, AttributeError):
            first = False
        if not first or not FILE.exists():
            self.open()
        else:
            QTimer.singleShot(0, self.app.quit)


if __name__ == '__main__':
    sys.exit(casa.start(Programa))
