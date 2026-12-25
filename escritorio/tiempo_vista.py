"""Volver a otro día arrastrando el sol, escucharlo y quedarse con su vidriera."""
import datetime
import math
import shutil
import subprocess
import time
from pathlib import Path

from PyQt6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import QColor, QDesktopServices, QPainter, QPen, QPixmap, QPolygonF
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QWidget, QVBoxLayout

import pedidos
import tiempo
import vitral
import vitral_ciudad as ciudad
from pedidos_vista import Teja, clear, label
from vitral_dia import DAYS, MONTHS, sky
from vitral_piezas import ink, soft

BACK = 90                                              # hasta dónde se puede volver, en días


def said(day):
    away = (datetime.date.today() - day).days
    name = f'{DAYS[day.weekday()].capitalize()}, {day.day} de {MONTHS[day.month - 1]}'
    return {0: 'Hoy. ', 1: 'Ayer. '}.get(away, '') + name


class Arco(QWidget):
    """El recorrido del sol en un día. Se arrastra; por los bordes se pasa al día de antes o al de después."""
    moved = pyqtSignal(float)
    turned = pyqtSignal(int)

    def __init__(self, compact):
        super().__init__()
        self.hour, self.data, self.held = 12.0, None, False
        self.setFixedHeight(92 if compact else 112)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName('Hora del día. Flechas para moverte')

    def x(self, hour):
        return 16 + (self.width() - 32) * hour / 24

    def y(self, hour):
        low = self.height() - 30
        return low - (low - 18) * max(0, math.sin(math.pi * (hour - 6.5) / 14.5)) if 6.5 <= hour <= 21 else low

    def to(self, x):
        return (x - 16) / max(1, self.width() - 32) * 24

    def mousePressEvent(self, event):
        self.held = True
        self.setCursor(Qt.CursorShape.ClosedHandCursor)
        self.mouseMoveEvent(event)

    def mouseMoveEvent(self, event):
        if not self.held:
            return
        hour = self.to(event.position().x())
        if hour < -.5 or hour > 24.5:                     # al otro lado de la medianoche
            self.held = False
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            self.turned.emit(-1 if hour < 0 else 1)
        else:
            self.moved.emit(min(23.99, max(0, hour)))

    def mouseReleaseEvent(self, _event):
        self.held = False
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    def keyPressEvent(self, event):
        step = {Qt.Key.Key_Left: -.25, Qt.Key.Key_Right: .25, Qt.Key.Key_PageUp: -3, Qt.Key.Key_PageDown: 3}.get(event.key())
        if step is None:
            return super().keyPressEvent(event)
        hour = self.hour + step
        self.turned.emit(-1 if hour < 0 else 1) if not 0 <= hour < 24 else self.moved.emit(hour)
        return None

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        low, w = self.height() - 30, (self.width() - 32) / 48
        p.setPen(Qt.PenStyle.NoPen)
        for k in range(48):                               # el cielo de cada media hora, hasta la altura del sol
            h = k / 2
            a, b = QPointF(self.x(h), self.y(h)), QPointF(self.x(h + .5), self.y(h + .5))
            c = sky(h + .25)
            c.setAlphaF(.95 if h <= self.hour else .38)
            p.setBrush(c)
            p.drawPolygon(QPolygonF([a, b, QPointF(b.x() + .6, low + 9), QPointF(a.x(), low + 9)]))
        p.setPen(soft())
        p.setFont(ciudad.font(10, 500))
        for h in range(0, 25, 3):
            p.drawText(QRectF(self.x(h) - 24, low + 12, 48, 16), Qt.AlignmentFlag.AlignCenter, f'{h}:00')
        for r in (self.data or {}).get('rows', []):       # lo que pasó, en su sitio
            who = next((k for k in r['team'] if k in ciudad.BY_ID), None)
            c = QColor('#ee4438' if r['kind'] == 'cierre' else ciudad.BY_ID[who]['col'] if who else '#ffd38a')
            p.setPen(QPen(QColor(255, 255, 255, 220), 1.2))
            p.setBrush(c)
            big = 5 if r['kind'] == 'pedido' else 3.2
            p.drawEllipse(QPointF(self.x(r['h']), low + 2), big, big)
        at = QPointF(self.x(self.hour), self.y(self.hour))
        sun = 6.5 <= self.hour <= 21
        p.setPen(Qt.PenStyle.NoPen)
        glow = QColor('#ffe2a0' if sun else '#cfe0ff')
        for r, a in ((19, 60), (14, 110)):
            glow.setAlpha(a)
            p.setBrush(glow)
            p.drawEllipse(at, r, r)
        p.setBrush(QColor('#ffb347' if sun else '#e8eefc'))
        p.setPen(QPen(ink() if self.hasFocus() else QColor('#ffffff'), 2))
        p.drawEllipse(at, 9.5, 9.5)


class Viaje(QFrame):
    """La caja de abajo: el día, el sol, lo que pasaba a esa hora y el botón de escucharlo."""

    def __init__(self, screen):
        super().__init__(screen)
        self.screen, self.hub, self.day, self.hour = screen, screen.hub, datetime.date.today(), 12.0
        self.data, self.player, self.music, self.fired, self.left_city, self.shown, self.ticket = None, None, None, 0, False, None, 0
        self.setObjectName('lamina')
        v = QVBoxLayout(self)
        v.setContentsMargins(16, 10, 16, 12)
        v.setSpacing(6)
        row = QHBoxLayout()
        row.setSpacing(4)
        row.addWidget(vitral.small_button('‹', lambda: self.turn(-1), 'El día de antes'))
        self.title = QLabel()
        self.title.setObjectName('laminaTitulo')
        row.addWidget(self.title)
        self.after = vitral.small_button('›', lambda: self.turn(1), 'El día de después')
        row.addWidget(self.after)
        self.sum = label('', wrap=False)
        row.addWidget(self.sum, 1)
        self.play = QPushButton('Escuchar este día')
        self.play.setObjectName('primary')
        self.play.setToolTip('Cada edificio que trabajó es un instrumento. Al final queda la vidriera del día')
        self.play.clicked.connect(self.listen)
        row.addWidget(self.play)
        self.window = vitral.small_button('Su vidriera', self.show_rose, 'Ver la vidriera de este día, sin música')
        row.addWidget(self.window)
        row.addWidget(vitral.small_button('Volver a ahora ✕', self.toggle, 'Volver a ahora (Esc)'))
        v.addLayout(row)
        self.arc = Arco(screen.compact)
        self.arc.moved.connect(self.go)
        self.arc.turned.connect(self.turn)
        v.addWidget(self.arc)
        self.now = QHBoxLayout()
        self.now.setSpacing(8)
        holder = QWidget()
        holder.setLayout(self.now)
        holder.setFixedHeight(60)
        self.now.setContentsMargins(0, 0, 0, 0)
        v.addWidget(holder)
        self.beat = QTimer(self)
        self.beat.setInterval(66)
        self.beat.timeout.connect(self.step)
        self.hide()

    # ----- entrar y salir -----
    def toggle(self):
        s = self.screen
        if self.isVisible():
            self.stop()
            self.hide()
            view = s.pages.get('workspace')
            if view is not None:
                view.port.set_era(None)
            if self.left_city:
                s.set_city(False)
            s.dock_mark = ''
            s.tell_city(self.hub.state)
            return s.glass_sync()
        for c in list(s.compas):
            if s.compact or c.key == 'cables':
                s.close_compa(c.key)
        if s.pedir.isVisible():
            s.pedir.toggle()
        if s.here() != 'workspace':
            s.page('workspace')
        self.left_city = not s.city_mode and bool(s.pages['workspace'].shown())
        if self.left_city:
            s.set_city(True)
        now = time.localtime()
        self.hour = now.tm_hour + now.tm_min / 60
        self.show()
        self.raise_()
        self.load(datetime.date.today())
        self.arc.setFocus()
        return s.glass_sync()

    def place(self):
        room = min([self.screen.width()] + [c.mapTo(self.screen, QPoint(0, 0)).x() for c in self.screen.compas if c.isVisible()])
        wide = min(1080, room - 40)
        self.layout().activate()
        tall = self.layout().sizeHint().height()
        self.setGeometry((room - wide) // 2, self.screen.dock.y() + self.screen.dock.over - tall - 30, wide, tall)

    # ----- el día -----
    def turn(self, way):
        day = self.day + datetime.timedelta(days=way)
        if day > datetime.date.today():
            return None
        if (datetime.date.today() - day).days > BACK:
            return self.screen.toast('Volver a otro día', f'Guardo la vuelta de los últimos {BACK} días.')
        self.stop()
        self.hour = 23.9 if way < 0 else 0
        return self.load(day)

    def load(self, day):
        self.day, self.data, self.music = day, None, None
        self.title.setText(said(day))
        self.sum.setText('Volviendo…')
        self.after.setEnabled(day < datetime.date.today())
        self.play.setEnabled(False)
        self.window.setEnabled(False)
        self.ticket += 1
        asked, mine = list(self.hub.pedidos), self.ticket

        def ready(data):
            if mine != self.ticket:
                return
            self.data = self.arc.data = data
            self.sum.setText(tiempo.resume(data))
            self.play.setEnabled(True)
            self.window.setEnabled(True)
            self.go(min(self.hour, data['until']))
        self.hub.submit(f'dia-{mine}', lambda: tiempo.day(day, asked), ready)
        self.go(self.hour)

    def go(self, hour, rush=1.0):
        """Poner la ciudad como estaba a esa hora."""
        if self.data:
            hour = min(hour, self.data['until'])
        self.hour = self.arc.hour = hour
        self.arc.update()
        view = self.screen.pages.get('workspace')
        rows = (self.data or {}).get('rows', [])
        here = [r for r in rows if r['h'] <= hour <= max(r['end'], r['h'] + .35)]
        if view is not None:
            port = view.port
            port.set_era(hour, rush)
            from pedidos_vista import color_of
            before = [r for r in rows if r['kind'] == 'pedido' and r['h'] <= hour]
            port.life.set_asked([(color_of(r['row']), r in here) for r in before[::-1]])
            port.life.set_links([('plaza', k, r['motor'] or 'codex', r['text']) for r in here if r['kind'] == 'pedido' for k in r['team'][:5] if k in ciudad.BY_ID])
            self.screen.glass.set_working({k: r['text'][:90] for r in here for k in r['team']})
        self.tell(hour, here)

    def tell(self, hour, here):
        """Lo de esa hora, con sus archivos a mano."""
        rows = (self.data or {}).get('rows', [])
        show = (here or [r for r in rows if r['h'] <= hour][-1:])[-2:]
        files = [f for r in show for f in r['files']] or [p for h, p in (self.data or {}).get('files', []) if abs(h - hour) < .4]
        files = [f for f in dict.fromkeys(files) if Path(f).is_file()][:1 if self.screen.compact else 2]
        mark = ([(r['at'], r['text']) for r in show], files, self.data is None)
        clock = f'{int(hour)}:{int(hour % 1 * 60):02d}'
        if mark == self.shown and self.now.count():
            return self.clock.setText(clock)
        self.shown = mark
        clear(self.now)
        self.clock = label(clock, 'metric', False)
        self.clock.setFixedWidth(68)
        self.now.addWidget(self.clock)
        text = ' '.join(show[-1]['text'].split()) if show else 'Nada apuntado todavía a esta hora.' if self.data else ''
        when = '' if not show or here else f"Lo último, a las {time.strftime('%H:%M', time.localtime(show[-1]['at']))}. "
        places = ', '.join(ciudad.BY_ID[k]['lugar'] for k in (show[-1]['team'] if show else []) if k in ciudad.BY_ID)
        about = label((when + text)[:170] + (f'\n{places}' if places else ''))
        self.now.addWidget(about, 1)
        for f in files:
            tile = Teja(Path(f).name, lambda f=f: QDesktopServices.openUrl(QUrl.fromLocalFile(f)), pedidos.short(f), 'en ' + Path(f).parent.name).short()
            tile.setFixedWidth(180 if self.screen.compact else 210)
            self.now.addWidget(tile)
        return None

    # ----- el concierto -----
    def first(self):
        """Se empieza una hora antes de que pasara algo: la madrugada vacía no se escucha entera."""
        hours = [r['h'] for r in self.data['rows']] + [h for h, _ in self.data['files']]
        return max(0, min(int(min(hours, default=7)) - 1, 8))

    def listen(self):
        if self.player is not None or self.beat.isActive():
            return self.stop()
        if self.music:
            return self.start(self.music)
        self.play.setText('Componiendo…')
        self.play.setEnabled(False)
        data, mine, start = self.data, self.ticket, self.first()

        def work():
            import concierto
            ciudad.CACHE.mkdir(parents=True, exist_ok=True)
            return concierto.save(data, ciudad.CACHE / f'concierto-{self.screen.role}.wav', start)

        def ready(path):
            if mine != self.ticket or not self.isVisible():
                return
            self.music = path
            self.start(path)
        return self.hub.submit(f'concierto-{mine}', work, ready)

    def start(self, path):
        import concierto
        self.play.setEnabled(True)
        self.play.setText('Parar')
        try:
            self.player = subprocess.Popen(['pw-play', '--volume', '0.8', str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:                                  # sin sonido, se ve igual
            self.player = None
        self.begun, self.fired = time.monotonic() + .15, self.first()
        self.bar = concierto.BAR
        self.sparks = sorted([(r['h'], k, None) for r in self.data['rows'] for k in (r['team'] or ['plaza'])] + [(h, 'plaza', '#ffe3a8') for h, _ in self.data['files'][:90]], key=lambda s: s[0])
        self.sparks = [s for s in self.sparks if s[0] >= self.fired]
        self.beat.start()

    def step(self):
        hour = self.first() + max(0, time.monotonic() - self.begun) / self.bar
        view = self.screen.pages.get('workspace')
        while self.sparks and self.sparks[0][0] <= hour:
            _h, who, color = self.sparks.pop(0)
            if view is not None:
                view.port.life.ping(who, color)
        if hour >= self.data['until']:
            self.beat.stop()                             # la música se apaga sola debajo de la vidriera
            self.play.setText('Escuchar otra vez')
            self.go(self.data['until'])
            self.player_end()
            return self.show_rose()
        return self.go(hour, 5)

    def player_end(self):
        old, self.player = self.player, None
        if old is not None:
            QTimer.singleShot(6000, lambda: old.poll())      # recoge el proceso al acabar

    def stop(self):
        self.beat.stop()
        if self.player is not None and self.player.poll() is None:
            self.player.terminate()
            self.player_end()
        self.player = None
        self.play.setText('Escuchar otra vez' if self.music else 'Escuchar este día')
        view = self.screen.pages.get('workspace')
        if view is not None:
            view.port.rush = 1.0

    def show_rose(self):
        if not self.data:
            return
        data, mine, size = self.data, self.ticket, int(min(self.screen.width(), self.screen.height()) * .78 * self.screen.devicePixelRatioF())

        def work():
            import concierto
            return concierto.rose(data, size)

        def ready(image):
            if mine == self.ticket and self.isVisible():
                if self.screen.rosa is None:
                    self.screen.rosa = Rosa(self.screen)
                self.screen.rosa.open(self, image)
        self.hub.submit(f'vidriera-{mine}', work, ready)


class Rosa(QWidget):
    """La vidriera del día, a toda la pantalla."""

    def __init__(self, screen):
        super().__init__(screen)
        self.screen, self.trip, self.image, self.age = screen, None, None, 0.0
        self.row = QWidget(self)
        line = QHBoxLayout(self.row)
        line.setContentsMargins(0, 0, 0, 0)
        line.setSpacing(8)
        self.keep = QPushButton('Guardar la vidriera')
        self.keep.setObjectName('primary')
        self.keep.clicked.connect(self.save)
        self.sound = QPushButton('Guardar la música')
        self.sound.clicked.connect(self.save_music)
        for b in (self.keep, self.sound):
            line.addWidget(b)
        close = QPushButton('Cerrar')
        close.clicked.connect(self.leave)
        line.addWidget(close)
        self.row.setStyleSheet('QPushButton{color:#fff6e0;background:rgba(255,255,255,30);border:1px solid rgba(255,255,255,70);}QPushButton#primary{color:#1b2a30;background:#ff8f6b;}')
        self.beat = QTimer(self)
        self.beat.setInterval(33)
        self.beat.timeout.connect(self.step)
        self.hide()

    def open(self, trip, image):
        self.trip, self.image, self.age, self.last = trip, QPixmap.fromImage(image), 0.0, time.monotonic()
        self.sound.setVisible(bool(trip.music))
        self.setGeometry(self.screen.rect())
        wide = self.row.sizeHint().width()
        self.row.setGeometry((self.width() - wide) // 2, self.height() - 58, wide, 40)
        self.show()
        self.raise_()
        self.keep.setFocus()
        self.beat.start()

    def leave(self):
        self.beat.stop()
        self.hide()
        self.image = None
        self.screen.glass_sync()

    def step(self):
        now = time.monotonic()
        self.age, self.last = min(1, self.age + min(.08, now - self.last) / 2.2), now
        if self.age >= 1:
            self.beat.stop()
        self.update()

    def mousePressEvent(self, event):
        event.accept()                                   # lo de debajo no se toca

    def keyPressEvent(self, event):
        self.leave() if event.key() == Qt.Key.Key_Escape else super().keyPressEvent(event)

    def paintEvent(self, _event):
        if self.image is None:
            return
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        k = 1 - (1 - self.age) ** 3
        p.fillRect(self.rect(), QColor(5, 18, 27, int(236 * min(1, k * 1.4))))
        side = min(self.width(), self.height()) * .78
        p.save()
        p.translate(self.width() / 2, self.height() * .435)
        p.rotate((1 - k) * -70)
        p.scale(.25 + .75 * k, .25 + .75 * k)
        p.setOpacity(min(1, k * 1.5))
        p.drawPixmap(QRectF(-side / 2, -side / 2, side, side), self.image, QRectF(self.image.rect()))
        p.restore()
        p.setOpacity(max(0, k * 2 - 1))
        p.setPen(QColor('#fff6e0'))
        p.setFont(ciudad.font(self.height() * .026, 600))
        p.drawText(QRectF(0, self.height() * .838, self.width(), self.height() * .04), Qt.AlignmentFlag.AlignCenter, said(self.trip.day))
        p.setPen(QColor('#b9d3d8'))
        p.setFont(ciudad.font(self.height() * .0165, 500))
        p.drawText(QRectF(0, self.height() * .878, self.width(), self.height() * .03), Qt.AlignmentFlag.AlignCenter, tiempo.resume(self.trip.data))

    # ----- quedársela -----
    def home(self, ending):
        folder = pedidos.bases()['imagen'] / 'Vidrieras'
        folder.mkdir(parents=True, exist_ok=True)
        return folder / f'{self.trip.day.isoformat()}{ending}'

    def told(self, path):
        self.screen.toast('Guardado', pedidos.short(path))
        self.screen.glass_sync()

    def save(self):
        data, title, line = self.trip.data, f'{DAYS[self.trip.day.weekday()].capitalize()}, {self.trip.day.day} de {MONTHS[self.trip.day.month - 1]}', tiempo.resume(self.trip.data)

        def work():
            import concierto
            path = self.home('.png')
            if not concierto.poster(data, title, line).save(str(path)):
                raise OSError('No se ha podido escribir la imagen')
            return path
        self.screen.hub.submit('guardar-vidriera', work, self.told)

    def save_music(self):
        try:
            path = self.home('.wav')
            shutil.copyfile(self.trip.music, path)
        except OSError as error:
            return self.screen.toast('No se ha guardado', str(error))
        return self.told(path)
