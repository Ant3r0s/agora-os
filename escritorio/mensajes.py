#!/usr/bin/env python3
"""Mensajes: los SMS de tu móvil, leídos y contestados desde aquí. Van por KDE Connect; en este PC no se guarda ninguno."""
import sys
import time

from PyQt6.QtCore import QObject, Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import QHBoxLayout, QLineEdit, QVBoxLayout, QWidget

import casa
import mensajes_motor as motor
import vitral
from archivos_piezas import behind
from casa import button, label
from piezas_vida import Lista, empty
from vitral_piezas import column

APP = 'org.nimbo.Mensajes'


def when(at):
    now, day = time.localtime(), time.localtime(at)
    return time.strftime('%H:%M', day) if day[:3] == now[:3] else time.strftime('%d/%m' if day[0] == now[0] else '%d/%m/%y', day)


class Oye(QObject):
    got = pyqtSignal(object)


class Ventana(casa.Ventana):
    least = (460, 360)

    def __init__(self, shell):
        super().__init__(shell, 'Mensajes', (920, 640))
        self.phone, self.names, self.last, self.messages, self.thread, self.stop, self.sending = None, {}, {}, {}, None, None, False
        self.ear = Oye()
        self.ear.got.connect(self.heard)
        row = QHBoxLayout(self)
        row.setContentsMargins(16, 14, 16, 14)
        row.setSpacing(14)
        self.side = QWidget()
        left = QVBoxLayout(self.side)
        left.setContentsMargins(0, 0, 0, 0)
        head = QHBoxLayout()
        self.title = label('Mensajes', 'laminaTitulo')
        head.addWidget(self.title, 1)
        head.addWidget(button('Nuevo', self.new, 'Escribir a un número (Ctrl + N)'))
        left.addLayout(head)
        self.find = QLineEdit()
        self.find.setPlaceholderText('Buscar persona o texto')
        self.find.setAccessibleName('Buscar en las conversaciones')
        self.find.setClearButtonEnabled(True)
        self.find.textChanged.connect(lambda _: self.fill())
        left.addWidget(self.find)
        self.list = Lista('Conversaciones')
        self.list.picked.connect(self.choose)
        left.addWidget(self.list, 1)
        row.addWidget(self.side)
        right = QVBoxLayout()
        self.who = label('', 'laminaTitulo', True)
        right.addWidget(self.who)
        self.area, self.talk = column((0, 0, 8, 0), 6)
        right.addWidget(self.area, 1)
        foot = QHBoxLayout()
        self.line = QLineEdit()
        self.line.setPlaceholderText('Escribe un mensaje')
        self.line.setAccessibleName('Mensaje')
        self.line.returnPressed.connect(self.send)
        self.b_go = button('Enviar', self.send, 'Se manda como SMS desde tu móvil', 'primary')
        foot.addWidget(self.line, 1)
        foot.addWidget(self.b_go)
        right.addLayout(foot)
        row.addLayout(right, 1)
        self.keys((('Ctrl+N', self.new), ('Ctrl+F', self.find.setFocus), ('F5', self.connect_phone), ('Ctrl+W', self.close)))
        self.soon = QTimer(self, singleShot=True, interval=120)
        self.soon.timeout.connect(self.fresh)
        self.write_on(False)
        self.connect_phone()

    # ----- el móvil -----
    def connect_phone(self):
        self.hint('Buscando tu móvil…')
        behind(self, lambda: (motor.phones(), motor.book()), self.found)

    def found(self, got):
        rows, self.names = got if isinstance(got, tuple) else ([], {})
        if not rows:
            self.phone = None
            return self.hint('No encuentro tu móvil. Conéctalo a la misma wifi, abre KDE Connect en él y pulsa F5.')
        self.phone = rows[0]
        self.title.setToolTip(self.phone['name'])
        if self.stop:
            self.stop()
        self.stop = motor.listen(self.phone['path'], self.ear.got.emit)
        behind(self, self.load, self.loaded)

    def load(self):
        rows = motor.threads(self.phone['path'])
        motor.ask_threads(self.phone['path'])
        return rows

    def loaded(self, rows):
        if isinstance(rows, Exception):
            return self.hint(str(rows) if isinstance(rows, motor.Problema) else 'El móvil no ha dejado leer los mensajes. Dale permiso de SMS a KDE Connect en el móvil.')
        for r in rows:
            self.last[r['hilo']] = r
        self.fill()
        self.hint('Elige una conversación.' if rows else 'Aún no hay mensajes. Si no aparecen, dale permiso de SMS a KDE Connect en el móvil.')

    def heard(self, row):
        self.messages.setdefault(row['hilo'], {})[row['id']] = row
        if row['hilo'] not in self.last or row['fecha'] >= self.last[row['hilo']]['fecha']:
            self.last[row['hilo']] = row
        self.soon.start()

    def fresh(self):
        self.fill()
        if self.thread is None and not self.list.now() and self.last:
            self.hint('Elige una conversación.')
        elif self.thread is not None:
            self.show_talk()

    # ----- las conversaciones -----
    def fill(self):
        words = self.find.text().casefold().split()
        rows = []
        for r in sorted(self.last.values(), key=lambda r: -r['fecha']):
            who = motor.called(r['de'], self.names)
            if all(w in (who + ' ' + r['texto']).casefold() for w in words):
                rows.append({'ref': r['hilo'], 'titulo': who, 'detalle': ('Tú: ' if r['mio'] else '') + (' '.join(r['texto'].split()) or 'Foto o archivo'), 'derecha': when(r['fecha']), 'color': '#25c0c8' if not r['leido'] and not r['mio'] else '#5a8df0', 'fuerte': not r['leido'] and not r['mio']})
        self.list.put(rows)

    def choose(self, row):
        if not row or row['ref'] == self.thread:
            return
        self.thread = row['ref']
        self.write_on(True)
        self.show_talk()
        behind(self, lambda t=self.thread: motor.ask_thread(self.phone['path'], t), lambda got: self.say(str(got)) if isinstance(got, motor.Problema) else None)

    def show_talk(self):
        last = self.last.get(self.thread)
        if not last:
            return
        self.who.setText(motor.called(last['de'], self.names))
        self.who.setToolTip(', '.join(last['de']))
        empty(self.talk)
        rows = sorted((self.messages.get(self.thread) or {last['id']: last}).values(), key=lambda r: r['fecha'])[-300:]
        night = vitral.dark()
        for r in rows:
            words = label(r['texto'] or ('Una foto o un archivo: míralo en el móvil.' if r['adjuntos'] else ''), '', True)
            words.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            words.setMaximumWidth(460)
            words.setToolTip(time.strftime('%d/%m/%Y %H:%M', time.localtime(r['fecha'])))
            tone = ('rgba(37,192,200,.34)' if night else 'rgba(37,192,200,.28)') if r['mio'] else ('rgba(255,255,255,.12)' if night else 'rgba(255,255,255,.78)')
            words.setStyleSheet(f'background:{tone};border-radius:14px;padding:8px 12px;')
            hold = QHBoxLayout()
            hold.setContentsMargins(0, 0, 0, 0)
            if r['mio']:
                hold.addStretch(1)
            hold.addWidget(words)
            if not r['mio']:
                hold.addStretch(1)
            w = QWidget()
            w.setLayout(hold)
            self.talk.addWidget(w)
        self.talk.addStretch()
        QTimer.singleShot(30, lambda: self.area.verticalScrollBar().setValue(self.area.verticalScrollBar().maximum()))

    def hint(self, text):
        if self.thread is None:
            self.who.setText('')
            empty(self.talk)
            self.talk.addWidget(label(text, 'muted', True))
            self.talk.addStretch()
        else:
            self.say(text)

    def write_on(self, on):
        self.line.setEnabled(on)
        self.b_go.setEnabled(on)

    # ----- mandar: siempre lo pulsas tú -----
    def send(self):
        text, thread = self.line.text().strip(), self.thread
        if not text or thread is None or not self.phone or self.sending:
            return
        self.sending = True
        self.write_on(False)

        def done(got):
            self.sending = False
            self.write_on(True)
            if isinstance(got, Exception):
                return self.say(str(got) if isinstance(got, motor.Problema) else 'No se ha podido enviar.')
            self.line.clear()
            self.say('Se lo he pasado al móvil para que lo envíe.', seconds=3)
        behind(self, lambda: motor.reply(self.phone['path'], thread, text), done)

    def new(self):
        if not self.phone:
            return self.say('Primero conecta el móvil.')
        said, got = casa.ask(self, 'Mensaje nuevo', 'Sale como SMS desde tu móvil, con lo que cueste en tu tarifa.', [('a', 'Número', '', False), ('texto', 'Mensaje', '', False)], (('no', 'Cancelar', ''), ('si', 'Enviar', 'primary')))
        number, text = got['a'].strip(), got['texto'].strip()
        if said != 'si':
            return
        if len(motor.digits(number)) < 3 or not text:
            return self.say('Hace falta un número y un mensaje.')
        behind(self, lambda: motor.write(self.phone['path'], number, text), lambda got: self.say(str(got) if isinstance(got, Exception) else 'Se lo he pasado al móvil para que lo envíe.'))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.side.setFixedWidth(min(320, max(190, self.width() // 3)))

    def leaving(self):
        if self.stop:
            self.stop()
            self.stop = None
        return True


class Programa(casa.Programa):
    app_id, key, name = APP, 'mensajes', 'Mensajes'

    def open(self, what=()):
        if self.windows:
            return self.windows[0].activateWindow()
        return self.add(Ventana(self))


if __name__ == '__main__':
    sys.exit(casa.start(Programa))
