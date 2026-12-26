"""Zonas: eliges cuántas ventanas quieres a la vez y cómo se reparten la pantalla. También saca las minimizadas.

Sale por encima de todo y no tapa nada que no puedas quitar: Escape, tocar fuera, o esperar un minuto.
"""
import json
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt, QTimer
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QMenu, QPushButton, QSizePolicy, QVBoxLayout, QWidget

import mosaico
import vitral
import vitral_ciudad as ciudad
from vitral_iconos import app_icon
from vitral_piezas import ink, plate, soft

FILE = Path.home() / '.config/nimbo/zonas.json'
HUES = ('#25c0c8', '#ff8f6b', '#f5b21d', '#9b6be0', '#1fbf83', '#5a8df0')


def mine():
    try:
        rows = json.loads(FILE.read_text())['mias']
        return [r for r in (mosaico.valid(r) for r in rows[:12]) if isinstance(r, dict)]
    except (OSError, ValueError, KeyError, TypeError):
        return []


def keep(rows):
    from nimbo_permisos import _atomic
    FILE.parent.mkdir(parents=True, exist_ok=True)
    _atomic(FILE, {'mias': rows[-12:]})


class Forma(QPushButton):
    """Una forma de repartir, en pequeño."""

    def __init__(self, name, form, wide, pick, drop=None):
        super().__init__()
        self.form, self.ratio, self.drop = form, wide, drop
        self.setCheckable(True)
        self.setToolTip(name)
        self.setAccessibleName(name)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(round(62 * wide) + 12, 74)
        self.clicked.connect(lambda: pick(self))

    def contextMenuEvent(self, event):
        if self.drop:
            menu = QMenu(self)
            menu.addAction('Olvidar esta forma', self.drop)
            menu.exec(event.globalPos())

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        box, on = QRectF(self.rect()).adjusted(2, 2, -2, -2), self.isChecked()
        p.setPen(QPen(QColor('#ff8f6b') if on or self.hasFocus() else QColor(128, 160, 170, 90), 2 if on else 1))
        p.setBrush(QColor(255, 143, 107, 40) if on else QColor(255, 255, 255, 26 if self.underMouse() else 10))
        p.drawRoundedRect(box, 10, 10)
        for key, r in mosaico.rects(self.form, box.adjusted(5, 5, -5, -5).getRect(), 3).items():
            c = QColor(HUES[int(key) % 6])
            c.setAlpha(230 if on else 150)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(c)
            p.drawRoundedRect(QRectF(*r), 3, 3)


class Mapa(QWidget):
    """Cómo va a quedar. Arrastra una ventana encima de otra para cambiarlas de sitio."""

    def __init__(self, panel, wide):
        super().__init__()
        self.panel, self.ratio, self.grip, self.at = panel, wide, None, None
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumHeight(190)

    def boxes(self):
        w, h = self.width() - 4, self.height() - 4
        w, h = min(w, h * self.ratio), min(h, w / self.ratio)
        return mosaico.rects(self.panel.tree(), ((self.width() - w) / 2, (self.height() - h) / 2, w, h), 7)

    def over(self, at):
        return next((k for k, r in self.boxes().items() if QRectF(*r).contains(at)), None)

    def mousePressEvent(self, event):
        self.grip, self.at = self.over(event.position()), event.position()

    def mouseMoveEvent(self, event):
        self.setCursor(Qt.CursorShape.ClosedHandCursor if self.grip else Qt.CursorShape.OpenHandCursor if self.over(event.position()) else Qt.CursorShape.ArrowCursor)
        self.at = event.position()
        self.update()

    def mouseReleaseEvent(self, event):
        there = self.over(event.position())
        if self.grip and there and there != self.grip:
            rows = self.panel.chosen
            a, b = rows.index(self.grip), rows.index(there)
            rows[a], rows[b] = rows[b], rows[a]
        self.grip = None
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        boxes = self.boxes()
        if not boxes:
            p.setPen(soft())
            p.setFont(ciudad.font(14, 500))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, 'Elige abajo las ventanas que quieres ver.')
            return
        target = self.over(self.at) if self.grip and self.at else None
        for key, r in boxes.items():
            box, meta, k = QRectF(*r), self.panel.clients.get(key, {}), self.panel.chosen.index(key)
            plate(p, box, HUES[k % 6], k * 17 + 3, 1.0, key == target and key != self.grip, 11)
            if key != self.grip:
                self.name(p, box, meta)
        if self.grip in boxes:
            self.name(p, QRectF(self.at.x() - 90, self.at.y() - 45, 180, 90), self.panel.clients.get(self.grip, {}))

    @staticmethod
    def name(p, box, meta):
        side = 38 if box.height() > 92 else 24
        c = box.center()
        app_icon(meta.get('app', '')).paint(p, round(c.x() - side / 2), round(c.y() - side / 2 - 11), side, side)
        p.setPen(ink())
        p.setFont(ciudad.font(12, 600))
        p.drawText(QRectF(box.x() + 8, c.y() + side / 2 - 7, box.width() - 16, 20), Qt.AlignmentFlag.AlignCenter, p.fontMetrics().elidedText(meta.get('title') or meta.get('app', ''), Qt.TextElideMode.ElideRight, int(box.width() - 18)))


class Zonas(QWidget):
    def __init__(self, screen):
        super().__init__(flags=Qt.WindowType.FramelessWindowHint)
        self.screen_, self.view = screen, screen.pages['workspace']
        self.clients = {k: m for k, m in screen.hub.native.clients.items() if m['screen'] == screen.output_name}
        self.most, space = self.view.limit(), self.view.space
        seen = self.view.shown()
        rest = sorted((k for k in self.clients if k not in seen), key=lambda k: (self.clients[k]['space'] != space, not self.clients[k].get('low'), -self.clients[k].get('born', 0)))
        self.all, self.chosen, self.form = [*seen, *rest], [*seen, *(k for k in rest if self.clients[k]['space'] == space)][:self.most], None
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle('nimbo-zonas')
        self.setStyleSheet(vitral.sheet())
        g = screen.geometry()
        self.wide = g.width() / max(1, g.height())
        self.card = QFrame(self)
        self.card.setObjectName('zonas')
        self.card.setStyleSheet('#zonas{background:%s;border:1px solid %s;border-radius:22px;}' % (('rgba(16,48,63,246)', 'rgba(255,255,255,70)') if vitral.dark() else ('rgba(244,250,247,248)', 'rgba(255,255,255,240)')))
        box = QVBoxLayout(self.card)
        box.setContentsMargins(22, 16, 22, 16)
        box.setSpacing(10)
        top = QHBoxLayout()
        title = QLabel('Zonas')
        title.setObjectName('laminaTitulo')
        top.addWidget(title)
        top.addSpacing(14)
        self.shapes = QHBoxLayout()
        self.shapes.setSpacing(6)
        top.addLayout(self.shapes)
        top.addStretch()
        box.addLayout(top)
        self.map = Mapa(self, self.wide)
        box.addWidget(self.map, 1)
        grid, cols = QGridLayout(), 3 if screen.compact else 4
        grid.setSpacing(6)
        self.chips = {}
        for n, key in enumerate(self.all[:12]):
            meta = self.clients[key]
            where = 'minimizada' if meta.get('low') else f"espacio {meta['space'] + 1}" if meta['space'] != space else ''
            chip = QPushButton(app_icon(meta.get('app', '')), '')
            chip.setText(chip.fontMetrics().elidedText(meta.get('title') or meta.get('app', ''), Qt.TextElideMode.ElideRight, 130 if where else 190) + (f'  ({where})' if where else ''))
            chip.setObjectName('mini')
            chip.setCheckable(True)
            chip.setIconSize(QSize(20, 20))
            chip.setMinimumHeight(34)
            chip.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            chip.setToolTip(meta.get('title', ''))
            chip.clicked.connect(lambda _=False, k=key: self.toggle(k))
            self.chips[key] = chip
            grid.addWidget(chip, n // cols, n % cols)
        for c in range(cols):
            grid.setColumnStretch(c, 1)
        box.addLayout(grid)
        foot = QHBoxLayout()
        self.note = QLabel()
        self.note.setObjectName('muted')
        foot.addWidget(self.note, 1)
        if isinstance(self.view.tree(), dict) and mosaico.blank(self.view.tree()) not in mine():
            foot.addWidget(self.make('Guardar cómo están ahora', self.save, 'El reparto que has hecho tirando de las juntas'))
        foot.addWidget(self.make('Cancelar', self.leave))
        self.go = self.make('Colocarlas', self.place, 'Intro', 'primary')
        foot.addWidget(self.go)
        box.addLayout(foot)
        self.life = QTimer(self, singleShot=True, interval=60000)
        self.life.timeout.connect(self.leave)
        self.life.start()
        self.watch = QTimer(self, interval=700)
        self.watch.timeout.connect(lambda: self.leave() if screen.hub.locked or getattr(screen.hub, 'sleeping', False) else None)
        self.watch.start()
        self.refresh()

    @staticmethod
    def make(text, fn, tip='', name='mini'):
        b = QPushButton(text)
        b.setObjectName(name)
        b.setToolTip(tip)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.clicked.connect(lambda: fn())
        return b

    # ---------- qué y cómo ----------
    def forms(self):
        n = len(self.chosen)
        rows = [r for r in mosaico.FORMS.get(n, ()) if not (r[0] == 'Cuatro columnas' and self.wide < 2)]
        return rows + [('Tuya', f) for f in mine() if len(mosaico.leaves(f)) == n]

    def tree(self):
        return mosaico.fill(self.form, self.chosen) if self.form and len(self.chosen) > 1 else self.chosen[0] if self.chosen else None

    def refresh(self, form=None):
        while self.shapes.count():
            w = self.shapes.takeAt(0).widget()
            w.hide()
            w.deleteLater()
        rows = self.forms()
        self.form = form if form in [f for _n, f in rows] else rows[0][1] if rows else None
        for name, f in rows[:7]:
            b = Forma(name, f, self.wide, lambda b: self.pick(b.form), (lambda f=f: self.forget(f)) if name == 'Tuya' else None)
            b.setChecked(f == self.form)
            self.shapes.addWidget(b)
        for key, chip in self.chips.items():
            chip.setChecked(key in self.chosen)
        n = len(self.chosen)
        self.go.setEnabled(n > 0)
        self.go.setText('Ponerla sola' if n == 1 else f'Colocar las {n}' if n else 'Colocarlas')
        need = mosaico.least(self.tree(), self.view.sizes(self.chosen), 12) if n > 1 else (0, 0)
        room = self.view.room()
        tight = need[0] > room.width() or need[1] > room.height()
        self.note.setText('Van a quedar apretadas. Con otra forma o una menos se ven mejor.' if tight else f'Caben hasta {self.most} en esta pantalla. Arrástralas en el dibujo para cambiarlas de sitio.')
        self.map.update()

    def pick(self, form):
        self.refresh(form)

    def toggle(self, key):
        if key in self.chosen:
            self.chosen.remove(key)
        elif len(self.chosen) < self.most:
            self.chosen.append(key)
        else:
            self.chosen[-1] = key                        # llena: la última deja su sitio
        self.refresh(self.form)

    def save(self):
        now = mosaico.blank(self.view.tree())
        keep([*mine(), now])
        self.sender().hide()
        self.refresh(now)

    def forget(self, form):
        keep([f for f in mine() if f != form])
        self.refresh()

    def place(self):
        tree, view = self.tree(), self.view
        self.leave()
        if tree:
            view.zones(tree)

    def leave(self):
        self.screen_.zonas = None
        self.life.stop()
        self.watch.stop()
        self.close()

    # ---------- la hoja ----------
    def keyPressEvent(self, event):
        key = event.key()
        if key == Qt.Key.Key_Escape:
            self.leave()
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.place()
        elif Qt.Key.Key_1 <= key <= Qt.Key.Key_9 and key - Qt.Key.Key_1 < len(self.forms()):
            self.pick(self.forms()[key - Qt.Key.Key_1][1])
        else:
            super().keyPressEvent(event)

    def mousePressEvent(self, event):
        if not self.card.geometry().contains(event.position().toPoint()):
            self.leave()

    def resizeEvent(self, _event):
        w, h = min(1000, self.width() - 60), min(700, self.height() - 60)
        self.card.setGeometry((self.width() - w) // 2, (self.height() - h) // 2, w, h)

    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(4, 18, 28, 120))


def open_on(screen):
    from asoma import float_over
    view = screen.pages.get('workspace')
    if view is None or not view.ids() and not any(m['screen'] == screen.output_name for m in screen.hub.native.clients.values()):
        screen.toast('Zonas', 'Abre un par de aplicaciones y vuelve: aquí se reparten la pantalla.')
        return None
    w = Zonas(screen)
    try:
        float_over(w, screen.sc, 'nimbo-zonas', 1 | 2 | 4 | 8, 1)
    except (OSError, RuntimeError, AttributeError) as error:
        print('Ágora: zonas sin capa ·', str(error)[:120], flush=True)
        w.deleteLater()
        return None
    w.resize(screen.sc.geometry().size())
    w.show()
    return w
