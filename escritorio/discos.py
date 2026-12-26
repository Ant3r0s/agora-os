#!/usr/bin/env python3
"""Discos: lo que hay enchufado, cuánto queda, y los puntos a los que el equipo puede volver.

    discos.py            la abre
    discos.py atras      en «Volver atrás»
"""
import sys
from datetime import datetime

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt, QTimer
from PyQt6.QtGui import QColor, QPainter, QPen, QPolygonF
from PyQt6.QtWidgets import QComboBox, QDialog, QHBoxLayout, QLineEdit, QSizePolicy, QVBoxLayout, QWidget

import casa
import discos_motor as motor
import vitral
import vitral_ciudad as ciudad
from archivos_piezas import behind
from casa import button, label
from piezas_vida import empty
from vitral_piezas import Placa, column, ink, soft

APP = 'org.nimbo.Discos'
SEA, GOLD, CORAL, GREEN = '#25c0c8', '#f5b21d', '#ff8f6b', '#1fbf83'


class Barra(QWidget):
    """Lo ocupado, en esquirlas de vidrio: se ponen coral cuando queda poco."""

    def __init__(self, used, total):
        super().__init__()
        self.part = min(1.0, used / total) if total else 0
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAccessibleName(f'Ocupado al {self.part * 100:.0f} por ciento')

    def sizeHint(self):
        return QSize(260, 26)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        n, w, h = max(12, self.width() // 22), self.width(), self.height()
        step = w / n
        color = CORAL if self.part > .9 else GOLD if self.part > .75 else SEA
        p.setPen(QPen(QColor(255, 255, 255, 60 if vitral.dark() else 190), 1))
        for k in range(n):
            full = (k + .5) / n <= self.part
            for j, tri in enumerate((((0, 0), (1, 0), (0, 1)), ((1, 0), (1, 1), (0, 1)))):
                c = QColor(color).lighter((112, 96)[j] + k * 5 % 17)
                c.setAlpha(235 if full else 34)
                p.setBrush(c)
                p.drawPolygon(QPolygonF([QPointF((k + x) * step, y * h) for x, y in tri]))


class Limpiar(QDialog):
    """Para borrar una memoria entera hay que escribir su nombre: no se hace sin querer."""

    def __init__(self, parent, disk):
        super().__init__(parent)
        self.word = disk['nombre'].split()[0]
        self.setWindowTitle('Borrar y empezar de cero')
        self.setStyleSheet(vitral.sheet() + 'QDialog{background:%s;}' % ('#143645' if vitral.dark() else '#f6faf7'))
        box = QVBoxLayout(self)
        box.setContentsMargins(22, 18, 22, 18)
        box.setSpacing(10)
        box.addWidget(label(f"Borrar «{disk['nombre']}»", 'laminaTitulo', True))
        names = [p['nombre'] or 'sin nombre' for p in disk['partes']]
        box.addWidget(label(f"Se pierde todo lo que hay dentro ({motor.size(disk['tamano'])}{', ' + ', '.join(names) if names else ''}). No se puede deshacer y no pasa por la papelera.", '', True))
        box.addWidget(label('Cómo dejarla'))
        self.kind = QComboBox()
        for key, name in motor.KINDS:
            self.kind.addItem(name, key)
        box.addWidget(self.kind)
        box.addWidget(label('Nombre nuevo'))
        self.name = QLineEdit('MEMORIA')
        self.name.setMaxLength(11)
        box.addWidget(self.name)
        box.addWidget(label(f'Para seguir, escribe: {self.word}'))
        self.sure = QLineEdit()
        self.sure.setAccessibleName('Escribe el nombre para confirmar')
        box.addWidget(self.sure)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(button('Cancelar', self.reject, '', ''))
        self.go = button('Borrarlo todo', self.accept, '', 'primary')
        self.go.setEnabled(False)
        self.go.setAutoDefault(False)
        row.addWidget(self.go)
        box.addLayout(row)
        self.sure.textChanged.connect(lambda t: self.go.setEnabled(t.strip().lower() == self.word.lower()))
        self.setMinimumWidth(430)


class Ventana(casa.Ventana):
    least = (400, 380)

    def __init__(self, shell):
        super().__init__(shell, 'Discos', (820, 640))
        self.part, self.busy, self.seen = 'discos', '', None
        box = QVBoxLayout(self)
        box.setContentsMargins(20, 16, 20, 16)
        box.setSpacing(12)
        top = QHBoxLayout()
        self.tabs = {k: button(n, lambda k=k: self.go(k), '', 'mini', True) for k, n in (('discos', 'Enchufados'), ('atras', 'Volver atrás'))}
        for b in self.tabs.values():
            top.addWidget(b)
        top.addStretch()
        top.addWidget(button('Qué ocupa sitio', lambda: casa.hub_call('Ir', 'pagina:taller/pesos'), 'Las carpetas que más pesan'))
        box.addLayout(top)
        area, self.box = column()
        box.addWidget(area, 1)
        self.keys(((['Ctrl+R', 'F5'], self.load), ('Ctrl+W', self.close)))
        self.look = QTimer(self, interval=2500)
        self.look.timeout.connect(lambda: self.isActiveWindow() and self.part == 'discos' and not self.busy and self.load(True))
        self.look.start()

    def go(self, part):
        self.part, self.seen = part, None
        for k, b in self.tabs.items():
            b.setChecked(k == part)
        self.load()

    def load(self, quiet=False):
        want = self.part

        def done(got):
            if want == self.part and not (quiet and got == self.seen):
                self.seen = got
                self.show_disks(got) if want == 'discos' else self.show_shots(got)
        behind(self, motor.disks if want == 'discos' else motor.shots, done)

    def card(self, color, seed=0):
        w = Placa('', color, seed, pad=(18, 14, 18, 14))
        self.box.addWidget(w)
        return w.box

    def show_disks(self, rows):
        empty(self.box)
        for k, d in enumerate(rows):
            lay = self.card(GREEN if d['suelto'] else SEA, k * 13 + 5)
            head = QHBoxLayout()
            said = QVBoxLayout()
            said.setSpacing(1)
            said.addWidget(label(d['nombre'], 'laminaTitulo'))
            said.addWidget(label(f"{motor.size(d['tamano'])} · " + ('Se puede quitar' if d['suelto'] else 'El disco de tu equipo' if d['sistema'] else 'Dentro del equipo'), 'muted'))
            head.addLayout(said, 1)
            if d['suelto']:
                head.addWidget(button('Borrar entera…', lambda d=d: self.wipe(d), 'Dejarla vacía, con otro formato'))
                head.addWidget(button('Sacar', lambda d=d: self.eject(d), 'Termina de escribir y la suelta', 'primary'))
            lay.addLayout(head)
            if not d['partes']:
                lay.addWidget(label('No tiene formato. Con «Borrar entera…» la dejas lista para usar.', '', True))
            for p in d['partes']:
                if p['sistema'] and p['donde'].startswith('/boot'):
                    continue                             # el arranque no es sitio para guardar nada
                row = QHBoxLayout()
                name = p['nombre'] or ('Sistema y tus archivos' if p['sistema'] else 'Sin nombre')
                row.addWidget(label(name), 1)
                if p.get('total'):
                    row.addWidget(label(f"Quedan {motor.size(p['libre'])} de {motor.size(p['total'])}", 'muted'))
                row.addWidget(button('Abrir', lambda p=p: self.enter(p)))
                lay.addLayout(row)
                if p.get('total'):
                    lay.addWidget(Barra(p['usado'], p['total']))
        if not any(d['suelto'] for d in rows):
            self.box.addWidget(label('Enchufa una memoria USB o un disco y saldrá aquí. Arriba, en la isla, también te avisa con «Abrir» y «Sacar».', 'muted', True))
        self.box.addStretch()

    def enter(self, part):
        if part['donde']:
            return casa.show_in_folder(str(casa.HOME) if part['sistema'] else part['donde'])
        return self.act(lambda: motor.mount(part['dev']), 'Abriendo…', lambda at: casa.show_in_folder(at))

    def eject(self, disk):
        self.act(lambda: motor.eject(disk), 'Terminando de escribir. No la saques todavía…', lambda name: self.say(f'Ya puedes sacar {name}.'))

    def wipe(self, disk):
        box = Limpiar(self, disk)
        if box.exec() and box.sure.text().strip().lower() == box.word.lower():
            kind, name = box.kind.currentData(), box.name.text()
            self.act(lambda: motor.wipe(disk, kind, name), 'Borrando. No la saques…', lambda _: self.say('Lista y vacía.'))

    def act(self, fn, doing, done):
        if self.busy:
            return self.say(self.busy)
        self.busy = doing
        self.say(doing, seconds=600)

        def end(got):
            self.busy = ''
            self.aviso.hide()
            self.say(str(got), seconds=12) if isinstance(got, ValueError) else done(got)
            self.load()

        def work():
            try:
                return fn()
            except ValueError as error:
                return error
            except Exception as error:                   # noqa: BLE001 — pase lo que pase, la ventana no se queda «ocupada»
                print('Discos:', type(error).__name__, str(error)[:160], flush=True)
                return ValueError('No ha salido bien. No saques el disco sin pulsar «Sacar».')
        return behind(self, work, end)

    # ---------- volver atrás ----------
    def show_shots(self, rows):
        empty(self.box)
        lay = self.card(GOLD, 31)
        lay.addWidget(label('Volver a como estaba', 'laminaTitulo'))
        lay.addWidget(label('Tu equipo guarda fotos del sistema, por ejemplo antes de actualizar. Si algo se rompe, enciéndelo, elige «Snapshots» en el menú de arranque y entra en la de antes. Tus archivos personales no cambian.', '', True))
        if rows is None:
            lay.addWidget(label('Este equipo no tiene puntos de restauración preparados.', 'muted', True))
        elif rows == 'cerrado':
            lay.addWidget(label('Ahora mismo solo el administrador puede verlos. Si quieres, tu cuenta podrá verlos, crearlos y borrarlos sin pedir la contraseña cada vez.', 'muted', True))
            row = QHBoxLayout()
            row.addWidget(button('Permitir a mi cuenta', self.allow, 'Se abre una terminal con la orden. La contraseña la escribes tú', 'primary'))
            row.addWidget(button('Solo verlos una vez', lambda: self.terminal('sudo snapper -c root list')))
            row.addStretch()
            lay.addLayout(row)
        else:
            row = QHBoxLayout()
            row.addWidget(button('Guardar un punto ahora', self.keep, 'Antes de cambiar algo delicado', 'primary'))
            row.addStretch()
            lay.addLayout(row)
            for k, r in enumerate(rows[:40]):
                c = self.card((SEA, GREEN, CORAL)[k % 3], k * 7)
                c.addWidget(label(r['que'] or 'Sin descripción', '', True))
                c.addWidget(label(f"{self.when(r['at'])} · punto {r['n']}", 'muted'))
        self.box.addStretch()

    @staticmethod
    def when(text):
        try:
            at = datetime.fromisoformat(text)
        except ValueError:
            return text
        days = (datetime.now().date() - at.date()).days
        return ('Hoy' if not days else 'Ayer' if days == 1 else f'{at:%d/%m/%Y}') + f' a las {at:%H:%M}'

    def keep(self):
        said = casa.ask(self, 'Guardar un punto', 'Ponle un nombre para reconocerlo.', [('que', 'Nombre', 'Antes de probar algo', False)])
        if said[0] == 'si':
            self.act(lambda: motor.shot(said[1]['que']), 'Guardando…', lambda _: self.say('Punto guardado.'))

    def allow(self):
        self.terminal(motor.SHOTS)

    @staticmethod
    def terminal(order):
        import ajustes
        ajustes.Ventana.install(order)

    def state(self):
        return {'abre': [self.part]}


class Programa(casa.Programa):
    app_id, key, name = APP, 'discos', 'Discos'

    def open(self, what=()):
        w = self.windows[0] if self.windows else self.add(Ventana(self))
        w.go(what[0] if what and what[0] in w.tabs else w.part)
        w.activateWindow()
        return w


if __name__ == '__main__':
    sys.exit(casa.start(Programa))
