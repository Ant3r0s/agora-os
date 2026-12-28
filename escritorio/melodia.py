#!/usr/bin/python
"""La Música de Ágora: tus archivos, YouTube sin anuncios, Audius, música Creative Commons, Internet Archive y radios de todo el mundo, sin cuenta.

    melodia.py [archivo, lista .m3u o enlace…]
    melodia.py --orden '{"pon": "jazz tranquilo", "fuente": "radio"}' | '{"accion": "pausa|sigue|siguiente|anterior|gusta|parecidas"}' | '{"abre": "youtube:…"}'
"""
import contextlib
import json
import math
import random
import sys
import time
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PyQt6.QtWidgets import QFileDialog, QHBoxLayout, QLineEdit, QListWidget, QMenu, QSizePolicy, QSlider, QStackedWidget, QVBoxLayout, QWidget

import casa
import lazos
import melodia_motor as motor
import vitral
from archivos_piezas import behind
from casa import alive, ask, button, fill, label, under
from ecualizador import tidy
from melodia_sonido import Ficha, Sonido
from musica import LISTENER
from piezas_vida import Lista, Rio, carry_rows
from vitral_piezas import ink, soft

APP = 'org.nimbo.Musica'
STATE = motor.FILE.parent / 'cola.json'
GLASS = ('#ff8f6b', '#f5b21d', '#25c0c8', '#5a8df0', '#9b6be0', '#ee4f9b')


class Rosa(QWidget):
    """La carátula en un rosetón de 16 vidrios: cada uno es una banda de lo que suena y crece con ella."""
    clicked = pyqtSignal()

    def __init__(self, shell):
        super().__init__()
        self.shell, self.pix, self.colors, self.levels, self.spin = shell, QPixmap(), list(GLASS), [0.0] * 16, 0.0
        self.setMinimumSize(150, 150)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setAccessibleName('Carátula')
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip('Pausar o seguir')
        self.clock = QTimer(self, interval=50)
        self.clock.timeout.connect(self.beat)

    def put(self, path):
        image = QImage(path) if path else QImage()
        self.pix = QPixmap.fromImage(image.scaled(480, 480, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)) if not image.isNull() else QPixmap()
        self.colors = list(GLASS)
        if not image.isNull():                           # los colores salen de la carátula
            tiny, seen = image.scaled(6, 6, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation), []
            for k in range(36):
                c = tiny.pixelColor(k % 6, k // 6)
                if c.hslSaturation() > 40 and 30 < c.lightness() < 230 and all(abs(c.hslHue() - o.hslHue()) > 18 or abs(c.lightness() - o.lightness()) > 40 for o in seen):
                    seen.append(QColor.fromHsl(max(0, c.hslHue()), min(255, c.hslSaturation() + 60), max(110, min(190, c.lightness()))))
            if len(seen) >= 2:
                self.colors = [c.name() for c in seen[:6]]
        self.update()

    def showEvent(self, event):
        super().showEvent(event)
        self.clock.start()

    def hideEvent(self, event):
        super().hideEvent(event)
        self.clock.stop()

    def beat(self):
        on = self.shell.song and not self.shell.sound.paused and not self.window().isMinimized()
        if on:
            now = LISTENER.want().levels
            self.levels = [max(a, b * .86) for a, b in zip(now, self.levels)]
            self.spin += .0025 + LISTENER.beat * .006
        elif max(self.levels) > .01:
            self.levels = [v * .85 for v in self.levels]
        else:
            return
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        c, r = QPointF(self.width() / 2, self.height() / 2), min(self.width(), self.height()) / 2 - 4
        lead = QPen(QColor(6, 26, 36, 200) if vitral.dark() else QColor(255, 255, 255, 230), 2)
        core = r * .66
        for ring, alpha in ((1, 70), (0, 235)):
            for k in range(32):
                level = self.levels[k if k < 16 else 31 - k]      # en espejo, para que sea un rosetón y no una aguja
                a, b = (self.spin + k / 32 * math.tau - math.pi / 2, self.spin + (k + 1) / 32 * math.tau - math.pi / 2)
                far = core + (r - core) * (min(1, .3 + level * .95) if ring else .12 + level * .72)
                color = QColor(self.colors[(k if k < 16 else 31 - k) % len(self.colors)])
                color.setAlpha(alpha)
                p.setPen(Qt.PenStyle.NoPen if ring else lead)
                p.setBrush(color)
                p.drawPolygon(QPolygonF([QPointF(c.x() + math.cos(t) * d, c.y() + math.sin(t) * d) for t, d in ((a, core - 3), (a, far), ((a + b) / 2, far * 1.02), (b, far), (b, core - 3))]))
        inner = QRectF(c.x() - core, c.y() - core, core * 2, core * 2)
        shape = QPainterPath()
        shape.addEllipse(inner)
        if self.pix.isNull():
            p.setPen(lead)
            for k in range(8):
                color = QColor(self.colors[k % len(self.colors)])
                p.setBrush(color.darker(100 + k * 6))
                a, b = k * math.tau / 8, (k + 1) * math.tau / 8
                p.drawPolygon(QPolygonF([c, *(QPointF(c.x() + math.cos(a + (b - a) * j / 4) * core, c.y() + math.sin(a + (b - a) * j / 4) * core) for j in range(5))]))
            f = QFont(self.font())
            f.setPixelSize(max(20, int(core * .6)))
            p.setFont(f)
            p.setPen(QColor('#ffffff'))
            p.drawText(inner, Qt.AlignmentFlag.AlignCenter, '♪')
        else:
            p.save()
            p.setClipPath(shape)
            side = min(self.pix.width(), self.pix.height())
            p.drawPixmap(inner, self.pix, QRectF((self.pix.width() - side) / 2, (self.pix.height() - side) / 2, side, side))
            p.restore()
            p.setPen(QPen(lead.color(), 4))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(inner)


class Barra(QSlider):
    """La barra de tiempo: clic en cualquier punto salta ahí."""
    jumped = pyqtSignal(float)

    def __init__(self):
        super().__init__(Qt.Orientation.Horizontal)
        self.setAccessibleName('Momento de la canción')
        self.setRange(0, 1000)
        self.held = False

    def mousePressEvent(self, event):
        self.held = True
        self.mouseMoveEvent(event)

    def mouseMoveEvent(self, event):
        if self.held:
            self.setValue(int(max(0, min(1, event.position().x() / max(1, self.width()))) * 1000))

    def mouseReleaseEvent(self, _):
        self.held = False
        self.jumped.emit(self.value() / 1000)

    def keyReleaseEvent(self, event):
        super().keyReleaseEvent(event)
        if event.key() in (Qt.Key.Key_Left, Qt.Key.Key_Right):
            self.jumped.emit(self.value() / 1000)


class Letra(QListWidget):
    """La letra, al compás si viene con sus tiempos. Clic en una línea salta ahí."""

    def __init__(self):
        super().__init__()
        self.setWordWrap(True)
        self.setAccessibleName('Letra')
        self.setStyleSheet('QListWidget{background:transparent;border:0;font-size:15px;} QListWidget::item{padding:4px 8px;border-radius:8px;}')
        self.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.rows = []

    def put(self, rows, words=''):
        self.rows = rows
        self.clear()
        for _at, line in rows:
            self.addItem(line or '♪' if rows and rows[0][0] is not None else line)
        if not rows:
            self.addItem(words)

    def follow(self, at):
        if self.rows and self.rows[0][0] is not None:
            k = max(0, sum(1 for t, _ in self.rows if t <= at + .3) - 1)
            if k != self.currentRow():
                self.setCurrentRow(k)
                self.scrollToItem(self.item(k), QListWidget.ScrollHint.PositionAtCenter)


class Ventana(casa.Ventana):
    least = (360, 420)

    board = None                                         # el ecualizador, si está a la vista

    def __init__(self, shell):
        super().__init__(shell, 'Música', (1120, 740))
        self.place, self.turn, self.found, self.pics, self.album = 'todo', 0, {}, {}, None
        box = QVBoxLayout(self)
        box.setContentsMargins(12, 10, 12, 10)
        box.setSpacing(8)
        body = QHBoxLayout()
        body.setSpacing(14)
        self.left = QWidget()
        col = QVBoxLayout(self.left)
        col.setContentsMargins(0, 0, 0, 0)
        line = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText('Una canción, un artista, una radio, o pega un enlace')
        self.search.setAccessibleName('Buscar música')
        self.search.setClearButtonEnabled(True)
        self.search.returnPressed.connect(lambda: self.look(True))
        self.search.textChanged.connect(lambda t: self.wait.start() if t.strip() else self.look())
        line.addWidget(self.search, 1)
        self.b_more = button('⋯', self.more_menu, 'Listas, archivos y más')
        line.addWidget(self.b_more)
        col.addLayout(line)
        chips = QWidget()
        policy = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        policy.setHeightForWidth(True)
        chips.setSizePolicy(policy)
        rio = Rio(chips, 4)
        self.chips = {}
        for key, name, tip in (('todo', 'Todo', 'Busca en todas las fuentes a la vez'), *((k, v[0], v[1]) for k, v in motor.SOURCES.items() if k != 'enlace'), ('gusta', '♥ Me gustan', ''), ('ultimas', 'Escuchadas', '')):
            self.chips[key] = button(name, lambda k=key: self.go(k), tip, check=True)
            rio.addWidget(self.chips[key])
        self.b_lists = button('Listas ▾', self.lists_menu, 'Tus listas', check=True)
        rio.addWidget(self.b_lists)
        col.addWidget(chips)
        self.head = label('', 'laminaTitulo', True)
        self.head.hide()
        col.addWidget(self.head)
        self.list = Lista('Canciones')
        self.list.clicked.connect(lambda at: self.play_row(self.list.rows.items[at.row()]))
        self.list.activated.connect(lambda at: None)
        self.list.asked.connect(lambda r, at: self.menu(r['song']).exec(at))
        self.list.installEventFilter(self)
        self.list.verticalScrollBar().valueChanged.connect(lambda _: self.art.start())
        col.addWidget(self.list, 1)
        self.fact = label('', 'muted', True)
        col.addWidget(self.fact)
        body.addWidget(self.left, 5)
        self.right = QWidget()
        col = QVBoxLayout(self.right)
        col.setContentsMargins(0, 0, 0, 0)
        self.rosa = Rosa(shell)
        self.rosa.clicked.connect(shell.toggle)
        col.addWidget(self.rosa, 5)
        self.name = label('', 'title', True)
        self.name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.who = label('', 'muted', True)
        self.who.setAlignment(Qt.AlignmentFlag.AlignCenter)
        col.addWidget(self.name)
        col.addWidget(self.who)
        tabs = QHBoxLayout()
        tabs.addStretch()
        self.b_queue, self.b_words = button('A continuación', lambda: self.tab(0), check=True), button('Letra', lambda: self.tab(1), check=True)
        tabs.addWidget(self.b_queue)
        tabs.addWidget(self.b_words)
        tabs.addStretch()
        col.addLayout(tabs)
        self.pile = QStackedWidget()
        self.queue = Lista('A continuación')
        self.queue.clicked.connect(lambda at: shell.jump(self.queue.rows.items[at.row()]['k']))
        self.queue.asked.connect(lambda r, at: self.menu(r['song'], r['k']).exec(at))
        self.words = Letra()
        self.words.itemClicked.connect(lambda _: self.words.rows and self.words.rows[0][0] is not None and shell.sound.seek(self.words.rows[self.words.currentRow()][0]))
        self.pile.addWidget(self.queue)
        self.pile.addWidget(self.words)
        col.addWidget(self.pile, 4)
        body.addWidget(self.right, 4)
        box.addLayout(body, 1)
        foot = QHBoxLayout()
        self.b_side = button('♪', self.flip, 'Ver lo que suena')
        foot.addWidget(self.b_side)
        for text, fn, tip, name in (('⏮', shell.back, 'Anterior (P)', 'b_back'), ('▶', shell.toggle, 'Pausar o seguir (espacio)', 'b_play'), ('⏭', shell.next, 'Siguiente (N)', 'b_next')):
            b = button(text, fn, tip, 'primary' if name == 'b_play' else 'mini')
            b.setAccessibleName(tip)
            setattr(self, name, b)
            foot.addWidget(b)
        self.t_now, self.bar, self.t_all = label('0:00', 'muted'), Barra(), label('0:00', 'muted')
        self.bar.jumped.connect(lambda part: shell.sound.seek(part * self.long()))
        foot.addWidget(self.t_now)
        foot.addWidget(self.bar, 1)
        foot.addWidget(self.t_all)
        self.b_like = button('♡', shell.like, 'Me gusta (L)')
        self.b_mix = button('⤨', lambda: shell.set_mix(not shell.mix), 'Mezclar', check=True)
        self.b_loop = button('↻', lambda: shell.set_loop({'': 'todas', 'todas': 'una', 'una': ''}[shell.loop]), 'Repetir', check=True)
        self.vol = QSlider(Qt.Orientation.Horizontal)
        self.vol.setRange(0, 100)
        self.vol.setFixedWidth(84)
        self.vol.setAccessibleName('Volumen de la música')
        self.vol.setToolTip('Volumen de la música')
        self.vol.setValue(shell.sound.volume)
        self.vol.valueChanged.connect(shell.volume)
        for b in (self.b_like, self.b_mix, self.b_loop, self.vol):
            foot.addWidget(b)
        box.addLayout(foot)
        self.wait = QTimer(self, singleShot=True, interval=650)
        self.wait.timeout.connect(self.look)
        self.art = QTimer(self, singleShot=True, interval=160)
        self.art.timeout.connect(self.paint_covers)
        self.keys([('Ctrl+F', self.search.setFocus), ('Ctrl+W', self.close), ('Ctrl+Q', shell.leave), ('Media Play', shell.toggle)])
        self.tide = QTimer(self, interval=180)            # el fondo se mueve despacio con lo que suena
        self.tide.timeout.connect(self.drift)
        self.tide.start()
        self.tab(0)
        self.go('todo')
        self.song_changed()
        behind(self, motor.scan, lambda v: v and not isinstance(v, Exception) and self.place in ('todo', 'mio') and not self.search.text().strip() and self.look(), 'biblioteca', 1)

    def drift(self):
        if self.shell.tono.playing and self.isVisible() and not self.isMinimized():
            self.phase += .14
            self.update()

    # ----- buscar -----
    def go(self, place):
        self.place = place
        for k, b in self.chips.items():
            b.setChecked(k == place)
        self.b_lists.setChecked(isinstance(place, int))
        self.look()

    def look(self, now=False):
        self.wait.stop()
        self.turn += 1
        turn, words, self.found, self.album = self.turn, self.search.text().strip(), {}, None
        self.head.hide()
        self.fact.setText('')
        if words.startswith(('http://', 'https://')):
            if now:
                self.fact.setText('Leyendo el enlace…')
                behind(self, lambda: motor.link(words), lambda v: turn == self.turn and (self.fact.setText(str(v)) if isinstance(v, Exception) else self.show_album(*v)), 'musica', 4)
            else:
                self.fact.setText('Intro para abrir el enlace.')
            return
        if self.place in ('gusta', 'ultimas') or isinstance(self.place, int):
            rows = motor.shelf(self.place)
            from pedidos import plain
            want = plain(words).split()
            self.put([s for s in rows if all(w in plain(f"{s['titulo']} {s['autor']}") for w in want)])
            if not rows:
                self.fact.setText({'gusta': 'Marca una canción con ♡ y aparecerá aquí.', 'ultimas': 'Aquí queda lo que vayas escuchando.'}.get(self.place, 'Lista vacía: botón derecho en una canción → Añadir a una lista.'))
            return
        if self.place == 'todo' and not words:
            mine = motor.known('', 40)
            self.put(mine)
            behind(self, lambda: motor.search('radio', '', 12), lambda v: turn == self.turn and isinstance(v, list) and self.put(mine + [s for s in v if motor.ref(s) not in {motor.ref(m) for m in mine}]), 'musica', 4)
            self.fact.setText('' if mine else 'Escribe arriba, o empieza por una radio.')
            return
        places = ('mio', *motor.ONLINE) if self.place == 'todo' else (self.place,)
        if self.place == 'youtube' and not words:
            self.put([])
            self.fact.setText('Buscando lo más escuchado…')

            def topped(v):
                if turn != self.turn:
                    return
                if isinstance(v, Exception) or not v:
                    self.fact.setText('YouTube no contesta ahora. Escribe arriba para buscar.')
                    return
                self.show_album('Lo más escuchado en YouTube', v)
                self.fact.setText('Toca una y suenan desde ahí, o busca arriba. Sin anuncios y sin cuenta.')
            behind(self, motor.popular, topped, 'musica', 4)
            return
        self.put([])
        self.fact.setText('Buscando…')
        left = set(places)

        def came(source, value):
            if turn != self.turn:
                return
            left.discard(source)
            self.found[source] = value
            good = {k: v for k, v in self.found.items() if isinstance(v, list)}
            self.put([s for k in places for s in good.get(k, [])])
            bad = [motor.SOURCES[k][0] for k, v in self.found.items() if isinstance(v, Exception)]
            some = any(good.values())
            if not left:
                self.fact.setText((f"No contesta: {', '.join(bad)}." if bad else '') if some else (f"No contesta: {', '.join(bad)}." if bad else 'Nada con ese nombre.' if words or self.place != 'mio' else f'Pon tu música en {motor.folder()} y aparecerá aquí.'))
        for source in places:
            behind(self, lambda k=source: motor.search(k, words, 24 if len(places) == 1 else 8), lambda v, k=source: came(k, v), 'musica', 4)

    def put(self, songs):
        self.list.put([self.row(s) for s in songs])
        self.art.start()

    def row(self, s, k=None):
        kind = motor.SOURCES[s['fuente']]
        return {'ref': motor.ref(s) if k is None else f'{k}:{motor.ref(s)}', 'titulo': ('♥ ' if s.get('gusta') else '') + s['titulo'], 'detalle': ' · '.join(x for x in (s['autor'], '' if k is not None else kind[0], s.get('licencia', '')) if x), 'derecha': 'En directo' if s.get('vivo') else 'Disco' if s.get('disco') else motor.clock(s['dura']) if s['dura'] else '',
                'color': kind[2], 'letra': '♪', 'imagen': self.pics.get(s.get('caratula') or ''), 'fuerte': k is not None and k == self.shell.k, 'song': s, 'k': k}

    def paint_covers(self):
        """Solo las carátulas que se ven."""
        for view in (self.list, self.queue):
            top, end = view.indexAt(view.viewport().rect().topLeft()).row(), view.indexAt(view.viewport().rect().bottomLeft()).row()
            for r in view.rows.items[max(0, top):(end if end >= 0 else len(view.rows.items)) + 1]:
                key = r['song'].get('caratula') or ''
                if not key:
                    continue
                if key in self.pics:
                    r['imagen'] = self.pics[key]
                    continue
                self.pics[key] = None
                if len(self.pics) > 600:
                    self.pics = {k: v for k, v in list(self.pics.items())[-300:]}

                def load(s=r['song']):
                    path = motor.cover(s)
                    image = QImage(path) if path else QImage()
                    return image.scaled(96, 96, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation) if not image.isNull() else None

                def done(image, key=key):
                    if isinstance(image, QImage):
                        self.pics[key] = QPixmap.fromImage(image)
                        for v in (self.list, self.queue):
                            for x in v.rows.items:
                                if x['song'].get('caratula') == key:
                                    x['imagen'] = self.pics[key]
                            v.viewport().update()
                behind(self, load, done, 'caratulas', 3)
            view.viewport().update()

    def play_row(self, row):
        s = row['song']
        if s.get('disco'):
            turn = self.turn = self.turn + 1
            self.fact.setText('Abriendo el disco…')
            return behind(self, lambda: motor.inside(s), lambda v: turn == self.turn and (self.fact.setText('No he podido abrir ese disco.') if isinstance(v, Exception) or not v else self.show_album(s['titulo'], v)), 'musica', 4)
        songs = [r['song'] for r in self.list.rows.items if not r['song'].get('disco')]
        if s.get('vivo') or self.place in ('todo', *motor.ONLINE) and not self.album:
            songs = [s]                                  # de una búsqueda se elige una; lo demás de la lista son versiones de lo mismo
        self.shell.play(songs, songs.index(s))
        return None

    def show_album(self, name, songs):
        self.album = name
        self.head.setText(name)
        self.head.show()
        self.fact.setText(f'{len(songs)} canciones. Al tocar una suenan desde ahí.')
        self.put(songs)

    # ----- lo que suena -----
    def tab(self, k):
        self.pile.setCurrentIndex(k)
        self.b_queue.setChecked(k == 0)
        self.b_words.setChecked(k == 1)
        if k == 1:
            self.shell.want_words()

    def long(self):
        return self.shell.sound.long or (self.shell.song or {}).get('dura') or 0

    waits = False

    def by(self):
        s = self.shell.song
        return ' · '.join(x for x in (s['autor'], self.shell.live or s.get('album'), motor.SOURCES[s['fuente']][0], s.get('licencia', '')) if x) if s else 'Todo lo de aquí es libre o sin cuenta'

    def song_changed(self):
        s = self.shell.song
        self.name.setText(s['titulo'] if s else 'Elige algo que escuchar')
        self.who.setText(self.by())
        self.waits = False
        self.setWindowTitle(f"{s['titulo']} — Música" if s else 'Música')
        self.rosa.put(self.shell.art)
        self.queue.put([self.row(x, k) for k, x in enumerate(self.shell.queue)])
        if s and self.shell.k < len(self.queue.rows.items):
            self.queue.scrollTo(self.queue.rows.index(self.shell.k))
        self.b_like.setText('♥' if s and self.shell.liked else '♡')
        self.words.put([], 'Buscando la letra…' if s else '')
        if self.pile.currentIndex() == 1:
            self.shell.want_words()
        self.art.start()
        self.moved()

    def moved(self):
        d, long = self.shell, self.long()
        waits = bool(d.song and d.sound.busy and not d.sound.at)
        if waits != self.waits:                          # YouTube tarda unos segundos en dar el sonido: que se vea que va
            self.waits = waits
            self.who.setText('Preparando el sonido…' if waits else self.by())
        self.b_play.setText('▶' if d.sound.paused or not d.song else '⏸')
        live = bool(d.song and d.song.get('vivo'))
        self.t_now.setText('Cargando…' if d.sound.busy and d.song else motor.clock(d.sound.at))
        self.t_all.setText('En directo' if live else motor.clock(long))
        self.bar.setEnabled(bool(d.song) and not live and long > 0)
        if not self.bar.held:
            self.bar.setValue(int(d.sound.at / long * 1000) if long and not live else 0)
        self.b_mix.setChecked(d.mix)
        self.b_loop.setChecked(bool(d.loop))
        self.b_loop.setText('↻1' if d.loop == 'una' else '↻')
        if self.pile.currentIndex() == 1:
            self.words.follow(d.sound.at)

    # ----- menús -----
    def lists_menu(self):
        self.b_lists.setChecked(isinstance(self.place, int))
        rows = [(f"{r['nombre']}  ({r['n']})", lambda r=r: self.go(r['id']), self.place == r['id']) for r in motor.lists()]
        now = next((r for r in motor.lists() if r['id'] == self.place), None)
        under(self.b_lists, [*rows, None, ('Lista nueva…', lambda: self.name_list(lambda n: self.go(motor.new_list(n)))), *([('Cambiar el nombre a esta…', lambda: self.name_list(lambda n: motor.rename_list(now['id'], n), now['nombre'])), ('Quitar esta lista…', lambda: self.drop_list(now))] if now else [])])

    def name_list(self, fn, now=''):
        said, got = ask(self, 'Nombre de la lista', '', [('n', 'Nombre', now, False)])
        if said == 'si' and got['n'].strip():
            fn(got['n'])

    def drop_list(self, r):
        if ask(self, f"Quitar «{r['nombre']}»", 'Las canciones siguen estando en su sitio.', (), (('no', 'Cancelar', ''), ('si', 'Quitar', 'danger'))) == 'si':
            motor.drop_list(r['id'])
            self.go('todo')

    def more_menu(self):
        d = self.shell
        left = d.sleep.remainingTime() // 60000 + 1 if d.sleep.isActive() else 0
        under(self.b_more, [('Abrir archivos…', self.files), ('Traer una lista (.m3u o enlace)…', self.bring), ('Guardar lo que suena como lista…', (lambda: self.name_list(lambda n: (motor.new_list(n, d.queue), self.say('Lista guardada')))) if d.queue else None), None,
                            ('Apagar la música' + (f' (quedan {left} min)' if left else ' al terminar' if d.last_one else ''), [(f'En {m} minutos', lambda m=m: d.sleep.start(m * 60000)) for m in (15, 30, 60, 90)] + [('Al acabar esta canción', lambda: setattr(d, 'last_one', not d.last_one), d.last_one), ('No apagarla', lambda: (d.sleep.stop(), setattr(d, 'last_one', False)))]),
                            ('Seguir con parecidas cuando se acabe', lambda: d.set_endless(not d.endless), d.endless), ('Ecualizador…', self.tones, any(d.eq)), None, ('Ver la carpeta de música', lambda: casa.show_in_folder(str(motor.folder()))), ('Olvidar lo escuchado', lambda: (motor.forget_heard(), self.look(), self.say('Olvidado. Lo que te gusta y tus listas siguen.')))])

    def tones(self):
        from ecualizador import Ecualizador
        if alive(self.board):
            return self.board.raise_()
        self.board = Ecualizador(self)
        return self.board.show()

    def files(self):
        self.shell.open(QFileDialog.getOpenFileNames(self, 'Abrir música', str(motor.folder()), 'Música (*' + ' *'.join(motor.SOUNDS) + ' *.m3u *.m3u8)')[0])

    def bring(self):
        said, got = ask(self, 'Traer una lista', 'Pega el enlace de una lista de YouTube, un disco de Bandcamp o algo de SoundCloud. O elige un archivo .m3u.', [('u', 'Enlace', '', False)], (('no', 'Cancelar', ''), ('archivo', 'Un archivo…', ''), ('si', 'Traer', 'primary')))
        if said == 'archivo':
            path = QFileDialog.getOpenFileName(self, 'Traer una lista', str(casa.HOME), 'Listas (*.m3u *.m3u8)')[0]
            if path:
                songs = motor.from_m3u(path)
                self.go(motor.new_list(Path(path).stem, songs))
                self.say(f'{len(songs)} canciones')
        elif said == 'si' and got['u'].strip():
            self.say('Leyendo la lista…')

            def done(v):
                if isinstance(v, Exception):
                    return self.say(str(v) if isinstance(v, ValueError) else 'No he podido leerla.')
                self.go(motor.new_list(*v))
                self.say(f'«{v[0]}»: {len(v[1])} canciones')
            behind(self, lambda: motor.link(got['u'].strip()), done, 'musica', 4)

    def menu(self, s, k=None):
        d, lists = self.shell, motor.lists()
        thing = ('cancion', motor.ref(s), f"{s['titulo']} — {s['autor']}" if s['autor'] else s['titulo'])
        free = s['fuente'] in ('libre', 'archivo') and not s.get('disco')
        rows = [('Escuchar', lambda: self.play_row({'song': s}) if s.get('disco') else d.play([s], 0) if k is None else d.jump(k))]
        if not s.get('disco'):
            rows += [('Poner a continuación', lambda: d.insert(s)), ('Al final de la cola', lambda: d.insert(s, True))] if k is None else [('Sacar de la cola', lambda: d.out(k))]
            rows += [None, ('Me gusta', lambda: (motor.like(s), d.refresh(), self.place == 'gusta' and self.look()), bool(s.get('gusta'))), ('Más como esta', lambda: self.like_this(s)),
                     ('Añadir a una lista', [(r['nombre'], lambda r=r: (motor.add_to(r['id'], [s]), self.say(f"En «{r['nombre']}»"))) for r in lists] + ([None] if lists else []) + [('Lista nueva…', lambda: self.name_list(lambda n: motor.new_list(n, [s])))])]
            if isinstance(self.place, int) and k is None:
                rows.append(('Sacar de esta lista', lambda: (motor.out_of(self.place, s), self.look())))
            rows.append(('Llevar a', carry_rows(self, thing, thing[2])))
        rows += [None, ('Abrir su página', (lambda: lazos.abre('web', s['pagina'])) if str(s.get('pagina', '')).startswith('http') else None)]
        if free:
            rows.append(('Guardar en mi Música', lambda: self.keep(s)))
        if s['fuente'] == 'mio':
            rows.append(('Ver el archivo', lambda: casa.show_in_folder(s['url'])))
        return fill(QMenu(self), rows)

    def like_this(self, s):
        self.say('Buscando parecidas…')

        def done(v):
            if isinstance(v, Exception) or not v:
                return self.say('No he encontrado parecidas.')
            self.turn += 1
            self.show_album(f"Más como «{s['titulo']}»", v)
            self.aviso.hide()
        behind(self, lambda: motor.similar(s), done, 'musica', 4)

    def keep(self, s):
        """Solo lo que tiene licencia para guardarse."""
        import re
        name = re.sub(r'[\\/:*?"<>|]+', ' ', f"{s['autor']} - {s['titulo']}".strip(' -'))[:120] + '.mp3'
        path = motor.folder() / name
        self.say('Guardando…', seconds=60)

        def work():
            data = motor._get(s['url'], 30, 80_000_000)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            motor.scan([path])
        behind(self, work, lambda v: self.say('No he podido guardarla.' if isinstance(v, Exception) else f'En tu carpeta Música: {name}', '' if isinstance(v, Exception) else 'Verla', lambda: casa.show_in_folder(str(path))), 'musica', 4)

    # ----- lo demás -----
    def flip(self):
        self.show_side(not self.right.isVisible())

    def show_side(self, on):
        narrow = self.width() < 760
        self.b_side.setVisible(narrow)
        self.b_side.setText('☰' if on and narrow else '♪')
        self.right.setVisible(on or not narrow)
        self.left.setVisible(not (on and narrow))
        for w in (self.vol, self.b_mix, self.b_loop):
            w.setVisible(self.width() >= 620)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.show_side(self.right.isVisible() and not self.left.isVisible() if self.width() < 760 else True)
        self.art.start()

    def eventFilter(self, _w, event):
        if event.type() == event.Type.KeyPress and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.list.now():
            self.play_row(self.list.now())
            return True
        return False

    def keyPressEvent(self, event):
        d = self.shell
        fn = {Qt.Key.Key_Space: d.toggle, Qt.Key.Key_N: d.next, Qt.Key.Key_P: d.back, Qt.Key.Key_L: d.like, Qt.Key.Key_Right: lambda: d.sound.seek(d.sound.at + 10), Qt.Key.Key_Left: lambda: d.sound.seek(d.sound.at - 10)}.get(event.key())
        fn() if fn and not event.modifiers() else super().keyPressEvent(event)

    def dressed(self):
        super().dressed()
        self.song_changed()

    def hands(self):
        d = self.shell
        return {'palma': ('Pausar o seguir', d.toggle), 'siguiente': ('Siguiente canción', d.next), 'anterior': ('Canción anterior', d.back), 'corazon': ('Me gusta', d.like), 'cuernos': ('Más como esta', lambda: d.song and self.like_this(d.song))}

    def on_view(self):
        s = self.shell.song
        return {'titulo': 'Música', 'texto': (f"Suena: {s['titulo']} — {s['autor']} ({motor.SOURCES[s['fuente']][0]}){', en pausa' if self.shell.sound.paused else ''}\n" if s else 'No suena nada.\n') + 'A la vista:\n' + '\n'.join(f"- {r['song']['titulo']} — {r['detalle']}" for r in self.list.rows.items[:40])}

    def do(self, what):
        if what['op'] == 'musica':
            return self.shell.ordered({k: v for k, v in what.items() if k in ('pon', 'fuente', 'accion')}) or '!No he entendido qué poner.'
        return super().do(what)


class Programa(casa.Programa):
    app_id, key, name = APP, 'musica', 'Musica'

    def __init__(self, app):
        old = casa.read_json(STATE, {})
        self.queue, self.k, self.song, self.art, self.live, self.liked = [], 0, None, '', '', False
        self.mix, self.loop, self.endless, self.last_one, self.fails, self.turn, self.stop_at = bool(old.get('mix')), old.get('loop') if old.get('loop') in ('una', 'todas') else '', old.get('endless', True), False, 0, 0, 0
        self.sound = Sonido()
        self.sound.volume = int(old.get('volumen', 100))
        self.eq = self.sound.eq = tidy(old.get('tono') or ())
        super().__init__(app)
        app.setApplicationDisplayName('Música')
        self.sound.ended.connect(self.over)
        self.sound.moved.connect(self.moved)
        self.sound.meta.connect(self.titled)
        self.sleep = QTimer(self, singleShot=True)
        self.sleep.timeout.connect(lambda: self.toggle(False))
        self.ficha = None
        with contextlib.suppress(Exception):
            self.ficha = Ficha(self)
        with contextlib.suppress(KeyError, TypeError, IndexError):
            self.queue, self.k = [s for s in old.get('cola') or [] if s['fuente'] in motor.SOURCES and s['url']], int(old.get('k', 0))
            if self.queue:
                self.song, self.stop_at = self.queue[self.k], 0 if self.queue[self.k].get('vivo') else float(old.get('en', 0))
                self.dress()
        app.aboutToQuit.connect(self.sound.stop)

    @property
    def stays(self):
        """Sin ventana sigue mientras suene."""
        return bool(self.song and self.sound.loaded and not self.sound.paused)

    # ----- mandos -----
    def play(self, songs, k=0):
        self.queue, self.k, self.fails = list(songs)[:1000], k, 0
        self.load()

    def load(self, at=0):
        self.song, self.live, self.art, self.turn = self.queue[self.k], '', '', self.turn + 1
        self.quick = motor.ready(self.song)
        self.sound.play(self.quick or self.song['url'], at)
        self.ahead = False
        self.stop_at = 0
        motor.played(self.song)
        self.dress()
        self.keep()

    def dress(self):
        song, turn = self.song, self.turn
        known = motor.one(motor.ref(song))
        self.liked = bool(known and known.get('gusta'))
        behind(self, lambda: motor.cover(song), lambda v: turn == self.turn and isinstance(v, str) and self.dressed(v), 'caratulas', 3)
        self.refresh()

    def dressed(self, path):
        self.art = path
        for w in self.windows:
            w.rosa.put(path)
        if self.ficha:
            self.ficha.tell()

    def refresh(self):
        if self.song:
            known = motor.one(motor.ref(self.song))
            self.liked = bool(known and known.get('gusta'))
        for w in self.windows:
            w.song_changed()
        if self.ficha:
            self.ficha.tell()

    def moved(self):
        for w in self.windows:
            w.moved()
        if self.ficha:
            self.ficha.tell()
        if self.sound.at > 5:
            self.fails = 0
            if not self.ahead:
                self.ahead = True
                if self.loop != 'una' and not self.mix and self.k + 1 < len(self.queue):
                    following = self.queue[self.k + 1]
                    behind(self, lambda: motor.prepare(following), lambda _: None, 'musica', 4)

    def titled(self, text):
        """Las radios dicen qué canción ponen."""
        if self.song and self.song.get('vivo') and text != self.live and text not in self.song['url'] and self.song['titulo'] not in text:
            self.live = text[:140]
            self.refresh()

    def toggle(self, on=None):
        if not self.song:
            return None
        on = self.sound.paused or not self.sound.loaded if on is None else on
        if on and not self.sound.loaded:
            self.load(self.stop_at)
        else:
            self.sound.pause(not on)
        self.keep()
        if not on and not self.windows:
            QTimer.singleShot(300000, lambda: self.windows or self.stays or self.leave())
        return 'Sigue' if on else 'Pausa'

    quick, ahead = '', False

    def halt(self):
        """Parar del todo: sin ventana, además se va."""
        self.toggle(False)
        if not self.windows:
            self.leave()
        return 'Parada'

    def next(self, by_hand=True):
        if not self.queue:
            return None
        if self.loop == 'una' and not by_hand:
            return self.load()
        if self.mix and len(self.queue) > 1:
            self.k = random.choice([k for k in range(len(self.queue)) if k != self.k])
        elif self.k + 1 < len(self.queue):
            self.k += 1
        elif self.loop == 'todas':
            self.k = 0
        elif self.endless:
            return self.more()
        else:
            self.sound.pause(True)
            return None
        self.load()
        return self.song['titulo']

    def more(self):
        """Se acabó la cola: sigue con parecidas."""
        song, turn = self.song, self.turn
        heard = {motor.ref(s) for s in self.queue}

        def done(rows):
            rows = [s for s in rows if motor.ref(s) not in heard] if isinstance(rows, list) else []
            if turn != self.turn:
                return
            if not rows:
                self.sound.pause(True)
                return self.tell('No encuentro más parecidas.')
            self.queue += rows
            self.k += 1
            self.load()
        self.tell('Buscando parecidas…')
        behind(self, lambda: motor.similar(song), done, 'musica', 4)
        return 'Buscando parecidas'

    def back(self):
        if not self.queue:
            return None
        if self.sound.at > 4 or self.k == 0:
            self.sound.seek(0) if self.sound.loaded else self.load()
        else:
            self.k -= 1
            self.load()
        return self.song['titulo']

    def jump(self, k):
        self.k, self.fails = k, 0
        self.load()

    def insert(self, song, last=False):
        if not self.queue:
            return self.play([song])
        self.queue.insert(len(self.queue) if last else self.k + 1, song)
        self.refresh()
        self.keep()
        return self.tell('Añadida')

    def out(self, k):
        if len(self.queue) < 2:
            return
        self.queue.pop(k)
        if k < self.k:
            self.k -= 1
        elif k == self.k:
            self.k = min(self.k, len(self.queue) - 1)
            return self.load()
        self.refresh()

    def like(self):
        if not self.song:
            return None
        self.liked = motor.like(self.song)
        self.refresh()
        self.tell('Entre las que te gustan' if self.liked else 'Ya no está entre las que te gustan')
        return 'Me gusta' if self.liked else 'Ya no me gusta'

    def set_mix(self, on):
        self.mix = bool(on)
        self.moved()
        self.keep()

    def set_loop(self, kind):
        self.loop = kind
        self.moved()
        self.keep()

    def set_endless(self, on):
        self.endless = on
        self.keep()

    def volume(self, value):
        self.sound.loud(value)
        for w in self.windows:
            if w.vol.value() != self.sound.volume:
                w.vol.setValue(self.sound.volume)

    def over(self, well):
        if self.last_one and well:
            self.last_one = False
            self.sound.paused = True
            return self.moved()
        if not well and self.quick:                      # la dirección preparada ya no vale: por el camino largo
            motor.forget(self.song)
            self.quick = ''
            return self.sound.play(self.song['url'], self.sound.at)
        if not well:
            self.fails += 1
            name = self.song['titulo'] if self.song else ''
            if self.fails > 2 or self.song and self.song.get('vivo') or len(self.queue) < 2:
                self.sound.paused = True
                self.moved()
                return self.tell(f'«{name}» no suena ahora mismo.')
            self.tell(f'«{name}» no suena. Paso a la siguiente.')
        return self.next(False)

    def tell(self, text):
        for w in self.windows:
            w.say(text)

    def want_words(self):
        song, turn = self.song, self.turn
        if not song:
            return
        if getattr(self, 'words_of', None) == motor.ref(song):
            for w in self.windows:
                w.words.put(self.words, 'No he encontrado la letra.')
            return

        def done(rows):
            if turn == self.turn:
                self.words, self.words_of = rows if isinstance(rows, list) else [], motor.ref(song)
                for w in self.windows:
                    w.words.put(self.words, 'No he encontrado la letra.')
        behind(self, lambda: motor.lyrics(song), done, 'musica', 4)

    def set_eq(self, rows):
        self.eq = tidy(rows)
        self.sound.tone(self.eq)

    # ----- quedarse, irse -----
    def keep(self):
        casa.write_json(STATE, {'cola': self.queue[max(0, self.k - 100):self.k + 200], 'k': min(self.k, 100), 'en': self.sound.at or self.stop_at, 'mix': self.mix, 'loop': self.loop, 'endless': self.endless, 'volumen': self.sound.volume, 'tono': self.eq})

    def closing(self, window):
        self.keep()
        playing = self.stays
        super().closing(window)
        if playing and not self.windows:                 # sin ventana, sigue sonando
            casa.run(['notify-send', '-a', 'Música', '-i', 'org.nimbo.Musica', '-h', 'string:desktop-entry:org.nimbo.Musica', 'La música sigue', 'La tienes arriba, en la isla: tócala para pausar, pasar de canción o pararla del todo.'])

    def leave(self):
        self.keep()
        self.app.quit()

    def beat(self):
        super().beat()
        if self.song:
            self.keep()

    def open(self, what):
        w = self.windows[0] if self.windows else self.add(Ventana(self))
        w.activateWindow()
        paths = [Path(p.removeprefix('file://')) for p in map(str, what) if not p.startswith(('http://', 'https://'))]
        links = [p for p in map(str, what) if p.startswith(('http://', 'https://'))]
        songs = []
        for p in paths:
            if p.suffix.lower() in ('.m3u', '.m3u8') and p.is_file():
                songs += motor.from_m3u(p)
            elif p.is_dir():
                songs += motor.scan(sorted(x for x in p.rglob('*') if x.suffix.lower() in motor.SOUNDS)[:500])
            elif p.is_file():
                motor.scan([p.resolve()])
                songs += [s for s in motor.shelf('mio', 100000) if s['url'] == str(p.resolve())]
        if songs:
            self.play(songs)
        elif links:
            w.search.setText(links[0])
            w.look(True)
        return w

    def order(self, text):
        with contextlib.suppress(ValueError, AttributeError):
            row = json.loads(text)
            if row.get('abre'):
                song = motor.one(str(row['abre']))
                w = self.open([])
                return self.play([song]) if song else w.say('Esa canción ya no está.')
            if self.ordered(row):
                return self.windows or self.open([])
        return self.open([])

    def ordered(self, row):
        """Lo que piden la IA, el móvil o el buscador."""
        fn = {'pausa': lambda: self.toggle(False), 'sigue': lambda: self.toggle(True), 'alterna': self.toggle, 'siguiente': self.next, 'anterior': self.back, 'gusta': self.like, 'parecidas': self.more, 'para': self.halt}.get(row.get('accion'))
        if fn:
            return str(fn() or 'No hay nada puesto.')
        words = str(row.get('pon') or '')[:200].strip()
        if not words:
            return ''
        source = row.get('fuente') if row.get('fuente') in motor.SOURCES else 'youtube'
        mine = [s for s in motor.known(words, 5) if s['fuente'] in (source, 'mio')]

        def done(rows):
            if isinstance(rows, Exception) or not rows:
                return self.tell('No encuentro eso.')
            return self.play(rows if source == 'mio' else rows[:1])
        if mine:
            self.play(mine[:1])
        else:
            behind(self, lambda: motor.search(source, words, 5), done, 'musica', 4)
        return f'Pongo «{words}».'

    def state(self):
        s = self.song
        return [{'titulo': s['titulo'], 'autor': s['autor'], 'suena': not self.sound.paused and self.sound.loaded}] if s else []

    def restore(self, _rows):
        self.open([])


if __name__ == '__main__':
    sys.exit(casa.start(Programa))
