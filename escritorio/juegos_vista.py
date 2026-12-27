"""Página Juegos: vestuario de los habitantes, Gran Premio, álbum de pesca, Radio Ágora y tu año."""
import math
import random
import subprocess
import time
import zipfile
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QIcon, QImage, QLinearGradient, QPainter, QPixmap
from PyQt6.QtWidgets import QFileDialog, QFrame, QGridLayout, QHBoxLayout, QInputDialog, QLabel, QMenu, QMessageBox, QScrollArea, QSpinBox, QStackedWidget, QVBoxLayout, QWidget

import nimbo_anual as anual
import nimbo_biblioteca as juegoteca
import nimbo_liga as liga
import nimbo_logros as logros
import nimbo_partida as partida
import nimbo_telediario as telediario
import habitantes_vidrio as vidrio
import nimbo_extras
import nimbo_juegos as juegos
import nimbo_vestuario as vestuario
from conversacion import button
from extras import text

BLUE = 'color:#23455f;'
TINTS = {name: row[1] for name, row in vestuario.PEOPLE.items()}


def portrait(name, skin=None, side=96, ratio=1.0, dim=False):
    """El retrato de vidrio de un habitante, con lo que lleve puesto."""
    kind, color, home = vestuario.PEOPLE.get(name, vestuario.PEOPLE['Codex'])
    data, n = vidrio.portrait(kind, color, skin or vestuario.wearing(name), home, round(side * ratio), state='duerme' if dim else 'quieto')
    pix = QPixmap.fromImage(QImage(data, n, n, n * 4, QImage.Format.Format_ARGB32_Premultiplied).copy())
    pix.setDevicePixelRatio(ratio)
    return pix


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
        box.addWidget(text('Corren de verdad por el borde inferior de tu pantalla. Todos tienen las mismas opciones: si aciertas, triplicas. Las monedas son de mentira: sirven para comprar pieles en el Vestuario.', 'muted'))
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
        return juegos.racers(str(self.page.hub.route).split(':')[0])

    def sync(self):
        s, names, wins, race = juegos.state(), self.names(), juegos.wins(), juegos.read(juegos.RACE)
        key = (s['monedas'], tuple(names), str(wins), str(race), self.pick, len(s['carreras']), tuple(vestuario.wearing(n) for n in names))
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
            b.setMinimumHeight(118)
            b.setIcon(QIcon(portrait(n, side=96, ratio=self.devicePixelRatioF())))
            b.setIconSize(QSize(96, 96))
            b.setStyleSheet(f"QPushButton{{font-size:16px;border:3px solid {'rgba(255,255,255,60)' if n != self.pick else TINTS[n]};border-radius:16px;background:rgba(255,255,255,{18 if n != self.pick else 46});}}")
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
            return self.page.wake('Gran Premio', 'Están en casa. Los llamo: en unos segundos pulsa otra vez «¡A correr!».')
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
        lay.addWidget(title('Radio Ágora', 24))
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
        self.page.hub.submit('radio-prueba', work, lambda problem: problem and self.page.screen.toast('Radio Ágora', problem))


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
        self.setAccessibleName('Resumen de tu año con Ágora')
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
        write(QRectF(w * .04, h * .035, w * .92, h * .1), f'Tu {self.year} con Ágora', h * .075, bold=True)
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
        from PyQt6.QtGui import QPixmap
        path, _ = QFileDialog.getSaveFileName(self, 'Guardar imagen', str(Path.home() / f'Mi {self.year} con Ágora.png'), 'Imagen (*.png)')
        if path:
            pix = QPixmap(1600, 900)
            pix.fill(Qt.GlobalColor.transparent)
            p = QPainter(pix)
            self.draw(p, 1600, 900, self.clock)
            p.end()
            self.page.screen.toast('Tu año', 'Imagen guardada.' if pix.save(path if path.endswith('.png') else path + '.png') else 'No pude guardarla ahí.')


class Library(QWidget):
    """Los juegos instalados y los .exe añadidos. Lo que se fija sale como pestaña y se abre de un clic."""

    def __init__(self, page):
        super().__init__()
        self.page, self.seen, self.games = page, None, None
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.addWidget(text('Lo que marques como pestaña se abre de un clic desde arriba. Los .exe corren con Wine en una burbuja: ven su carpeta y sus partidas, pero no tus archivos ni internet, salvo que lo permitas. No todos los juegos funcionan con Wine.', 'muted'))
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area.setStyleSheet('QScrollArea,QWidget#estante{background:transparent;}')
        shelf = QWidget()
        shelf.setObjectName('estante')
        self.grid = QGridLayout(shelf)
        self.grid.setSpacing(12)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop)
        area.setWidget(shelf)
        box.addWidget(area, 1)
        line = QHBoxLayout()
        line.addStretch()
        line.addWidget(button('Añadir un .exe…', self.add, primary=True))
        box.addLayout(line)

    def showEvent(self, _):
        self.games = None

    def sync(self):
        if self.games is None:
            self.games = juegoteca.installed()
        data = juegoteca.load()
        if (self.games, data) == self.seen:
            return
        self.seen = (self.games, data)
        while self.grid.count():
            old = self.grid.takeAt(0).widget()
            old.hide()
            old.deleteLater()
        rows, wide = [('exe:' + r['id'], r['nombre'], r) for r in data['exes']] + [('app:' + a, n, None) for a, n in self.games], 3 if self.page.screen.compact else 4
        for i, (key, name, exe) in enumerate(rows):
            card = QFrame()
            card.setObjectName('card')
            card.setFixedHeight(150)
            lay = QVBoxLayout(card)
            lay.setContentsMargins(14, 10, 14, 10)
            head = title(name, 16)
            head.setWordWrap(True)
            lay.addWidget(head, 1)
            there = not exe or Path(exe['ruta']).is_file()
            lay.addWidget(text('Instalado' if not exe else 'No encuentro el archivo' if not there else 'Windows · con internet' if exe.get('red') else 'Windows · sin internet', 'muted'))
            line = QHBoxLayout()
            play = button('Jugar', lambda k=key: self.page.play(k), primary=True)
            play.setEnabled(there)
            line.addWidget(play)
            fixed = key in data['fijos']
            line.addWidget(button('Quitar pestaña' if fixed else 'Poner pestaña', lambda k=key, f=fixed: self.pin(k, not f)))
            if exe:
                line.addWidget(button('⋯', lambda r=exe: self.more(r), 'Más opciones de ' + name))
            line.addStretch()
            lay.addLayout(line)
            self.grid.addWidget(card, i // wide, i % wide)
        for c in range(wide):
            self.grid.setColumnStretch(c, 1)
        self.page.shortcuts()

    def pin(self, key, on):
        juegoteca.pin(key, on)
        self.sync()

    def more(self, row):
        menu = QMenu(self)
        menu.addAction('Quitarle internet' if row.get('red') else 'Darle internet', lambda: self.net(row))
        menu.addAction('Cambiar nombre…', lambda: self.rename(row))
        old = menu.addMenu('Volver a una partida anterior')
        copies = partida.history(row['id'])
        for file, at, size in copies:
            old.addAction(time.strftime('%d/%m a las %H:%M', time.localtime(at)) + f' · {size:.1f} MB'.replace('.', ','), lambda f=file: self.back(row, f))
        if not copies:
            old.addAction('Aún no hay copias: se hacen al cerrar el juego').setEnabled(False)
        menu.addAction('Guardar una copia ahora', lambda: self.save_now(row))
        menu.addAction('Quitar de la lista', lambda: (juegoteca.remove(row['id']), self.sync()))
        menu.exec(self.cursor().pos())

    def back(self, row, file):
        if QMessageBox.question(self, 'Volver a una partida anterior', f"{row['nombre']} volverá a como estaba el {time.strftime('%d/%m a las %H:%M', time.localtime(file.stat().st_mtime))}. Antes guardo la partida de ahora.",
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel, QMessageBox.StandardButton.Cancel) == QMessageBox.StandardButton.Yes:
            self.work(row, lambda: partida.restore(row['id'], file), lambda n: f'Partida recuperada: {n} archivos.')

    def save_now(self, row):
        self.work(row, lambda: partida.save(row['id'], time.time() - 30 * 86400), lambda f: 'Copia guardada.' if f else 'No ha cambiado nada desde la última copia.')

    def work(self, row, job, say):
        def safe():
            try:
                return say(job())
            except (OSError, ValueError, RuntimeError, zipfile.BadZipFile) as error:
                return str(error)[:200]
        self.hub.submit('partida-' + row['id'], safe, lambda told: self.page.screen.toast(row['nombre'], told))

    def net(self, row):
        if not row.get('red') and QMessageBox.question(self, 'Darle internet', f"{row['nombre']} podrá conectarse. Hazlo solo si te fías de dónde sacaste el programa.", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                                                       QMessageBox.StandardButton.Cancel) != QMessageBox.StandardButton.Yes:
            return
        juegoteca.change(row['id'], red=not row.get('red'))
        self.sync()

    def rename(self, row):
        name, good = QInputDialog.getText(self, 'Cambiar nombre', 'Nombre del juego', text=row['nombre'])
        if good and name.strip():
            juegoteca.change(row['id'], nombre=' '.join(name.split())[:40])
            self.sync()

    def add(self):
        start = next((str(p) for n in ('Descargas', 'Downloads', 'Juegos') if (p := Path.home() / n).is_dir()), str(Path.home()))
        path, _ = QFileDialog.getOpenFileName(self, 'Elige el .exe del juego', start, 'Programas de Windows (*.exe *.EXE)')
        if not path:
            return
        try:
            row = juegoteca.add(path)
            self.page.screen.toast('Mis juegos', row['nombre'] + ' ya tiene su pestaña.')
        except (OSError, ValueError) as error:
            self.page.screen.toast('Mis juegos', str(error))
        self.sync()


class League(QWidget):
    """Clasificación, copas y casita. Y jugar tú."""

    def __init__(self, page):
        super().__init__()
        from utilidades_vista import table
        self.page, self.seen = page, None
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        line = QHBoxLayout()
        line.addWidget(text('Cuentan los partidos que juegan solos y los tuyos. Un gol vale uno; una chilena, dos. Cada semana hay campeón.', 'muted'), 1)
        self.span = button('Ver desde siempre', self.turn)
        line.addWidget(self.span)
        line.addWidget(button('Jugar yo', self.play, 'Coges a uno con el teclado o un mando y juegas a tres goles', True))
        box.addLayout(line)
        self.always = False
        self.list = table('', 'Jugador', 'Puntos', 'Partidos', 'Ganados', 'Empatados', 'Perdidos', 'Goles', 'En contra', 'Chilenas')
        box.addWidget(self.list, 3)
        row = QHBoxLayout()
        self.cards = []
        for name in ('Últimos partidos', 'Copas', 'Su casa'):
            card = QFrame()
            card.setObjectName('card')
            lay = QVBoxLayout(card)
            lay.addWidget(title(name, 16))
            body = text('')
            body.setAlignment(Qt.AlignmentFlag.AlignTop)
            lay.addWidget(body, 1)
            self.cards.append(body)
            row.addWidget(card, 1)
        box.addLayout(row, 2)

    def turn(self):
        self.always = not self.always
        self.span.setText('Ver esta semana' if self.always else 'Ver desde siempre')
        self.seen = None
        self.sync()

    def sync(self):
        from utilidades_vista import fill
        liga.crown()
        data = liga.state()
        home = liga.house()
        mark = (len(data['partidos']), data['partidos'][-1:], data['campeones'], home, self.always)
        if repr(mark) == self.seen:
            return
        self.seen = repr(mark)
        rows = liga.table(None if self.always else liga.week(), data)
        fill(self.list, [(('🥇', '🥈', '🥉')[i] if i < 3 else i + 1, r['nombre'], r['puntos'], r['pj'], r['pg'], r['pe'], r['pp'], r['goles'], r['contra'], r['chilenas']) for i, r in enumerate(rows)])
        self.cards[0].setText('\n'.join(time.strftime('%d/%m %H:%M  ', time.localtime(m['at'])) + ' – '.join(f'{k} {v}' if i == 0 else f'{v} {k}' for i, (k, v) in enumerate(m['goles'].items())) for m in reversed(data['partidos'][-6:])) or 'Todavía no han jugado. Enciende los habitantes y espera un poco.')
        cups = {}
        for who in data['campeones'].values():
            cups[who] = cups.get(who, 0) + 1
        self.cards[1].setText('\n'.join(f'🏆 × {n}   {who}' for who, n in sorted(cups.items(), key=lambda c: -c[1])) or 'La primera copa se da al acabar esta semana.')
        self.cards[2].setText(f'{home[1]}.\n\nHan juntado {home[2]} entre peces, carreras y goles.' + (f'\nLes faltan {home[3]} para ampliarla.' if home[3] else '\nYa no se puede ampliar más.'))

    def play(self):
        if not nimbo_extras.on('habitantes'):
            return self.page.wake('Liga', 'Están en casa. Los llamo: en unos segundos pulsa otra vez «Jugar yo».')
        logros.files._atomic(juegos.R / 'nimbo-orden-habitantes.json', {'que': 'jugar', 'at': time.time()})
        self.page.screen.toast('Liga', '← → correr · ↑ saltar · Espacio chutar · Esc para dejarlo.')
        return None


class News(QWidget):
    def __init__(self, page):
        super().__init__()
        self.page, self.lines, self.stop = page, [], False
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.addWidget(text('Un minuto con lo que ha pasado hoy en tu PC y en la ciudad. Si los habitantes están encendidos, uno lo presenta en directo. No gasta tokens.', 'muted'))
        card = QFrame()
        card.setObjectName('card')
        lay = QVBoxLayout(card)
        lay.setContentsMargins(26, 20, 26, 20)
        lay.addWidget(title('Telediario de Ágora', 22))
        self.body = text('')
        self.body.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.body.setStyleSheet('font-size:16px;color:#23455f;')
        lay.addWidget(self.body, 1)
        box.addWidget(card, 1)
        line = QHBoxLayout()
        line.addWidget(button('Ensayar las campanadas', self.rehearse, 'El 31 de diciembre salen solas. Aquí las ves ahora: dura minuto y medio'))
        line.addStretch()
        self.go = button('Ponerlo', self.air, primary=True)
        line.addWidget(self.go)
        box.addLayout(line)

    def showEvent(self, _):
        if 'telediario' not in self.page.hub.jobs:
            self.write()

    def write(self):
        self.lines = telediario.news(self.page.hub.state.get('weather'))
        self.body.setText('\n\n'.join(self.lines))

    def sync(self):
        self.go.setText('Cortar' if 'telediario' in self.page.hub.jobs else 'Ponerlo')

    def air(self):
        if 'telediario' in self.page.hub.jobs:
            self.stop = True
            return
        self.write()
        self.stop = False
        import nimbo_radio

        def work():
            try:
                telediario.air(self.lines, nimbo_radio.speak, lambda: self.stop)
                return ''
            except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
                return str(error)[:160]
        self.page.hub.submit('telediario', work, lambda bad: bad and self.page.screen.toast('Telediario', 'No pude ponerle voz: ' + bad))
        self.sync()

    def rehearse(self):
        self.page.hub.party(True)


class Trophies(QWidget):
    def __init__(self, page):
        super().__init__()
        self.page, self.seen = page, None
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        self.head = text('', 'muted')
        box.addWidget(self.head)
        self.grid = QGridLayout()
        self.grid.setSpacing(10)
        box.addLayout(self.grid, 1)

    def sync(self):
        got = logros.read()
        if got == self.seen:
            return
        self.seen = got
        self.head.setText(f'{len(got)} de {len(logros.ALL)}. Los que faltan son secretos; solo dejan una pista.')
        while self.grid.count():
            old = self.grid.takeAt(0).widget()
            old.hide()
            old.deleteLater()
        for i, (key, (icon, name, about, hint)) in enumerate(logros.ALL.items()):
            card = QFrame()
            card.setObjectName('card')
            lay = QHBoxLayout(card)
            lay.setContentsMargins(12, 6, 12, 6)
            pic = QLabel(icon if key in got else '？')
            pic.setStyleSheet('font-size:26px;' + ('' if key in got else 'color:#9db4c6;'))
            lay.addWidget(pic)
            words = QVBoxLayout()
            words.setSpacing(0)
            words.addStretch()
            words.addWidget(title(name if key in got else '???', 14))
            words.addWidget(text(about + time.strftime(' · %d/%m', time.localtime(got[key])) if key in got else hint, 'muted'))
            words.addStretch()
            lay.addLayout(words, 1)
            self.grid.addWidget(card, i // 3, i % 3)
        for c in range(3):
            self.grid.setColumnStretch(c, 1)


class Wardrobe(QWidget):
    """Quién vive fuera y qué piel de vidrio lleva. Las pieles se ganan jugando o se compran con monedas."""

    def __init__(self, page):
        super().__init__()
        self.page, self.who, self.seen = page, '', None
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(10)
        line = QHBoxLayout()
        self.head = text('', 'muted')
        line.addWidget(self.head, 1)
        self.power = button('', self.flip)
        line.addWidget(self.power)
        box.addLayout(line)
        self.people = QHBoxLayout()
        self.people.setSpacing(8)
        box.addLayout(self.people)
        self.grid = QGridLayout()
        self.grid.setSpacing(10)
        box.addLayout(self.grid, 1)

    def flip(self):
        self.page.screen.toggle_habitantes()
        QTimer.singleShot(1500, self.sync)

    def choose(self, who):
        self.who = who
        self.sync()

    def sync(self):
        on, coins, rows = nimbo_extras.on('habitantes'), juegos.state()['monedas'], vestuario.closet()
        self.who = self.who or juegos.racers(str(self.page.hub.route).split(':')[0])[0]
        worn = {n: vestuario.wearing(n) for n in vestuario.PEOPLE}
        if self.seen == (mark := (on, coins, rows, self.who, worn)):
            return
        self.seen = mark
        self.head.setText(f'{sum(r[6] for r in rows)} de {len(rows)} pieles. Tienes {coins} monedas. Fuera están Noa, Teo, Lía y quien piense contigo: Pluma con Claude, Codex con ChatGPT y Candil con la IA local.')
        self.power.setText('Que vuelvan a casa' if on else 'Que salgan de la ciudad')
        for lay in (self.people, self.grid):
            while lay.count():
                if old := lay.takeAt(0).widget():
                    old.hide()
                    old.deleteLater()
        ratio = self.devicePixelRatioF()
        for name in vestuario.PEOPLE:
            b = button(name, lambda n=name: self.choose(n), 'Vestir a ' + name)
            b.setCheckable(True)
            b.setChecked(name == self.who)
            b.setIcon(QIcon(portrait(name, side=64, ratio=ratio)))
            b.setIconSize(QSize(64, 64))
            self.people.addWidget(b, 1)
        for i, (key, name, price, how, have, need, mine) in enumerate(rows):
            card = QFrame()
            card.setObjectName('card')
            lay = QHBoxLayout(card)
            lay.setContentsMargins(12, 8, 12, 8)
            pic = QLabel()
            pic.setPixmap(portrait(self.who, key, 92, ratio, not mine))
            lay.addWidget(pic)
            words = QVBoxLayout()
            words.setSpacing(3)
            words.addWidget(title(name, 15))
            words.addWidget(text('La lleva puesta' if worn[self.who] == key else 'Es tuya' if mine else f'{how}: {have} de {need}', 'muted'))
            if mine and worn[self.who] != key:
                words.addWidget(button('Ponérsela', lambda k=key: self.do(vestuario.wear, self.who, k), primary=True))
            elif not mine:
                b = button(f'Comprar por {price} monedas', lambda k=key: self.do(vestuario.buy, k))
                b.setEnabled(coins >= price)
                words.addWidget(b)
            words.addStretch()
            lay.addLayout(words, 1)
            self.grid.addWidget(card, i // 3, i % 3)
        for c in range(3):
            self.grid.setColumnStretch(c, 1)

    def do(self, what, *args):
        try:
            what(*args)
        except ValueError as error:
            self.page.screen.toast('Vestuario', str(error))
        self.sync()


class Arcade(QWidget):
    def __init__(self, screen):
        super().__init__()
        self.screen, self.hub = screen, screen.hub
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(10)
        line, self.tabs, self.stack = QHBoxLayout(), {}, QStackedWidget()
        for key, name, view in (('vestuario', 'Vestuario', Wardrobe(self)), ('premio', 'Gran Premio', GrandPrix(self)), ('album', 'Álbum de pesca', Album(self)), ('radio', 'Radio Ágora', RadioCard(self)), ('anual', 'Tu año', Year(self)), ('liga', 'Liga', League(self)), ('noticias', 'Telediario', News(self)), ('logros', 'Logros', Trophies(self)), ('mios', 'Mis juegos', Library(self))):
            b = button(name, lambda k=key: self.show_tab(k))
            b.setCheckable(True)
            line.addWidget(b)
            self.tabs[key] = (b, view)
            self.stack.addWidget(view)
        self.pins = QHBoxLayout()
        line.addLayout(self.pins)
        line.addStretch()
        box.addLayout(line)
        box.addWidget(self.stack, 1)
        self.shortcuts()
        self.clock = QTimer(self)
        self.clock.setInterval(1000)
        self.clock.timeout.connect(lambda: self.stack.currentWidget().sync())
        self.show_tab('vestuario')

    def wake(self, name, words):
        """Un juego necesita a los habitantes y están en casa."""
        self.screen.toast(name, words)
        self.hub.submit('habitantes', lambda: nimbo_extras.put('habitantes', True), lambda _: None)

    def shortcuts(self):
        """Una pestaña por juego fijado: no enseña una página, lo abre."""
        data = juegoteca.load()
        names = {'exe:' + r['id']: r['nombre'] for r in data['exes']}
        keys = [k for k in data['fijos'] if k in names or k.startswith('app:')][:3 if self.screen.compact else 6]
        if (keys, names) == getattr(self, 'pinned', None):
            return
        self.pinned = (keys, names)
        while self.pins.count():
            old = self.pins.takeAt(0).widget()
            old.hide()
            old.deleteLater()
        for key in keys:
            name = names.get(key)
            if not name:
                from centro_util import app_info
                info = app_info(key[4:])
                name = info.get_name() if info else ''
            if name:
                b = button('▶ ' + (name if len(name) < 25 else name[:23] + '…'), lambda k=key: self.play(k), 'Abrir ' + name)
                self.pins.addWidget(b)

    def play(self, key):
        if key.startswith('app:'):
            self.hub.submit('modo-juego', lambda: partida.begin(key, key[4:].removesuffix('.desktop')), lambda _: None)
            return self.hub.bridge.LaunchOn(self.screen.output_name, key[4:])
        row = next((r for r in juegoteca.load()['exes'] if 'exe:' + r['id'] == key), None)
        if not row:
            return None
        if juegoteca.missing():
            self.screen.page('extras')
            return self.screen.pages['extras'].explain('Falta Wine', 'Los juegos de Windows necesitan Wine. Pega esto en la Terminal y vuelve a darle:', juegoteca.missing())
        first = not (juegoteca.prefix(row['id']) / 'windows/system.reg').exists()
        self.screen.toast(row['nombre'], 'Preparando el juego. La primera vez tarda cerca de un minuto…' if first else 'Abriendo…')

        def work():
            try:
                argv = juegoteca.prepare(row)
                partida.begin(key, row['nombre'])
                return argv, ''
            except (OSError, RuntimeError, subprocess.SubprocessError) as error:
                return None, str(error)[:200]

        def done(result):
            if result[1]:
                self.screen.toast(row['nombre'], result[1])
            else:
                self.hub.native.launch({'id': 'juego-' + row['id'], 'name': row['nombre'], 'argv': result[0], 'any_new': True, 'wait': 90}, self.screen)
        self.hub.submit('juego-' + row['id'], work, done)
        return None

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
