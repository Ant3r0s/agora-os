#!/usr/bin/python
"""La Agenda de Ágora: el mes y la semana en vidrio, el día como un rosetón de 24 horas, y escribir las citas como las dices.

    agenda.py [archivo.ics]
    agenda.py --orden '{"abre": "uid"}' | '{"nueva": {"frase": "cena el viernes a las 21"}, "une": ["correo", "<id>", "Asunto"]}'
"""
import contextlib
import json
import math
import sys
from datetime import date, datetime, timedelta

from PyQt6.QtCore import QDate, QPointF, QRectF, Qt, QTime, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF
from PyQt6.QtWidgets import QCheckBox, QComboBox, QDateEdit, QDialog, QFileDialog, QHBoxLayout, QLineEdit, QMenu, QPlainTextEdit, QSizePolicy, QStackedWidget, QTimeEdit, QToolTip, QVBoxLayout, QWidget

import casa
import agenda_motor as motor
import lazos
import vitral
from archivos_piezas import behind
from casa import ask, button, fill, label, under
from piezas_vida import Lista, Unidas, carry_rows
from vitral_piezas import ink, plate, readable, soft

APP = 'org.nimbo.Agenda'
ALERTS = ((None, 'Sin aviso'), (0, 'Cuando empieza'), (5, '5 minutos antes'), (15, '15 minutos antes'), (30, 'Media hora antes'), (60, 'Una hora antes'), (120, 'Dos horas antes'), (1440, 'El día antes'))


def font(base, px, weight=QFont.Weight.Medium):
    f = QFont(base)
    f.setPixelSize(px)
    f.setWeight(weight)
    return f


class Mes(QWidget):
    """Seis semanas en vidrio. Las citas, tiras de color; el fondo del día se tiñe con lo cargado que va."""
    chosen, made, opened, asked = pyqtSignal(object), pyqtSignal(object), pyqtSignal(object), pyqtSignal(object, object)

    def __init__(self):
        super().__init__()
        self.day, self.rows, self.over, self.hits = date.today(), {}, None, []
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumSize(280, 260)
        self.setAccessibleName('Mes')
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def first(self):
        one = self.day.replace(day=1)
        return one - timedelta(days=one.weekday())

    def span(self):
        return self.first(), self.first() + timedelta(days=42)

    def put(self, rows):
        self.rows = {}
        for r in rows:
            day, last = r['de'].date(), max(r['de'], r['a'] - timedelta(minutes=1)).date()
            for _ in range(min(60, (last - day).days + 1)):
                self.rows.setdefault(day, []).append(r)
                day += timedelta(days=1)
        self.update()

    def cell(self, k):
        w, h = self.width() / 7, (self.height() - 26) / 6
        return QRectF(k % 7 * w + 2, 26 + k // 7 * h + 2, w - 4, h - 4)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(soft())
        p.setFont(font(self.font(), 12, QFont.Weight.DemiBold))
        narrow = self.width() < 560
        for k, name in enumerate(motor.DAYS):
            p.drawText(QRectF(k * self.width() / 7, 2, self.width() / 7, 20), Qt.AlignmentFlag.AlignCenter, name[:2 if narrow else 3].capitalize())
        self.hits, first, today = [], self.first(), date.today()
        for k in range(42):
            day, box = first + timedelta(days=k), self.cell(k)
            rows, mine = self.rows.get(day, []), day.month == self.day.month
            color = rows[0]['color'] if rows else '#5a8df0'
            p.setOpacity(1 if mine else .45)
            plate(p, box, color, day.toordinal() % 97, min(.9, .12 + .22 * len(rows)) if rows else .05, day == self.day or day == self.over, 9)
            if day == today:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor('#ff8f6b'))
                p.drawEllipse(QPointF(box.x() + 16, box.y() + 14), 11, 11)
            p.setFont(font(self.font(), 13, QFont.Weight.Bold if day == today else QFont.Weight.DemiBold))
            p.setPen(QColor('#10262d') if day == today else ink())
            p.drawText(QRectF(box.x() + 3, box.y() + 4, 26, 20), Qt.AlignmentFlag.AlignCenter, str(day.day))
            y, room = box.y() + 27, int((box.height() - 29) // 17)
            if box.width() < 62 or room < 1:             # sin sitio para letras: puntos
                p.setPen(Qt.PenStyle.NoPen)
                for n, r in enumerate(rows[:4]):
                    p.setBrush(QColor(r['color']))
                    p.drawEllipse(QPointF(box.x() + 10 + n * 9, min(box.bottom() - 7, y + 6)), 3, 3)
                continue
            show = rows if len(rows) <= room else rows[:room - 1]
            p.setFont(font(self.font(), 11, QFont.Weight.DemiBold))
            for r in show:
                bar = QRectF(box.x() + 4, y, box.width() - 8, 15)
                c = QColor(r['color'])
                c.setAlpha(225 if r['todo'] else 70)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(c)
                p.drawRoundedRect(bar, 4, 4)
                if not r['todo']:
                    p.setBrush(QColor(r['color']))
                    p.drawRoundedRect(QRectF(bar.x(), bar.y(), 3, bar.height()), 1.5, 1.5)
                p.setPen(readable(r['color']) if r['todo'] else ink())
                text = ('' if r['todo'] or box.width() < 96 or r['de'].date() != day else f"{r['de']:%H:%M} ") + r['titulo']
                p.drawText(bar.adjusted(7, 0, -3, 0), Qt.AlignmentFlag.AlignVCenter, p.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, int(bar.width() - 10)))
                self.hits.append((bar, r))
                y += 17
            if len(rows) > len(show):
                p.setPen(soft())
                p.drawText(QRectF(box.x() + 7, y, box.width() - 10, 15), Qt.AlignmentFlag.AlignVCenter, f'y {len(rows) - len(show)} más')
        p.setOpacity(1)

    def at(self, pos):
        k = next((k for k in range(42) if self.cell(k).contains(pos)), None)
        return self.first() + timedelta(days=k) if k is not None else None

    def hit(self, pos):
        return next((r for box, r in self.hits if box.contains(pos)), None)

    def mousePressEvent(self, event):
        if (day := self.at(event.position())) and event.button() == Qt.MouseButton.LeftButton:
            self.chosen.emit(day)

    def mouseDoubleClickEvent(self, event):
        if r := self.hit(event.position()):
            self.opened.emit(r)
        elif day := self.at(event.position()):
            self.made.emit(datetime(day.year, day.month, day.day))

    def contextMenuEvent(self, event):
        if r := self.hit(QPointF(event.pos())):
            self.asked.emit(r, event.globalPos())

    def mouseMoveEvent(self, event):
        self.over, r = self.at(event.position()), self.hit(event.position())
        self.setToolTip(f"{motor.said_time(r)} · {r['titulo']}" + (f"\n{r['sitio']}" if r['sitio'] else '') if r else '')
        self.update()

    def leaveEvent(self, _):
        self.over = None
        self.update()

    def step(self, way):
        month = self.day.year * 12 + self.day.month - 1 + way
        self.chosen.emit(date(month // 12, month % 12 + 1, min(self.day.day, 28)))

    def wheelEvent(self, event):
        if abs(event.angleDelta().y()) >= 120:
            self.step(-1 if event.angleDelta().y() > 0 else 1)

    def keyPressEvent(self, event):
        go = {Qt.Key.Key_Left: -1, Qt.Key.Key_Right: 1, Qt.Key.Key_Up: -7, Qt.Key.Key_Down: 7}.get(event.key())
        if go:
            self.chosen.emit(self.day + timedelta(days=go))
        elif event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.made.emit(datetime(self.day.year, self.day.month, self.day.day))
        else:
            super().keyPressEvent(event)


class Semana(Mes):
    """Siete columnas y las horas. Arrastrar hace una cita de ese rato."""

    def __init__(self):
        super().__init__()
        self.top, self.pull, self.items = 7, None, []
        self.setAccessibleName('Semana')

    def first(self):
        return self.day - timedelta(days=self.day.weekday())

    def span(self):
        return self.first(), self.first() + timedelta(days=7)

    def put(self, rows):
        self.items = rows
        timed = [r for r in rows if not r['todo']]
        self.top = max(0, min(13, min([r['de'].hour for r in timed] or [8]), 8))
        super().put(rows)

    def hour(self):
        return (self.height() - 66) / 14

    def y(self, at):
        return 62 + (at - self.top) * self.hour()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        first, now, self.hits = self.first(), datetime.now(), []
        left, wide = 40, (self.width() - 42) / 7
        for h in range(15):
            p.setPen(QPen(QColor(255, 255, 255, 26) if vitral.dark() else QColor(16, 60, 70, 34), 1))
            p.drawLine(QPointF(left, self.y(self.top + h)), QPointF(self.width(), self.y(self.top + h)))
            if h < 14:
                p.setPen(soft())
                p.setFont(font(self.font(), 11))
                p.drawText(QRectF(0, self.y(self.top + h) - 1, left - 6, 16), Qt.AlignmentFlag.AlignRight, f'{self.top + h}:00')
        for k in range(7):
            day = first + timedelta(days=k)
            x = left + k * wide
            rows = [r for r in self.items if r['de'].date() <= day and (r['a'] > datetime(day.year, day.month, day.day) or r['de'].date() == day)]
            if day == self.day or day == self.over:
                plate(p, QRectF(x + 1, 2, wide - 2, self.height() - 4), '#5a8df0', k, .12, day == self.day, 8)
            p.setPen(QColor('#ff8f6b') if day == now.date() else ink())
            p.setFont(font(self.font(), 13, QFont.Weight.Bold))
            p.drawText(QRectF(x, 4, wide, 20), Qt.AlignmentFlag.AlignCenter, f'{motor.DAYS[k][:3].capitalize()} {day.day}')
            whole = [r for r in rows if r['todo'] or r['a'] - r['de'] >= timedelta(hours=24)]
            p.setFont(font(self.font(), 11, QFont.Weight.DemiBold))
            for n, r in enumerate(whole[:2]):
                bar = QRectF(x + 2, 26 + n * 17, wide - 4, 15)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(r['color']))
                p.drawRoundedRect(bar, 4, 4)
                p.setPen(readable(r['color']))
                p.drawText(bar.adjusted(5, 0, -3, 0), Qt.AlignmentFlag.AlignVCenter, p.fontMetrics().elidedText(r['titulo'] if n == 0 or len(whole) == 2 else f'y {len(whole) - 1} más', Qt.TextElideMode.ElideRight, int(bar.width() - 8)))
                self.hits.append((bar, r))
            timed = [r for r in rows if r not in whole]
            for r, lane, lanes in self.lanes(timed):
                start = max(r['de'], datetime(day.year, day.month, day.day))
                end = min(r['a'], datetime(day.year, day.month, day.day) + timedelta(days=1))
                a = self.y(start.hour + start.minute / 60)
                b = self.y(start.hour + start.minute / 60 + max(.4, (end - start).total_seconds() / 3600))
                if b < 62 or a > self.height():
                    continue
                box = QRectF(x + 2 + lane * (wide - 4) / lanes, max(62, a) + 1, (wide - 4) / lanes - 1, b - max(62, a) - 2)
                plate(p, box, r['color'], sum(map(ord, r['titulo'])) % 97, .9, False, 7)
                p.setPen(ink())
                p.drawText(box.adjusted(6, 3, -3, -2), Qt.TextFlag.TextWordWrap, f"{r['de']:%H:%M} {r['titulo']}" if box.height() > 28 else p.fontMetrics().elidedText(r['titulo'], Qt.TextElideMode.ElideRight, int(box.width() - 8)))
                self.hits.append((box, r))
            if day == now.date() and self.top <= now.hour < self.top + 14:
                y = self.y(now.hour + now.minute / 60)
                p.setPen(QPen(QColor('#ff5d4d'), 2))
                p.drawLine(QPointF(x, y), QPointF(x + wide, y))
        if self.pull:
            k, a, b = self.pull
            c = QColor('#ff8f6b')
            c.setAlpha(110)
            p.fillRect(QRectF(left + k * wide + 2, self.y(min(a, b)), wide - 4, abs(b - a) * self.hour()), c)

    @staticmethod
    def lanes(rows):
        """Las que coinciden, una al lado de otra."""
        out, group, end = [], [], None
        for r in [*sorted(rows, key=lambda r: r['de']), None]:
            if r is None or end and r['de'] >= end:
                lanes = []
                for g in group:
                    k = next((k for k, last in enumerate(lanes) if last <= g['de']), len(lanes))
                    lanes[k:k + 1] = [max(g['a'], g['de'] + timedelta(minutes=24))]
                    g_ = (g, k)
                    out.append(g_)
                out = [o if len(o) == 3 else (*o, len(lanes)) for o in out]
                group, end = [], None
            if r is not None:
                group.append(r)
                end = max(end or r['a'], r['a'], r['de'] + timedelta(minutes=24))
        return out

    def at(self, pos):
        k = int((pos.x() - 40) // ((self.width() - 42) / 7))
        return self.first() + timedelta(days=k) if 0 <= k < 7 and pos.x() >= 40 else None

    def when(self, pos):
        return max(0, min(24, round((self.top + (pos.y() - 62) / self.hour()) * 4) / 4))

    def mousePressEvent(self, event):
        super().mousePressEvent(event)
        day = self.at(event.position())
        if day and event.button() == Qt.MouseButton.LeftButton and event.position().y() > 62 and not self.hit(event.position()):
            self.pull = [(day - self.first()).days, self.when(event.position()), self.when(event.position())]

    def mouseMoveEvent(self, event):
        super().mouseMoveEvent(event)
        if self.pull:
            self.pull[2] = self.when(event.position())
            self.update()

    def mouseReleaseEvent(self, _):
        if self.pull:
            k, a, b = self.pull
            self.pull = None
            self.update()
            if abs(b - a) >= .5:
                day = self.first() + timedelta(days=k)
                base = datetime(day.year, day.month, day.day)
                self.made.emit((base + timedelta(hours=min(a, b)), base + timedelta(hours=max(a, b))))

    def mouseDoubleClickEvent(self, event):
        if r := self.hit(event.position()):
            self.opened.emit(r)
        elif (day := self.at(event.position())) and event.position().y() > 62:
            self.pull = None
            start = datetime(day.year, day.month, day.day) + timedelta(hours=math.floor(self.when(event.position()) * 2) / 2)
            self.made.emit((start, start + timedelta(hours=1)))

    def step(self, way):
        self.chosen.emit(self.day + timedelta(days=7 * way))


class Roseton(QWidget):
    """El día entero en un rosetón: arriba la medianoche, cada cita un vidrio, la aguja es ahora."""
    opened = pyqtSignal(object)

    def __init__(self):
        super().__init__()
        self.rows, self.day, self.hits = [], date.today(), []
        self.setMinimumSize(150, 190)
        self.setMaximumHeight(270)
        self.setMouseTracking(True)
        self.setAccessibleName('El día en un rosetón')

    def put(self, day, rows):
        self.day, self.rows = day, [r for r in rows if not r['todo']]
        self.update()

    def wedge(self, c, a, b, inner, outer):
        """Un vidrio entre dos horas."""
        steps = max(2, int((b - a) * 4))
        angle = lambda h: h / 24 * math.tau - math.pi / 2
        out = [QPointF(c.x() + math.cos(angle(a + (b - a) * k / steps)) * outer, c.y() + math.sin(angle(a + (b - a) * k / steps)) * outer) for k in range(steps + 1)]
        back = [QPointF(c.x() + math.cos(angle(a + (b - a) * k / steps)) * inner, c.y() + math.sin(angle(a + (b - a) * k / steps)) * inner) for k in range(steps, -1, -1)]
        return QPolygonF(out + back)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c, r = QPointF(self.width() / 2, self.height() / 2), min(self.width(), self.height()) / 2 - 14
        lead = QPen(QColor(6, 26, 36, 190) if vitral.dark() else QColor(255, 255, 255, 220), 2)
        sky = ['#23406e'] * 6 + ['#9b6be0', '#ff8f6b', '#f5b21d'] + ['#8cc8ff'] * 9 + ['#f5b21d', '#ff8f6b', '#ee4f9b', '#9b6be0'] + ['#23406e'] * 2
        for h in range(24):
            color = QColor(sky[h])
            color.setAlpha(95 if vitral.dark() else 120)
            p.setPen(lead)
            p.setBrush(color)
            p.drawPolygon(self.wedge(c, h, h + 1, r * .80, r))
        self.hits = []
        start = datetime(self.day.year, self.day.month, self.day.day)
        for row, lane, lanes in Semana.lanes(self.rows):
            a, b = max(0, (row['de'] - start).total_seconds() / 3600), min(24, (row['a'] - start).total_seconds() / 3600)
            deep = r * .42 / lanes
            shape = self.wedge(c, a, max(b, a + .35), r * .36 + lane * deep, r * .36 + (lane + 1) * deep - 1)
            p.setPen(lead)
            p.setBrush(QColor(row['color']))
            p.drawPolygon(shape)
            self.hits.append((shape, row))
        p.setPen(soft())
        p.setFont(font(self.font(), 10, QFont.Weight.DemiBold))
        for h in (0, 6, 12, 18):
            t = h / 24 * math.tau - math.pi / 2
            p.drawText(QRectF(c.x() + math.cos(t) * (r + 7) - 12, c.y() + math.sin(t) * (r + 7) - 8, 24, 16), Qt.AlignmentFlag.AlignCenter, str(h))
        now = datetime.now()
        if now.date() == self.day:
            t = (now.hour + now.minute / 60) / 24 * math.tau - math.pi / 2
            p.setPen(QPen(QColor('#ff5d4d'), 2.4))
            p.drawLine(QPointF(c.x() + math.cos(t) * r * .30, c.y() + math.sin(t) * r * .30), QPointF(c.x() + math.cos(t) * r, c.y() + math.sin(t) * r))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(6, 28, 40, 150) if vitral.dark() else QColor(255, 255, 255, 190))
        p.drawEllipse(c, r * .30, r * .30)
        p.setPen(ink())
        p.setFont(font(self.font(), max(13, int(r * .22)), QFont.Weight.Bold))
        p.drawText(QRectF(c.x() - r * .3, c.y() - r * .3, r * .6, r * .6), Qt.AlignmentFlag.AlignCenter, str(self.day.day))

    def hit(self, pos):
        return next((r for s, r in self.hits if s.containsPoint(pos, Qt.FillRule.OddEvenFill)), None)

    def mouseMoveEvent(self, event):
        r = self.hit(event.position())
        self.setCursor(Qt.CursorShape.PointingHandCursor if r else Qt.CursorShape.ArrowCursor)
        QToolTip.showText(event.globalPosition().toPoint(), f"{motor.said_time(r)} · {r['titulo']}" if r else '', self)

    def mousePressEvent(self, event):
        if r := self.hit(event.position()):
            self.opened.emit(r)


class Ficha(QDialog):
    """Una cita, para ponerla o cambiarla."""

    def __init__(self, parent, row, new=False):
        super().__init__(parent)
        self.row = row
        self.setWindowTitle('Cita')
        self.setStyleSheet(vitral.sheet() + 'QDialog{background:%s;}' % ('#143645' if vitral.dark() else '#f6faf7'))
        box = QVBoxLayout(self)
        box.setContentsMargins(20, 16, 20, 16)
        box.setSpacing(8)
        box.addWidget(label('Cita nueva' if new else 'Cambiar la cita', 'laminaTitulo'))
        self.title = QLineEdit(row.get('titulo') or '')
        self.title.setAccessibleName('Título')
        self.title.setPlaceholderText('Qué es')
        box.addWidget(self.title)
        a, b = (datetime.fromisoformat(row[k]) for k in ('inicio', 'fin'))
        self.whole = QCheckBox('Todo el día')
        self.whole.setChecked(bool(row.get('todo')))
        if row.get('todo'):
            b -= timedelta(days=1)
            a, b = a.replace(hour=10), b.replace(hour=11)       # por si deja de ser de todo el día
        line = QHBoxLayout()
        self.d1, self.t1, self.t2, self.d2 = QDateEdit(QDate(a.year, a.month, a.day)), QTimeEdit(QTime(a.hour, a.minute)), QTimeEdit(QTime(b.hour, b.minute)), QDateEdit(QDate(b.year, b.month, b.day))
        for w, name in ((self.d1, 'Día'), (self.t1, 'Empieza'), (self.t2, 'Termina'), (self.d2, 'Último día')):
            w.setAccessibleName(name)
            w.setToolTip(name)
            line.addWidget(w)
        for w in (self.d1, self.d2):
            w.setCalendarPopup(True)
            w.setDisplayFormat('ddd d MMM yyyy')
        for w in (self.t1, self.t2):
            w.setDisplayFormat('HH:mm')
        line.insertWidget(2, label('a', 'muted'))
        box.addLayout(line)
        box.addWidget(self.whole)
        self.place = QLineEdit(row.get('sitio') or '')
        self.place.setPlaceholderText('Sitio')
        self.place.setAccessibleName('Sitio')
        box.addWidget(self.place)
        line = QHBoxLayout()
        self.rule, self.alert = QComboBox(), QComboBox()
        self.rule.setAccessibleName('Repetición')
        self.alert.setAccessibleName('Aviso')
        for key, name in motor.RULES.items():
            self.rule.addItem(name, key)
        if row.get('regla') and row['regla'] not in motor.RULES:
            self.rule.addItem('Como estaba', row['regla'])
        self.rule.setCurrentIndex(max(0, self.rule.findData(row.get('regla') or '')))
        for minutes, name in ALERTS:
            self.alert.addItem(name, minutes)
        self.alert.setCurrentIndex(next((k for k, (m, _) in enumerate(ALERTS) if m == row.get('aviso', 30)), 0))
        line.addWidget(self.rule, 1)
        line.addWidget(self.alert, 1)
        box.addLayout(line)
        self.notes = QPlainTextEdit(row.get('notas') or '')
        self.notes.setPlaceholderText('Notas')
        self.notes.setAccessibleName('Notas')
        self.notes.setFixedHeight(90)
        self.notes.setTabChangesFocus(True)
        box.addWidget(self.notes)
        self.said = label('', 'muted', True)
        box.addWidget(self.said)
        line = QHBoxLayout()
        line.addStretch()
        line.addWidget(button('Cancelar', self.reject))
        self.b_ok = button('Guardar', self.keep, '', 'primary')
        self.b_ok.setDefault(True)
        line.addWidget(self.b_ok)
        box.addLayout(line)
        self.long = b - a
        self.whole.toggled.connect(lambda _: self.shape())
        self.t1.timeChanged.connect(self.pushed)
        self.d1.dateChanged.connect(lambda d: self.d2.date() < d and self.d2.setDate(d))
        self.shape()
        self.title.setFocus()
        self.setMinimumWidth(460)

    def shape(self):
        whole = self.whole.isChecked()
        self.t1.setVisible(not whole)
        self.t2.setVisible(not whole)
        self.d2.setVisible(whole)

    def pushed(self, at):
        """Mover el principio mueve el final."""
        self.t2.setTime(at.addSecs(int(self.long.total_seconds()) % 86400 if timedelta() < self.long < timedelta(days=1) else 3600))

    def value(self):
        a, b = self.d1.date().toPyDate(), self.d2.date().toPyDate()
        whole = self.whole.isChecked()
        if whole:
            start, end = datetime(a.year, a.month, a.day), datetime(b.year, b.month, b.day) + timedelta(days=1)
        else:
            start, end = datetime.combine(a, self.t1.time().toPyTime()), datetime.combine(a, self.t2.time().toPyTime())
            end += timedelta(days=1) if end < start else timedelta()                # acaba pasada la medianoche
        return {**{k: self.row[k] for k in ('uid',) if k in self.row}, 'titulo': self.title.text(), 'inicio': start, 'fin': end, 'todo': whole, 'sitio': self.place.text(), 'notas': self.notes.toPlainText(),
                'regla': self.rule.currentData(), 'aviso': self.alert.currentData(), 'quita': json.loads(self.row.get('quita') or '[]') if self.rule.currentData() else []}

    def keep(self):
        try:
            self.uid = motor.save(self.value())
            self.accept()
        except ValueError as error:
            self.said.setText(str(error))


class Ventana(casa.Ventana):
    least = (380, 420)

    def __init__(self, shell):
        super().__init__(shell, 'Agenda', (1180, 760))
        self.day, self.now_row, self.busy = date.today(), None, 0
        box = QVBoxLayout(self)
        box.setContentsMargins(12, 10, 12, 12)
        box.setSpacing(8)
        top = QHBoxLayout()
        self.b_back = button('‹', lambda: self.view().step(-1), 'Antes')
        self.b_next = button('›', lambda: self.view().step(1), 'Después')
        top.addWidget(self.b_back)
        top.addWidget(self.b_next)
        self.head = label('', 'title')
        self.head.setMinimumWidth(0)
        self.head.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        top.addWidget(self.head, 1)
        self.b_today = button('Hoy', lambda: self.go(date.today()), 'Volver a hoy (H)')
        self.b_kind = button('Semana', self.turn, 'Cambiar entre mes y semana (V)')
        self.b_cals = button('Calendarios', self.cals_menu, 'Cuáles se ven, añadir el de Google…')
        for b in (self.b_today, self.b_kind, self.b_cals):
            top.addWidget(b)
        box.addLayout(top)
        line = QHBoxLayout()
        self.fast = QLineEdit()
        self.fast.setPlaceholderText('Escríbelo como lo dirías: cena con Ana el viernes a las 21')
        self.fast.setAccessibleName('Cita rápida')
        self.fast.returnPressed.connect(self.quick)
        self.fast.textChanged.connect(self.guess)
        line.addWidget(self.fast, 1)
        line.addWidget(button('Apuntar', self.quick, '', 'primary'))
        box.addLayout(line)
        self.hint = label('', 'muted')
        self.hint.hide()
        box.addWidget(self.hint)
        body = QHBoxLayout()
        body.setSpacing(12)
        self.pile = QStackedWidget()
        self.month, self.week = Mes(), Semana()
        for v in (self.month, self.week):
            v.chosen.connect(self.go)
            v.made.connect(self.make)
            v.opened.connect(self.edit)
            v.asked.connect(lambda r, at: self.row_menu(r).exec(at))
            self.pile.addWidget(v)
        body.addWidget(self.pile, 1)
        self.side = QWidget()
        self.side.setFixedWidth(300)
        col = QVBoxLayout(self.side)
        col.setContentsMargins(0, 0, 0, 0)
        self.rose = Roseton()
        self.rose.opened.connect(self.edit)
        col.addWidget(self.rose)
        self.said = label('', 'laminaTitulo', True)
        col.addWidget(self.said)
        self.list = Lista('Citas del día')
        self.list.picked.connect(self.pick)
        self.list.opened.connect(lambda r: self.edit(r['cita']))
        self.list.asked.connect(lambda r, at: self.row_menu(r['cita']).exec(at))
        col.addWidget(self.list, 1)
        self.more = label('', 'muted', True)
        col.addWidget(self.more)
        self.tied = Unidas(self)
        col.addWidget(self.tied)
        body.addWidget(self.side)
        box.addLayout(body, 1)
        self.keys([('Ctrl+N', lambda: self.make(datetime(self.day.year, self.day.month, self.day.day))), ('Ctrl+F', self.find), ('F5', self.renew), ('Ctrl+W', self.close), ('Ctrl+Q', self.close)])
        if casa.read_json(casa.CONF / 'agenda.json', {}).get('vista') == 'semana':
            self.turn()
        self.go(self.day)
        QTimer.singleShot(400, lambda: self.renew(False))

    # ----- ver -----
    def view(self):
        return self.pile.currentWidget()

    def turn(self):
        week = self.view() is self.month
        self.pile.setCurrentWidget(self.week if week else self.month)
        self.b_kind.setText('Mes' if week else 'Semana')
        casa.write_json(casa.CONF / 'agenda.json', {'vista': 'semana' if week else 'mes'})
        self.go(self.day)

    def go(self, day):
        self.day = day
        view = self.view()
        view.day = day
        a, b = view.span()
        rows = motor.between(datetime(a.year, a.month, a.day), datetime(b.year, b.month, b.day))
        view.put(rows)
        self.head.setText(f'{motor.MONTHS[day.month - 1].capitalize()} de {day.year}')
        start = datetime(day.year, day.month, day.day)
        mine = [r for r in rows if r['de'] < start + timedelta(days=1) and (r['a'] > start or r['de'] >= start)]
        self.rose.put(day, mine)
        self.said.setText(motor.said_day(day))
        self.list.put([{'ref': r['uid'], 'titulo': r['titulo'], 'detalle': ' · '.join(x for x in (motor.said_time(r), r['sitio']) if x), 'color': r['color'], 'cita': r, 'letra': f"{r['de'].hour}" if not r['todo'] else '●'} for r in mine])
        if not mine:
            after = next((r for r in motor.between(start + timedelta(days=1), start + timedelta(days=60)) if r['cal'] != 'cumple'), None)
            self.more.setText('Día libre.' + (f"\nLo siguiente: {after['titulo']}, {motor.said_day(after['de']).lower()}." if after else ''))
        self.pick(self.list.now())

    def pick(self, row):
        self.now_row = row['cita'] if row else None
        self.tied.show_of(self.thing(self.now_row) if self.now_row and self.now_row['cal'] != 'cumple' else None)
        if row:
            self.more.setText((row['cita']['notas'] or '')[:600])
        elif self.list.rows.items:
            self.more.setText('')

    @staticmethod
    def thing(r):
        return 'cita', r['uid'], r['titulo']

    # ----- hacer -----
    def guess(self, text):
        if len(text.split()) < 2:
            return self.hint.hide()
        u = motor.understand(text)
        at = datetime.fromisoformat(u['inicio'])
        self.hint.setText(f"{u['titulo']} · {motor.said_day(at)}" + ('' if u['todo'] else f', {at:%H:%M}') + ('' if u['seguro'] else ' · no veo cuándo; te lo preguntaré'))
        self.hint.show()

    def quick(self):
        text = self.fast.text().strip()
        if not text:
            return
        u = motor.understand(text)
        self.fast.clear()
        if not u.pop('seguro'):
            return self.fill_in({**u, 'aviso': 30})
        uid = motor.save({**u, 'aviso': 30})
        self.go(datetime.fromisoformat(u['inicio']).date())
        self.list.choose(uid, quiet=False)
        self.say(f"Apuntado: {u['titulo']}", 'Cambiar', lambda: self.edit(motor.one(uid)))

    def fill_in(self, row, tie=None):
        box = Ficha(self, row, 'uid' not in row)
        if box.exec():
            if tie:
                lazos.une(tie, ('cita', box.uid, box.title.text()))
            lazos.llama('cita', box.uid, box.title.text())
            self.go(box.d1.date().toPyDate())
            self.list.choose(box.uid, quiet=False)
            self.say('Guardada')
            return box.uid
        return None

    def make(self, at):
        a, b = at if isinstance(at, tuple) else (at + timedelta(hours=datetime.now().hour + 1 if at.date() == date.today() and datetime.now().hour < 22 else 10), None)
        b = b or a + timedelta(hours=1)
        self.fill_in({'titulo': '', 'inicio': a.isoformat(timespec='minutes'), 'fin': b.isoformat(timespec='minutes'), 'aviso': 30})

    def edit(self, r):
        if r['cal'] == 'cumple':
            return lazos.abre('persona', r['persona'])
        row = motor.one(r['uid'], r['cal'])
        if not row:
            return self.go(self.day)
        if row['fuera']:
            self.list.choose(r['uid'], quiet=False)
            return self.say(f"Es de «{row['calendario']}»: aquí se ve, y se cambia donde lo tengas.", 'Copiar a mi agenda', lambda: self.copy(row))
        return self.fill_in({**row, 'zona': ''} if not row['zona'] else {**row, 'inicio': r['de'].isoformat(timespec='minutes') if 'de' in r and not row['regla'] else motor.to_zone((row['inicio'], False, row['zona']), ''), 'fin': motor.to_zone((row['fin'], False, row['zona']), '')})

    def copy(self, row):
        shift = (lambda t: t) if row['todo'] else lambda t: motor.to_zone((t, False, row['zona']), '')
        uid = motor.save({k: row[k] for k in ('titulo', 'todo', 'sitio', 'notas', 'regla')} | {'inicio': shift(row['inicio']), 'fin': shift(row['fin']), 'aviso': 30})
        self.go(self.day)
        self.say('Copiada a tu agenda', 'Cambiar', lambda: self.edit(motor.one(uid)))

    def remove(self, r):
        if r['regla'] and 'de' in r:
            said = ask(self, r['titulo'], 'Se repite. ¿Qué quito?', (), (('no', 'Nada', ''), ('una', 'Solo este día', ''), ('todas', 'Todas', 'danger')))
            if said == 'no':
                return
            if said == 'una':
                motor.skip(r['uid'], r['de'])
                self.go(self.day)
                return
        row = motor.drop(r['uid'])
        self.go(self.day)
        self.say('Quitada', 'Deshacer', lambda: (motor.back(row), self.go(self.day)))

    def row_menu(self, r):
        if r['cal'] == 'cumple':
            return fill(QMenu(self), [('Ver su ficha', lambda: self.edit(r)), ('Apuntar un regalo en Notas', lambda: lazos.nueva('nota', {'titulo': 'Regalo para ' + r['titulo'].removeprefix('Cumple de '), 'texto': '- [ ] '}, ('persona', r['persona'], r['titulo'].removeprefix('Cumple de '))))])
        mine = not r['fuera']
        text = f"{r['titulo']}\n{motor.said_day(r['de'])}, {motor.said_time(r)}\n{r['sitio']}\n{r['notas']}".strip()
        return fill(QMenu(self), [('Cambiar…' if mine else 'Copiar a mi agenda', (lambda: self.edit(r)) if mine else lambda: self.copy(motor.one(r['uid'], r['cal']))), ('Llevar a', carry_rows(self, self.thing(r), text, lambda: self.pick(self.list.now()))),
                                  *([('Cómo se llega', lambda: casa.open_path('https://www.google.com/maps/search/?api=1&query=' + __import__('urllib.parse').parse.quote(r['sitio'])))] if r['sitio'] else []),
                                  ('Invitar por correo…', lambda: self.invite(r)), None, ('Quitar', (lambda: self.remove(r)) if mine else None)])

    def invite(self, r):
        """Un correo a medio escribir con la cita dentro. Lo envías tú."""
        path = casa.CACHE / 'citas' / 'cita.ics'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(motor.ics([motor.one(r['uid'], r['cal'])]), newline='')
        lazos.orden('correo.py', {'escribe': {'asunto': r['titulo'], 'texto': f"{motor.said_day(r['de'])}, {motor.said_time(r).lower()}" + (f"\n{r['sitio']}" if r['sitio'] else '') + '\n', 'adjuntos': [str(path)]}})

    # ----- calendarios -----
    def cals_menu(self):
        rows = []
        for c in motor.calendars():
            rows.append((('● ' if c['ver'] else '○ ') + c['nombre'] + ('  ⚠' if c['fallo'] else ''), [
                ('Se ve', lambda c=c: (motor.tune(c['id'], ver=int(not c['ver'])), self.go(self.day)), c['ver']), ('Cambiarle el nombre…', lambda c=c: self.rename(c)),
                ('Color', [(n, lambda c=c, v=v: (motor.tune(c['id'], color=v), self.go(self.day)), c['color'] == v) for n, v in zip(('Coral', 'Mar', 'Ámbar', 'Azul', 'Malva', 'Verde mar', 'Rosa', 'Hierba'), motor.COLORS)]),
                *([(c['fallo'], None)] if c['fallo'] else []), *([None, ('Quitarlo de aquí…', lambda c=c: self.leave(c))] if c['fuera'] else [])]))
        under(self.b_cals, [*rows, None, ('Añadir el de Google u otro…', self.join), ('Traer un archivo .ics…', self.load), ('Guardar mi agenda en un archivo…', self.export)])

    def rename(self, c):
        said, got = ask(self, 'Nombre del calendario', '', [('n', 'Nombre', c['nombre'], False)])
        if said == 'si' and got['n'].strip():
            motor.tune(c['id'], nombre=got['n'].strip()[:60])

    def leave(self, c):
        if ask(self, f"Quitar «{c['nombre']}»", 'Deja de verse aquí. En su sitio no se toca nada.', (), (('no', 'Cancelar', ''), ('si', 'Quitar', 'danger'))) == 'si':
            motor.drop_calendar(c['id'])
            self.go(self.day)

    def join(self):
        said = ask(self, 'Añadir un calendario', 'Hace falta su dirección en formato iCal. Se ve aquí y se refresca sola; para cambiar esas citas, donde lo tengas ahora.\n\nEn Google Calendar: Configuración, eliges tu calendario a la izquierda, y abajo «Dirección secreta en formato iCal». Es una llave: queda en la cartera del sistema.',
                   (), (('no', 'Cancelar', ''), ('google', 'Abrir Google Calendar', ''), ('si', 'Ya la tengo', 'primary')))
        if said == 'google':
            casa.run(['google-chrome-stable', 'https://calendar.google.com/calendar/r/settings'])
        if said == 'no':
            return
        said, got = ask(self, 'Dirección del calendario', 'Pega aquí la que has copiado.', [('u', 'Dirección', '', True), ('n', 'Nombre (si quieres)', '', False)], (('no', 'Cancelar', ''), ('si', 'Añadir', 'primary')))
        if said == 'si' and got['u'].strip():
            self.say('Leyendo el calendario…')

            def done(value):
                if isinstance(value, Exception):
                    return self.say(str(value) if isinstance(value, ValueError) else 'No he podido añadirlo.', '', None, 12)
                self.go(self.day)
                self.say(f'Añadido: {value[1]} citas')
            behind(self, lambda: motor.subscribe(got['u'], got['n'].strip()), done, 'agenda', 1)

    def renew(self, now=True):
        def done(value):
            if value and not isinstance(value, Exception):
                self.go(self.day)
            if now:
                bad = [c['nombre'] for c in motor.calendars() if c['fallo']]
                self.say(f"No he podido con: {', '.join(bad)}" if bad else 'Al día')
        behind(self, lambda: motor.refresh(0 if now else 1500), done, 'agenda', 1)

    def load(self, path=''):
        path = path or QFileDialog.getOpenFileName(self, 'Traer citas', str(casa.HOME), 'Calendario (*.ics)')[0]
        if not path:
            return
        try:
            ids = motor.bring(open(path, encoding='utf-8', errors='replace').read())
        except (OSError, ValueError):
            return self.say('No he podido leer ese archivo.')
        if ids:
            self.go(datetime.fromisoformat(motor.one(ids[0])['inicio']).date())
        self.say(f'{len(ids)} citas en tu agenda' if ids else 'Ahí no hay citas.', 'Deshacer' if ids else '', lambda: ([motor.drop(u) for u in ids], self.go(self.day)))

    def export(self):
        path = QFileDialog.getSaveFileName(self, 'Guardar mi agenda', str(casa.special('Documentos') / 'Mi agenda.ics'), 'Calendario (*.ics)')[0]
        if path:
            with motor.base() as db:
                rows = [dict(r) for r in db.execute('SELECT * FROM citas WHERE cal=?', (motor.MINE,))]
            with open(path, 'w', encoding='utf-8', newline='') as f:
                f.write(motor.ics(rows))
            self.say('Guardada')

    def find(self):
        from piezas_vida import pick_one
        if got := pick_one(self, 'Buscar una cita', ['cita']):
            self.show_uid(got[1])

    def show_uid(self, uid):
        row = motor.one(uid)
        if not row:
            return self.say('Esa cita ya no está.')
        day = datetime.fromisoformat(row['inicio'] if row['todo'] or not row['zona'] else motor.to_zone((row['inicio'], False, row['zona']), ''))
        if row['regla']:
            day = next((r['de'] for r in motor.between(datetime.now() - timedelta(hours=2), datetime.now() + timedelta(days=400), True) if r['uid'] == uid), day)
        self.go(day.date())
        self.list.choose(uid, quiet=False)

    # ----- lo demás -----
    def keyPressEvent(self, event):
        fn = {Qt.Key.Key_H: lambda: self.go(date.today()), Qt.Key.Key_V: self.turn, Qt.Key.Key_Delete: lambda: self.now_row and not self.now_row['fuera'] and self.remove(self.now_row)}.get(event.key())
        if fn and not event.modifiers() and not self.fast.hasFocus():
            fn()
        else:
            super().keyPressEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.side.setVisible(self.width() >= 760)

    def hands(self):
        return {'siguiente': ('Adelante', lambda: self.view().step(1)), 'anterior': ('Atrás', lambda: self.view().step(-1)), 'palma': ('Hoy', lambda: self.go(date.today()))}

    def on_view(self):
        start = datetime(self.day.year, self.day.month, self.day.day)
        rows = [f"- {motor.said_day(r['de'])}, {motor.said_time(r)}: {r['titulo']}" + (f" ({r['sitio']})" if r['sitio'] else '') for r in motor.between(start, start + timedelta(days=14))]
        return {'titulo': 'Agenda, ' + self.head.text(), 'texto': 'Citas en las dos semanas desde el día elegido:\n' + ('\n'.join(rows) or 'Ninguna.'), 'seleccion': f"{self.now_row['titulo']} · {self.now_row['notas']}" if self.now_row else ''}

    def do(self, what):
        if what['op'] != 'cita':
            return super().do(what)
        row = motor.understand(str(what.get('texto', ''))[:300])
        row.pop('seguro')
        QTimer.singleShot(0, lambda: self.fill_in({**row, 'aviso': 30}))
        return 'Cita abierta para que la revise y la guarde la persona.'

    def dressed(self):
        super().dressed()
        self.go(self.day)

    def state(self):
        return None


class Programa(casa.Programa):
    app_id, key, name = APP, 'agenda', 'Agenda'

    def open(self, what):
        w = self.windows[0] if self.windows else self.add(Ventana(self))
        w.activateWindow()
        for path in what:
            if str(path).lower().endswith('.ics'):
                w.load(path)
        return w

    def order(self, text):
        w = self.open([])
        with contextlib.suppress(ValueError, AttributeError):
            row = json.loads(text)
            if row.get('abre'):
                w.show_uid(str(row['abre']))
            elif row.get('nueva') is not None:
                new = motor.understand(str(row['nueva'].get('frase') or ''))
                if not new.pop('seguro'):
                    new = {**new, 'todo': False, 'inicio': new['inicio'][:10] + 'T10:00', 'fin': new['inicio'][:10] + 'T11:00'}
                tie = tuple(row['une']) if row.get('une') else None
                QTimer.singleShot(200, lambda: w.fill_in({**new, 'notas': str(row['nueva'].get('notas') or ''), 'aviso': 30}, tie))

    def beat(self):
        super().beat()
        today = date.today()
        if self.windows and getattr(self, 'was', today) != today and self.windows[0].day == self.was:
            self.windows[0].go(today)
        self.was = today
        for w in self.windows:
            w.rose.update()

    def restore(self, _rows):
        self.open([])


if __name__ == '__main__':
    sys.exit(casa.start(Programa))
