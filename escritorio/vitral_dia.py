"""Tu día: el día entero como una vidriera de veinticuatro horas, y debajo lo que pasa, lo que viene y tu equipo."""
import datetime
import time

from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPen, QPolygonF
from PyQt6.QtWidgets import QHBoxLayout, QLineEdit, QStackedWidget, QTabBar, QVBoxLayout, QWidget

import agenda_motor
import lazos
import vitral
import vitral_ciudad as ciudad
from vitral_piezas import Aro, Placa, button, column, ink, label, soft

DAYS = ('lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo')
MONTHS = ('enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre')
# El color del cielo a cada hora, sobre un día de amanecer a las 7 y anochecer a las 20; se estira al sol de hoy.
SKY = ((0, '#1b2a5c'), (5, '#33347c'), (6.5, '#a4508f'), (7.5, '#ff8f6b'), (9, '#ffd38a'), (12, '#8cd2f0'), (16, '#7cc4f0'), (18.5, '#ffc06e'), (19.8, '#ff7f6e'), (21, '#8a4a9e'), (23, '#2c3474'), (24, '#1b2a5c'))


def mix(a, b, t):
    a, b = QColor(a), QColor(b)
    return QColor(*(round(x + (y - x) * t) for x, y in zip((a.red(), a.green(), a.blue()), (b.red(), b.green(), b.blue()))))


def sky(hour, rise=7.0, sunset=20.0):
    """Color del cielo a esa hora con el sol de hoy."""
    if hour < rise:
        at = hour / max(.1, rise) * 7
    elif hour < sunset:
        at = 7 + (hour - rise) / max(.1, sunset - rise) * 13
    else:
        at = 20 + (hour - sunset) / max(.1, 24 - sunset) * 4
    for (h0, c0), (h1, c1) in zip(SKY, SKY[1:]):
        if h0 <= at <= h1:
            return mix(c0, c1, (at - h0) / (h1 - h0))
    return QColor(SKY[0][1])


class Banda(QWidget):
    """Las veinticuatro horas de hoy. Encima, la temperatura; dentro, tus citas; la línea clara es ahora."""
    opened = pyqtSignal()

    def __init__(self, compact):
        super().__init__()
        self.compact, self.sun, self.temps, self.events, self.minute = compact, (7.0, 20.0), {}, [], -1
        self.setFixedHeight(104 if compact else 150)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName('Las veinticuatro horas de hoy')

    def show_data(self, weather, hours, events):
        clock = lambda stamp: (lambda t: t.hour + t.minute / 60)(datetime.datetime.fromtimestamp(stamp))
        sun = (clock(weather['sunrise']), clock(weather['sunset'])) if weather and weather.get('sunrise') else self.sun
        today = datetime.date.today()
        temps = {datetime.datetime.fromtimestamp(h['t']).hour: (round(h['temp']), h.get('pop') or 0) for h in hours or [] if datetime.date.fromtimestamp(h['t']) == today}
        rows = []
        for e in events or []:
            start = str(e.get('start', ''))
            if start[:10] == today.isoformat() and len(start) > 15:
                rows.append((int(start[11:13]) + int(start[14:16]) / 60, e.get('title') or 'Cita'))
        now = time.localtime()
        state = (sun, temps, rows, now.tm_hour * 60 + now.tm_min)
        if state != (self.sun, self.temps, self.events, self.minute):
            self.sun, self.temps, self.events, self.minute = state
            self.setAccessibleDescription('. '.join(f'{int(h)}:{round(h % 1 * 60):02d} {t}' for h, t in rows) or 'Sin citas hoy')
            self.update()

    def mouseReleaseEvent(self, _event):
        self.opened.emit()

    def mouseMoveEvent(self, event):
        hour = min(23, int(event.position().x() / max(1, self.width()) * 24))
        here = [f'{int(h)}:{round(h % 1 * 60):02d}  {t}' for h, t in self.events if int(h) == hour]
        temp = self.temps.get(hour)
        self.setToolTip('\n'.join([f'{hour}:00' + (f' · {temp[0]}° · lluvia {temp[1]} %' if temp else '')] + here))

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h, step = self.width(), self.height(), self.width() / 24
        top, low = 20, h - 20
        lean = lambda k: 0 if k in (0, 24) else (9, -7, 5, -10)[k % 4]
        now = self.minute / 60
        for k in range(24):
            a, b = k * step, (k + 1) * step
            color = sky(k + .5, *self.sun)
            middle = top + (low - top) * (.36 + .3 * ((k * 7) % 5) / 5)
            pieces = ((QPointF(a + lean(k), top), QPointF(b + lean(k + 1), top), QPointF(b, middle), QPointF(a, middle + 7)),
                      (QPointF(a, middle + 7), QPointF(b, middle), QPointF(b - lean(k + 1), low), QPointF(a - lean(k), low)))
            for j, piece in enumerate(pieces):
                tint = color.lighter((112, 94)[j] + (k % 3) * 5)
                tint.setAlphaF(.42 if k + 1 <= now else .95)          # lo que ya pasó se apaga
                p.setPen(QPen(QColor(255, 255, 255, 105), 1.1))
                p.setBrush(tint)
                p.drawPolygon(QPolygonF(list(piece)))
            p.setFont(ciudad.font(10 if self.compact else 11, 500))
            p.setPen(soft())
            if k % (3 if self.compact else 2) == 0:
                p.drawText(QRectF(a + 2, low + 2, 60, 17), Qt.AlignmentFlag.AlignVCenter, f'{k}:00')
            if k in self.temps:
                temp, rain = self.temps[k]
                p.setPen(QColor('#7cc4f0') if rain >= 50 and vitral.dark() else ink())
                p.drawText(QRectF(a, 0, step, 18), Qt.AlignmentFlag.AlignCenter, f'{temp}°')
        p.setFont(ciudad.font(11 if self.compact else 12, 650))
        ends = [-1.0, -1.0, -1.0]
        for at, title in self.events:
            x = at * step
            lane = next((i for i, end in enumerate(ends) if end < x), 2)
            text = f'{int(at)}:{round(at % 1 * 60):02d}  ' + title
            text = p.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, int(min(230, max(step * 2.6, 110))))
            wide, high = p.fontMetrics().horizontalAdvance(text) + 18, 21 if self.compact else 25
            x = min(x, w - wide - 2)
            box = QRectF(x, top + 7 + lane * (high + 4), wide, high)
            ends[lane] = x + wide + 6
            p.setPen(QPen(QColor('#ff8f6b'), 1.5))
            p.setBrush(QColor(8, 30, 42, 226) if vitral.dark() else QColor(255, 255, 255, 236))
            p.drawRoundedRect(box, 8, 8)
            p.setPen(ink())
            p.drawText(box, Qt.AlignmentFlag.AlignCenter, text)
        x = now * step
        p.setPen(QPen(QColor('#ffffff'), 2.6))
        p.drawLine(QPointF(x, top - 5), QPointF(x, low + 4))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor('#ff8f6b'))
        p.drawEllipse(QPointF(x, top - 5), 5, 5)


class Dia(QWidget):
    """La página. Deja en la pantalla las piezas que centro.refresh rellena cada segundo."""

    def __init__(self, screen):
        super().__init__()
        from iconos import Working
        from motores import Engines
        from nimbo_visuales import RichBubble
        import sys
        Orb = (sys.modules.get("centro") or sys.modules["__main__"]).Orb
        from pluma import Pluma
        self.screen, self.hub, self.hours_at, self.shown = screen, screen.hub, 0, None
        s, compact = screen, screen.compact
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(9 if compact else 14)

        # Saludo, voz y la caja para pedir
        top = QHBoxLayout()
        top.setSpacing(16)
        s.orb = Orb()
        s.orb.source, s.orb.low_power = s.hub, s.hub.routines.saving
        s.orb.setFixedSize(84 if compact else 118, 84 if compact else 118)
        s.pluma = Pluma(s.orb)
        words = QVBoxLayout()
        words.setSpacing(2)
        words.addStretch()
        s.voicestate = label('', 'habitatGreeting')
        s.substate = label('')
        words.addWidget(s.voicestate)
        words.addWidget(s.substate)
        words.addStretch()
        ask = QVBoxLayout()
        ask.setSpacing(7)
        ask.addStretch()
        line = QHBoxLayout()
        line.setSpacing(7)
        s.query = QLineEdit()
        s.query.setObjectName('habitatPrompt')
        s.query.setAccessibleName('Pedir algo a Ágora')
        s.query.returnPressed.connect(s.send)
        line.addWidget(s.query, 1)
        line.addWidget(button('Preguntar', s.send, True))
        ask.addLayout(line)
        more = QHBoxLayout()
        more.setSpacing(7)
        for text, fn, tip in (('Hablar', s.talk, 'Ágora te escucha'), ('Adjuntar', s.compose_attach, 'Llevar un archivo a la conversación'), ('Enseñar la pantalla', s.compose_photo, 'Captura para la conversación'),
                              ('Parte del día', s.day_brief, 'Resumen de hoy. Gasta cuota del motor')):
            more.addWidget(button(text, fn, tip=tip))
        more.addStretch()
        ask.addLayout(more)
        ask.addStretch()
        top.addWidget(s.orb)
        top.addLayout(words, 5)
        top.addLayout(ask, 6)
        box.addLayout(top)

        self.band = Banda(compact)
        self.band.opened.connect(lambda: lazos.orden('agenda.py', {}))
        box.addWidget(self.band)

        # Lo que pasa, lo que viene y el equipo; o la respuesta, si has preguntado
        s.center_content = QStackedWidget()
        three = QWidget()
        row = QHBoxLayout(three)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(10 if compact else 14)

        from descubre import Tarjeta
        left, pair = QVBoxLayout(), QHBoxLayout()         # las dos tarjetas y, debajo, a lo ancho de ambas, «Descubre Ágora»
        for lay in (left, pair):
            lay.setSpacing(10 if compact else 14)
        now = Placa('Ahora mismo', '#7cc4f0', 3)
        now.head.addWidget(vitral.small_button('Ver quién trabaja', lambda: s.page('agents'), 'La ciudad, con el trabajo al lado'))
        s.working = Working(compact)
        s.working.chosen.connect(s.open_work)
        now.box.addWidget(s.working)
        s.latest = label('', 'muted')
        s.latest.setMaximumHeight(52)
        now.box.addWidget(s.latest)
        now.box.addStretch()
        from actualizar_vista import Tarjeta as Sistema
        s.update_card = Sistema(s)
        stack = QVBoxLayout()
        stack.setSpacing(10 if compact else 14)
        stack.addWidget(now, 1)
        stack.addWidget(s.update_card)
        from visitas_vista import Linea
        s.dream_line = Linea(s)
        stack.addWidget(s.dream_line)
        from obrador_vista import Linea as Taller
        s.shop_line = Taller(s)
        stack.addWidget(s.shop_line)
        pair.addLayout(stack, 1)

        coming = Placa('Lo que viene', '#ff8f6b', 11)
        coming.head.addWidget(vitral.small_button('Agenda', lambda: lazos.orden('agenda.py', {}), 'Abrir la Agenda'))
        area, self.list = column((0, 0, 4, 0), 5)
        coming.box.addWidget(area, 1)
        pair.addWidget(coming, 1)
        s.update_card.beside(now, coming)
        left.addLayout(pair, 1)
        self.discover = Tarjeta(s)
        left.addWidget(self.discover)
        row.addLayout(left, 8)

        gear = Placa('Tu equipo', '#2fd3a0', 7)
        gear.head.addWidget(vitral.small_button('Sistema', lambda: s.page('system'), 'Abrir Sistema'))
        rings, s.readouts = QHBoxLayout(), {}
        rings.setSpacing(4)
        for key, title, color in (('cpu', 'Procesador', '#7cc4f0'), ('mem', 'Memoria', '#b78af0'), ('disk', 'Disco', '#f5b21d'), ('battery', 'Batería', '#2fd3a0')):
            s.readouts[key] = Aro(title, color, compact)
            rings.addWidget(s.readouts[key], 1)
        gear.box.addLayout(rings)
        s.uptime, s.network, s.health = label('', 'muted'), label('', 'muted'), label('', 'muted')
        for item in (s.network, s.uptime, s.health):
            if compact and item is s.uptime:
                item.hide()
            gear.box.addWidget(item)
        gear.box.addStretch()
        minds = QHBoxLayout()
        s.corestate = label('', 'muted')
        minds.addWidget(s.corestate, 1)
        minds.addWidget(vitral.small_button('Actualizar límites', lambda: s.hub.refresh_limits(True), 'Con Claude puede hacer una petición mínima a tu cuenta'))
        gear.box.addLayout(minds)
        s.engines = Engines(s)
        gear.box.addWidget(s.engines)
        s.login = button('Iniciar sesión en Claude', s.claude_login, tip='Abre un terminal con el inicio de sesión oficial de Claude Code')
        gear.box.addWidget(s.login)
        s.login.hide()
        row.addWidget(gear, 5)
        s.center_content.addWidget(three)

        s.quick_panel = Placa('', '#ffd38a', 5)
        s.quick_text = RichBubble()
        s.quick_text.setMinimumSize(180, 65)
        s.quick_panel.box.addWidget(s.quick_text, 1)
        foot = QHBoxLayout()
        s.quick_continue = button('Seguir en Conversación', lambda: s.page('chat'), True)
        foot.addWidget(s.quick_continue)
        foot.addWidget(button('Volver a tu día', s.dismiss_quick))
        foot.addStretch()
        s.quick_panel.box.addLayout(foot)
        s.center_content.addWidget(s.quick_panel)
        box.addWidget(s.center_content, 1)
        s.summary_tabs = QTabBar(self)                    # lo consulta el editor de tarjetas
        s.summary_tabs.hide()

    def showEvent(self, event):
        super().showEvent(event)
        if time.time() - self.hours_at > 1800:            # la previsión, cada media hora y solo si se mira
            self.hours_at = time.time()
            import datos

            def got(rows):
                from PyQt6 import sip
                if isinstance(rows, list):
                    self.hub.state['hourly'] = rows
                    if not sip.isdeleted(self):
                        self.tell(self.hub.state)
            self.hub.submit('hourly', datos.hourly, got)
        self.tell(self.hub.state)

    @staticmethod
    def greeting():
        hour = time.localtime().tm_hour
        return 'Buenas noches' if hour < 6 or hour >= 21 else 'Buenos días' if hour < 13 else 'Buenas tardes'

    @staticmethod
    def sentence(weather):
        t = time.localtime()
        text = f'{DAYS[t.tm_wday].capitalize()}, {t.tm_mday} de {MONTHS[t.tm_mon - 1]}.'
        if weather:
            text += f" En {weather['city']}, {weather['temp']:.0f}° y {weather['label'].lower()}, entre {weather['lo']:.0f}° y {weather['hi']:.0f}°."
        return text

    def tell(self, data):
        """Con el estado de Ágora, una vez por segundo si se está viendo."""
        if not self.isVisible():
            return
        far = (data.get('connections') or {}).get('calendar') or []
        events = sorted({(str(e.get('start', ''))[:16], e.get('title')): e for e in [*far, *agenda_motor.near()]}.values(), key=lambda e: str(e.get('start', '')))
        self.band.show_data(data.get('weather'), data.get('hourly'), events)
        import nimbo_programadas
        stamp, rows = time.strftime('%Y-%m-%dT%H:%M'), []
        for e in events:
            start = str(e.get('start', ''))
            if start >= stamp or len(start) <= 10 and start >= stamp[:10]:
                day = '' if start[:10] == stamp[:10] else f'{int(start[8:10])}/{int(start[5:7])}  '
                rows.append((day + (start[11:16] or 'Todo el día'), e.get('title') or 'Cita', '#ff8f6b', 'agenda'))
        for r in nimbo_programadas.rows():
            if r['activa']:
                rows.append((nimbo_programadas.when(r).capitalize(), r['texto'], '#b78af0', 'mine'))
        if rows == self.shown:
            return
        self.shown = rows
        while self.list.count():
            old = self.list.takeAt(0).widget()
            if old:
                old.hide()
                old.deleteLater()
        for when, text, color, page in rows[:12]:
            line = button(f"{when}\n{' '.join(text.split())[:90]}", lambda k=page: lazos.orden('agenda.py', {}) if k == 'agenda' else self.screen.page(k))
            line.setObjectName('habitatTile')
            line.setStyleSheet(f'QPushButton{{border-left:4px solid {color};padding:6px 11px;}}')
            self.list.addWidget(line)
        if not rows:
            self.list.addWidget(label('Nada por delante. Pide una tarea que se repita, por ejemplo: «cada viernes a las 9, resume las facturas de Descargas».', 'muted'))
        self.list.addStretch()
