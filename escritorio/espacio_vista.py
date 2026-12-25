"""El escritorio de Ágora: la ciudad al fondo y, encima, tus aplicaciones de verdad en marcos de vidrio.

Cada espacio enseña una aplicación o varias unidas. Unidas comparten borde: el vidrio se funde
entre ellas y de la unión cuelga una gota (ver vitral.Gota). Ninguna tapa a otra.
"""
import time
from pathlib import Path

from PyQt6.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer
from PyQt6.QtGui import QColor, QIcon, QPainter
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QMenu, QPushButton, QSizePolicy, QTabBar, QVBoxLayout, QWidget

import vitral
import vitral_ciudad as ciudad

HERE = Path(__file__).parent
SEAM = 12                       # hueco entre dos marcos unidos: con esto el vidrio se funde


def app_icon(app):
    path = HERE / 'assets/app-icons' / (app + '.desktop.png')
    if path.is_file():
        return QIcon(str(path))
    for name in (app, app.split('.')[-1], app.lower()):
        if name and QIcon.hasThemeIcon(name):
            return QIcon.fromTheme(name)
    return ciudad.icon('apps')


APP_TINT = (('chrome', '#25c0c8'), ('firefox', '#ff8038'), ('claude', ciudad.CLAUDE), ('chatgpt', ciudad.GPT), ('konsole', '#7cf0b4'), ('dolphin', '#4f9cf5'), ('steam', '#5a8df0'), ('kate', '#29a3e0'), ('code', '#29a3e0'), ('discover', '#9b6be0'), ('systemsettings', '#cfd9da'))


def tint(app):
    low = app.lower()
    return next((c for k, c in APP_TINT if k in low), ciudad.AG[sum(map(ord, low)) % 24]['col'])


class Mesa(QFrame):
    """La superficie del escritorio. Sin ventanas delante, los edificios se tocan."""

    def __init__(self, view):
        super().__init__()
        self.view, self.screen = view, view.screen
        self.setObjectName('mesa')
        self.setMouseTracking(True)
        self.press = None

    def free(self):
        return not self.view.shown()

    def spot(self, pos):
        return QPointF(self.mapTo(self.screen, pos))

    def mouseMoveEvent(self, event):
        glass, at = self.screen.glass, self.spot(event.position().toPoint())
        glass.light_to(at)
        agent = glass.agent_at(at) if self.free() else None
        if agent is not glass.hover:
            glass.set_hover(agent)
            self.setCursor(Qt.CursorShape.PointingHandCursor if agent else Qt.CursorShape.ArrowCursor)
            self.setToolTip(f"{agent['lugar']}: {agent['hace']}" if agent else '')
            self.update()

    def leaveEvent(self, _event):
        self.screen.glass.set_hover(None)
        self.update()

    def mousePressEvent(self, event):
        self.press = self.screen.glass.agent_at(self.spot(event.position().toPoint())) if self.free() else None

    def mouseReleaseEvent(self, event):
        agent, self.press = self.press, None
        if not self.free():
            return
        here = self.screen.glass.agent_at(self.spot(event.position().toPoint()))
        if agent and agent is here:
            if event.button() == Qt.MouseButton.RightButton:
                menu = QMenu(self)
                menu.addAction(f"Entrar en {agent['lugar']}", lambda: self.screen.enter_building(agent['id']))
                menu.addAction(f"Tener a {agent['n']} al lado", lambda: self.screen.open_compa(agent['id']))
                menu.exec(event.globalPosition().toPoint())
            else:
                self.screen.enter_building(agent['id'])
        elif agent is None and here is None and event.button() == Qt.MouseButton.RightButton:
            self.screen.desk_menu(event.globalPosition().toPoint())

    def paintEvent(self, _event):
        if not self.free():
            return
        glass = self.screen.glass
        if glass.cam is None:
            return
        rows = {}
        if glass.wide:
            rows = {a['id']: (a['lugar'], a['n']) for a in ciudad.AG}
        for key, text in glass.working.items():
            rows[key] = (ciudad.BY_ID[key]['lugar'], text)
        if glass.hover:
            a = glass.hover
            rows[a['id']] = (a['lugar'], a['hace'])
        if not rows:
            return
        night, off = vitral.dark(), self.mapTo(self.screen, QPoint(0, 0))
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        big, small = ciudad.font(13, 700), ciudad.font(11, 500)
        for key, (name, text) in sorted(rows.items(), key=lambda r: (glass.hover is not None and r[0] == glass.hover['id'], ciudad.BY_ID[r[0]]['y'])):
            a = ciudad.BY_ID[key]
            at = glass.to_screen(QPointF(a['x'], a['y'] + 58)) - QPointF(off)
            p.setFont(small)
            text = p.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, 250)
            wide = p.fontMetrics().horizontalAdvance(text)
            p.setFont(big)
            wide = max(wide, p.fontMetrics().horizontalAdvance(name)) + 22
            box = QRectF(min(max(4, at.x() - wide / 2), max(4, self.width() - wide - 4)), min(at.y(), self.height() - 40), wide, 36)
            p.setPen(QColor(a['col']))
            p.setBrush(QColor(8, 30, 42, 214) if night else QColor(255, 255, 255, 228))
            p.drawRoundedRect(box, 12, 12)
            p.setPen(QColor('#f6f4ee' if night else '#10262d'))
            p.drawText(box.adjusted(0, 3, 0, -16), Qt.AlignmentFlag.AlignCenter, name)
            p.setFont(small)
            p.setPen(QColor('#cfdcde' if night else '#3d565c'))
            p.drawText(box.adjusted(0, 17, 0, -2), Qt.AlignmentFlag.AlignCenter, text)


class Cabeza(QWidget):
    """Cabecera de vidrio de una aplicación real."""

    def __init__(self, view, key):
        super().__init__(view.port)
        self.view, self.key = view, key
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 2, 6, 0)
        row.setSpacing(3)
        self.icon, self.title = QLabel(), QLabel()
        self.title.setTextFormat(Qt.TextFormat.PlainText)
        self.title.setObjectName('laminaTitulo')
        self.title.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        row.addWidget(self.icon)
        row.addSpacing(4)
        row.addWidget(self.title, 1)
        self.join = vitral.small_button('Unir', self.join_menu, 'Unir con otra ventana, Claude, ChatGPT o un especialista')
        row.addWidget(self.join)
        row.addWidget(vitral.small_button('⛶', lambda: view.m.fullscreen(key), 'Pantalla completa'))
        row.addWidget(vitral.small_button('↗', lambda: view.m.detach(key), 'Sacar de Ágora: ventana suelta de Plasma'))
        row.addWidget(vitral.small_button('✕', lambda: view.m.close(key), 'Cerrar'))

    def show_meta(self, meta):
        self.icon.setPixmap(app_icon(meta.get('app', '')).pixmap(QSize(18, 18)))
        self.title.setText(meta.get('title') or meta.get('app', 'Aplicación'))
        self.title.setToolTip(meta.get('title', ''))

    def join_menu(self):
        menu = self.view.join_menu(self.key)
        menu.exec(self.join.mapToGlobal(QPoint(0, self.join.height())))


class Workspace(QWidget):
    def __init__(self, screen, manager):
        super().__init__()
        self.screen, self.m, self.compact = screen, manager, screen.compact
        self.space, self.heads, self.last_shown = manager.current.get(screen.output_name, 0), {}, None
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        self.port = Mesa(self)
        v.addWidget(self.port, 1)
        self.make_tools()
        self.update_tabs()

    # ---------- lo que va en la cabecera de la pantalla ----------
    def make_tools(self):
        self.tools = QWidget()
        r = QHBoxLayout(self.tools)
        r.setContentsMargins(0, 0, 0, 0)
        r.setSpacing(3)
        self.buttons = []
        for i in range(4):
            b = vitral.small_button(str(i + 1), lambda k=i: self.change(k), f'Espacio {i + 1}')
            b.setCheckable(True)
            b.setFixedWidth(30)
            r.addWidget(b)
            self.buttons.append(b)
        self.tabs = QTabBar()
        self.tabs.setExpanding(False)
        self.tabs.setDrawBase(False)
        self.tabs.setElideMode(Qt.TextElideMode.ElideRight)
        self.tabs.setTabsClosable(True)
        self.tabs.setUsesScrollButtons(True)
        self.tabs.setMaximumWidth(max(260, self.screen.width() - 800))
        self.tabs.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tabs.customContextMenuRequested.connect(self.tab_menu)
        self.tabs.currentChanged.connect(self.selected)
        self.tabs.tabCloseRequested.connect(self.close_client)
        r.addWidget(self.tabs)
        r.addWidget(vitral.small_button('＋', lambda: self.screen.page('apps'), 'Abrir una aplicación'))
        more = vitral.small_button('⋯', lambda: None, 'Más opciones de este espacio')
        menu = QMenu(more)
        more.setMenu(menu)
        more.setStyleSheet('QPushButton::menu-indicator{image:none;width:0;}')
        menu.addAction('Vista global de los espacios', lambda: self.screen.page('overview'))
        menu.addAction('Pantalla completa / volver', lambda: self.m.fullscreen(self.current_id()))
        menu.addAction('Sacar de Ágora', lambda: self.m.detach(self.current_id()))
        menu.addAction('Recuperar vista sin cerrar', lambda: self.m.recover_surfaces(self.screen.output_name))
        menu.addAction('Actualizar ventanas', self.m.refresh)
        r.addWidget(more)

    # ---------- qué ventanas ----------
    def slot(self):
        return self.screen.output_name + '|' + str(self.space)

    def ids(self):
        return [k for k, meta in self.m.clients.items() if meta['screen'] == self.screen.output_name and meta['space'] == self.space]

    def current_id(self):
        return self.tabs.tabData(self.tabs.currentIndex()) if self.tabs.currentIndex() >= 0 else None

    def limit(self):
        return 2 if self.compact else 3

    def shown(self):
        """Las aplicaciones que se ven ahora, de izquierda a derecha."""
        current = self.current_id()
        if not current or self.screen.city_mode:
            return []
        mine, joined = set(self.ids()), [k for k in self.m.joined.get(self.slot(), []) if k in self.m.clients]
        joined = [k for k in joined if k in mine]
        return joined[:self.limit()] if current in joined[:self.limit()] else [current]

    def join(self, key, other):
        """Pone other al lado de key y los une."""
        row = [k for k in self.m.joined.get(self.slot(), []) if k in self.ids() and k != other]
        if key not in row:
            row = [key]
        row.insert(row.index(key) + 1, other)
        if len(row) > self.limit():
            row = [k for k in row if k in (key, other)] if self.limit() == 2 else [k for k in row if k in (key, other)] + [k for k in row if k not in (key, other)][:self.limit() - 2]
        self.m.joined[self.slot()] = row
        self.m.shares.pop(self.slot(), None)
        self.show_only(other)

    def split(self, key):
        row = [k for k in self.m.joined.get(self.slot(), []) if k != key]
        self.m.joined[self.slot()] = row if len(row) > 1 else []
        self.m.shares.pop(self.slot(), None)
        self.show_only(row[0] if row else key)

    def show_only(self, key):
        self.m.selection[self.slot()] = key
        self.m.save()
        self.update_tabs()
        self.m.focus_target, self.m.intent_until = key, time.monotonic() + 1.2
        self.m.fit(self)

    def join_menu(self, key):
        menu, row = QMenu(self), self.m.joined.get(self.slot(), [])
        for other in self.ids():
            if other != key and not (other in row and key in row):
                meta = self.m.clients[other]
                menu.addAction(app_icon(meta.get('app', '')), (meta['title'] or meta['app'])[:46], lambda checked=False, k=other: self.join(key, k))
        if not menu.isEmpty():
            menu.addSeparator()
        menu.addAction(ciudad.icon('claude'), 'Claude', lambda: self.screen.open_compa('claude'))
        menu.addAction(ciudad.icon('gpt'), 'ChatGPT', lambda: self.screen.open_compa('gpt'))
        people = menu.addMenu(ciudad.icon('ciudad'), 'Un especialista')
        for a in sorted(ciudad.AG, key=lambda a: a['n']):
            people.addAction(f"{a['n']} · {a['hace']}", lambda checked=False, k=a['id']: self.screen.open_compa(k))
        if key in row and len(row) > 1:
            menu.addSeparator()
            menu.addAction('Cambiar de lado', lambda: (self.m.joined.update({self.slot(): row[::-1]}), self.show_only(key)))
            menu.addAction('Separar', lambda: self.split(key))
        return menu

    # ---------- dónde ----------
    def frames(self):
        """{clave: (marco de vidrio, hueco de la ventana)} en coordenadas de port."""
        keys = self.shown()
        if not keys:
            return {}
        share = self.m.shares.get(self.slot(), [])
        if len(share) != len(keys):
            share = [1 / len(keys)] * len(keys)
        room, dock = self.port.rect(), getattr(self.screen, 'terminal_dock', None)
        if dock and dock.isVisible():
            room.setBottom(max(80, dock.mapTo(self.screen, QPoint(0, 0)).y() - self.port.mapTo(self.screen, QPoint(0, 0)).y() - 8))
        wide, x, result = room.width() - SEAM * (len(keys) - 1), room.x(), {}
        head = 27 if self.compact else 32
        for k, key in enumerate(keys):
            w = round(wide * share[k]) if k < len(keys) - 1 else room.right() + 1 - x
            frame = QRect(x, room.y(), w, room.height())
            result[key] = (frame, frame.adjusted(8, head, -8, -8))
            x += w + SEAM
        return result

    def resize_seam(self, index, delta):
        keys = self.shown()
        share = self.m.shares.get(self.slot()) or [1 / len(keys)] * len(keys)
        if len(share) != len(keys) or index + 1 >= len(keys):
            return
        step = delta / max(1, self.port.width())
        step = max(.2 - share[index], min(share[index + 1] - .2, step))
        share[index] += step
        share[index + 1] -= step
        self.m.shares[self.slot()] = share
        self.place_heads()
        self.screen.glass_sync()
        self.settle.start() if hasattr(self, 'settle') else self._settle()

    def _settle(self):
        self.settle = QTimer(self)
        self.settle.setSingleShot(True)
        self.settle.setInterval(120)
        self.settle.timeout.connect(lambda: self.m.fit(self))
        self.settle.start()

    def place_heads(self):
        frames, high = self.frames(), 27 if self.compact else 32
        for key in [k for k in self.heads if k not in frames]:
            self.heads.pop(key).deleteLater()
        for key, (frame, _hole) in frames.items():
            head = self.heads.get(key)
            if head is None:
                head = self.heads[key] = Cabeza(self, key)
            head.show_meta(self.m.clients[key])
            head.setGeometry(frame.x(), frame.y() + 1, frame.width(), high - 2)
            head.show()
        self.port.update()

    # ---------- pestañas ----------
    def update_tabs(self):
        current = self.m.selection.get(self.slot(), self.current_id())
        self.tabs.blockSignals(True)
        while self.tabs.count():
            self.tabs.removeTab(0)
        for key in self.ids():
            meta = self.m.clients[key]
            title = meta['title'] or meta.get('app', 'Aplicación')
            idx = self.tabs.addTab(app_icon(meta.get('app', '')), title[:20 if self.compact else 28])
            self.tabs.setTabData(idx, key)
            self.tabs.setTabToolTip(idx, meta['title'])
            if key == current:
                self.tabs.setCurrentIndex(idx)
        for i, b in enumerate(self.buttons):
            count = sum(1 for m in self.m.clients.values() if m['screen'] == self.screen.output_name and m['space'] == i)
            b.setChecked(i == self.space)
            b.setText(str(i + 1) + ('•' if count else ''))
            b.setToolTip(f'Espacio {i + 1}: ' + (f'{count} abiertas' if count > 1 else 'una abierta' if count else 'libre'))
        self.tabs.blockSignals(False)
        self.tabs.setVisible(self.tabs.count() > 1)
        self.place_heads()
        self.screen.glass_sync()

    def change(self, space):
        if self.current_id():
            self.m.selection[self.slot()] = self.current_id()
        self.screen.set_city(False)
        self.space = space
        self.m.current[self.screen.output_name] = space
        self.m.save()
        self.update_tabs()
        self.m.focus_target, self.m.intent_until = self.current_id(), time.monotonic() + 1.2
        self.m.fit(self)

    def selected(self, *_):
        if self.current_id():
            self.screen.set_city(False)
            self.show_only(self.current_id())

    def tab_menu(self, pos):
        index = self.tabs.tabAt(pos)
        if index < 0:
            return
        key = self.tabs.tabData(index)
        menu = QMenu(self)
        menu.addAction('Pantalla completa / volver', lambda: self.m.fullscreen(key))
        if key != self.current_id():
            menu.addAction('Unir con la de delante', lambda: self.join(self.current_id(), key))
        move = menu.addMenu('Mover a espacio')
        for i in range(4):
            move.addAction('Espacio ' + str(i + 1), lambda _=False, n=i: self.m.move(key, self.screen.output_name, n))
        monitors = menu.addMenu('Mover a pantalla')
        for window in self.m.hub.windows:
            monitors.addAction(window.output_name, lambda _=False, name=window.output_name: self.m.move(key, name, self.space))
        menu.addSeparator()
        menu.addAction('Sacar de Ágora', lambda: self.m.detach(key))
        menu.addAction('Cerrar ventana', lambda: self.m.close(key))
        menu.exec(self.tabs.mapToGlobal(pos))

    def close_client(self, index):
        key = self.tabs.tabData(index)
        if key:
            self.m.close(key)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.place_heads()
        self.screen.glass_sync()
        QTimer.singleShot(70, lambda: self.m.fit(self))
