#!/usr/bin/env python3
"""Calculadora: escribe la cuenta como la dirías y sale el resultado mientras escribes.

    calculadora.py              la abre
    calculadora.py '12*3'       con esa cuenta puesta
"""
import json
import sys

from PyQt6.QtCore import QRectF, QSize, Qt, QVariantAnimation
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import QApplication, QComboBox, QGridLayout, QHBoxLayout, QLineEdit, QPushButton, QSizePolicy, QVBoxLayout, QWidget

import calculo
import casa
import vitral
import vitral_ciudad as ciudad
from casa import button, label
from piezas_vida import empty
from vitral_piezas import column, ink, plate, readable

APP = 'org.nimbo.Calculadora'
FILE = casa.STATE / 'calculadora.json'
CORAL, GOLD, PLUM, SEA = '#ff8f6b', '#f5b21d', '#9b6be0', '#25c0c8'
KEYS = (('C', '(', ')', '÷'), ('7', '8', '9', '×'), ('4', '5', '6', '−'), ('1', '2', '3', '+'), ('0', ',', '%', '='))
WISE = (('√', '√('), ('x²', '^2'), ('xʸ', '^'), ('π', 'π'), ('n!', '!'), ('sen', 'sen('), ('cos', 'cos('), ('tan', 'tan('), ('ln', 'ln('), ('log', 'log('))


class Tecla(QPushButton):
    """Un vidrio que se ilumina al tocarlo, también desde el teclado."""

    def __init__(self, text, color, fn, big=True):
        super().__init__(text)
        self.color, self.big, self.glow = color, big, 0.0
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setAccessibleName({'C': 'Borrar todo', '÷': 'Entre', '×': 'Por', '−': 'Menos', '+': 'Más', '=': 'Igual', ',': 'Coma', '%': 'Por ciento'}.get(text, text))
        self.clicked.connect(lambda _=False: (self.flash(), fn()))
        self.fade = QVariantAnimation(self, duration=260, startValue=1.0, endValue=0.0)
        self.fade.valueChanged.connect(self.lit)

    def lit(self, v):
        self.glow = float(v)
        self.update()

    def flash(self):
        self.fade.stop()
        self.fade.start()

    def sizeHint(self):
        return QSize(64, 52 if self.big else 34)

    def minimumSizeHint(self):
        return QSize(38, 38 if self.big else 28)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        box = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        strong = self.text() == '='
        plate(p, box, self.color, sum(map(ord, self.text())) * 7 % 97, 1.0 if self.color != SEA else .55, self.underMouse() or self.hasFocus(), 14)
        if strong or self.glow > .01:
            c = QColor(self.color)
            c.setAlphaF(.82 if strong else .6 * self.glow)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(c)
            p.drawRoundedRect(box, 14, 14)
        p.setPen(readable(self.color) if strong else ink())
        p.setFont(ciudad.font(min(26, int(self.height() * .42)) if self.big else 14, 600))
        p.drawText(box, Qt.AlignmentFlag.AlignCenter, self.text())


class Ventana(casa.Ventana):
    least = (300, 430)

    def __init__(self, shell):
        super().__init__(shell, 'Calculadora', (400, 620))
        kept = casa.read_json(FILE, {'filas': [], 'sabia': False})
        self.rows, self.ans, self.value, self.done = kept['filas'][-60:], 0, None, False
        if self.rows:
            self.ans = self.rows[-1].get('v', 0)
        box = QHBoxLayout(self)
        box.setContentsMargins(16, 14, 16, 16)
        box.setSpacing(14)
        main = QVBoxLayout()
        main.setSpacing(8)
        box.addLayout(main, 3)
        top = QHBoxLayout()
        self.b_wise = button('Funciones', self.wise, 'Raíces, potencias y ángulos en grados', 'mini', True)
        self.b_units = button('Unidades', self.units, 'De kilómetros a millas, de grados a Fahrenheit…', 'mini', True)
        self.b_tape = button('Cinta', self.tape, 'Las cuentas de antes', 'mini', True)
        for b in (self.b_wise, self.b_units, self.b_tape):
            top.addWidget(b)
        top.addStretch()
        main.addLayout(top)
        main.addStretch(1)
        self.line = QLineEdit()
        self.line.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.line.setAccessibleName('Cuenta')
        self.line.setPlaceholderText('200 + 10 %   o   12 km en millas')
        self.line.setStyleSheet('font-size:19px;background:transparent;border:0;padding:2px;')
        self.line.textChanged.connect(self.live)
        self.line.returnPressed.connect(self.equal)
        main.addWidget(self.line)
        self.out = label('0', 'habitatGreeting')
        self.out.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.out.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.out.setMinimumHeight(56)
        self.out.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        main.addWidget(self.out)
        self.change = self.changer()
        main.addWidget(self.change)
        self.wide = QWidget()
        grid = QGridLayout(self.wide)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(6)
        for k, (name, put) in enumerate(WISE):
            grid.addWidget(Tecla(name, PLUM, lambda t=put: self.type(t), False), k // 5, k % 5)
        main.addWidget(self.wide)
        pad = QGridLayout()
        pad.setSpacing(7)
        self.pads = {}
        for y, row in enumerate(KEYS):
            for x, key in enumerate(row):
                color = CORAL if key == '=' else GOLD if key in '÷×−+' else PLUM if key in 'C()%' else SEA
                b = self.pads[key] = Tecla(key, color, lambda k=key: self.press(k))
                pad.addWidget(b, y, x)
        main.addLayout(pad, 8)
        self.side = QWidget()
        side = QVBoxLayout(self.side)
        side.setContentsMargins(0, 0, 0, 0)
        head = QHBoxLayout()
        head.addWidget(label('Cinta', 'laminaTitulo'), 1)
        head.addWidget(button('Vaciar', self.wipe, 'Olvida todas las cuentas'))
        side.addLayout(head)
        self.area, self.roll = column((0, 0, 6, 0), 4)
        side.addWidget(self.area, 1)
        box.addWidget(self.side, 2)
        self.side.hide()
        self.wide.setVisible(kept['sabia'])
        self.b_wise.setChecked(kept['sabia'])
        self.change.hide()
        self.keys([('Esc', lambda: self.press('C') if self.line.text() else self.close()), ('Ctrl+W', self.close), ('Ctrl+Shift+C', self.copy), ('Ctrl+H', self.b_tape.click)])
        self.line.setFocus()
        self.draw_tape()

    # ---------- escribir ----------
    def keyPressEvent(self, event):
        text = {'*': '×', '/': '÷', '-': '−', '.': ',', '\r': '='}.get(event.text(), event.text())
        if text in self.pads and text != 'C':
            self.pads[text].flash()
            self.press(text)
        else:
            super().keyPressEvent(event)

    def type(self, text):
        if self.done and self.line.text():                # tras el igual: una operación sigue; un número empieza de nuevo
            self.line.setText(self.short(self.ans) if text[0] in '÷×−+%^!' else '')
        self.done = False
        self.line.insert(text)
        self.line.setFocus()

    @staticmethod
    def short(value):
        text = calculo.show(value, False)
        return f"({text.replace(' ', '')})" if '^' in text else text

    def press(self, key):
        if key == 'C':
            self.line.clear()
            self.done = False
        elif key == '=':
            self.equal()
        else:
            self.type(key)

    def live(self, text):
        if not text.strip():
            self.value = None
            return self.tell('0')
        try:
            self.value, shown = calculo.answer(text, self.ans)
            self.tell(shown)
        except ValueError:                                # a medio escribir no se riñe: se queda lo último
            self.value = None
            self.out.setStyleSheet('font-size:34px;font-weight:700;color:%s;' % ('#7f9aa2' if vitral.dark() else '#7b9096'))
        return None

    def tell(self, text, small=False):
        n = len(text)
        size = 17 if small else 40 if n < 13 else 30 if n < 19 else 22 if n < 28 else 17
        self.out.setStyleSheet(f'font-size:{size}px;font-weight:700;')
        self.out.setText(text)
        self.out.setAccessibleName('Resultado: ' + text)

    def equal(self):
        text = self.line.text().strip()
        if not text or self.done:
            return
        try:
            value, shown = calculo.answer(text, self.ans)
        except ValueError as error:
            self.tell(str(error), True)
            return
        self.ans, self.done = value, True
        self.rows = [*self.rows, {'q': text, 'r': shown, 'v': value if abs(value) < 1e300 else 0}][-60:]
        self.tell(shown)
        self.keep()
        self.draw_tape()

    def copy(self):
        QApplication.clipboard().setText(self.out.text().replace('\u202f', '').replace('−', '-'))
        self.say('Copiado')

    def keep(self):
        casa.write_json(FILE, {'filas': self.rows, 'sabia': self.b_wise.isChecked()})

    # ---------- funciones, unidades y cinta ----------
    def wise(self):
        self.wide.setVisible(self.b_wise.isChecked())
        self.keep()

    def changer(self):
        w = QWidget()
        row = QHBoxLayout(w)
        row.setContentsMargins(0, 0, 0, 0)
        self.kind, self.one, self.two = QComboBox(), QComboBox(), QComboBox()
        self.kind.addItems(calculo.UNITS)
        for c, name in ((self.kind, 'Qué se mide'), (self.one, 'De'), (self.two, 'A')):
            c.setAccessibleName(name)
            c.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            row.addWidget(c, 1)
            if c is self.one:
                row.addWidget(button('⇄', self.swap, 'Cambiar el sentido'))
        self.kind.currentTextChanged.connect(self.kinds)
        self.one.activated.connect(self.turn)
        self.two.activated.connect(self.turn)
        self.kinds('Longitud')
        return w

    def kinds(self, kind):
        names = list(calculo.UNITS[kind])
        for c, at in ((self.one, 'km'), (self.two, 'millas')):
            c.clear()
            c.addItems(names)
            c.setCurrentText(at if at in names else names[0 if c is self.one else 1])

    def units(self):
        self.change.setVisible(self.b_units.isChecked())
        if self.b_units.isChecked():
            self.turn()

    def swap(self):
        a, b = self.one.currentText(), self.two.currentText()
        self.one.setCurrentText(b)
        self.two.setCurrentText(a)
        self.turn()

    def turn(self):
        """Pone la frase en la línea: se ve cómo escribirla la próxima vez."""
        now = calculo.asked(self.line.text()) if self.line.text() else None
        try:
            n = now[0] if now else self.ans if self.done else calculo.solve(self.line.text()) if self.line.text() else 1
        except ValueError:
            n = 1
        self.done = False
        self.line.setText(f'{self.short(n)} {self.one.currentText()} en {self.two.currentText()}')

    def tape(self):
        on = self.b_tape.isChecked()
        self.side.setVisible(on)
        if not self.isMaximized():
            self.resize(self.width() + (260 if on else -260), self.height())

    def draw_tape(self):
        empty(self.roll)
        while self.roll.count():
            self.roll.takeAt(0)
        for r in reversed(self.rows):
            b = button(f"{r['q']}\n= {r['r']}", lambda r=r: (self.line.setText(r['q']), self.line.setFocus()), 'Volver a ponerla')
            b.setStyleSheet('text-align:right;padding:6px 8px;font-size:13px;')
            self.roll.addWidget(b)
        if not self.rows:
            self.roll.addWidget(label('Aquí se quedan las cuentas que vayas haciendo.', 'muted', True))
        self.roll.addStretch()

    def wipe(self):
        old, self.rows = self.rows, []
        self.keep()
        self.draw_tape()
        if old:
            self.say('Cinta vacía', 'Deshacer', lambda: (setattr(self, 'rows', old), self.keep(), self.draw_tape()))

    def on_view(self):
        return {'cuenta': self.line.text(), 'resultado': self.out.text()}


class Programa(casa.Programa):
    app_id, key, name = APP, 'calculadora', 'Calculadora'

    def open(self, what=()):
        w = self.windows[0] if self.windows else self.add(Ventana(self))
        w.show()
        w.activateWindow()
        if what:
            w.line.setText(' '.join(what)[:400])
        return w

    def order(self, text):
        try:
            self.open([str(json.loads(text).get('cuenta', ''))])
        except (ValueError, AttributeError):
            self.open()


if __name__ == '__main__':
    sys.exit(casa.start(Programa))
