"""Imprimir, en vidrio: impresora, copias, qué hojas, dos caras y color. Lo usan el Visor y el Editor (Ctrl+P y Ctrl+Mayús+P)."""
import re
import subprocess

from PyQt6.QtWidgets import QCheckBox, QComboBox, QDialog, QHBoxLayout, QLineEdit, QSpinBox, QVBoxLayout

import vitral
from archivos_piezas import behind
from casa import HERE, button, label, run


def printers():
    """([nombres], la de siempre)"""
    def out(*args):
        return subprocess.run(args, capture_output=True, text=True, timeout=8, stdin=subprocess.DEVNULL, env={'LC_ALL': 'C', 'PATH': '/usr/bin:/bin'}).stdout
    return [x.strip() for x in out('lpstat', '-e').splitlines() if x.strip()], out('lpstat', '-d').rpartition(':')[2].strip()


def pages(text):
    """«1-3, 5» bien escrito para la impresora, '' si son todas, None si no se entiende."""
    text = re.sub(r'\s', '', text)
    if not text:
        return ''
    parts = [p for p in text.split(',') if p]
    good = all(re.fullmatch(r'[1-9]\d{0,4}(-[1-9]\d{0,4})?', p) and (('-' not in p) or int(p.split('-')[0]) <= int(p.split('-')[1])) for p in parts)
    return ','.join(parts) if parts and good else None


def order(path, printer, copies=1, which='', both=False, grey=False, fit=True, title=''):
    args = ['lp', '-d', printer, '-n', str(max(1, min(99, int(copies))))]
    if which:
        args += ['-P', which]
    args += ['-o', 'sides=' + ('two-sided-long-edge' if both else 'one-sided')]
    if grey:
        args += ['-o', 'print-color-mode=monochrome']
    if fit:
        args += ['-o', 'fit-to-page']
    return [*args, '-t', title[:80] or 'Ágora', '--', str(path)]


class Hoja(QDialog):
    def __init__(self, window, path, title='', paged=True, after=None):
        super().__init__(window)
        self.after = after or (lambda: None)             # cuando ya no hace falta el archivo
        self.window_, self.path, self.name = window, path, title
        self.setWindowTitle('Imprimir')
        self.setStyleSheet(vitral.sheet() + 'QDialog{background:%s;}' % ('#143645' if vitral.dark() else '#f6faf7'))
        box = QVBoxLayout(self)
        box.setContentsMargins(20, 16, 20, 16)
        box.setSpacing(10)
        box.addWidget(label('Imprimir', 'laminaTitulo'))
        self.what = label(title, 'muted', True)
        box.addWidget(self.what)
        self.where = QComboBox()
        self.many = QSpinBox()
        self.many.setRange(1, 99)
        self.which = QLineEdit()
        self.which.setPlaceholderText('Todas, o por ejemplo 1-3, 5')
        rows = [('Impresora', self.where), ('Copias', self.many)] + [('Hojas', self.which)] * paged
        for name, w in rows:
            row = QHBoxLayout()
            tag = label(name)
            tag.setFixedWidth(90)
            w.setAccessibleName(name)
            row.addWidget(tag)
            row.addWidget(w, 1)
            box.addLayout(row)
        self.both, self.grey = QCheckBox('Por las dos caras'), QCheckBox('En blanco y negro')
        box.addWidget(self.both)
        box.addWidget(self.grey)
        foot = QHBoxLayout()
        self.b_add = button('Añadir una impresora', self.add)
        foot.addWidget(self.b_add)
        foot.addStretch()
        foot.addWidget(button('Cancelar', self.reject, 'Esc', ''))
        self.b_go = button('Imprimir', self.go, 'Intro', 'primary')
        self.b_go.setDefault(True)
        self.b_go.setEnabled(False)
        foot.addWidget(self.b_go)
        box.addLayout(foot)
        self.setMinimumWidth(420)
        behind(self, printers, self.found)

    def found(self, got):
        names, usual = got if isinstance(got, tuple) else ([], '')
        self.where.addItems(names)
        self.where.setEnabled(bool(names))
        if usual in names:
            self.where.setCurrentText(usual)
        self.b_go.setEnabled(bool(names))
        self.b_add.setVisible(not names)
        if not names:
            self.what.setText('No hay ninguna impresora puesta en este equipo.')

    def add(self):
        run(['/usr/bin/python', HERE / 'ajustes.py', 'imprimir'])
        self.reject()

    def go(self):
        which = pages(self.which.text())
        if which is None:
            self.which.setFocus()
            return self.what.setText('Escribe las hojas así: 1-3, 5')
        if not self.where.currentText():
            return None
        args = order(self.path, self.where.currentText(), self.many.value(), which, self.both.isChecked(), self.grey.isChecked(), title=self.name)
        window = self.window_

        def work():
            return subprocess.run(args, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)

        def done(got):
            self.after()
            good = not isinstance(got, Exception) and got.returncode == 0
            window.say('Mandado a la impresora.' if good else 'La impresora no lo ha aceptado. Mira que esté encendida.')
        behind(window, work, done)
        self.sent = True
        self.accept()


def show(window, path, title='', paged=True, after=None):
    sheet = Hoja(window, path, title, paged, after)
    sheet.finished.connect(lambda _: getattr(sheet, 'sent', False) or sheet.after())
    sheet.open()
    return sheet
