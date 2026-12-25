"""Selector de motor de Centro: Codex y Claude, cada uno con sus límites y su consumo."""
import datetime
import time

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import QHBoxLayout, QPushButton, QWidget

import nimbo_consumo

ENGINES = (('codex', 'Codex', '#3f8fc4', '#e2f1fc'), ('claude', 'Claude', '#7d62ad', '#efe8f9'), ('local', 'IA local', '#6f5be0', '#ece8ff'))
WARN = '#c9822b'


class EngineButton(QPushButton):
    def __init__(self, key, name, color, tint, compact):
        super().__init__()
        self.key, self.name, self.color, self.tint, self.compact = key, name, QColor(color), QColor(tint), compact
        self.data, self.used = {}, {'5h': 0, '7d': 0}
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(84 if compact else 94)
        self.setMinimumWidth(150)
        self.setAccessibleName('Pensar con ' + name)

    def sizeHint(self):
        return QSize(230, self.minimumHeight())

    def minimumSizeHint(self):
        return QSize(150, self.minimumHeight())

    def show_data(self, data, used):
        if (data, used) == (self.data, self.used):
            return
        self.data, self.used = dict(data), dict(used)
        tip = ['Pensar con ' + self.name]
        for row in data.get('windows', []):
            tip.append(f"{row['label']}: gastado {row['used']:g} %, queda {row['remaining']:g} %" + (
                ' · se renueva ' + datetime.datetime.fromtimestamp(row['reset']).strftime('%d/%m a las %H:%M') if row.get('reset') else ''))
        if data.get('at'):
            tip.append('Dato de las ' + datetime.datetime.fromtimestamp(data['at']).strftime('%H:%M') + '. Es de toda tu cuenta.')
        tip.append(f"Tokens gastados desde Ágora: {nimbo_consumo.short(used['5h'])} en 5 horas, {nimbo_consumo.short(used['7d'])} en 7 días")
        if data.get('error'):
            tip.append(data['error'])
        self.setToolTip('\n'.join(tip))
        self.setAccessibleDescription('. '.join(tip[1:]))
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        import vitral
        night, ink, soft = vitral.dark(), QColor('#f2f7fb' if vitral.dark() else '#243d55'), QColor('#b9cad8' if vitral.dark() else '#587387')
        r, on = QRectF(self.rect()).adjusted(1, 1, -1, -1), self.isChecked()
        p.setPen(QPen(self.color if on or self.hasFocus() or self.underMouse() else QColor(255, 255, 255, 60) if night else QColor('#c8dce9'), 2 if on else 1.2))
        fill = QColor(self.color) if night else QColor(self.tint)
        if night:
            fill.setAlpha(62)
        p.setBrush(fill if on else QColor(255, 255, 255, 20 if night else 170))
        p.drawRoundedRect(r, 12, 12)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self.color if on else QColor('#c3d3de'))
        p.drawEllipse(QPointF(16, 16), 4.5, 4.5)
        font = QFont('Noto Sans', 10 if self.compact else 11)
        font.setBold(True)
        p.setFont(font)
        p.setPen(ink)
        p.drawText(QRectF(27, 4, r.width() - 34, 24), Qt.AlignmentFlag.AlignVCenter, self.name)
        small = QFont('Noto Sans', 7 if self.compact else 8)
        p.setFont(small)
        p.setPen(soft)
        p.drawText(QRectF(60, 4, r.width() - 70, 24), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
                   'en uso' if on else 'cambiar')
        if self.key == 'local':
            p.drawText(QRectF(12, 30, r.width() - 22, r.height() - 34), Qt.TextFlag.TextWordWrap, 'En este PC. Sin internet y sin cuota, para cosas pequeñas.')
            p.end()
            return
        rows = {row.get('minutes'): row for row in self.data.get('windows', [])}
        step = 17 if self.compact else 22
        for i, (minutes, title) in enumerate(((300, '5 horas'), (10080, 'Semana'))):
            row, y = rows.get(minutes), 28 + i * step
            p.setPen(soft)
            p.drawText(QRectF(12, y, 52, 14), Qt.AlignmentFlag.AlignVCenter, title)
            stale = row and row.get('reset') and row['reset'] <= time.time()
            text = 'sin dato' if not row else 'por actualizar' if stale else f"queda {row['remaining']:.0f} %"
            if row and row.get('reset') and not stale and r.width() > 205:
                when = datetime.datetime.fromtimestamp(row['reset'])
                text += when.strftime(' · %H:%M') if row['reset'] - time.time() < 86400 else when.strftime(' · %d/%m')
            width = p.fontMetrics().horizontalAdvance(text) + 2
            p.drawText(QRectF(r.right() - width - 10, y, width, 14), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, text)
            bar = QRectF(62, y + 5, max(12, r.right() - width - 80), 5)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 46) if night else QColor('#d8e4ec'))
            p.drawRoundedRect(bar, 2.5, 2.5)
            if row and not stale:
                p.setBrush(QColor(WARN) if row['remaining'] < 15 else self.color)
                p.drawRoundedRect(QRectF(bar.x(), bar.y(), max(3, bar.width() * row['remaining'] / 100), 5), 2.5, 2.5)
        p.setPen(soft)
        text = f"Tokens en Ágora: {nimbo_consumo.short(self.used['5h'])} en 5 h · {nimbo_consumo.short(self.used['7d'])} en 7 días"
        if self.data.get('logged') is False:
            text = 'Falta iniciar sesión'
            p.setPen(vitral.tone(WARN))
        box = QRectF(12, 27 + 2 * step, r.width() - 22, 15)
        p.drawText(box, Qt.AlignmentFlag.AlignVCenter, p.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, int(box.width())))
        p.end()


class Engines(QWidget):
    def __init__(self, screen):
        super().__init__()
        self.screen, self.buttons = screen, {}
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 2, 0, 2)
        row.setSpacing(8)
        import ia_local
        for key, name, color, tint in ENGINES:
            if key == 'local' and not ia_local.motor.ready():
                continue
            button = EngineButton(key, name, color, tint, screen.compact)
            button.clicked.connect(lambda _=False, k=key: self.choose(k))
            row.addWidget(button, 1)
            self.buttons[key] = button
        self.sync()

    def choose(self, key):
        route = str(self.screen.hub.route)
        if not route.startswith(key):         # conserva la variante elegida (Opus, Sonnet…)
            self.screen.choose_brain(key)
        self.sync()

    def sync(self):
        route = str(self.screen.hub.route)
        for key, button in self.buttons.items():
            button.setChecked(route.startswith(key))

    def show_data(self, state):
        for key, name in (('codex', 'codex_limits'), ('claude', 'claude_limits')):
            self.buttons[key].show_data(state.get(name) or {}, (state.get('tokens') or {}).get(key) or {'5h': 0, '7d': 0})
