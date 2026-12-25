"""Por dentro de cada edificio: quién trabaja ahí, qué sabe hacer, qué ha aprendido y vuestra conversación."""
import math
import time

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QMessageBox, QScrollArea, QVBoxLayout, QWidget

import nimbo_agente as agente
import nimbo_habilidades
from ciudad import SCARVES, Actor, City
from conversacion import Fold, button
from nimbo_equipo import TEAM, card
from pedidos import examples
from pedidos_vista import Charla


class Interior(QWidget):
    """Su despacho. La pantalla se mueve cuando trabaja de verdad y la estantería crece con lo que aprende."""

    def __init__(self, key):
        super().__init__()
        self.key, self.text, self.busy, self.books, self.clock, self.unit, self.hits = key, '', False, 0, 0.0, 2.1, []
        self.actor = Actor('dentro-' + key, QPointF())
        self.actor.kind, self.actor.role, self.actor.name, self.actor.scarf = 'agent', key, TEAM[key].title, SCARVES[sum(map(ord, key)) % len(SCARVES)]
        self.setMinimumHeight(150)
        self.setMaximumHeight(215)
        self.timer = QTimer(self)
        self.timer.setInterval(60)
        self.timer.timeout.connect(self.tick)

    def tick(self):
        self.clock += .06
        self.update()

    def showEvent(self, _):
        self.timer.start()

    def hideEvent(self, _):
        self.timer.stop()

    def paintEvent(self, _):
        p, w, h, color, t = QPainter(self), self.width(), self.height(), QColor(TEAM[self.key].color), self.clock
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            clip = QPainterPath()
            clip.addRoundedRect(QRectF(self.rect()), 14, 14)
            p.setClipPath(clip)
            wall = QLinearGradient(0, 0, 0, h * .74)
            soft = QColor(color)
            soft.setAlpha(46)
            p.fillRect(self.rect(), QColor('#f7fbfe'))
            wall.setColorAt(0, soft)
            soft.setAlpha(20)
            wall.setColorAt(1, soft)
            p.fillRect(QRectF(0, 0, w, h * .74), wall)
            p.fillRect(QRectF(0, h * .74, w, h * .26), QColor('#d9c6ac'))
            p.setPen(QPen(QColor('#c9b394'), 1))
            for i in range(1, 9):
                p.drawLine(QPointF(w * i / 9, h * .74), QPointF(w * (i / 9 + (i - 4.5) * .05), h))
            p.setPen(Qt.PenStyle.NoPen)
            p.fillRect(QRectF(0, h * .725, w, h * .02), color.lighter(140))
            # ventana con la hora que es
            hour = time.localtime().tm_hour
            sky = '#27405e' if hour >= 21 or hour < 7 else '#ffd9a8' if hour >= 19 else '#bfe2f7'
            box = QRectF(w * .05, h * .14, w * .17, h * .34)
            p.setPen(QPen(QColor('#ffffff'), 4))
            p.setBrush(QColor(sky))
            p.drawRoundedRect(box, 4, 4)
            p.drawLine(QPointF(box.center().x(), box.top()), QPointF(box.center().x(), box.bottom()))
            p.setPen(Qt.PenStyle.NoPen)
            # estantería: un libro por habilidad
            shelf = QRectF(w * .28, h * .16, w * .19, h * .34)
            p.setBrush(QColor('#a98560'))
            for row in range(2):
                p.drawRect(QRectF(shelf.x(), shelf.y() + shelf.height() * (row + 1) / 2 - 3, shelf.width(), 4))
            for i in range(min(18, self.books + 5)):
                wide = shelf.width() / 9.5
                height = shelf.height() * (.27 + .05 * (i * 7 % 3))
                p.setBrush(QColor(SCARVES[i % len(SCARVES)]) if i < self.books else QColor('#cfdbe4'))
                p.drawRect(QRectF(shelf.x() + 3 + (i % 9) * wide, shelf.y() + shelf.height() * (i // 9 + 1) / 2 - 3 - height, wide - 2, height))
            # escritorio y pantalla
            desk = QRectF(w * .62, h * .6, w * .32, h * .05)
            screen = QRectF(w * .67, h * .24, w * .22, h * .3)
            p.setBrush(QColor('#3b5266'))
            p.drawRect(QRectF(screen.center().x() - 4, screen.bottom(), 8, desk.y() - screen.bottom()))
            p.drawRoundedRect(screen, 5, 5)
            inner = screen.adjusted(4, 4, -4, -4)
            p.setBrush(QColor('#12283a'))
            p.drawRect(inner)
            for i in range(6):
                p.setBrush(QColor(color).lighter(150) if self.busy else QColor('#3a5872'))
                length = .25 + .6 * abs(math.sin(i * 2.1 + (int(t * 3) if self.busy else 0)))
                p.drawRect(QRectF(inner.x() + 6, inner.y() + inner.height() * (.1 + i * .145), (inner.width() - 12) * length, max(2, h * .013)))
            p.setBrush(QColor('#b08a62'))
            p.drawRect(desk)
            p.drawRect(QRectF(desk.x() + 6, desk.bottom(), 6, h * .24))
            p.drawRect(QRectF(desk.right() - 12, desk.bottom(), 6, h * .24))
            # él
            self.actor.pos, self.actor.state = QPointF(w * .55, h * .9), 'trabajando' if self.busy else 'espera'
            self.unit = h / 95
            City.paint_actor(self, p, self.actor)
            if self.text:
                font = QFont('Noto Sans', 9)
                p.setFont(font)
                text = p.fontMetrics().elidedText(self.text, Qt.TextElideMode.ElideRight, int(w * .5))
                wide = p.fontMetrics().horizontalAdvance(text) + 20
                bubble = QRectF(max(6, w * .5 - wide * .7), 7, wide, 22)
                p.setPen(QPen(color, 1.2))
                p.setBrush(QColor('#ffffff'))
                p.drawRoundedRect(bubble, 9, 9)
                p.setPen(QColor('#243d55'))
                p.drawText(bubble, Qt.AlignmentFlag.AlignCenter, text)
        finally:
            p.end()


class Building(QWidget):
    def __init__(self, screen):
        super().__init__()
        self.screen, self.key, self.view, self.agent, self.shown = screen, None, None, None, None
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(14)
        side = QScrollArea()
        side.setWidgetResizable(True)
        side.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        side.setFixedWidth(340 if screen.compact else 430)
        body = QWidget()
        self.side = QVBoxLayout(body)
        self.side.setContentsMargins(0, 0, 8, 0)
        self.side.setSpacing(8)
        side.setWidget(body)
        root.addWidget(side)
        self.main = QVBoxLayout()
        self.main.addWidget(button('Pasar a otro especialista', self.screen.city_handoff))
        root.addLayout(self.main, 1)
        self.beat = QTimer(self)
        self.beat.setInterval(700)
        self.beat.timeout.connect(self.tick)

    def showEvent(self, _):
        self.beat.start()

    def hideEvent(self, _):
        self.beat.stop()

    def enter(self, key, agent=None):
        """agent = {'conv', 'id'}: un ayudante concreto de una conversación o encargo."""
        self.agent = agent
        if key != self.key:
            self.key = key
            if self.view:
                self.view.hide()
                self.main.removeWidget(self.view)
                self.view.deleteLater()
            sesion = self.screen.hub.sesion(key)
            r = TEAM[key]
            self.view = Charla(sesion, self.screen.toast, f'Estás con {r.title.capitalize()}. Pídele algo de lo suyo; si no sabe hacerlo, buscará cómo y te pedirá permiso para aprenderlo.',
                                 self.screen.compact, [key])
            self.view.agentOpened.connect(lambda row: self.screen.enter_agent(row, sesion.conv['id']))
            self.main.addWidget(self.view)
        self.fill()
        self.tick()

    def text(self, content, style='', name=''):
        label = QLabel(content)
        label.setWordWrap(True)
        label.setTextFormat(Qt.TextFormat.PlainText)
        if style:
            label.setStyleSheet(style)
        if name:
            label.setObjectName(name)
        self.side.addWidget(label)
        return label

    def fill(self):
        while self.side.count():
            old = self.side.takeAt(0).widget()
            if old:
                old.hide()          # sin soltarlo: puede ser el botón que se está pulsando
                old.deleteLater()
        data = self.data = card(self.key)
        self.shown = None
        self.side.addWidget(button('‹ Volver a la ciudad', lambda: self.screen.page('workspace')), alignment=Qt.AlignmentFlag.AlignLeft)
        self.room = Interior(self.key)
        self.room.books = len(data['learned'])
        if self.screen.compact:
            self.room.setFixedHeight(118)
        self.side.addWidget(self.room)
        self.text(data['title'].capitalize() + ' · ' + data['place'], 'font-size:17px;font-weight:bold;color:#23455f;')
        self.text(('Nivel ' + str(data['nivel'] + 1) + ' · ' if data['nivel'] else '') + (f"{data['trabajos']} trabajos hechos" if data['trabajos'] != 1 else '1 trabajo hecho'), name='muted')
        self.text(data['detail'] + '. ' + data['style'])
        self.live = QFrame()
        self.live.setObjectName('card')
        self.live_box = QVBoxLayout(self.live)
        self.side.addWidget(self.live)
        self.live.hide()
        self.text('PRUEBA CON', name='eyebrow')
        for example in examples(self.key):
            b = button(example, lambda e=example: self.try_example(e), 'Ponerlo en el mensaje para enviarlo o cambiarlo')
            b.setText(self.wrap(example))
            b.setStyleSheet(f'QPushButton{{text-align:left;font-weight:normal;padding:8px 10px;border-left:4px solid {data["color"]};}}')
            self.side.addWidget(b)
        self.text('LO QUE HA APRENDIDO', name='eyebrow')
        if not data['learned']:
            self.text('Todavía nada. Cuando le pidas algo que no sepa, buscará en GitHub, Reddit y documentación, te enseñará qué quiere instalar y lo guardará aquí.', name='muted')
        for skill in data['learned']:
            fold = Fold({'text': skill['nombre'] + (' · ' + skill['para'] if skill['para'] else ''), 'detail': skill['text'] + ('\n\nFuente: ' + skill['fuente'] if skill['fuente'] else '')})
            fold.finish(True, '')
            fold.box.addWidget(button('Olvidar', lambda s=skill: self.forget(s), 'Que deje de usar esta habilidad'), alignment=Qt.AlignmentFlag.AlignLeft)
            self.side.addWidget(fold)
        self.side.addWidget(button('Enséñale algo nuevo', lambda: self.try_example('Aprende a ')))
        from memoria import Timed
        self.text('SUS TAREAS PROGRAMADAS', name='eyebrow')
        self.side.addWidget(Timed(self.screen, self.key))
        self.side.addWidget(button('Programar algo', lambda: self.try_example('Cada lunes a las 9:00, ')))
        if data['propio']:
            self.side.addWidget(button('Retirar de la ciudad', self.retire))
        self.side.addStretch()

    def wrap(self, text):
        limit, lines = 40 if self.screen.compact else 52, ['']
        for word in text.split():
            if len(lines[-1]) + len(word) > limit:
                lines.append('')
            lines[-1] += (' ' if lines[-1] else '') + word
        return '\n'.join(lines).replace('&', '&&')

    def try_example(self, text):
        self.view.input.setPlainText(text)
        cursor = self.view.input.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        self.view.input.setTextCursor(cursor)
        self.view.input.setFocus()

    def forget(self, skill):
        ask = QMessageBox.question(self, 'Olvidar', f"¿Olvidar «{skill['nombre']}»? Los programas que instaló se quedan en su carpeta.",
                                   QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel, QMessageBox.StandardButton.Cancel)
        if ask == QMessageBox.StandardButton.Yes:
            nimbo_habilidades.forget(self.key, skill['id'])
            self.fill()

    def retire(self):
        ask = QMessageBox.question(self, 'Retirar', '¿Quitar a este especialista de la ciudad? Sus conversaciones y habilidades se conservan.',
                                   QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel, QMessageBox.StandardButton.Cancel)
        if ask == QMessageBox.StandardButton.Yes:
            import nimbo_equipo
            nimbo_equipo.remove_own(self.key)
            self.screen.toast('La ciudad', 'Se irá cuando Ágora se reinicie.')
            self.screen.page('workspace')

    def person(self):
        """El ayudante en el que se ha entrado, buscado donde esté trabajando."""
        if not self.agent:
            return None
        rows = agente.live() + (self.screen.hub.state.get('encargos') or [])
        job = next((r for r in rows if r.get('id') == self.agent['conv']), {})
        return (job.get('agents') or {}).get(self.agent['id'])

    def tick(self):
        if not self.key:
            return
        if len(nimbo_habilidades.learned(self.key)) != len(self.data['learned']):
            self.fill()
        mine = next((r for r in agente.live() if r['slot'] == self.key and r['status'] == 'ejecutando'), None)
        person = self.person()
        working = bool(mine) or bool(person and person.get('state') not in ('hecho', 'fallido'))
        self.room.busy = working
        self.room.text = mine['last'] if mine else person['text'] if person and working else ''
        shown = repr(person)
        if shown == self.shown:
            return
        self.shown = shown
        while self.live_box.count():
            old = self.live_box.takeAt(0).widget()
            if old:
                old.deleteLater()
        self.live.setVisible(bool(person))
        if not person:
            return
        done = person.get('state') in ('hecho', 'fallido')
        head = QLabel(person.get('name', 'Ayudante') + (' ha terminado su parte' if done else ' está trabajando aquí'))
        head.setStyleSheet('font-weight:bold;')
        self.live_box.addWidget(head)
        goal = QLabel('Encargo: ' + person.get('goal', '')[:300])
        goal.setTextFormat(Qt.TextFormat.PlainText)
        goal.setWordWrap(True)
        self.live_box.addWidget(goal)
        steps = Fold({'text': f"Sus pasos ({len(person.get('log') or [])})", 'detail': '\n'.join(person.get('log') or [person.get('text', '')])})
        steps.finish(True if done else '', '')
        self.live_box.addWidget(steps)
        if person.get('report'):
            report = Fold({'text': 'Su informe', 'detail': person['report']})
            report.finish(True, '')
            self.live_box.addWidget(report)
        self.live_box.addWidget(button('Seguir hablando de esto', self.carry_on, 'Tu próximo mensaje llevará su encargo y su informe', True))

    def carry_on(self):
        person = self.person()
        if not person:
            return
        self.view.s.context = (f"Continúas el trabajo que hizo {person.get('name')} como parte de tu equipo.\nObjetivo: {person.get('goal', '')}\nPasos: "
                               + ' · '.join((person.get('log') or [person.get('text', '')])[-15:]) + f"\nInforme: {person.get('report') or 'aún sin terminar'}")
        self.view.input.setPlaceholderText(f"Pregúntale a {person.get('name')} por su trabajo. Ya sabe lo que ha hecho.")
        self.view.input.setFocus()
