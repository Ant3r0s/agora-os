"""El mapa de conocimiento, dibujado: cada punto es algo que Ágora sabe o que ha pasado."""
import math
import random
import sqlite3
import time

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import QColor, QDesktopServices, QFont, QLinearGradient, QPainter, QPen, QPixmap, QRadialGradient
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QSlider, QVBoxLayout, QWidget

import nimbo_mapa as mapa
from conversacion import button
from nimbo_mapa import KINDS, fold


class Canvas(QWidget):
    chosen = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.setMouseTracking(True)
        self.setMinimumSize(360, 260)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName('Mapa de conocimiento')
        self.nodes, self.links, self.near, self.pos, self.speed = {}, [], {}, {}, {}
        self.zoom, self.shift, self.heat, self.clock = .8, QPointF(0, 0), 0.0, 0.0
        self.pick, self.hover, self.search, self.off, self.until = '', '', '', set(), None
        self.grab, self.held, self.moved, self.fitted = None, '', False, False
        self.halos = {}
        self.stars = [(random.random(), random.random(), random.random()) for _ in range(120)]
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)

    # ----- datos -----
    def load(self, data):
        fresh = {n['id']: n for n in data['nodos']}
        changed = fresh.keys() != self.nodes.keys()
        self.nodes, self.links, self.near = fresh, data['lazos'], {k: {} for k in fresh}
        for a, b, kind, weight in self.links:
            self.near[a].setdefault(b, kind)
            self.near[b].setdefault(a, kind)
        order = list(KINDS)
        for ident, n in fresh.items():
            if ident not in self.pos:                   # nace junto a alguien conocido, o en el sector de su tipo
                mate = next((self.pos[m] for m in self.near[ident] if m in self.pos and m != 'tu:yo'), None)
                rng = random.Random(ident)
                angle, far = order.index(n['tipo']) * math.tau / len(order) + rng.uniform(-.3, .3), rng.uniform(140, 380)
                self.pos[ident] = [mate[0] + rng.uniform(-50, 50), mate[1] + rng.uniform(-50, 50)] if mate else [math.cos(angle) * far, math.sin(angle) * far]
                self.speed[ident] = [0.0, 0.0]
        if 'tu:yo' in self.pos and not self.fitted:
            self.pos['tu:yo'] = [0.0, 0.0]
        if changed:
            self.heat = 1.0
            if not self.fitted:                         # la primera vez aparece ya colocado
                for _ in range(130):
                    self.relax()
                self.fit()
                self.fitted, self.heat = True, .25
        self.update()

    def radius(self, n):
        return (15 if n['tipo'] == 'tu' else 3.6 + min(11, (n['peso'] + n['grado'] * .5) ** .5 * 1.9))

    def visible_nodes(self):
        return [i for i, n in self.nodes.items() if n['tipo'] not in self.off and (self.until is None or (n['desde'] or 0) <= self.until or n['tipo'] == 'tu')]

    # ----- fuerzas -----
    def relax(self):
        ids, cell, grid, pos, speed = self.visible_nodes(), 120, {}, self.pos, self.speed
        shown, wide = set(ids), max(.7, min(2.2, self.width() / max(1, self.height())))        # llena el hueco que haya
        for i in ids:
            grid.setdefault((int(pos[i][0] // cell), int(pos[i][1] // cell)), []).append(i)
        for (gx, gy), group in grid.items():
            around = [j for dx in (-1, 0, 1) for dy in (-1, 0, 1) for j in grid.get((gx + dx, gy + dy), ())]
            for i in group:
                x, y = pos[i]
                fx = fy = 0.0
                for j in around:
                    if j is not i:
                        dx, dy = x - pos[j][0], y - pos[j][1]
                        d2 = dx * dx + dy * dy + .5
                        if d2 < 14400:
                            push = 1500 / d2
                            fx += dx * push / (d2 ** .5) * 3
                            fy += dy * push / (d2 ** .5) * 3
                speed[i][0] += fx - x * .0032 / wide
                speed[i][1] += fy - y * .0032 * wide
        for a, b, _, weight in self.links:
            if a in shown and b in shown:
                dx, dy = pos[b][0] - pos[a][0], pos[b][1] - pos[a][1]
                far = math.hypot(dx, dy) or 1
                rest = 150 if 'tu:yo' in (a, b) else 62
                pull = (far - rest) * .014 * min(1.6, .5 + weight * .3) / max(1, min(len(self.near[a]), len(self.near[b])) ** .5)
                for i, s in ((a, 1), (b, -1)):
                    speed[i][0] += s * dx / far * pull
                    speed[i][1] += s * dy / far * pull
        for i in ids:
            v = speed[i]
            v[0], v[1] = max(-22, min(22, v[0] * .82)), max(-22, min(22, v[1] * .82))
            if i != self.held and i != 'tu:yo':
                pos[i][0] += v[0] * max(.12, self.heat)
                pos[i][1] += v[1] * max(.12, self.heat)

    def fit(self):
        ids = self.visible_nodes()
        if not ids:
            return
        xs, ys = sorted(self.pos[i][0] for i in ids), sorted(self.pos[i][1] for i in ids)
        w, h = xs[-1] - xs[0] + 140, ys[-1] - ys[0] + 110
        self.zoom = max(.25, min(1.7, self.width() / w, self.height() / h))
        self.shift = QPointF(-(xs[0] + xs[-1]) / 2 * self.zoom, -(ys[0] + ys[-1]) / 2 * self.zoom)
        self.update()

    def tick(self):
        self.clock += .05
        if self.heat > .02 or self.held:
            self.relax()
            self.heat *= .955
        elif int(self.clock * 20) % 8:
            return                                      # en reposo, solo titila
        self.update()

    def showEvent(self, _):
        self.timer.start(50)

    def hideEvent(self, _):
        self.timer.stop()

    def resizeEvent(self, _):
        if self.fitted:
            self.fit()

    # ----- dibujo -----
    def halo(self, kind):
        if kind not in self.halos:
            pix = QPixmap(64, 64)
            pix.fill(Qt.GlobalColor.transparent)
            c, glow = QColor(KINDS[kind][1]), QRadialGradient(32, 32, 32)
            c.setAlpha(110)
            glow.setColorAt(0, c)
            c.setAlpha(0)
            glow.setColorAt(1, c)
            p = QPainter(pix)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(glow)
            p.drawEllipse(0, 0, 64, 64)
            p.end()
            self.halos[kind] = pix
        return self.halos[kind]

    def screen_of(self, ident):
        x, y = self.pos[ident]
        return QPointF(self.width() / 2 + self.shift.x() + x * self.zoom, self.height() / 2 + self.shift.y() + y * self.zoom)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        sky = QLinearGradient(0, 0, w, h)
        sky.setColorAt(0, QColor('#101a35'))
        sky.setColorAt(1, QColor('#1f2450'))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(sky)
        p.drawRoundedRect(QRectF(0, 0, w, h), 18, 18)
        p.setClipRect(QRectF(2, 2, w - 4, h - 4))
        for x, y, k in self.stars:
            p.setBrush(QColor(255, 255, 255, int(30 + 40 * k + 25 * math.sin(self.clock * .8 + k * 40))))
            p.drawEllipse(QPointF(x * w, y * h), .7 + k * .7, .7 + k * .7)
        ids = self.visible_nodes()
        shown, at = set(ids), {i: self.screen_of(i) for i in ids}
        focus = self.pick if self.pick in shown else self.hover if self.hover in shown else ''
        lit = {focus, *self.near.get(focus, ())} if focus else None
        if self.search:
            lit = {i for i in ids if self.search in fold(self.nodes[i]['nombre'] + ' ' + (self.nodes[i]['detalle'] or ''))}
        for a, b, _, weight in self.links:
            if a in shown and b in shown:
                hot = focus and focus in (a, b)
                c = QColor(KINDS[self.nodes[b if a == focus else a]['tipo']][1]) if hot else QColor('#8aa5d8')
                c.setAlpha(210 if hot else 14 if lit is not None else 52)
                p.setPen(QPen(c, 1.7 if hot else min(1.8, .6 + weight * .2)))
                p.drawLine(at[a], at[b])
        p.setPen(Qt.PenStyle.NoPen)
        scale = max(.62, min(1.7, self.zoom ** .6))
        for i in ids:
            n, q = self.nodes[i], at[i]
            if not -60 < q.x() < w + 60 or not -60 < q.y() < h + 60:
                continue
            r, c, dim = self.radius(n) * scale, QColor(KINDS[n['tipo']][1]), lit is not None and i not in lit
            if not dim:
                p.setOpacity(1 if i == focus else .6)
                p.drawPixmap(QRectF(q.x() - r * 2.7, q.y() - r * 2.7, r * 5.4, r * 5.4), self.halo(n['tipo']), QRectF(0, 0, 64, 64))
                p.setOpacity(1)
            c.setAlpha(50 if dim else 255)
            p.setBrush(c)
            p.drawEllipse(q, r, r)
            if i == self.pick:
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(QColor('#ffffff'), 2))
                p.drawEllipse(q, r + 4 + math.sin(self.clock * 3), r + 4 + math.sin(self.clock * 3))
                p.setPen(Qt.PenStyle.NoPen)
        self.labels(p, ids, at, lit, focus, scale)
        if len(ids) <= 1:
            p.setPen(QColor('#c9d6f2'))
            p.drawText(QRectF(0, h * .6, w, 40), Qt.AlignmentFlag.AlignCenter, 'El mapa crecerá con lo que hables, aprendas y hagas.')
        p.end()

    def labels(self, p, ids, at, lit, focus, scale):
        """Primero los importantes; ninguno pisa a otro."""
        font, used = QFont('Noto Sans'), []
        first = lambda i: (i != focus, lit is not None and i not in lit, -self.radius(self.nodes[i]))          # noqa: E731
        most = 26 + int(60 * max(0, self.zoom - .5))
        for i in sorted(ids, key=first)[:most * 2]:
            if lit is not None and i not in lit:
                continue
            n, q = self.nodes[i], at[i]
            r = self.radius(n) * scale
            font.setPixelSize(int(max(10.5, min(16, 9.5 + r * .32))))
            font.setBold(i == focus or n['tipo'] in ('tu', 'proyecto'))
            p.setFont(font)
            words = p.fontMetrics().elidedText(n['nombre'], Qt.TextElideMode.ElideRight, 280 if i == focus else 150)
            box = QRectF(q.x() - p.fontMetrics().horizontalAdvance(words) / 2 - 3, q.y() + r + 2, p.fontMetrics().horizontalAdvance(words) + 6, font.pixelSize() + 5)
            if i != focus and (len(used) >= most or any(box.intersects(o) for o in used)):
                continue
            used.append(box)
            p.setPen(QColor(8, 14, 34, 210))
            p.drawText(box.translated(1, 1), Qt.AlignmentFlag.AlignCenter, words)
            p.setPen(QColor('#ffffff') if i == focus else QColor('#dbe5fb'))
            p.drawText(box, Qt.AlignmentFlag.AlignCenter, words)

    # ----- ratón y teclado -----
    def at(self, point):
        best, far = '', 1e9
        for i in self.visible_nodes():
            q = self.screen_of(i)
            d = math.hypot(q.x() - point.x(), q.y() - point.y()) - self.radius(self.nodes[i])
            if d < far:
                best, far = i, d
        return best if far < 9 else ''

    def select(self, ident, center=False):
        self.pick = ident
        if center and ident in self.pos:
            self.zoom = max(self.zoom, .95)
            self.shift = QPointF(-self.pos[ident][0] * self.zoom, -self.pos[ident][1] * self.zoom)
        self.chosen.emit(ident)
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.grab, self.held, self.moved = e.position(), self.at(e.position()), False

    def mouseMoveEvent(self, e):
        if self.grab is None:
            over = self.at(e.position())
            if over != self.hover:
                self.hover = over
                self.setCursor(Qt.CursorShape.PointingHandCursor if over else Qt.CursorShape.ArrowCursor)
                self.setToolTip(self.nodes[over]['nombre'] + ' · ' + KINDS[self.nodes[over]['tipo']][0] if over else '')
                self.update()
            return
        d = e.position() - self.grab
        if self.moved or abs(d.x()) + abs(d.y()) > 5:
            self.moved, self.grab = True, e.position()
            if self.held:
                self.pos[self.held][0] += d.x() / self.zoom
                self.pos[self.held][1] += d.y() / self.zoom
                self.heat = max(self.heat, .35)
            else:
                self.shift += d
            self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.grab is not None:
            held, self.held, self.grab = self.held, '', None
            if not self.moved:
                self.select(held)

    def mouseDoubleClickEvent(self, e):
        if not self.at(e.position()):
            self.fit()

    def wheelEvent(self, e):
        old, self.zoom = self.zoom, max(.2, min(4, self.zoom * 1.0016 ** e.angleDelta().y()))
        q = e.position() - QPointF(self.width() / 2, self.height() / 2)
        self.shift = q - (q - self.shift) * (self.zoom / old)
        self.update()

    def keyPressEvent(self, e):
        step = {Qt.Key.Key_Left: (60, 0), Qt.Key.Key_Right: (-60, 0), Qt.Key.Key_Up: (0, 60), Qt.Key.Key_Down: (0, -60)}.get(e.key())
        if step:
            self.shift += QPointF(*step)
        elif e.key() in (Qt.Key.Key_Plus, Qt.Key.Key_Minus):
            self.zoom = max(.2, min(4, self.zoom * (1.2 if e.key() == Qt.Key.Key_Plus else .83)))
        elif e.key() == Qt.Key.Key_Escape:
            self.select('')
        else:
            return super().keyPressEvent(e)
        self.update()
        return None


def plain(words, style=''):
    label = QLabel(words)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    label.setStyleSheet(style)
    return label


class Map(QWidget):
    def __init__(self, screen):
        super().__init__()
        self.screen, self.hub, self.span, self.playing = screen, screen.hub, (0, 1), False
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(8)
        self.query = QLineEdit()
        self.query.setPlaceholderText('Busca en el mapa…')
        self.query.setAccessibleName('Buscar en el mapa')
        self.query.textChanged.connect(self.look)
        self.query.returnPressed.connect(self.jump)
        self.chips = {}
        for kind, (name, color) in KINDS.items():
            if kind != 'tu':
                b = button(name, lambda k=kind: self.toggle(k), 'Mostrar u ocultar ' + name.lower())
                b.setCheckable(True)
                b.setChecked(True)
                b.setStyleSheet(f'QPushButton{{padding:4px 9px;font-size:11px;border:1px solid #c9dcea;border-radius:11px;background:#eef3f7;color:#8a9aa8;}}QPushButton:checked{{background:#fbfdff;color:#23455f;border:2px solid {QColor(color).darker(115).name()};}}')
                self.chips[kind] = b
        self.flow = QHBoxLayout()
        self.flow.setSpacing(5)
        for b in self.chips.values():
            self.flow.addWidget(b)
        self.flow.addStretch()
        root.addLayout(self.flow)
        body = QHBoxLayout()
        self.canvas = Canvas()
        self.canvas.chosen.connect(self.show_node)
        body.addWidget(self.canvas, 1)
        self.side = QWidget()
        self.side.setFixedWidth(270 if screen.compact else 330)
        panel = QVBoxLayout(self.side)
        panel.setContentsMargins(6, 0, 0, 0)
        panel.addWidget(self.query)
        self.kind, self.name, self.about = plain('', 'color:#5f7e95;font-weight:bold;'), plain('', 'font-size:17px;font-weight:bold;color:#23455f;'), plain('', 'color:#3b5870;')
        for w in (self.kind, self.name, self.about):
            panel.addWidget(w)
        self.list = QListWidget()
        self.list.setWordWrap(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setStyleSheet('QListWidget{background:#fbfdff;border:1px solid #c9dcea;border-radius:12px;}QListWidget::item{padding:6px 8px;color:#23455f;}QListWidget::item:hover{background:#e6f1f9;}QListWidget::item:selected{background:#d9ecfa;color:#23455f;}')
        self.list.itemClicked.connect(lambda item: item.data(Qt.ItemDataRole.UserRole) and self.canvas.select(item.data(Qt.ItemDataRole.UserRole), True))
        panel.addWidget(self.list, 1)
        self.open_, self.ask_, self.drop_ = button('Abrir', self.open, primary=True), button('Preguntar a Ágora', self.ask, 'Deja la pregunta escrita en Conversación, sin enviarla'), button('Quitar del mapa', self.drop)
        for b in (self.open_, self.ask_, self.drop_):
            panel.addWidget(b)
        body.addWidget(self.side)
        root.addLayout(body, 1)
        foot = QHBoxLayout()
        self.play = button('▶ Ver cómo creció', self.replay)
        foot.addWidget(self.play)
        self.time = QSlider(Qt.Orientation.Horizontal)
        self.time.setRange(0, 1000)
        self.time.setValue(1000)
        self.time.setAccessibleName('Máquina del tiempo')
        self.time.valueChanged.connect(self.travel)
        foot.addWidget(self.time, 1)
        self.when = plain('Hoy', 'color:#5f7e95;min-width:150px;')
        self.when.setWordWrap(False)
        foot.addWidget(self.when)
        foot.addWidget(button('Centrar', self.canvas.fit))
        root.addLayout(foot)
        self.film = QTimer(self)
        self.film.setInterval(60)
        self.film.timeout.connect(self.frame)
        self.beat = QTimer(self)
        self.beat.setInterval(45000)
        self.beat.timeout.connect(self.refresh)
        self.show_node('')

    def showEvent(self, _):
        self.beat.start()
        self.refresh()

    def hideEvent(self, _):
        self.beat.stop()
        self.film.stop()

    def refresh(self):
        def work():
            try:
                mapa.update()
                return mapa.read(170 if self.screen.compact else 240), ''
            except (OSError, ValueError, KeyError, sqlite3.Error) as error:
                return None, f'{type(error).__name__}: {error}'[:200]

        def done(result):
            data, problem = result
            if problem:
                return self.screen.toast('Mapa', 'No pude actualizarlo. ' + problem)
            dates = [n['desde'] for n in data['nodos'] if n['desde'] and n['tipo'] != 'tu']
            self.span = (min(dates), time.time()) if dates else (time.time() - 1, time.time())
            count = {}
            for n in data['nodos']:
                count[n['tipo']] = count.get(n['tipo'], 0) + 1
            for kind, b in self.chips.items():
                b.setVisible(kind in count)
                b.setText(f'{KINDS[kind][0]} {count.get(kind, 0)}')
            self.canvas.load(data)
            self.total = data['total']
            if not self.canvas.pick:
                self.show_node('')
            return None
        self.hub.submit('mapa', work, done)

    def toggle(self, kind):
        self.canvas.off ^= {kind}
        self.chips[kind].setChecked(kind not in self.canvas.off)
        self.canvas.heat = max(self.canvas.heat, .5)
        self.canvas.update()

    def look(self, text):
        self.canvas.search = fold(text.strip())
        self.canvas.update()
        if not self.canvas.search:
            return self.show_node(self.canvas.pick)
        hits = sorted((n for n in self.canvas.nodes.values() if self.canvas.search in fold(n['nombre'] + ' ' + (n['detalle'] or ''))), key=lambda n: -n['peso'])
        self.kind.setText('Resultados')
        self.name.setText(f'{len(hits)} coincidencia' + ('s' if len(hits) != 1 else ''))
        self.about.setText('')
        self.rows([(n['id'], KINDS[n['tipo']][0]) for n in hits[:60]])
        return None

    def jump(self):
        first = self.list.item(0)
        if self.canvas.search and first and first.data(Qt.ItemDataRole.UserRole):
            ident = first.data(Qt.ItemDataRole.UserRole)
            self.query.clear()
            self.canvas.select(ident, True)

    def rows(self, pairs):
        self.list.clear()
        for ident, note in pairs:
            n = self.canvas.nodes.get(ident)
            if n:
                item = QListWidgetItem(('' if not note else note + ' · ') + n['nombre'])
                item.setData(Qt.ItemDataRole.UserRole, ident)
                self.list.addItem(item)

    def show_node(self, ident):
        n = self.canvas.nodes.get(ident)
        for b in (self.open_, self.ask_, self.drop_):
            b.setVisible(bool(n) and n['tipo'] != 'tu')
        if not n:
            recent = sorted((x for x in self.canvas.nodes.values() if x['hasta'] and x['tipo'] not in ('tu', 'tema', 'especialista')), key=lambda x: -x['hasta'])[:25]
            self.kind.setText('Todo lo que sé')
            self.name.setText(f"{getattr(self, 'total', 0)} cosas" if getattr(self, 'total', 0) else 'Dibujando el mapa…')
            self.about.setText('Toca un punto para ver con qué se relaciona. Rueda para acercar, arrastra para moverte. Se hace en este PC y no gasta tokens.\n\nLo último:')
            return self.rows([(x['id'], time.strftime('%d/%m', time.localtime(x['hasta']))) for x in recent])
        self.open_.setVisible(bool(n['abrir']))
        when = [time.strftime('%d/%m/%Y', time.localtime(t)) for t in (n['desde'], n['hasta']) if t]
        self.kind.setText(KINDS[n['tipo']][0])
        self.name.setText(n['nombre'])
        self.about.setText('\n'.join(x for x in (n['detalle'] if n['detalle'] != n['nombre'] else '', ' → '.join(dict.fromkeys(when))) if x) + '\n\nSe relaciona con:')
        near = self.canvas.near.get(ident, {})
        return self.rows([(i, near[i] if near[i] not in ('', 'trata') else KINDS[self.canvas.nodes[i]['tipo']][0]) for i in sorted(near, key=lambda i: -self.canvas.nodes[i]['peso']) if i != 'tu:yo' or len(near) == 1])

    # ----- tiempo -----
    def travel(self, value):
        now = value >= 1000
        self.canvas.until = None if now else self.span[0] + (self.span[1] - self.span[0]) * value / 1000
        self.when.setText('Hoy' if now else time.strftime('%d/%m/%Y %H:%M', time.localtime(self.canvas.until)))
        self.canvas.heat = max(self.canvas.heat, .3)
        self.canvas.update()

    def replay(self):
        if self.film.isActive():
            self.film.stop()
            self.play.setText('▶ Ver cómo creció')
            return self.time.setValue(1000)
        # Avanza por sucesos, no por días: si todo pasó esta semana, también se ve crecer.
        self.steps = sorted(n['desde'] for n in self.canvas.nodes.values() if n['desde'] and n['tipo'] != 'tu')
        self.step = 0
        self.play.setText('■ Parar')
        self.film.start()
        return None

    def frame(self):
        self.step += max(1, len(self.steps) // 130)
        if self.step >= len(self.steps):
            return self.replay()
        length = max(1, self.span[1] - self.span[0])
        self.time.blockSignals(True)
        self.time.setValue(min(999, int((self.steps[self.step] - self.span[0]) / length * 1000)))
        self.time.blockSignals(False)
        self.canvas.until = self.steps[self.step]
        self.canvas.heat = max(self.canvas.heat, .3)
        self.when.setText(time.strftime('%d/%m/%Y %H:%M', time.localtime(self.canvas.until)))
        return None

    # ----- acciones -----
    def current(self):
        return self.canvas.nodes.get(self.canvas.pick)

    def open(self):
        n = self.current()
        if not n or not n['abrir']:
            return None
        what, _, rest = n['abrir'].partition(':')
        if what == 'edificio':
            return self.screen.page('chat') if rest == 'centro' else self.screen.enter_building(rest)
        if what == 'charla':
            slot, _, ident = rest.partition(':')
            if not self.hub.sesion(slot).open(ident):
                return self.screen.toast('Mapa', 'Esa conversación está ocupada o ya no existe.')
            from nimbo_equipo import TEAM
            return self.screen.enter_building(slot) if slot in TEAM else self.screen.page('chat')
        if what in ('taller', 'juegos'):
            self.screen.page(what)
            return self.screen.pages[what].show_tab(rest)
        if what == 'memoria':
            return self.window_tab()
        if what == 'web':
            return self.hub.bridge.OpenWeb(rest)
        from pathlib import Path
        if not Path(rest).exists():
            return self.screen.toast('Mapa', 'Eso ya no está en su sitio.')
        return self.hub.bridge.OpenPath(rest) if what == 'carpeta' else QDesktopServices.openUrl(QUrl.fromLocalFile(rest))

    def window_tab(self):
        self.screen.page('mine')
        self.screen.pages['mine'].show_tab('notas')

    def ask(self):
        n = self.current()
        if n:
            near = [self.canvas.nodes[i]['nombre'] for i in list(self.canvas.near.get(n['id'], {}))[:6] if i != 'tu:yo']
            self.screen.page('chat')
            if getattr(self.screen, 'chat_view', None):
                self.screen.chat_view.input.setPlainText(f"Cuéntame qué sabes de «{n['nombre']}»" + (' y cómo se relaciona con ' + ', '.join(f'«{x}»' for x in near) if near else '') + '. ')
                self.screen.chat_view.input.setFocus()

    def drop(self):
        n = self.current()
        if not n:
            return
        more = 'La nota se borrará también de la memoria.' if n['tipo'] == 'nota' else 'Solo se quita de aquí: lo original no se borra.'
        if QMessageBox.question(self, 'Quitar del mapa', f"¿Quitar «{n['nombre'][:80]}»? {more}", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel, QMessageBox.StandardButton.Cancel) == QMessageBox.StandardButton.Yes:
            mapa.forget(n['id'])
            self.canvas.select('')
            self.refresh()
