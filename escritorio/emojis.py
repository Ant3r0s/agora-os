#!/usr/bin/env python3
"""Emojis y símbolos: escribe qué quieres decir, tócalo y queda copiado.

    emojis.py [lo que buscas]
"""
import sys

from PyQt6.QtCore import QAbstractListModel, QModelIndex, QRectF, QSize, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QPainter
from PyQt6.QtWidgets import QApplication, QHBoxLayout, QLineEdit, QListView, QStyle, QStyledItemDelegate, QVBoxLayout

import casa
import emojis_motor as motor
from archivos_piezas import behind
from casa import button, label
from vitral_piezas import PALETTE, ink, plate

APP = 'org.nimbo.Emojis'
TABS = (('🕘', 'Los que usas', 'ultimos'), ('😀', 'Caras', 1), ('👋', 'Personas', 2), ('🐶', 'Animales y plantas', 4), ('🍎', 'Comida', 5), ('🚗', 'Viajes', 6), ('⚽', 'Fiesta y deporte', 7), ('💡', 'Objetos', 8), ('❤️', 'Símbolos', 9), ('🏁', 'Banderas', 10), ('Ω', 'Letras, flechas y mates', 'signos'))
SKIN = '🏻🏼🏽🏾🏿'


class Filas(QAbstractListModel):
    rows = []

    def rowCount(self, _parent=QModelIndex()):
        return len(self.rows)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        r = self.rows[index.row()] if 0 <= index.row() < len(self.rows) else None
        if r and role in (Qt.ItemDataRole.ToolTipRole, Qt.ItemDataRole.AccessibleTextRole, Qt.ItemDataRole.DisplayRole):
            return r['nombre']
        return r if role == Qt.ItemDataRole.UserRole else None

    def put(self, rows):
        self.beginResetModel()
        self.rows = rows
        self.endResetModel()


class Pincel(QStyledItemDelegate):
    def sizeHint(self, _o, _i):
        return QSize(54, 54)

    def paint(self, p, option, index):
        r = index.data(Qt.ItemDataRole.UserRole)
        if not r:
            return
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        box = QRectF(option.rect).adjusted(3, 3, -3, -3)
        hot = bool(option.state & (QStyle.StateFlag.State_MouseOver | QStyle.StateFlag.State_Selected))
        if hot:
            plate(p, box, QColor(PALETTE[index.row() % len(PALETTE)]), index.row(), .9, True, 12)
        sign = isinstance(r['grupo'], str)
        f = QFont('Inter' if sign else 'Noto Color Emoji')
        f.setPixelSize(26 if sign else 28)
        p.setFont(f)
        p.setPen(ink())
        p.drawText(box, Qt.AlignmentFlag.AlignCenter, r['s'])
        p.restore()


class Ventana(casa.Ventana):
    least = (360, 300)

    def __init__(self, shell):
        super().__init__(shell, 'Emojis y símbolos', (610, 520))
        self.rows, self.signs, self.tab = [], motor.signs(), 'ultimos'
        box = QVBoxLayout(self)
        box.setContentsMargins(16, 14, 16, 12)
        box.setSpacing(8)
        self.find = QLineEdit()
        self.find.setPlaceholderText('Escribe qué buscas: risa, corazón, café, flecha…')
        self.find.setAccessibleName('Buscar emojis y símbolos')
        self.find.setClearButtonEnabled(True)
        self.find.textChanged.connect(self.fill)
        self.find.returnPressed.connect(lambda: self.model.rows and self.take(self.model.index(0)))
        box.addWidget(self.find)
        row = QHBoxLayout()
        row.setSpacing(2)
        self.tabs = {}
        for sign, name, key in TABS:
            b = self.tabs[key] = button(sign, lambda k=key: self.go(k), name, 'mini', True)
            b.setAccessibleName(name)
            f = QFont('Noto Color Emoji' if sign != 'Ω' else 'Inter')
            f.setPixelSize(18)
            b.setStyleSheet('font-family:"%s";font-size:18px;padding:4px 5px;' % f.family())
            row.addWidget(b, 1)
        box.addLayout(row)
        self.view, self.model = QListView(), Filas()
        self.view.setModel(self.model)
        self.view.setItemDelegate(Pincel(self.view))
        self.view.setViewMode(QListView.ViewMode.IconMode)
        self.view.setResizeMode(QListView.ResizeMode.Adjust)
        self.view.setMovement(QListView.Movement.Static)
        self.view.setUniformItemSizes(True)
        self.view.setMouseTracking(True)
        self.view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.view.setStyleSheet('QListView{background:transparent;border:0;outline:0;}')
        self.view.clicked.connect(self.take)
        self.view.activated.connect(self.take)
        box.addWidget(self.view, 1)
        self.foot = label('Tócalo y queda copiado. Mayús + toque: junta varios.', 'muted')
        box.addWidget(self.foot)
        self.keys((('Ctrl+F', self.find.setFocus), ('Escape', self.escape), ('Ctrl+W', self.close)))
        self.bag = ''
        self.go('ultimos')
        behind(self, motor.emojis, self.ready)
        QTimer.singleShot(0, self.find.setFocus)

    def ready(self, rows):
        # Los tonos de piel salen al buscar «piel clara» o «piel oscura»; a la vista, uno de cada.
        self.rows = rows
        self.go('ultimos' if motor.recent() else 1)

    def escape(self):
        self.find.clear() if self.find.text() else self.close()

    def go(self, key):
        self.tab = key
        self.find.blockSignals(True)
        self.find.clear()
        self.find.blockSignals(False)
        self.fill()

    def fill(self):
        words = self.find.text().strip()
        for k, b in self.tabs.items():
            b.setChecked(k == self.tab and not words)
        if words:
            rows = motor.find(self.rows + self.signs, words)
            if 'piel' not in motor.plain(words):
                rows = [r for r in rows if not any(c in r['s'] for c in SKIN)]
        elif self.tab == 'ultimos':
            by = {r['s']: r for r in self.rows + self.signs}
            rows = [by[s] for s in motor.recent() if s in by]
        elif self.tab == 'signos':
            rows = self.signs
        else:
            rows = [r for r in self.rows if r['grupo'] == self.tab and not any(c in r['s'] for c in SKIN)]
        self.model.put(rows[:900])
        self.view.scrollToTop()
        self.foot.setText('Tócalo y queda copiado. Mayús + toque: junta varios.' if rows else f'No hay ninguno para «{words}».' if words else 'Aquí se irán quedando los que uses.')

    def take(self, index):
        r = index.data(Qt.ItemDataRole.UserRole)
        if not r:
            return
        self.bag = self.bag + r['s'] if QApplication.keyboardModifiers() & Qt.KeyboardModifier.ShiftModifier else r['s']
        QApplication.clipboard().setText(self.bag)
        motor.used(r['s'])
        self.foot.setText(f"Copiado: {self.bag[-40:]}   {r['nombre']}. Pégalo con Ctrl + V.")

    def state(self):
        return {'abre': []}


class Programa(casa.Programa):
    app_id, key, name = APP, 'emojis', 'Emojis'

    def open(self, what=()):
        w = self.windows[0] if self.windows else self.add(Ventana(self))
        if what:
            w.find.setText(' '.join(what))
        w.activateWindow()
        return w


if __name__ == '__main__':
    sys.exit(casa.start(Programa))
