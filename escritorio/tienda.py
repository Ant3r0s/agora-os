#!/usr/bin/env python3
"""Tienda: encontrar programas, ver cómo quedan en Ágora antes de ponerlos, y quitarlos sin romper nada.

    tienda.py                    la portada
    tienda.py puestos            lo que tienes
    tienda.py busca PALABRAS     directamente buscando
    tienda.py appstream:ID       la ficha de ese programa (también un .flatpakref de Flathub)
"""
import sys

from PyQt6.QtCore import QAbstractListModel, QByteArray, QModelIndex, QPointF, QRectF, QSize, Qt, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import QColor, QDesktopServices, QFont, QIcon, QImage, QPainter, QPainterPath, QPen, QPixmap, QTextLayout, QTextOption
from PyQt6.QtNetwork import QNetworkAccessManager, QNetworkRequest
from PyQt6.QtWidgets import QHBoxLayout, QLineEdit, QListView, QSizePolicy, QStackedWidget, QStyle, QStyledItemDelegate, QVBoxLayout, QWidget

import casa
import tienda_motor as motor
import vitral
import vitral_ciudad as ciudad
import vitral_iconos as iconos
from actividad import Actividad
from archivos_piezas import behind
from casa import button, label
from piezas_vida import Rio, empty
from vitral_piezas import Placa, column, ink, plate, shards, soft

APP, SEA, GOLD, GREEN, CORAL = 'org.nimbo.Tienda', '#25c0c8', '#f5b21d', '#1fbf83', '#ff8f6b'
FROM = {'sistema': 'Del sistema', 'flathub': 'Flathub, aislado'}
ABOUT = {'sistema': 'Se actualiza con el resto del equipo y ocupa menos.', 'flathub': 'Va en su propia burbuja, con sus piezas aparte. Ocupa más, y solo toca lo que se le permite.'}


class Rejilla(QAbstractListModel):
    def __init__(self):
        super().__init__()
        self.rows = []

    def rowCount(self, _parent=QModelIndex()):
        return len(self.rows)

    def data(self, at, role=Qt.ItemDataRole.DisplayRole):
        r = self.rows[at.row()] if 0 <= at.row() < len(self.rows) else None
        if r is None:
            return None
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.AccessibleTextRole):
            return f"{r['nombre']}. {r['dice']}{'. Lo tienes puesto' if r['puesto'] else ''}"
        return r if role == Qt.ItemDataRole.UserRole else None

    def put(self, rows):
        self.beginResetModel()
        self.rows = rows
        self.endResetModel()


class Talla(QTimer):
    """Los iconos se tallan de uno en uno, solo los que se ven y sin parar la ventana."""
    done = pyqtSignal()

    def __init__(self, parent):
        super().__init__(parent, interval=12)
        self.queue, self.plain = {}, {}
        self.timeout.connect(self.carve)

    def icon(self, r):
        app = r['app']
        if r.get('terminal'):
            return ciudad.icon('terminal')
        if iconos.ready(app):
            return iconos.app_icon(app)
        if not r['icono']:
            return iconos.app_icon(app) if r['puesto'] else ciudad.icon('apps')
        self.queue[app] = r
        if not self.isActive():
            self.start()
        if app not in self.plain:
            self.plain[app] = QIcon(QPixmap(r['icono']))
        return self.plain[app]

    def carve(self):
        if not self.queue:
            return self.stop()
        app, _r = self.queue.popitem()                   # lo último pedido es lo que se está mirando
        iconos.app_icon(app, self.plain.pop(app, QIcon()))
        return self.done.emit()


class Pincel(QStyledItemDelegate):
    def __init__(self, parent, carver):
        super().__init__(parent)
        self.carver, self.size = carver, QSize(260, 92)

    def sizeHint(self, _o, _i):
        return self.size

    def paint(self, p, option, at):
        r = at.data(Qt.ItemDataRole.UserRole)
        if not r:
            return
        p.save()
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        box = QRectF(option.rect).adjusted(5, 5, -5, -5)
        hot = bool(option.state & (QStyle.StateFlag.State_MouseOver | QStyle.StateFlag.State_HasFocus))
        color = iconos.main_color(r['app']) if not r.get('terminal') and iconos.ready(r['app']) else SEA
        plate(p, box, color, sum(map(ord, r['id'])) % 97, .75, hot, 14)
        self.carver.icon(r).paint(p, int(box.x()) + 13, int(box.center().y()) - 24, 48, 48)
        x, wide = box.x() + 73, box.width() - 85
        f = QFont(option.font)
        f.setPixelSize(14)
        f.setWeight(QFont.Weight.DemiBold)
        p.setFont(f)
        p.setPen(ink())
        p.drawText(QRectF(x, box.y() + 11, wide - (18 if r['puesto'] else 0), 20), Qt.AlignmentFlag.AlignVCenter, p.fontMetrics().elidedText(r['nombre'], Qt.TextElideMode.ElideRight, int(wide - (20 if r['puesto'] else 0))))
        if r['puesto']:                                  # ya lo tienes: una esquirla verde
            c = QPointF(box.right() - 16, box.y() + 21)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(GREEN))
            p.drawEllipse(c, 8, 8)
            p.setPen(QPen(QColor('white'), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.drawPolyline([c + QPointF(-3.4, .2), c + QPointF(-.8, 2.8), c + QPointF(3.6, -2.6)])
        f.setPixelSize(12)
        f.setWeight(QFont.Weight.Normal)
        p.setPen(soft())
        lay = QTextLayout(r['dice'], f)
        lay.setTextOption(QTextOption(Qt.AlignmentFlag.AlignLeft))
        lay.beginLayout()
        for k in range(2):
            line = lay.createLine()
            if not line.isValid():
                break
            line.setLineWidth(wide)
            text = r['dice'][line.textStart():] if k else r['dice'][line.textStart():line.textStart() + line.textLength()]
            p.setFont(f)
            p.drawText(QRectF(x, box.y() + 33 + 17 * k, wide, 17), Qt.AlignmentFlag.AlignVCenter, p.fontMetrics().elidedText(text.strip(), Qt.TextElideMode.ElideRight, int(wide)))
        lay.endLayout()
        p.restore()


class Vista(QListView):
    opened = pyqtSignal(object)

    def __init__(self, carver):
        super().__init__()
        self.grid = Rejilla()
        self.setModel(self.grid)
        self.brush = Pincel(self, carver)
        self.setItemDelegate(self.brush)
        self.setViewMode(QListView.ViewMode.IconMode)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setMovement(QListView.Movement.Static)
        self.setUniformItemSizes(True)
        self.setMouseTracking(True)
        self.setFrameShape(QListView.Shape.NoFrame)
        self.setStyleSheet('QListView{background:transparent;border:0}')
        self.setVerticalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setAccessibleName('Programas')
        self.clicked.connect(lambda at: self.opened.emit(self.grid.rows[at.row()]))
        self.activated.connect(lambda at: QTimer.singleShot(0, lambda k=at.row(): k < len(self.grid.rows) and self.opened.emit(self.grid.rows[k])) if not self.underMouse() else None)
        carver.done.connect(self.viewport().update)

    def resizeEvent(self, event):
        wide = self.viewport().width() - 2
        n = max(1, wide // 250)
        self.brush.size = QSize(wide // n, 92)
        self.setGridSize(self.brush.size)
        super().resizeEvent(event)


class Escaparate(QWidget):
    """El programa, ya dentro de Ágora: su foto en una ventana de vidrio, con el icono que tendrá."""

    def __init__(self, row, carver):
        super().__init__()
        self.row, self.carver, self.shots, self.k = row, carver, [], 0
        self.setMinimumHeight(330)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName('Cómo se ve en Ágora. Pulsa para la siguiente foto')
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        carver.done.connect(self.update)

    def add(self, pix):
        self.shots.append(pix)
        self.update()

    def step(self, way=1):
        if self.shots:
            self.k = (self.k + way) % len(self.shots)
            self.update()

    def mousePressEvent(self, event):
        self.step(-1 if event.position().x() < self.width() * .3 else 1)

    def keyPressEvent(self, event):
        way = {Qt.Key.Key_Left: -1, Qt.Key.Key_Right: 1, Qt.Key.Key_Space: 1}.get(event.key())
        return self.step(way) if way else super().keyPressEvent(event)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        r, night = QRectF(self.rect()).adjusted(1, 1, -1, -1), vitral.dark()
        color = QColor(iconos.main_color(self.row['app']) if iconos.ready(self.row['app']) else SEA)
        edge = QPainterPath()
        edge.addRoundedRect(r, 18, 18)
        p.setClipPath(edge)
        back = QColor(color)
        back = back.darker(330) if night else back.lighter(150)
        p.fillRect(r, back)
        for k, seed in enumerate((7, 31, 58)):           # la vidriera de detrás
            shards(p, QRectF(r.x() + r.width() * k / 3, r.y(), r.width() / 3, r.height()), color.name(), seed, 1.0)
        shot = self.shots[self.k % len(self.shots)] if self.shots else None
        high = r.height() - 62
        wide = min(r.width() - 60, high * (shot.width() / max(1, shot.height()) if shot else 1.62))
        high = wide / (shot.width() / max(1, shot.height())) if shot else high
        box = QRectF(r.center().x() - wide / 2, r.y() + 18 + (r.height() - 62 - high) / 2, wide, high + 26)
        frame = QPainterPath()
        frame.addRoundedRect(box.adjusted(-6, 0, 6, 6), 13, 13)
        tint = QColor(color).lighter(115)
        tint.setAlpha(150 if night else 175)
        p.fillPath(frame, tint)
        p.setPen(QPen(QColor(255, 255, 255, 150), 1.2))
        p.drawPath(frame)
        self.carver.icon(self.row).paint(p, int(box.x()) + 4, int(box.y()) + 4, 18, 18)
        p.setPen(QColor('#ffffff') if night or color.lightnessF() < .5 else QColor('#10262d'))
        p.setFont(ciudad.font(12, 650))
        p.drawText(QRectF(box.x() + 28, box.y(), box.width() - 110, 26), Qt.AlignmentFlag.AlignVCenter, p.fontMetrics().elidedText(self.row['nombre'], Qt.TextElideMode.ElideRight, int(box.width() - 120)))
        p.drawText(QRectF(box.x(), box.y(), box.width() - 6, 26), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, '–   ⛶   ✕')
        inside = QRectF(box.x(), box.y() + 26, wide, high)
        hole = QPainterPath()
        hole.addRoundedRect(inside, 9, 9)
        p.save()
        p.setClipPath(hole, Qt.ClipOperation.IntersectClip)
        if shot:
            p.drawPixmap(inside, shot, QRectF(shot.rect()))
        else:                                            # sin foto: el icono, en grande
            p.fillRect(inside, QColor('#12313f') if night else QColor('#f4faf8'))
            self.carver.icon(self.row).paint(p, int(inside.center().x()) - 48, int(inside.center().y()) - 48, 96, 96)
        p.restore()
        if len(self.shots) > 1:
            p.setPen(Qt.PenStyle.NoPen)
            for k in range(len(self.shots)):
                p.setBrush(QColor(255, 255, 255, 235 if k == self.k else 100))
                p.drawEllipse(QPointF(r.center().x() + (k - (len(self.shots) - 1) / 2) * 14, r.bottom() - 9), 3.4, 3.4)


class Ficha(QWidget):
    def __init__(self, window, row):
        super().__init__()
        self.window_, self.row, self.origin, self.plan, self.out = window, row, row['puesto'] or next(k for k in ('sistema', 'flathub') if k in row['de']), None, None
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 8, 12)
        box.setSpacing(14)
        head = QHBoxLayout()
        head.setSpacing(16)
        self.face = label()
        self.face.setFixedSize(84, 84)
        head.addWidget(self.face)
        names = QVBoxLayout()
        names.setSpacing(2)
        names.addStretch()
        names.addWidget(label(row['nombre'], 'habitatGreeting', True))
        self.maker = label(row['dice'], 'muted', True)
        names.addWidget(self.maker)
        names.addStretch()
        head.addLayout(names, 1)
        box.addLayout(head)
        self.acts = QWidget()
        self.flow = Rio(self.acts, 8)
        box.addWidget(self.acts)
        self.note = label('', 'muted', True)
        box.addWidget(self.note)
        self.show_ = None
        if not row.get('terminal'):
            self.show_ = Escaparate(row, window.carver)
            box.addWidget(self.show_)
        self.text = label('', '', True)
        self.text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        box.addWidget(self.text)
        self.facts = Placa('Antes de ponerlo', SEA, 11)
        self.lines = QVBoxLayout()
        self.lines.setSpacing(6)
        self.facts.box.addLayout(self.lines)
        box.addWidget(self.facts)
        box.addStretch()
        window.carver.done.connect(self.paint_face)
        self.paint_face()
        self.look()

    def paint_face(self):
        self.face.setPixmap(self.window_.carver.icon(self.row).pixmap(QSize(84, 84), self.devicePixelRatioF()))

    def look(self):
        """Lee la ficha y ensaya, por detrás."""
        row, origin, cat = self.row, self.origin, self.window_.cat
        self.plan = self.out = None

        def both():
            card = cat.card(row, origin)
            try:
                return card, motor.plan_out(row) if row['puesto'] else motor.plan(row, origin)
            except motor.No as error:
                return card, error

        def came(got):
            if isinstance(got, Exception) or not casa.alive(self) or origin != self.origin:
                return
            card, self.plan = got
            self.text.setText(card['texto'])
            if card['autor']:
                self.maker.setText(self.row['dice'] + '\nDe ' + card['autor'])
            self.tell_facts(card)
            self.sync()
            if self.show_ and not self.show_.shots:
                self.window_.fetch(card['fotos'], self.show_)
        self.sync()
        behind(self, both, came, 'ficha', 2)

    def tell_facts(self, card):
        empty(self.lines)
        plan, rows = self.plan if isinstance(self.plan, dict) else {}, []
        mates = sorted({r['nombre'] for r in self.window_.cat.rows if r is not self.row and self.row['de'].get('sistema') and r['de'].get('sistema') == self.row['de'].get('sistema')})
        if self.row['puesto']:
            self.facts.name.setText('Si lo quitas')
            if isinstance(self.plan, motor.No):
                rows.append(str(self.plan))
            else:
                rows += ['Ágora se apoya en él para alguna cosa: eso dejará de funcionar.' if plan.get('usa') else '', f"Libera {motor.size(plan['libera'])}." if plan.get('libera') else '', f"Se va también: {', '.join(mates[:6])}." if mates and self.row['puesto'] == 'sistema' else '',
                         f"Con él se van {len(plan['con'])} piezas que ya no usa nadie." if plan.get('con') else '', 'Tus documentos y tu configuración se quedan.']
        else:
            self.facts.name.setText('Antes de ponerlo')
            rows += [ABOUT[self.origin], f"Trae consigo {len(plan['con'])} piezas más." if len(plan.get('con', ())) > 1 else '', 'Es el primero de los suyos: bajará además su base común, que suele pasar de 500 MB y luego sirve para otros.' if plan.get('base') else '',
                     'Podrá usar ' + (', '.join(plan['puede'][:-1]) + ' y ' + plan['puede'][-1] if len(plan['puede']) > 1 else plan['puede'][0]) + '.' if plan.get('puede') else '',
                     'Se usa escribiendo en la terminal: no tiene ventana ni sale en el menú.' if self.row.get('terminal') else 'Entra en el menú con ese icono y su ventana lleva el marco de vidrio. Por dentro conserva su propio aspecto.',
                     'Antes de poner nada se guarda un punto al que volver.' if self.origin == 'sistema' else '']
        rows.append(card['licencia'] and card['licencia'] + '.')
        for text in rows:
            if text:
                self.lines.addWidget(label(text, '', True))
        if card['web'].startswith(('https://', 'http://')):
            self.lines.addWidget(button('Su página web', lambda u=card['web']: QDesktopServices.openUrl(QUrl(u))), 0, Qt.AlignmentFlag.AlignLeft)

    def sync(self):
        """Los botones que tocan ahora."""
        empty(self.flow)
        row, work, w = self.row, self.window_.shell.work, self.window_
        mine = work.job and work.job['row']['id'] == row['id'] or any(j['row']['id'] == row['id'] for j in work.queue)
        note = ''
        if mine:
            now = work.job and work.job['row']['id'] == row['id']
            part = f" · {work.part * 100:.0f} %" if now and work.part else ''
            b = button((work.what if now else 'En cola') + part, lambda: None, '', 'primary')
            b.setEnabled(False)
            self.flow.addWidget(b)
            note = 'Puedes seguir con lo tuyo: no se corta aunque cierres esta ventana.'
        elif row['puesto']:
            if not row.get('terminal'):
                self.flow.addWidget(button('Abrir', lambda: w.shell.launch(row), '', 'primary'))
                self.flow.addWidget(button('Poner en la barra', lambda: w.shell.pin(row)))
            else:
                self.flow.addWidget(button('Abrir la terminal', lambda: casa.hub_call('Utensilio', 'abre:terminal'), '', 'primary'))
            go = button('Quitar…', self.take_out)
            go.setEnabled(isinstance(self.plan, dict))
            self.flow.addWidget(go)
            note = str(self.plan) if isinstance(self.plan, motor.No) else ''
        else:
            stop = isinstance(self.plan, motor.No)
            if stop and self.plan.go == 'actualizar':
                self.flow.addWidget(button('Poner el sistema al día', lambda: casa.hub_call('Ir', 'pagina:control'), '', 'primary'))
            else:
                text = 'Instalar' + (f" · {motor.size(self.plan['baja'])}" if isinstance(self.plan, dict) else '')
                go = button(text, lambda: self.window_.shell.work.add(row, self.origin, True), '', 'primary')
                go.setEnabled(isinstance(self.plan, dict))
                self.flow.addWidget(go)
            note = str(self.plan) if stop else '' if self.plan else 'Mirando qué necesita…'
            if len(row['de']) > 1:
                for key in ('sistema', 'flathub'):
                    b = button(FROM[key], lambda k=key: self.turn(k), ABOUT[key], 'mini', True)
                    b.setChecked(key == self.origin)
                    self.flow.addWidget(b)
        self.note.setText(note)
        self.note.setVisible(bool(note))
        self.acts.updateGeometry()

    def turn(self, origin):
        self.origin = origin
        self.look()

    def take_out(self):
        plan = self.plan
        more = f"Con él se van {len(plan['con'])} piezas que ya no usa nadie. " if plan['con'] else ''
        more += 'Ágora se apoya en él para alguna cosa, que dejará de funcionar. ' if plan.get('usa') else ''
        if casa.ask(self.window_, f"¿Quitar «{self.row['nombre']}»?", more + 'Tus documentos se quedan, y puedes volver a ponerlo cuando quieras.', buttons=(('no', 'Dejarlo', ''), ('si', 'Quitarlo', 'primary'))) == 'si':
            self.window_.shell.work.add(self.row, self.row['puesto'], False)


class Ventana(casa.Ventana):
    least = (430, 420)

    def __init__(self, shell):
        super().__init__(shell, 'Tienda', (1100, 740))
        self.cat, self.part, self.small, self.card, self.turn, self.from_ = shell.cat, 'portada', None, None, 0, 0
        self.carver, self.net = Talla(self), QNetworkAccessManager(self)
        self.net.setTransferTimeout(20000)
        self.carver.done.connect(self.update)
        whole = QHBoxLayout(self)
        whole.setContentsMargins(18, 16, 14, 14)
        whole.setSpacing(18)
        self.side = QWidget()
        self.side.setFixedWidth(196)
        left = QVBoxLayout(self.side)
        left.setContentsMargins(0, 0, 0, 0)
        left.setSpacing(3)
        self.tabs = {}
        for key, name, icon in (('portada', 'Portada', 'tienda'), *((s[0], s[1], s[2]) for s in motor.SHELVES), ('puestos', 'Lo que tienes', 'apps')):
            b = self.tabs[key] = button(name, lambda k=key: self.go(k), '', 'mini', True)
            b.setIcon(ciudad.icon(icon))
            b.setIconSize(QSize(24, 24))
            b.setStyleSheet('text-align:left;padding:7px 10px;font-size:13px;')
            left.addWidget(b)
        left.addStretch()
        whole.addWidget(self.side)
        right = QVBoxLayout()
        right.setSpacing(10)
        whole.addLayout(right, 1)
        top = QHBoxLayout()
        self.back = button('‹ Volver', self.leave)
        top.addWidget(self.back)
        self.find = QLineEdit()
        self.find.setPlaceholderText('Qué necesitas: «editar vídeo», «ajedrez», «Spotify»…')
        self.find.setAccessibleName('Buscar programas')
        self.find.setClearButtonEnabled(True)
        self.find.setMinimumHeight(38)
        top.addWidget(self.find, 1)
        from ajustes import choice
        self.pick = choice([(k, b.text()) for k, b in self.tabs.items()], 'portada', self.go)
        self.pick.setAccessibleName('Apartado')
        self.pick.setFixedWidth(150)
        top.addWidget(self.pick)
        right.addLayout(top)
        self.name = label('', 'laminaTitulo')
        self.hint = label('', 'muted', True)
        self.flats = button('', self.freshen)
        self.flats.hide()
        line = QHBoxLayout()
        line.addWidget(self.name)
        line.addWidget(self.hint, 1)
        line.addWidget(self.flats)
        right.addLayout(line)
        self.pages = QStackedWidget()
        self.view = Vista(self.carver)
        self.view.opened.connect(self.open_card)
        self.pages.addWidget(self.view)
        self.area, self.room = column((0, 0, 0, 0), 0)
        self.pages.addWidget(self.area)
        right.addWidget(self.pages, 1)
        self.wait = QTimer(self, singleShot=True, interval=220)
        self.wait.timeout.connect(self.search)
        self.find.textChanged.connect(lambda _t: self.wait.start())
        self.find.returnPressed.connect(self.first)
        self.keys([('Ctrl+F', self.find.setFocus), ('Ctrl+W', self.close), (['Esc', 'Alt+Left'], self.escape), ('F5', self.reload)])
        shell.work.changed.connect(self.sync)
        self.go('portada')

    # ---------- lo que se ve ----------
    def resizeEvent(self, event):
        super().resizeEvent(event)
        small = self.width() < 720
        if small != self.small:
            self.small = small
            self.side.setVisible(not small)
            self.pick.setVisible(small)

    def state(self):
        return {'abre': ['appstream:' + self.card.row['id']] if self.card else [self.part] if self.part != 'busca' else ['busca', self.find.text()]}

    def on_view(self):
        rows = [f"{r['nombre']}: {r['dice']}{' (puesto)' if r['puesto'] else ''}" for r in self.view.grid.rows[:40]]
        return {'que': 'La tienda de programas', 'texto': f"{self.card.row['nombre']}\n{self.card.text.text()}" if self.card else '\n'.join(rows)}

    def go(self, key):
        self.part = key
        self.find.blockSignals(True)
        self.find.clear()
        self.find.blockSignals(False)
        self.close_card()
        for k, b in self.tabs.items():
            b.setChecked(k == key)
        self.pick.setCurrentIndex(list(self.tabs).index(key))
        if not self.cat.rows:
            self.title('Abriendo la tienda…', '')
            return
        if key == 'portada':
            self.title('Para empezar', 'Conocidos y que funcionan bien aquí')
            self.fill(self.cat.picks())
        elif key == 'puestos':
            rows = self.cat.installed()
            self.title('Lo que tienes', f'{len(rows)} programas')
            self.fill(rows)
            behind(self, motor.fresh_flats, lambda n: self.part == 'puestos' and isinstance(n, int) and n and (self.flats.setText('Poner al día 1 de Flathub' if n == 1 else f'Poner al día {n} de Flathub'), self.flats.show()), 'ficha', 2)
        else:
            rows = self.cat.shelf(key)
            self.title(next(s[1] for s in motor.SHELVES if s[0] == key), f'{len(rows)} programas')
            self.fill(rows)

    def title(self, name, hint):
        self.name.setText(name)
        self.hint.setText(hint)
        self.flats.hide()

    def fill(self, rows):
        self.view.grid.put(rows)
        self.view.scrollToTop()

    def search(self):
        text = self.find.text().strip()
        if not self.cat.rows:
            return None
        if not text:
            return self.go('portada' if self.part == 'busca' else self.part)
        self.part = 'busca'
        self.close_card()
        for b in self.tabs.values():
            b.setChecked(False)
        self.turn += 1
        turn = self.turn

        def came(rows):
            if turn != self.turn or isinstance(rows, Exception):
                return
            self.title(f'«{text}»', 'No sale nada con esas palabras. Prueba con otra más corta.' if not rows else '1 programa' if len(rows) == 1 else f'{len(rows)} programas')
            self.fill(rows)
            if len(text) > 1:                            # después, sin hacer esperar: lo que se usa desde la terminal
                behind(self, lambda: self.cat.tools(text), more, 'busca', 2)

        def more(rows):
            if turn == self.turn and isinstance(rows, list) and rows:
                had = [r for r in self.view.grid.rows if not r.get('terminal')]
                spot = self.view.verticalScrollBar().value()
                self.view.grid.put(had + rows)
                self.view.verticalScrollBar().setValue(spot)
                self.hint.setText(('' if not had else '1 programa y ' if len(had) == 1 else f'{len(had)} programas y ') + ('1 herramienta' if len(rows) == 1 else f'{len(rows)} herramientas') + ' para la terminal')
        return behind(self, lambda: self.cat.search(text), came, 'busca', 2)

    def first(self):
        self.wait.stop()
        self.search()

    def open_card(self, row):
        self.close_card()
        self.card = Ficha(self, row)
        self.room.addWidget(self.card)
        self.area.verticalScrollBar().setValue(0)
        self.pages.setCurrentIndex(1)
        self.back.show()
        for w in (self.name, self.hint, self.flats):
            w.hide()

    def close_card(self):
        self.back.hide()
        if self.card:
            empty(self.room)
            self.card = None
        self.pages.setCurrentIndex(0)
        self.name.show()
        self.hint.show()

    def leave(self):
        self.close_card()
        self.view.setFocus()

    def escape(self):
        if self.card:
            self.leave()
        elif self.find.text():
            self.find.clear()
        else:
            self.close()

    def reload(self):
        behind(self, self.cat.refresh, lambda _v: self.sync(), 'busca', 2)

    def loaded(self):
        self.go(self.part if self.part != 'busca' else 'portada')

    def sync(self):
        """Ha cambiado algo de lo que se está poniendo o quitando."""
        if self.card:
            self.card.sync()
        elif self.part == 'puestos' and not self.shell.work.job:
            self.go('puestos')
        self.view.viewport().update()

    def after(self, row):
        if self.card and self.card.row['id'] == row['id']:
            self.card.look()

    def freshen(self):
        self.flats.hide()
        self.shell.work.add({'id': '', 'app': '', 'nombre': 'los programas de Flathub', 'de': {}, 'puesto': 'flathub'}, 'flathub', True)

    # ---------- fotos ----------
    def fetch(self, urls, show):
        for url in urls:
            ask = QNetworkRequest(QUrl(url))
            ask.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute, QNetworkRequest.RedirectPolicy.NoLessSafeRedirectPolicy)
            ask.setRawHeader(QByteArray(b'User-Agent'), QByteArray(b'Mozilla/5.0'))
            got = self.net.get(ask)
            got.downloadProgress.connect(lambda n, _t, g=got: g.abort() if n > 15_000_000 else None)
            got.finished.connect(lambda g=got: self.came(g, show))

    def came(self, got, show):
        if got.error() == got.NetworkError.NoError and casa.alive(show):
            image = QImage.fromData(got.readAll())
            if not image.isNull():
                show.add(QPixmap.fromImage(image.scaled(1280, 800, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation) if image.width() > 1280 else image))
        got.deleteLater()


class Obra(casa.QObject):
    """Lo que se está poniendo o quitando, de uno en uno."""
    changed, moved = pyqtSignal(), pyqtSignal(float, str)

    def __init__(self, shell):
        super().__init__()
        self.shell, self.job, self.queue, self.part, self.what, self.live = shell, None, [], 0.0, '', None
        self.moved.connect(self.move)

    def add(self, row, origin, on):
        if self.job and self.job['row']['id'] == row['id'] or any(j['row']['id'] == row['id'] for j in self.queue):
            return
        self.queue.append({'row': row, 'de': origin, 'pone': on})
        if self.job is None:
            self.next()
        self.changed.emit()

    def move(self, part, what):
        self.part, self.what = part, what
        if self.live:
            self.live.va(parte=part or None, detalle=what)
        self.changed.emit()

    def next(self):
        self.job = job = self.queue.pop(0) if self.queue else None
        self.part, self.what = 0.0, 'Preparándolo'
        if job is None:
            return
        row, on, tell = job['row'], job['pone'], lambda part, what: self.moved.emit(float(part), what)
        self.live = Actividad(APP, ('Instalando ' if on else 'Quitando ') + row['nombre'], parent=self, color=GREEN if on else CORAL)
        self.live.va(detalle='Esperando tu permiso')

        def work():
            if not row['id']:
                return motor.run_flat([], False, tell)
            return motor.install(row, job['de'], tell) if on else motor.remove(row, tell)

        def came(got):
            bad = isinstance(got, Exception)
            self.live.acaba(not bad, str(got) if isinstance(got, motor.No) else 'No ha podido ser.' if bad else None)
            self.live, self.job = None, None
            if bad and not isinstance(got, motor.No):
                print('Tienda:', repr(got), file=sys.stderr, flush=True)
            behind(None, self.shell.cat.refresh, lambda _v: self.told(job, got, bad), 'busca', 2)
        behind(None, work, came, 'obra', 1)

    def told(self, job, got, bad):
        row, on = job['row'], job['pone']
        if not bad and row['id']:
            if on and got:
                row['app'] = got                         # el nombre de su lanzador manda para el icono y para abrirlo
            casa.hub_call('Estrena', row['app'])
        for w in list(self.shell.windows):
            if bad:
                w.say(str(got) if isinstance(got, motor.No) else 'No ha podido ser. No ha cambiado nada.', seconds=12)
            elif not row['id']:
                w.say('Los programas de Flathub están al día.')
            elif on:
                w.say(f"«{row['nombre']}» ya está puesto.", 'Abrir' if got else '', lambda: self.shell.launch(row))
            else:
                w.say(f"«{row['nombre']}» ya no está.")
            w.after(row)
        self.next()
        self.changed.emit()
        if not self.shell.windows and self.job is None:
            self.shell.app.quit()


class Programa(casa.Programa):
    app_id, key, name = APP, 'tienda', 'Tienda'

    def __init__(self, app):
        super().__init__(app)
        self.cat, self.work, self.first = motor.Catalogo(), Obra(self), []
        behind(None, self.cat.load, self.ready, 'busca', 2)

    @property
    def stays(self):
        return self.work.job is not None                 # con algo a medias no se va aunque cierres la ventana

    def ready(self, got):
        if isinstance(got, Exception):
            print('Tienda:', repr(got), file=sys.stderr, flush=True)
            for w in self.windows:
                w.title('No he podido abrir el catálogo', 'Pon el sistema al día y vuelve a entrar.')
            return
        for w in self.windows:
            w.loaded()
        what, self.first = self.first, []
        if what:
            self.open(what)

    def open(self, what=()):
        w = self.windows[0] if self.windows else self.add(Ventana(self))
        what = list(what or ())
        if what and not self.cat.rows:
            self.first = what
        elif what[:1] == ['busca']:
            w.find.setText(' '.join(what[1:]))
        elif what and what[0] in w.tabs:
            w.go(what[0])
        elif what:
            row = motor.asked(what[0], self.cat)
            w.open_card(row) if row else w.say('Ese programa no está aquí. Búscalo por su nombre.')
        w.activateWindow()
        return w

    def launch(self, row):
        name = motor.launcher(row, row['puesto']) if row['puesto'] else ''
        if name:
            casa.run(['gtk-launch', name])

    def pin(self, row):
        name = motor.launcher(row, row['puesto'])
        if name and casa.hub_call('Anclar', name):
            for w in self.windows:
                w.say(f"«{row['nombre']}» está en la barra.")


if __name__ == '__main__':
    sys.exit(casa.start(Programa))
