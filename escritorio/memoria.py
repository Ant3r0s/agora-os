"""Página Memoria: lo que Nimbo recuerda y lo que hace solo. Todo visible, editable y borrable."""
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMessageBox, QScrollArea, QStackedWidget, QVBoxLayout, QWidget

import nimbo_memoria as notas
import nimbo_programadas as programadas
from conversacion import button
from nimbo_equipo import TEAM


def clear(box):
    while box.count():
        old = box.takeAt(0).widget()
        if old:
            old.hide()          # sin soltarlo: puede ser el botón que se está pulsando
            old.deleteLater()


def label(text, name=''):
    item = QLabel(text)
    item.setTextFormat(Qt.TextFormat.PlainText)
    item.setWordWrap(True)
    if name:
        item.setObjectName(name)
    return item


class Timed(QWidget):
    """Tareas programadas de un especialista, o de todos."""

    def __init__(self, screen, key=None):
        super().__init__()
        self.screen, self.key, self.seen = screen, key, None
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(0, 0, 0, 0)
        self.box.setSpacing(6)
        self.beat = QTimer(self)
        self.beat.setInterval(2500)
        self.beat.timeout.connect(self.fill)
        self.fill()

    def showEvent(self, _):
        self.beat.start()
        self.fill()

    def hideEvent(self, _):
        self.beat.stop()

    def fill(self):
        rows = [r for r in programadas.rows() if self.key in (None, r['slot'])]
        if repr(rows) == self.seen:
            return
        self.seen = repr(rows)
        clear(self.box)
        if not rows:
            self.box.addWidget(label('Ninguna. Pídela hablando: «cada viernes a las 9, resume las facturas de Descargas».', 'muted'))
        for row in rows:
            frame = QFrame()
            frame.setObjectName('card')
            box = QVBoxLayout(frame)
            box.setContentsMargins(12, 8, 12, 8)
            box.setSpacing(4)
            who = TEAM[row['slot']].title.capitalize() if row['slot'] in TEAM else 'Conversación'
            head = label(('' if row['activa'] else 'En pausa · ') + programadas.when(row).capitalize() + ('' if self.key else ' · ' + who) + (' · avisa en Telegram' if row['avisar'] == 'telegram' else ''))
            head.setStyleSheet('font-weight:bold;' + ('' if row['activa'] else 'color:#8a98a3;'))
            box.addWidget(head)
            box.addWidget(label(row['texto'][:300]))
            if row['estado']:
                box.addWidget(label('Última vez: ' + row['estado'], 'muted'))
            line = QHBoxLayout()
            line.setSpacing(5)
            line.addWidget(button('Pausar' if row['activa'] else 'Activar', lambda r=row: self.toggle(r)))
            line.addWidget(button('Hacerla ahora', lambda r=row: self.now(r), 'Gasta cuota del motor elegido'))
            if row.get('conv'):
                line.addWidget(button('Ver', lambda r=row: self.see(r), 'Abrir la conversación de la última vez'))
            line.addWidget(button('Borrar', lambda r=row: self.drop(r)))
            line.addStretch()
            box.addLayout(line)
            self.box.addWidget(frame)

    def toggle(self, row):
        import time
        programadas.mark(row['id'], activa=not row['activa'], creada=time.time())
        self.fill()

    def now(self, row):
        programadas.mark(row['id'], estado='en marcha')
        self.screen.hub.submit('programada-' + row['id'], lambda: programadas.run(row, True), lambda _: None)
        self.screen.toast('Tarea', 'En marcha. La verás en la ciudad.')
        self.fill()

    def see(self, row):
        sesion = self.screen.hub.sesion(row['slot'])
        if not sesion.open(row['conv']):
            return self.screen.toast('Tarea', 'Esa conversación está ocupada o ya no existe.')
        return self.screen.enter_building(row['slot']) if row['slot'] in TEAM else self.screen.page('chat')

    def drop(self, row):
        if QMessageBox.question(self, 'Borrar', '¿Borrar esta tarea programada?', QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                                QMessageBox.StandardButton.Cancel) == QMessageBox.StandardButton.Yes:
            programadas.remove(row['id'])
            self.fill()


class Mine(QWidget):
    def __init__(self, screen):
        super().__init__()
        self.screen, self.seen = screen, None
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(18)
        left, right = QVBoxLayout(), QVBoxLayout()
        root.addLayout(left, 1)
        root.addLayout(right, 1)
        left.addWidget(label('Lo que recuerdo', 'title'))
        left.addWidget(label('Lo comparten Codex, Claude y todos los especialistas. Sin claves ni números de cuenta.', 'muted'))
        line = QHBoxLayout()
        self.entry = QLineEdit()
        self.entry.setPlaceholderText('Añade algo: «Trabajo en Madrid», «prefiero respuestas cortas»…')
        self.entry.returnPressed.connect(self.add)
        line.addWidget(self.entry, 1)
        line.addWidget(button('Recordar', self.add, primary=True))
        left.addLayout(line)
        self.notes = self.area(left)
        right.addWidget(label('Lo que hago solo', 'title'))
        right.addWidget(label('Solo las tareas que has aprobado. Cada una gasta cuota al ejecutarse; el PC tiene que estar encendido.', 'muted'))
        box = self.area(right)
        box.addWidget(Timed(screen))
        box.addStretch()
        self.beat = QTimer(self)
        self.beat.setInterval(2500)
        self.beat.timeout.connect(self.fill)
        self.fill()

    def area(self, parent):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QWidget()
        box = QVBoxLayout(body)
        box.setContentsMargins(0, 0, 10, 0)
        box.setSpacing(6)
        scroll.setWidget(body)
        parent.addWidget(scroll, 1)
        return box

    def showEvent(self, _):
        self.beat.start()
        self.fill()

    def hideEvent(self, _):
        self.beat.stop()

    def fill(self):
        rows = notas.rows()
        if repr(rows) == self.seen:
            return
        self.seen = repr(rows)
        clear(self.notes)
        if not rows:
            self.notes.addWidget(label('Todavía nada. También puedes decirme «recuerda que…» en cualquier conversación.', 'muted'))
        for row in reversed(rows):
            frame = QFrame()
            frame.setObjectName('card')
            line = QHBoxLayout(frame)
            line.setContentsMargins(12, 6, 8, 6)
            line.addWidget(label(row['text']), 1)
            line.addWidget(button('Cambiar', lambda r=row: self.edit(r)))
            line.addWidget(button('Olvidar', lambda r=row: (notas.forget(r['id']), self.fill())))
            self.notes.addWidget(frame)
        self.notes.addStretch()

    def attempt(self, work):
        try:
            work()
        except ValueError as error:
            self.screen.toast('Memoria', str(error))
            return False
        self.fill()
        return True

    def add(self):
        if not self.entry.text().strip():
            self.entry.setFocus()
            return self.screen.toast('Memoria', 'Escribe primero qué quieres que recuerde.')
        if self.attempt(lambda: notas.add(self.entry.text())):
            self.entry.clear()

    def edit(self, row):
        text, ok = QInputDialog.getText(self, 'Cambiar', 'Nota:', text=row['text'])
        if ok:
            self.attempt(lambda: notas.edit(row['id'], text))


class Memory(QWidget):
    """Memoria con dos hojas: el mapa de todo y las notas de siempre."""

    def __init__(self, screen):
        super().__init__()
        from mapa_vista import Map
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(8)
        line, self.tabs, self.stack = QHBoxLayout(), {}, QStackedWidget()
        for key, name, view in (('notas', 'Notas y tareas', Mine(screen)), ('mapa', 'Mapa de conocimiento', Map(screen))):
            b = button(name, lambda k=key: self.show_tab(k))
            b.setCheckable(True)
            line.addWidget(b)
            self.tabs[key] = (b, view)
            self.stack.addWidget(view)
        line.addStretch()
        box.addLayout(line)
        box.addWidget(self.stack, 1)
        self.show_tab('notas')

    def show_tab(self, key):
        for k, (b, view) in self.tabs.items():
            b.setChecked(k == key)
            if k == key:
                self.stack.setCurrentWidget(view)
