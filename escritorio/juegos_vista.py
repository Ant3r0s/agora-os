"""Página Juegos: Gran Premio, álbum de pesca, Radio Nimbo y tu año."""
import math
import random
import time

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QLinearGradient, QPainter
from PyQt6.QtWidgets import QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QSpinBox, QStackedWidget, QVBoxLayout, QWidget

import nimbo_anual as anual
import nimbo_extras
import nimbo_juegos as juegos
from conversacion import button
from extras import text

BLUE = 'color:#23455f;'
TINTS = {'Pluma': '#7d62ad', 'Nimbo': '#3f8fc4', 'Noa': '#c4608f', 'Teo': '#3c9d8f'}


def title(words, size=17):
    label = QLabel(words)
    label.setStyleSheet(f'font-size:{size}px;font-weight:bold;{BLUE}')
    return label


class GrandPrix(QWidget):
    def __init__(self, page):
        super().__init__()
        self.page, self.pick, self.shown = page, '', None
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(10)
        box.addWidget(text('Corren de verdad por el borde inferior de tu pantalla. Todos tienen las mismas opciones: si aciertas, triplicas. Las monedas son de mentira y no se compran.', 'muted'))
        self.cards = QHBoxLayout()
        box.addLayout(self.cards)
        line = QHBoxLayout()
        self.purse = title('')
        line.addWidget(self.purse)
        line.addStretch()
        line.addWidget(text('Apuesta'))
        self.coins = QSpinBox()
        self.coins.setAccessibleName('Monedas que apuestas')
        self.coins.setRange(1, 100)
        self.coins.setValue(10)
        line.addWidget(self.coins)
        self.go = button('¡A correr!', self.start, primary=True)
        line.addWidget(self.go)
        box.addLayout(line)
        self.state = title('', 20)
        self.state.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.state.setMinimumHeight(60)
        box.addWidget(self.state)
        self.past = text('')
        self.past.setAlignment(Qt.AlignmentFlag.AlignTop)
        box.addWidget(self.past, 1)

    def names(self):
        return juegos.racers('claude' if str(self.page.hub.route).startswith('claude') else 'codex')

    def sync(self):
        s, names, wins, race = juegos.state(), self.names(), juegos.wins(), juegos.read(juegos.RACE)
        key = (s['monedas'], tuple(names), str(wins), str(race), self.pick, len(s['carreras']))
        if key == self.shown:
            return
        self.shown = key
        if self.pick not in names:
            self.pick = names[0]
        while self.cards.count():
            old = self.cards.takeAt(0).widget()
            old.hide()
            old.deleteLater()
        for i, n in enumerate(names):
            b = button(f"{n}\n{wins.get(n, 0)} victoria{'s' if wins.get(n, 0) != 1 else ''}", lambda who=n: self.choose(who))
            b.setCheckable(True)
            b.setChecked(n == self.pick)
            b.setMinimumHeight(86)
            b.setStyleSheet(f"QPushButton{{font-size:16px;border:3px solid {'#c9dcea' if n != self.pick else TINTS[n]};border-radius:16px;background:{'#fbfdff' if n != self.pick else '#ffffff'};color:{TINTS[n]};}}")
            self.cards.addWidget(b, 1)
        self.purse.setText(f"{s['monedas']} monedas")
        self.coins.setMaximum(max(1, s['monedas'] if s['monedas'] >= 5 else 25))
        fresh, state = time.time() - race.get('at', 0) < 90, race.get('estado', '')
        self.go.setEnabled(not (fresh and state in ('pedida', 'corriendo')))
        self.state.setText({'pedida': 'Van a la línea de salida…', 'corriendo': '¡Están corriendo! Mira abajo', 'anulada': 'Carrera anulada. Te devuelvo la apuesta.',
                            'acabada': f"Gana {(race.get('podio') or ['?'])[0]}. " + (f"¡Te llevas {race.get('gana')} monedas!" if race.get('gana') else 'Otra vez será.')}.get(state, '') if fresh else '')
        rows = [f"{time.strftime('%d/%m %H:%M', time.localtime(r['at']))}   ·   {' › '.join(r['podio'])}   ·   " + (f"ganaste {r['gana'] - r['apuesta']}" if r['gana'] else f"perdiste {r['apuesta']}") for r in s['carreras'][-10:][::-1]]
        self.past.setText('Últimas carreras\n\n' + '\n'.join(rows) if rows else 'Aún no se ha corrido ninguna.')

    def choose(self, who):
        self.pick = who
        self.sync()

    def start(self):
        if not nimbo_extras.on('habitantes'):
            return self.page.screen.toast('Gran Premio', 'Enciende antes los Habitantes en Extras: son ellos los que corren.')
        try:
            juegos.bet(self.pick, self.coins.value(), self.names())
        except ValueError as error:
            self.page.screen.toast('Gran Premio', str(error))
        self.sync()
        return None


class Album(QWidget):
    def __init__(self, page):
        super().__init__()
        self.shown = None
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        self.note = text('', 'muted')
        box.addWidget(self.note)
        self.grid = QGridLayout()
        self.grid.setSpacing(12)
        box.addLayout(self.grid, 1)

    def sync(self):
        got = juegos.state()['peces']
        if got == self.shown:
            return
        self.shown = got
        while self.grid.count():
            old = self.grid.takeAt(0).widget()
            old.hide()
            old.deleteLater()
        self.note.setText(f"{len(got)} de {len(juegos.FISH)} descubiertos. Pescan solos cuando se sientan en el borde de una ventana. La ballena aparece, con suerte, una vez al mes.")
        for i, (kind, (name, icon, _, _)) in enumerate(juegos.FISH.items()):
            row, card = got.get(kind), QFrame()
            card.setObjectName('card')
            lay = QVBoxLayout(card)
            lay.setContentsMargins(8, 8, 8, 8)
            pic, label = QLabel(icon if row else '?'), QLabel(name if row else 'Por descubrir')
            pic.setStyleSheet('font-size:38px;' + ('' if row else 'color:#b9cbd9;'))
            label.setStyleSheet('font-weight:bold;' + (BLUE if row else 'color:#8ba3b5;'))
            for w in (pic, label):
                w.setAlignment(Qt.AlignmentFlag.AlignCenter)
                lay.addWidget(w)
            more = text(f"×{row['n']} · primero, {row['quien']}" if row else ' ', 'muted')
            more.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lay.addWidget(more)
            self.grid.addWidget(card, i // 5, i % 5)


class RadioCard(QWidget):
    def __init__(self, page):
        super().__init__()
        self.page = page
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        card = QFrame()
        card.setObjectName('card')
        lay = QVBoxLayout(card)
        lay.setContentsMargins(22, 18, 22, 18)
        lay.setSpacing(12)
        lay.addWidget(title('Radio Nimbo', 24))
        lay.addWidget(text('Cuando cambia la canción o el vídeo, un locutor la presenta con la voz de tu PC: a veces da la hora y el tiempo, a veces suelta una pulla. Baja la música mientras habla y luego la deja como estaba. '
                           'Habla como mucho cada cuatro minutos, y se calla si estás grabando una reunión. No gasta tokens.'))
        self.now = title('')
        self.now.setWordWrap(True)
        lay.addWidget(self.now)
        line = QHBoxLayout()
        self.switch = button('Encender', self.flip, primary=True)
        line.addWidget(self.switch)
        line.addWidget(button('Escuchar una prueba', self.demo))
        line.addStretch()
        lay.addLayout(line)
        box.addWidget(card)
        box.addStretch()

    def sync(self):
        on = nimbo_extras.on('radio')
        self.switch.setText('Apagar' if on else 'Encender')
        song = (self.page.hub.state.get('media') or {}).get('title') or ''
        self.now.setText(('En el aire' if on else 'Apagada') + (f' · suena {song}' if song else ' · no suena nada'))

    def flip(self):
        nimbo_extras.put('radio', not nimbo_extras.on('radio'))
        self.sync()

    def demo(self):
        import nimbo_radio
        song = (self.page.hub.state.get('media') or {}).get('title') or 'Los Píxeles · La ventana de arriba'
        words = nimbo_radio.script(song, self.page.hub.state.get('weather'))

        def work():
            try:
                nimbo_radio.speak(words)
                return ''
            except Exception as error:
                return 'No pude usar la voz local: ' + str(error)[:120]
        self.now.setText('«' + words + '»')
        self.page.hub.submit('radio-prueba', work, lambda problem: problem and self.page.screen.toast('Radio Nimbo', problem))


class Year(QWidget):
    """El resumen, dibujado, con fuegos. Se puede guardar como imagen."""

    def __init__(self, page):
        super().__init__()
        self.page, self.rows, self.year, self.clock = page, [], anual.season() or time.localtime().tm_year, 0.0
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.addStretch()
        line = QHBoxLayout()
        line.addStretch()
        line.addWidget(button('Guardar como imagen', self.save))
        box.addLayout(line)
        self.setAccessibleName('Resumen de tu año con Nimbo')
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)

    def sync(self):
        if not self.rows:
            self.rows = anual.gather(self.year)
            self.setAccessibleDescription('. '.join(f'{a}: {b}, {c}' for a, b, c in self.rows))
            self.update()

    def showEvent(self, _):
        self.rows = []
        self.timer.start(50)

    def hideEvent(self, _):
        self.timer.stop()

    def tick(self):
        self.clock += .05
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        self.draw(p, self.width(), self.height() - 44, self.clock)
        p.end()

    def draw(self, p, w, h, t):
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        sky = QLinearGradient(0, 0, 0, h)
        for at, c in ((0, '#141b3f'), (.6, '#33306b'), (1, '#6b4a86')):
            sky.setColorAt(at, QColor(c))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(sky)
        p.drawRoundedRect(QRectF(0, 0, w, h), 22, 22)
        p.setClipRect(QRectF(0, 0, w, h))
        rng = random.Random(4)
        for _ in range(80):
            p.setBrush(QColor(255, 255, 255, rng.randint(40, 170)))
            r = rng.uniform(.6, 1.7)
            p.drawEllipse(QPointF(rng.uniform(0, w), rng.uniform(0, h)), r, r)
        for i in range(6):
            f, n = (t * .3 + i / 6) % 1, int(t * .3 + i / 6)
            seed = random.Random(n * 7 + i)
            x, y, c = seed.uniform(.05, .95) * w, seed.uniform(.06, .5) * h, QColor(seed.choice(('#ffd34d', '#ff7d6e', '#6fd6b0', '#79b8ff', '#e39bf0')))
            c.setAlpha(int(210 * (1 - f)))
            p.setBrush(c)
            for j in range(26):
                a, r = j * math.tau / 26, h * .19 * (1 - (1 - f) ** 3) * (1 if j % 2 else .6)
                p.drawEllipse(QPointF(x + math.cos(a) * r, y + math.sin(a) * r + f * f * 22), 2.6, 2.6)
        font = QFont('Noto Sans')

        def write(box, words, size, color='#ffffff', bold=False, flags=Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter):
            font.setPixelSize(max(9, int(size)))
            font.setBold(bold)
            p.setFont(font)
            while p.fontMetrics().horizontalAdvance(words) > box.width() and font.pixelSize() > 10 and not flags & Qt.TextFlag.TextWordWrap:
                font.setPixelSize(font.pixelSize() - 1)
                p.setFont(font)
            p.setPen(QColor(color))
            p.drawText(box, int(flags), words)
            p.setPen(Qt.PenStyle.NoPen)
        write(QRectF(w * .04, h * .035, w * .92, h * .1), f'Tu {self.year} con Nimbo', h * .075, bold=True)
        if not self.rows:
            return write(QRectF(w * .04, h * .4, w * .92, h * .1), 'Todavía no hay nada que contar. Vuelve en unos días.', h * .04)
        cols = 4 if len(self.rows) > 6 else 3
        lines = -(-len(self.rows) // cols)
        gap, top = w * .016, h * .165
        cw, ch = (w * .92 - gap * (cols - 1)) / cols, min(h * .25, (h * .8 - gap * (lines - 1)) / lines)
        for i, (name, value, more) in enumerate(self.rows):
            box = QRectF(w * .04 + (i % cols) * (cw + gap), top + (i // cols) * (ch + gap), cw, ch)
            p.setBrush(QColor(255, 255, 255, 34))
            p.drawRoundedRect(box, 16, 16)
            inner = box.adjusted(cw * .07, ch * .1, -cw * .07, -ch * .08)
            write(QRectF(inner.x(), inner.y(), inner.width(), ch * .2), name, ch * .125, '#ffd98a', True)
            write(QRectF(inner.x(), inner.y() + ch * .2, inner.width(), ch * .36), str(value), ch * .27, bold=True)
            write(QRectF(inner.x(), inner.y() + ch * .56, inner.width(), ch * .27), more, ch * .12, '#d9d6f2', flags=Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap)
        return None

    def save(self):
        from pathlib import Path

        from PyQt6.QtGui import QPixmap
        path, _ = QFileDialog.getSaveFileName(self, 'Guardar imagen', str(Path.home() / f'Mi {self.year} con Nimbo.png'), 'Imagen (*.png)')
        if path:
            pix = QPixmap(1600, 900)
            pix.fill(Qt.GlobalColor.transparent)
            p = QPainter(pix)
            self.draw(p, 1600, 900, self.clock)
            p.end()
            self.page.screen.toast('Tu año', 'Imagen guardada.' if pix.save(path if path.endswith('.png') else path + '.png') else 'No pude guardarla ahí.')


class Arcade(QWidget):
    def __init__(self, screen):
        super().__init__()
        self.screen, self.hub = screen, screen.hub
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(10)
        line, self.tabs, self.stack = QHBoxLayout(), {}, QStackedWidget()
        for key, name, view in (('premio', 'Gran Premio', GrandPrix(self)), ('album', 'Álbum de pesca', Album(self)), ('radio', 'Radio Nimbo', RadioCard(self)), ('anual', 'Tu año', Year(self))):
            b = button(name, lambda k=key: self.show_tab(k))
            b.setCheckable(True)
            line.addWidget(b)
            self.tabs[key] = (b, view)
            self.stack.addWidget(view)
        line.addStretch()
        box.addLayout(line)
        box.addWidget(self.stack, 1)
        self.clock = QTimer(self)
        self.clock.setInterval(1000)
        self.clock.timeout.connect(lambda: self.stack.currentWidget().sync())
        self.show_tab('premio')

    def show_tab(self, key):
        for k, (b, view) in self.tabs.items():
            b.setChecked(k == key)
            if k == key:
                self.stack.setCurrentWidget(view)
                view.sync()

    def showEvent(self, _):
        self.clock.start()

    def hideEvent(self, _):
        self.clock.stop()
