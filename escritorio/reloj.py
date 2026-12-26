#!/usr/bin/env python3
"""Reloj: alarmas, temporizador, cronómetro y la hora en otros sitios. Suena aunque lo cierres.

    reloj.py [alarmas|temporizador|cronometro|mundo]
"""
import contextlib
import json
import math
import subprocess
import sys
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt, QTime, QTimer
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF
from PyQt6.QtWidgets import QHBoxLayout, QLineEdit, QSizePolicy, QStackedWidget, QTimeEdit, QVBoxLayout, QWidget

import casa
import reloj_motor as motor
import vitral
import vitral_ciudad as ciudad
from ajustes import act, line, switch
from archivos_piezas import behind
from casa import button, label
from piezas_vida import Rio, empty
from vitral_piezas import PALETTE, Placa, column, ink, soft

APP = 'org.nimbo.Reloj'
TABS = (('alarmas', 'Alarmas'), ('temporizador', 'Temporizador'), ('cronometro', 'Cronómetro'), ('mundo', 'El mundo'))


class Roseton(QWidget):
    """Un rosetón de iglesia: doce vidrios que se encienden según pasa la hora o el tiempo que queda."""

    def __init__(self, least=170):
        super().__init__()
        self.setMinimumSize(least, least)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.part, self.text, self.under, self.hands = None, '', '', True

    def sizeHint(self):
        return QSize(300, 300)

    def show_time(self, part, text, under=''):
        """part: de 0 a 1 lo que está encendido; None es un reloj con agujas."""
        if (part, text, under) != (self.part, self.text, self.under):
            self.part, self.text, self.under = part, text, under
            self.setAccessibleName(f'{text}. {under}')
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        side, night = min(self.width(), self.height()) - 8, vitral.dark()
        p.translate(self.width() / 2, self.height() / 2)
        r, now = side / 2, datetime.now()
        inner, lead = r * .7, QPen(QColor(255, 255, 255, 70 if night else 170), 1.2)
        lit = (now.hour % 12 + now.minute / 60) / 12 if self.part is None else self.part
        at = lambda deg, rad: QPointF(math.sin(math.radians(deg)) * rad, -math.cos(math.radians(deg)) * rad)
        p.setPen(lead)
        for k in range(24):                               # dos vidrios por hora
            a, b = k * 15, k * 15 + 15
            glow = max(0.0, min(1.0, lit * 24 - k))
            c = QColor(PALETTE[k // 2 % len(PALETTE)])
            for tri, tone in (([at(a, inner), at(a, r), at(b, r)], 1.0), ([at(a, inner), at(b, r), at(b, inner)], .8)):
                tint = QColor(c).lighter(112 if tone == 1 else 92)
                tint.setAlphaF((.14 if night else .2) + .72 * glow * tone)
                p.setBrush(tint)
                p.drawPolygon(QPolygonF(tri))
        plate = QPainterPath()
        plate.addEllipse(QPointF(0, 0), inner - 3, inner - 3)
        p.fillPath(plate, QColor(8, 32, 43, 190) if night else QColor(255, 255, 255, 205))
        p.setPen(ink())
        size = max(16, int(inner * (.5 if len(self.text) < 6 else .36)))
        p.setFont(ciudad.font(size, 700))
        p.drawText(QRectF(-inner, -inner * (.42 if self.under else .5), inner * 2, inner), Qt.AlignmentFlag.AlignCenter, self.text)
        if self.under:
            p.setPen(soft())
            p.setFont(ciudad.font(max(11, int(inner * .125)), 500))
            p.drawText(QRectF(-inner * .8, inner * .28, inner * 1.6, inner * .3), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, self.under)
        if self.part is None:                             # el segundo, un punto de luz que da la vuelta
            dot = at(now.second * 6, inner - 3)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor('#ff8f6b'))
            p.drawEllipse(dot, 4.5, 4.5)


class Suena(QWidget):
    """Lo que tapa el Reloj cuando algo suena."""

    def __init__(self, window):
        super().__init__(window)
        self.window_, self.rows, self.play, self.since = window, [], None, 0
        box = QVBoxLayout(self)
        box.setContentsMargins(24, 24, 24, 28)
        self.rose = Roseton(200)
        box.addWidget(self.rose, 1)
        self.name = label('', 'habitatGreeting', True)
        self.name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        box.addWidget(self.name)
        row = QHBoxLayout()
        row.addStretch()
        self.b_more = button('Otros 9 minutos', self.more, 'Vuelve a sonar dentro de un rato', '')
        self.b_stop = button('Parar', self.stop, 'Esc o Intro', 'primary')
        for b in (self.b_more, self.b_stop):
            b.setMinimumSize(150, 44)
            row.addWidget(b)
        row.addStretch()
        box.addLayout(row)
        self.beat = QTimer(self, interval=60)
        self.beat.timeout.connect(self.tick)
        self.hide()

    def ring(self, rows):
        fresh = not self.rows
        self.rows += [r for r in rows if r[:2] not in [x[:2] for x in self.rows]]
        if self.rows and fresh:
            self.since = time.time()
            self.head()

    def head(self):
        kind, _ident, name, detail = self.rows[0]
        self.name.setText(name)
        self.detail = detail if kind == 'cuenta' else ''
        self.setGeometry(self.window_.rect())
        self.show()
        self.raise_()
        self.b_stop.setFocus()
        self.beat.start()
        self.tick()

    def tick(self):
        t = time.time() - self.since
        self.rose.show_time(t / 2.4 % 1.18, f'{datetime.now():%H:%M}', self.detail)
        if self.play is None or self.play.poll() is not None:
            with contextlib.suppress(OSError):
                self.play = subprocess.Popen(['pw-play', '--volume', str(min(1.0, .35 + t / 40)), motor.bell()], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if t > 300:                                       # cinco minutos y nadie: se calla y queda dicho
            name, detail = self.rows[0][2:]
            subprocess.Popen(['notify-send', '-a', 'Reloj', '-i', APP, '--', name, f'Ha sonado cinco minutos ({detail}).'], stderr=subprocess.DEVNULL)
            self.stop()

    def quiet(self):
        self.beat.stop()
        if self.play is not None and self.play.poll() is None:
            self.play.terminate()
        self.play = None

    def next(self):
        self.quiet()
        self.rows.pop(0)
        self.since = time.time()
        if self.rows:
            self.head()
        else:
            self.hide()
            self.window_.all()

    def stop(self):
        if self.rows:
            if self.rows[0][0] == 'cuenta':
                motor.count_drop(self.rows[0][1])
            self.next()

    def more(self):
        if self.rows:
            motor.snooze(*self.rows[0][:2])
            self.next()

    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor('#10303f' if vitral.dark() else '#eef5f2'))


class Ventana(casa.Ventana):
    least = (340, 480)

    def __init__(self, shell):
        super().__init__(shell, 'Reloj', (520, 720))
        self.data, self.tab, self.editing = motor.load(), 'alarmas', None
        box = QVBoxLayout(self)
        box.setContentsMargins(20, 14, 20, 16)
        box.setSpacing(10)
        top = QHBoxLayout()
        self.tabs = {}
        top.addStretch()
        for key, name in TABS:
            b = self.tabs[key] = button(name, lambda k=key: self.go(k), '', 'mini', True)
            b.setStyleSheet('font-size:13px;padding:6px 10px;')
            top.addWidget(b)
        top.addStretch()
        box.addLayout(top)
        self.rose = Roseton()
        self.rose.setMaximumHeight(330)
        box.addWidget(self.rose, 2)
        self.pages = QStackedWidget()
        box.addWidget(self.pages, 3)
        self.make_alarms()
        self.make_counts()
        self.make_watch()
        self.make_world()
        self.ringer = Suena(self)
        self.keys([('Esc', self.back), ('Ctrl+W', self.close), ('Space', self.space), *((f'Ctrl+{k + 1}', lambda key=t[0]: self.go(key)) for k, t in enumerate(TABS))])
        self.pulse = QTimer(self, interval=250)
        self.pulse.timeout.connect(self.beat)
        self.pulse.start()
        self.go('alarmas')

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.ringer.setGeometry(self.rect())

    def leaving(self):
        self.ringer.quiet()
        return True

    def hands(self):
        return {'palma': ('Parar', self.ringer.stop if self.ringer.rows else self.close)}

    def on_view(self):
        return {'alarmas': [f"{a['hora']} {motor.days_said(a['dias'])} {a['nombre']} {'' if a['on'] else '(apagada)'}" for a in self.data['alarmas']], 'temporizadores': [c['nombre'] or motor.said(c['dura']) for c in self.data['cuentas']]}

    # ---------- moverse ----------
    def go(self, key):
        self.tab = key
        for k, b in self.tabs.items():
            b.setChecked(k == key)
        self.pages.setCurrentIndex([t[0] for t in TABS].index(key))
        self.all()

    def back(self):
        if self.ringer.rows:
            self.ringer.stop()
        elif self.editing is not None:
            self.edit(None)
        else:
            self.close()

    def space(self):
        if self.ringer.rows:
            self.ringer.stop()
        elif self.tab == 'cronometro':
            self.watch_go()
        elif self.tab == 'temporizador' and self.data['cuentas']:
            self.change(motor.count_hold, self.data['cuentas'][-1]['id'])

    def all(self):
        self.data = motor.load()
        {'alarmas': self.show_alarms, 'temporizador': self.show_counts, 'cronometro': self.show_laps, 'mundo': self.show_world}[self.tab]()
        self.beat()

    def change(self, fn, *args):
        """Guardar es rápido, pero avisar a systemd no: va por detrás."""
        behind(self, lambda: fn(*args), lambda value: self.say('No se ha podido guardar.') if isinstance(value, Exception) else self.all(), 'reloj', 1)

    def beat(self):
        now, fast = time.time(), False
        if self.tab == 'temporizador' and self.data['cuentas']:
            c = min(self.data['cuentas'], key=lambda c: c['fin'] or 9e12)
            left = max(0, c['fin'] - now) if c['fin'] else c['queda']
            self.rose.show_time(left / c['dura'], motor.face(left), c['nombre'] or ('' if c['fin'] else 'En pausa'))
            for ident, w in self.faces.items():
                r = next((r for r in self.data['cuentas'] if r['id'] == ident), None)
                if r:
                    w.setText(motor.face(r['fin'] - now if r['fin'] else r['queda']))
        elif self.tab == 'cronometro':
            w = self.data['crono']
            spent = w['antes'] + (now - w['desde'] if w['desde'] else 0)
            fast = bool(w['desde'])
            tenth = f'{int(spent // 60):02d}:{int(spent % 60):02d},{int(spent * 10 % 10)}' if spent < 3600 else motor.face(spent)
            self.rose.show_time(spent % 60 / 60, tenth, f"Vuelta {len(w['vueltas']) + 1}" if w['vueltas'] else '')
        else:
            soon = next(iter(motor.coming(self.data, now)), None)
            self.rose.show_time(None, f'{datetime.now():%H:%M}', motor.until(soon[0], now) if soon else '')
            self.rose.update()
            if self.tab == 'mundo':
                self.tell_world()
        want = 80 if fast else 250 if self.isActiveWindow() else 1000
        if self.pulse.interval() != want:
            self.pulse.setInterval(want)
        if any(at <= now for at, _k, _r in motor.coming(self.data, now - 1)[:1]):      # abierto, no hace falta que nos despierten
            if rows := motor.due(now):
                self.ring(rows)
            self.data = motor.load()

    def ring(self, rows):
        self.show()
        self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)
        self.raise_()
        self.activateWindow()
        self.ringer.ring([list(r) for r in rows if len(r) == 4])

    # ---------- alarmas ----------
    def make_alarms(self):
        page, box = QWidget(), QVBoxLayout()
        page.setLayout(box)
        box.setContentsMargins(0, 0, 0, 0)
        self.editor = Placa('', '#f5b21d', 5)
        row = QHBoxLayout()
        self.when = QTimeEdit()
        self.when.setDisplayFormat('HH:mm')
        self.when.setButtonSymbols(QTimeEdit.ButtonSymbols.NoButtons)     # se escribe, o se cambia con las flechas y la rueda
        self.when.setAccessibleName('Hora')
        self.when.setStyleSheet('font-size:24px;font-weight:700;padding:6px 10px;')
        row.addWidget(self.when)
        self.what = QLineEdit()
        self.what.setPlaceholderText('Para qué es (si quieres)')
        self.what.setAccessibleName('Nombre')
        self.what.returnPressed.connect(self.save)
        row.addWidget(self.what, 1)
        self.editor.box.addLayout(row)
        self.editor.box.addWidget(label('Sin días marcados, suena una vez.', 'muted'))
        row = QHBoxLayout()
        self.days = []
        for k, name in enumerate('LMXJVSD'):
            b = button(name, lambda: None, motor.DAYS[k].capitalize(), 'mini', True)
            b.setStyleSheet('font-size:14px;min-width:20px;padding:6px;')
            self.days.append(b)
            row.addWidget(b)
        row.addStretch()
        self.editor.box.addLayout(row)
        row = QHBoxLayout()
        self.b_drop = button('Quitar', self.drop, 'Quita esta alarma')
        row.addWidget(self.b_drop)
        row.addStretch()
        row.addWidget(button('Cancelar', lambda: self.edit(None)))
        row.addWidget(button('Guardar', self.save, '', 'primary'))
        self.editor.box.addLayout(row)
        box.addWidget(self.editor)
        self.editor.hide()
        area, self.alarms = column((0, 0, 6, 0), 8)
        box.addWidget(area, 1)
        self.b_new = button('Nueva alarma', lambda: self.edit(''), '', 'primary')
        box.addWidget(self.b_new, 0, Qt.AlignmentFlag.AlignCenter)
        self.pages.addWidget(page)

    def clear(self, lay):
        empty(lay)
        while lay.count():
            lay.takeAt(0)

    def show_alarms(self):
        self.clear(self.alarms)
        for k, a in enumerate(self.data['alarmas']):
            card = Placa('', PALETTE[(k + 1) % len(PALETTE)] if a['on'] else '#7d93a0', k * 13 + 3, .8 if a['on'] else .3)
            row = line(a['hora'], f"{a['nombre']}, {motor.days_said(a['dias']).lower()}" if a['nombre'] else motor.days_said(a['dias']), act('Cambiar', lambda a=a: self.edit(a['id'])), switch(a['on'], lambda on, a=a: self.change(motor.alarm_on, a['id'], on)))
            row.findChildren(type(label()))[0].setStyleSheet('font-size:22px;font-weight:700;')
            card.box.addWidget(row)
            self.alarms.addWidget(card)
        if not self.data['alarmas']:
            self.alarms.addWidget(label('Pon una y suena aunque cierres el Reloj. El equipo tiene que estar encendido.', 'muted', True))
        self.alarms.addStretch()

    def edit(self, ident):
        self.editing = ident
        self.editor.setVisible(ident is not None)
        self.b_new.setVisible(ident is None)
        self.rose.setVisible(ident is None or self.height() > 640)
        if ident is None:
            return
        a = next((a for a in self.data['alarmas'] if a['id'] == ident), None)
        self.when.setTime(QTime.fromString(a['hora'], 'HH:mm') if a else QTime(8, 0))
        self.what.setText(a['nombre'] if a else '')
        self.b_drop.setVisible(a is not None)
        for k, b in enumerate(self.days):
            b.setChecked(bool(a) and k in a['dias'])
        self.when.setFocus()

    def save(self):
        t = self.when.time()
        self.change(motor.alarm, t.hour(), t.minute(), [k for k, b in enumerate(self.days) if b.isChecked()], self.what.text(), self.editing or '')
        self.edit(None)

    def drop(self):
        old = next((a for a in self.data['alarmas'] if a['id'] == self.editing), None)
        self.change(motor.alarm_drop, self.editing)
        self.edit(None)
        if old:
            h, m = map(int, old['hora'].split(':'))
            self.say('Alarma quitada', 'Deshacer', lambda: self.change(motor.alarm, h, m, old['dias'], old['nombre']))

    # ---------- temporizador ----------
    def make_counts(self):
        page, box = QWidget(), QVBoxLayout()
        page.setLayout(box)
        box.setContentsMargins(0, 0, 0, 0)
        holder = QWidget()
        river = Rio(holder)
        policy = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        policy.setHeightForWidth(True)
        holder.setSizePolicy(policy)
        for m in (1, 3, 5, 10, 15, 25, 45, 60):
            river.addWidget(button(f'{m} min' if m < 60 else '1 hora', lambda m=m: self.start(m * 60), '', ''))
        box.addWidget(holder)
        row = QHBoxLayout()
        self.long = QLineEdit()
        self.long.setPlaceholderText('12, 1:30 o 1 h 20 min')
        self.long.setAccessibleName('Cuánto tiempo')
        self.long.returnPressed.connect(self.own)
        self.aim = QLineEdit()
        self.aim.setPlaceholderText('Para qué es')
        self.aim.setAccessibleName('Para qué es')
        self.aim.returnPressed.connect(self.own)
        row.addWidget(self.long, 1)
        row.addWidget(self.aim, 1)
        row.addWidget(button('Empezar', self.own, '', 'primary'))
        box.addLayout(row)
        area, self.counts = column((0, 0, 6, 0), 8)
        box.addWidget(area, 1)
        self.faces = {}
        self.pages.addWidget(page)

    def start(self, seconds):
        self.change(motor.count, seconds, self.aim.text())
        self.aim.clear()
        self.long.clear()

    def own(self):
        got = lapse(self.long.text())
        if got:
            self.start(got)
        else:
            self.say('Escribe cuánto: «12» son minutos, «1:30» minuto y medio, «1 h 20 min».')

    def show_counts(self):
        self.clear(self.counts)
        self.faces = {}
        for k, c in enumerate(self.data['cuentas']):
            card = Placa('', PALETTE[k % len(PALETTE)], k * 7 + 2, .7)
            row = line(motor.face(c['dura']), c['nombre'] or motor.said(c['dura']), act('Pausa' if c['fin'] else 'Seguir', lambda c=c: self.change(motor.count_hold, c['id'])), act('Quitar', lambda c=c: self.change(motor.count_drop, c['id'])))
            self.faces[c['id']] = row.findChildren(type(label()))[0]
            self.faces[c['id']].setStyleSheet('font-size:20px;font-weight:700;')
            card.box.addWidget(row)
            self.counts.addWidget(card)
        if not self.data['cuentas']:
            self.counts.addWidget(label('Toca un tiempo y empieza. Puedes tener varios a la vez.', 'muted', True))
            self.rose.show_time(1.0, '00:00')
        self.counts.addStretch()

    # ---------- cronómetro ----------
    def make_watch(self):
        page, box = QWidget(), QVBoxLayout()
        page.setLayout(box)
        box.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        row.addStretch()
        self.b_lap = button('Vuelta', self.lap, 'Apunta este momento y sigue', '')
        self.b_go = button('Empezar', self.watch_go, 'Barra espaciadora', 'primary')
        self.b_zero = button('A cero', self.zero, '', '')
        for b in (self.b_lap, self.b_go, self.b_zero):
            b.setMinimumWidth(100)
            row.addWidget(b)
        row.addStretch()
        box.addLayout(row)
        area, self.laps = column((0, 0, 6, 0), 3)
        box.addWidget(area, 1)
        self.pages.addWidget(page)

    def watch_set(self, fn):
        with motor.book() as data:
            fn(data['crono'])
        self.all()

    def watch_go(self):
        def turn(w):
            if w['desde']:
                w.update(antes=w['antes'] + time.time() - w['desde'], desde=0)
            else:
                w['desde'] = time.time()
        self.watch_set(turn)

    def lap(self):
        self.watch_set(lambda w: w['vueltas'].append(w['antes'] + (time.time() - w['desde'] if w['desde'] else 0)))

    def zero(self):
        self.watch_set(lambda w: w.update(antes=0, vueltas=[], desde=0))

    def show_laps(self):
        w = self.data['crono']
        self.b_go.setText('Parar' if w['desde'] else 'Seguir' if w['antes'] else 'Empezar')
        self.b_lap.setEnabled(bool(w['desde']))
        self.b_zero.setEnabled(bool(w['desde'] or w['antes']))
        self.clear(self.laps)
        before, rows = 0, []
        for k, t in enumerate(w['vueltas']):
            rows.append((k + 1, t - before, t))
            before = t
        quick = min((r[1] for r in rows), default=0)
        for n, one, total in reversed(rows):
            b = label(f"{n}.   {one:.1f} s".replace('.', ',').replace(',   ', '.   ', 1) + ('   la más rápida' if one == quick and len(rows) > 1 else '') + f'        {motor.face(total)}')
            b.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.laps.addWidget(b)
        self.laps.addStretch()

    # ---------- el mundo ----------
    def make_world(self):
        page, box = QWidget(), QVBoxLayout()
        page.setLayout(box)
        box.setContentsMargins(0, 0, 0, 0)
        area, self.world = column((0, 0, 6, 0), 8)
        box.addWidget(area, 1)
        self.b_city = button('Añadir una ciudad', self.cities, '', 'primary')
        box.addWidget(self.b_city, 0, Qt.AlignmentFlag.AlignCenter)
        self.clocks = {}
        self.pages.addWidget(page)

    def cities(self):
        casa.under(self.b_city, [(name, lambda z=zone: self.city(z, True)) for name, zone in sorted(motor.CITIES) if zone not in self.data['mundo']])

    def city(self, zone, on):
        with motor.book() as data:
            data['mundo'] = [z for z in data['mundo'] if z != zone] + ([zone] if on else [])
        self.all()

    def show_world(self):
        self.clear(self.world)
        self.clocks, names = {}, {z: n for n, z in motor.CITIES}
        for k, zone in enumerate(self.data['mundo']):
            if zone not in names:
                continue
            card = Placa('', PALETTE[k % len(PALETTE)], k * 11 + 4, .8)
            hour = label('')
            hour.setStyleSheet('font-size:22px;font-weight:700;')
            row = line(names[zone], ' ', hour, act('Quitar', lambda z=zone: self.city(z, False)))
            self.clocks[zone] = hour, row.findChildren(type(label()))[1]
            card.box.addWidget(row)
            self.world.addWidget(card)
        self.world.addStretch()
        self.tell_world()

    def tell_world(self):
        here = datetime.now().astimezone()
        for zone, (hour, more) in self.clocks.items():
            there = here.astimezone(ZoneInfo(zone))
            gap = (there.utcoffset() - here.utcoffset()).total_seconds() / 3600
            day = (there.date() - here.date()).days
            hour.setText(f'{there:%H:%M}')
            more.setText(('Misma hora' if not gap else f'{abs(gap):g} h {"más" if gap > 0 else "menos"}'.replace('.', ',')) + (', mañana' if day > 0 else ', ayer' if day < 0 else ''))


def lapse(text):
    """«12» minutos, «1:30», «1 h 20 min», «45 s» → segundos."""
    import re
    text = text.strip().lower().replace(',', '.')
    if re.fullmatch(r'\d+(\.\d+)?', text):
        return round(float(text) * 60)
    if m := re.fullmatch(r'(?:(\d+):)?(\d+):(\d\d)', text):
        return int(m[1] or 0) * 3600 + int(m[2]) * 60 + int(m[3])
    found = re.findall(r'(\d+(?:\.\d+)?)\s*(h|m|s)[a-z]*', text)
    return round(sum(float(n) * {'h': 3600, 'm': 60, 's': 1}[u] for n, u in found))


class Programa(casa.Programa):
    app_id, key, name = APP, 'reloj', 'Reloj'

    def open(self, what=()):
        w = self.windows[0] if self.windows else self.add(Ventana(self))
        w.show()
        w.activateWindow()
        for x in what:
            if x in w.tabs:
                w.go(x)
        return w

    def order(self, text):
        """{'suena': [...]} | {'cuenta': segundos, 'nombre'} | {'alarma': 'HH:MM', 'dias', 'nombre'} | {'abre': apartado}"""
        with contextlib.suppress(ValueError, AttributeError, TypeError, KeyError):
            got = json.loads(text)
            w = self.open([got.get('abre', '')])
            if got.get('suena'):
                w.ring(got['suena'])
            elif got.get('cuenta'):
                w.go('temporizador')
                w.change(motor.count, int(got['cuenta']), str(got.get('nombre', '')))
            elif got.get('alarma'):
                h, m = map(int, got['alarma'].split(':'))
                w.change(motor.alarm, h % 24, m % 60, [int(d) for d in got.get('dias', []) if 0 <= int(d) < 7], str(got.get('nombre', '')), '', str(got.get('dia', '')))


if __name__ == '__main__':
    sys.exit(casa.start(Programa))
