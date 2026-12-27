"""La Fortaleza (antes modo Legacy): el centro de operaciones. Panel de tu máquina, campo de tiro, herramientas, auditorías y objetivos."""
import math
import time

from PyQt6.QtCore import Qt, QTimer, QPointF, QRectF, QProcess, QProcessEnvironment
from PyQt6.QtGui import QColor, QFont, QGuiApplication, QPainter, QPen, QPolygonF
from PyQt6.QtWidgets import (QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                             QMenu, QMessageBox, QPlainTextEdit, QScrollArea, QStackedWidget, QVBoxLayout, QWidget)

import nimbo_seguridad as seg
import nimbo_simulacro as sim
import nimbo_campana as camp
import nimbo_retos as retos
import nimbo_chuleta as chuleta
import nimbo_diccionarios as dicc
from conversacion import button
from extras import text
from utilidades_vista import fill
from PyQt6.QtWidgets import QTableWidget, QHeaderView, QGridLayout as _Grid, QInputDialog

RED = '#6f93ff'   # el azul de la Fortaleza; los fallos de verdad van en FAIL
FAIL = '#ff5a5a'
ERRORS = (OSError, ValueError, RuntimeError)
BADGE = {'mia': ('TUYO', '#1f8f7e'), 'lab': ('LAB', '#c23b4a'), 'autor-scan': ('SOLO ESCANEO', '#c9822b'),
         'autor-full': ('AUTORIZADO', '#2f7d5b'), 'propia': ('TUYO', '#1f8f7e'), 'desconocido': ('FUERA', '#8a2b2b')}


def table(*heads, wide=1):
    t = QTableWidget(0, len(heads))
    t.setHorizontalHeaderLabels(heads)
    t.verticalHeader().hide()
    t.setShowGrid(False)
    t.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    t.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    t.horizontalHeader().setSectionResizeMode(wide, QHeaderView.ResizeMode.Stretch)
    t.horizontalHeader().setHighlightSections(False)
    return t


def head(words, size=16, color='#e7edf3'):
    label = QLabel(words)
    label.setStyleSheet(f'font-size:{size}px;font-weight:bold;color:{color};')
    return label


def mono(widget):
    widget.setObjectName('mono')
    return widget


def copybox(screen, label, command):
    """Una fila con una orden y un botón para copiarla (las que piden sudo)."""
    row = QFrame()
    row.setObjectName('card')
    lay = QHBoxLayout(row)
    lay.setContentsMargins(12, 7, 10, 7)
    body = QVBoxLayout()
    body.setSpacing(1)
    body.addWidget(text(label, 'muted'))
    field = QLineEdit(command)
    field.setReadOnly(True)
    mono(field)
    body.addWidget(field)
    lay.addLayout(body, 1)

    def copy():
        QGuiApplication.clipboard().setText(command)
        screen.toast('Fortaleza', 'Copiado. Pégalo en la Terminal.')
    lay.addWidget(button('Copiar', copy))
    return row


class Radar(QWidget):
    """Un mapa sencillo de tu red: tú en el centro, la puerta de enlace y los vecinos alrededor."""

    def __init__(self, pick):
        super().__init__()
        self.pick, self.nodes, self.center, self.gw = pick, [], 'este PC', ''
        self.setMinimumHeight(230)

    def set(self, center, gw, nodes):
        self.center, self.gw, self.nodes = center, gw, nodes[:16]
        self.update()

    def mousePressEvent(self, event):
        for x, y, ip, _ in getattr(self, 'spots', []):
            if (event.position().x() - x) ** 2 + (event.position().y() - y) ** 2 < 220:
                self.pick(ip)
                return

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        cx, cy, rad = w / 2, h / 2, min(w, h) / 2 - 26
        night_glass(p, w, h)
        for i in range(1, 4):
            p.setPen(QPen(QColor(90, 120, 140, 70), 1))
            p.drawEllipse(QPointF(cx, cy), rad * i / 3, rad * i / 3)
        p.setPen(QPen(QColor(40, 62, 120, 120), 1))
        for a in range(0, 360, 30):
            p.drawLine(QPointF(cx, cy), QPointF(cx + math.cos(math.radians(a)) * rad, cy + math.sin(math.radians(a)) * rad))
        sweep = (time.time() * 1.2) % (2 * math.pi)
        p.setPen(QPen(QColor(90, 136, 255, 150), 2))
        p.drawLine(QPointF(cx, cy), QPointF(cx + math.cos(sweep) * rad, cy + math.sin(sweep) * rad))
        self.spots = []
        n = max(1, len(self.nodes))
        for i, (ip, mac, name) in enumerate(self.nodes):
            a = i / n * 2 * math.pi - math.pi / 2
            x, y = cx + math.cos(a) * rad * .82, cy + math.sin(a) * rad * .82
            is_gw = ip == self.gw
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor('#c9822b' if is_gw else '#4f9fe0'))
            p.drawEllipse(QPointF(x, y), 7, 7)
            p.setPen(QColor('#9fb0bf'))
            p.setFont(QFont('Noto Sans', 7))
            p.drawText(QPointF(x + 10, y + 3), ip + (' · router' if is_gw else (' · ' + name if name else '')))
            self.spots.append((x, y, ip, mac))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(RED))
        p.drawEllipse(QPointF(cx, cy), 11, 11)
        p.setPen(QColor('#d0ddff'))
        p.setFont(QFont('Noto Sans', 8, QFont.Weight.Bold))
        p.drawText(QPointF(cx + 14, cy + 4), self.center)


def night_glass(p, w, h):
    """Una lámina con el fondo oscuro también de día: lo que se dibuja encima es luz."""
    from vitral_piezas import plate
    plate(p, QRectF(.7, .7, w - 1.4, h - 1.4), '#4f7fd6', 41, .9)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(8, 32, 48, 175))
    p.drawRoundedRect(QRectF(6, 6, w - 12, h - 12), 11, 11)


class SandboxCanvas(QWidget):
    """El sandbox dinámico: dibuja en vivo lo que hace la herramienta real contra el objetivo."""

    def __init__(self):
        super().__init__()
        self.setMinimumHeight(230)
        self.style_name, self.walk, self.flags, self.soldiers, self.hits, self.flash, self.flash_at = 'pulso', 0., [], [], 0, '', 0.
        self.timer = QTimer(self)
        self.timer.setInterval(45)
        self.timer.timeout.connect(self._tick)
        self.timer.start()

    def set_style(self, style):
        self.style_name = style
        self.reset()

    def reset(self):
        self.walk, self.flags, self.soldiers, self.hits, self.flash = 0., [], [], 0, ''
        self.update()

    def _tick(self):
        for s in self.soldiers:
            s[0] = min(1.08, s[0] + 0.018)
        self.soldiers = [s for s in self.soldiers if s[0] < 1.08 or s[1] != 'marcha']
        if self.flash and time.time() - self.flash_at > 0.7:
            self.flash = ''
        self.update()

    def pulse(self, event):
        kind, label = event.get('kind', 'tick'), event.get('label', '')
        if kind == 'hit':
            self.hits += 1
            self.walk = min(1., self.walk + 0.07)
            self.flags.append([self.walk, label, time.time()])
            self.flags = self.flags[-9:]
        elif kind == 'attempt':
            self.soldiers.append([0., 'marcha', (len(self.soldiers) % 7 - 3) * 9])
            self.soldiers = self.soldiers[-24:]
        elif kind == 'success':
            self.hits += 1
            self.flash, self.flash_at = 'success', time.time()
            for s in self.soldiers:
                s[1] = 'éxito'
        elif kind == 'fail':
            self.flash, self.flash_at = 'fail', time.time()
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        night_glass(p, w, h)
        getattr(self, '_draw_' + self.style_name, self._draw_pulso)(p, w, h)
        if self.flash:
            glow = QColor(FAIL if self.flash == 'fail' else '#2fbf7a')
            glow.setAlpha(110)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(glow)
            p.drawRoundedRect(QRectF(6, 6, w - 12, h - 12), 11, 11)
        p.end()

    def _target(self, p, x, y):
        p.setPen(QPen(QColor('#8faeff'), 1.6))
        p.setBrush(QColor('#141f3a'))
        p.drawRect(int(x - 16), int(y - 20), 32, 40)
        p.drawLine(int(x - 10), int(y - 10), int(x + 10), int(y - 10))
        p.drawLine(int(x - 10), int(y), int(x + 10), int(y))
        p.drawLine(int(x - 10), int(y + 10), int(x + 10), int(y + 10))

    def _draw_pulso(self, p, w, h):
        cx, cy = w / 2, h / 2
        p.setBrush(Qt.BrushStyle.NoBrush)
        for i in range(3):
            r = 20 + ((time.time() * 40 + i * 30) % 90)
            p.setPen(QPen(QColor(90, 136, 255, max(0, 140 - int(r))), 2))
            p.drawEllipse(QPointF(cx, cy), r, r)
        p.setPen(QColor('#a9bae7'))
        p.setFont(QFont('Noto Sans', 10))
        p.drawText(QPointF(cx - 60, cy + 60), f'{self.hits} hallazgos')

    def _draw_radar(self, p, w, h):
        ox, oy, tx, ty = 50, h / 2, w - 55, h / 2
        p.setPen(QPen(QColor('#8faeff'), 2))
        p.setBrush(QColor(RED))
        p.drawEllipse(QPointF(ox, oy), 8, 8)
        self._target(p, tx, ty)
        sweep = (time.time() * 1.6) % (2 * math.pi)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for i in range(1, 4):
            p.setPen(QPen(QColor(60, 68, 90, 90), 1))
            p.drawEllipse(QPointF((ox + tx) / 2, oy), (tx - ox) / 2 * i / 3, 40 * i / 3)
        p.setPen(QPen(QColor(120, 158, 255, 160), 2))
        p.drawLine(QPointF(ox, oy), QPointF(ox + math.cos(sweep) * (tx - ox), oy + math.sin(sweep) * 35))
        p.setFont(QFont('Noto Sans', 8))
        for i, (_, label, t) in enumerate(self.flags[-7:]):
            age = min(1., (time.time() - t) / 4)
            p.setPen(QColor(int(255), int(170 - age * 60), int(170 - age * 60)))
            p.drawText(QPointF(tx - 140, ty - 60 + i * 16), '· ' + label)

    def _draw_arana(self, p, w, h):
        tx, ty = w - 45, h / 2
        self._target(p, tx, ty)
        x = 40 + self.walk * (tx - 80)
        y = ty + math.sin(time.time() * 4) * 6
        p.setPen(QPen(QColor('#5a678a', ), 1))
        for i in range(0, int(x), 26):
            p.drawLine(int(i), int(ty), int(i + 26), int(ty + math.sin(i / 20) * 4))
        p.setPen(QPen(QColor('#ff9f6a'), 1.6))
        for a in (-50, -25, 25, 50):
            p.drawLine(QPointF(x, y), QPointF(x + math.cos(math.radians(a + 90)) * 16, y + math.sin(math.radians(a + 90)) * 16 + 6))
            p.drawLine(QPointF(x, y), QPointF(x + math.cos(math.radians(a + 90)) * -16, y + math.sin(math.radians(a + 90)) * 16 + 6))
        p.setBrush(QColor('#141a2a'))
        p.setPen(QPen(QColor('#ff9f6a'), 1.6))
        p.drawEllipse(QPointF(x, y), 10, 8)
        p.drawEllipse(QPointF(x - 8, y - 2), 5, 4)
        p.setFont(QFont('Noto Sans', 8))
        for i, (fx, label, t) in enumerate(self.flags[-6:]):
            fx_px = 40 + fx * (tx - 80)
            p.setPen(QColor('#ffd9a0'))
            p.drawLine(QPointF(fx_px, ty), QPointF(fx_px, ty - 18 - i * 2))
            p.drawText(QPointF(fx_px - 20, ty - 20 - i * 2), label[:26])

    def _draw_ejercito(self, p, w, h):
        tx, ty = w - 50, h / 2
        self._target(p, tx, ty)
        for s, state, off in self.soldiers:
            x = 40 + min(s, 1.0) * (tx - 90)
            y = ty + off
            col = QColor('#2fbf7a') if state == 'éxito' else QColor('#ff5a5a') if s >= 1.0 else QColor('#c9822b')
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(col)
            p.drawPolygon(QPolygonF([QPointF(x, y - 7), QPointF(x - 6, y + 7), QPointF(x + 6, y + 7)]))
        p.setPen(QColor('#a7b5d8'))
        p.setFont(QFont('Noto Sans', 9))
        p.drawText(QPointF(16, 20), f'{len(self.soldiers)} probando ahora mismo')

    def _draw_cebolla(self, p, w, h):
        # tu PC → 3 saltos Tor (entrada, medio, salida) → internet. Cada salto se ilumina.
        cy = h / 2
        xs = [55, w * 0.3, w * 0.5, w * 0.7, w - 55]
        labels = ['TÚ', 'relé 1', 'relé 2', 'salida', 'web']
        lit = min(3, self.hits)
        ok = self.flash == 'success' or (self.flags and 'Anónimo' in self.flags[-1][1])
        # cable
        p.setPen(QPen(QColor('#2a2e3a'), 2))
        p.drawLine(int(xs[0]), int(cy), int(xs[-1]), int(cy))
        # paquete viajando
        t = (time.time() * 0.6) % 1.0
        px = xs[0] + (xs[-1] - xs[0]) * t
        for i, x in enumerate(xs):
            relay = 0 < i < 4
            on = (i == 0) or (relay and i <= lit) or (i == 4 and ok)
            if relay:
                # capas de cebolla: 3 aros
                for k, r in enumerate((15, 10, 5)):
                    col = QColor('#c9822b') if on else QColor('#3a3e4a')
                    p.setPen(QPen(col, 2))
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawEllipse(QPointF(x, cy), r, r)
            else:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor('#2fbf7a') if (i == 4 and ok) else QColor(RED) if i == 0 else QColor('#3f4555'))
                p.drawEllipse(QPointF(x, cy), 11, 11)
            p.setPen(QColor('#d8b7a0' if on else '#5c616d'))
            p.setFont(QFont('Noto Sans', 8))
            p.drawText(QPointF(x - 16, cy + 32), labels[i])
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor('#ffd9a0'))
        p.drawEllipse(QPointF(px, cy), 5, 5)
        p.setPen(QColor('#9fe0c0' if ok else '#a7b5d8'))
        p.setFont(QFont('Noto Sans', 10, QFont.Weight.Bold))
        msg = (self.flags[-1][1] if self.flags else '') or ('cifrado en 3 capas' if lit < 3 else 'saliendo a internet…')
        p.drawText(QPointF(16, 24), msg[:60])

    def _draw_rayosx(self, p, w, h):
        tx, ty = w - 60, h / 2
        p.setPen(QPen(QColor('#8faeff'), 1.4))
        p.setBrush(QColor('#141824'))
        p.drawRect(80, 20, w - 160, h - 40)
        beam_x = 80 + ((time.time() * 90) % (w - 160))
        p.setPen(QPen(QColor(90, 136, 255, 190), 3))
        p.drawLine(int(beam_x), 20, int(beam_x), h - 20)
        p.setFont(QFont('Noto Sans', 8))
        p.setBrush(QColor(RED))
        for i, (fx, label, t) in enumerate(self.flags[-8:]):
            fx_px = 90 + (hash(label) % (w - 200))
            fy = 40 + (i % 5) * 28
            p.setPen(QColor(RED))
            p.drawEllipse(QPointF(fx_px, fy), 4, 4)
            p.drawText(QPointF(fx_px + 8, fy + 4), label[:34])


class Legacy(QWidget):
    """El centro de operaciones completo (pantalla principal)."""

    def __init__(self, screen):
        super().__init__()
        self.screen, self.hub, self.seen = screen, screen.hub, {}
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(10)
        banner = QHBoxLayout()
        self.name = text('Panel', 'title')
        banner.addWidget(self.name)
        banner.addSpacing(12)
        only = text('Solo lo tuyo o lo que tengas autorizado', 'muted')
        only.setWordWrap(False)
        banner.addWidget(only)
        banner.addStretch()
        banner.addWidget(text('Campaña', 'eyebrow'))
        self.camp_pick = QComboBox()
        self.camp_pick.setMinimumWidth(170)
        self.camp_pick.activated.connect(self._pick_campaign)
        banner.addWidget(self.camp_pick)
        self.scope = text('Alcance autorizado', 'eyebrow')
        banner.addWidget(self.scope)
        banner.addWidget(button('Asistente aquí', lambda: __import__('asistente_estancia').open_here(self.screen)))
        box.addLayout(banner)
        self.tabs, self.stack = {}, QStackedWidget()
        order = (('panel', 'Panel', self.make_panel), ('defensa', 'Defensa', self.make_defensa), ('campo', 'Campo de tiro', self.make_labs),
                 ('tools', 'Herramientas', self.make_tools), ('kali', 'Kali operativo', self.make_kali), ('investigacion', 'Investigación', self.make_investigacion), ('recon', 'Recon', self.make_recon),
                 ('auditar', 'Auditar', self.make_audit), ('simulacro', 'Simulacro', self.make_sandbox),
                 ('retos', 'Retos', self.make_retos), ('chuleta', 'Chuleta', self.make_chuleta),
                 ('campanas', 'Campañas', self.make_campaigns), ('actividad', 'Actividad', self.make_activity),
                 ('objetivos', 'Objetivos', self.make_targets))
        for key, name, make in order:
            b = button(name, lambda k=key: self.show_tab(k))
            b.setCheckable(True)
            b.setParent(self)
            b.hide()                                     # el menú es el carril de la izquierda
            view = make()
            self.tabs[key] = (b, view)
            self.stack.addWidget(view)
        box.addWidget(self.stack, 1)
        self.clock = QTimer(self)
        self.clock.setInterval(4000)
        self.clock.timeout.connect(self.refresh)
        self.show_tab('panel')

    # ---------- utilidades ----------
    def toast(self, msg):
        self.screen.toast('Fortaleza', msg)

    def work(self, key, fn, done):
        def safe():
            try:
                return fn(), ''
            except ERRORS as error:
                return None, str(error)[:200]

        def back(result):
            data, bad = result
            if bad:
                self.toast(bad)
            elif data is not None:
                done(data)
        self.hub.submit('legacy-' + key, safe, back)

    def konsole(self, argv):
        self.hub.native.launch({'id': 'org.kde.konsole.desktop', 'name': 'Fortaleza', 'argv': argv, 'any_new': True}, self.screen)

    def show_tab(self, key):
        import vitral_escritorio
        names = {tab[1]: title for _group, rows in vitral_escritorio.ROOMS['fortaleza'] for tab, title in rows if not isinstance(tab, str)}
        self.name.setText(names.get(key, 'Fortaleza'))
        for k, (b, view) in self.tabs.items():
            b.setChecked(k == key)
            if k == key:
                self.stack.setCurrentWidget(view)
        self.refresh()
        import terminales_estancia
        terminales_estancia.sync(self.screen)
        if hasattr(self.screen,'card_editor'):self.screen.card_editor.schedule()

    def current(self):
        return next((k for k, (b, v) in self.tabs.items() if v is self.stack.currentWidget()), 'panel')

    leaf = current

    # ---------- campaña activa (barra superior) ----------
    def _pick_campaign(self, _index):
        data = self.camp_pick.currentData()
        if data == '__nueva__':
            nombre, ok = QInputDialog.getText(self, 'Nueva campaña', 'Nombre de la campaña (p. ej. «Auditoría del router»):')
            if ok and nombre.strip():
                slug = camp.crear(nombre.strip())
                self.toast('Campaña creada: ' + nombre.strip())
                camp.set_activa(slug)
            self.sync_campaign_picker()
        elif data == '__ninguna__':
            camp.set_activa('')
        elif data:
            camp.set_activa(data)
        if self.current() == 'campanas':
            self.sync_campanas()

    def sync_campaign_picker(self):
        rows = camp.lista()
        act = camp.activa()
        key = (tuple((r['slug'], r['nombre']) for r in rows), act)
        if key == self.seen.get('camppick'):
            return
        self.seen['camppick'] = key
        self.camp_pick.blockSignals(True)
        self.camp_pick.clear()
        self.camp_pick.addItem('— sin campaña —', '__ninguna__')
        for r in rows:
            self.camp_pick.addItem(r['nombre'], r['slug'])
        self.camp_pick.addItem('+ Nueva campaña…', '__nueva__')
        want = act or '__ninguna__'
        for i in range(self.camp_pick.count()):
            if self.camp_pick.itemData(i) == want:
                self.camp_pick.setCurrentIndex(i)
                break
        self.camp_pick.blockSignals(False)

    def showEvent(self, _):
        self.clock.start()
        self.refresh()

    def hideEvent(self, _):
        self.clock.stop()

    def refresh(self):
        self.sync_campaign_picker()
        getattr(self, 'sync_' + self.current(), lambda: None)()

    # ---------- Panel: tu máquina ----------
    def make_kali(self):
        from legacy_operaciones import Operations
        return Operations(self)

    def make_investigacion(self):
        from legacy_investigacion import Investigation
        return Investigation(self)

    def make_panel(self):
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(10)
        from tablero import Board
        board=Board(group="Estado")
        self.fw = QFrame()
        self.fw.setObjectName('card')
        fwl = QVBoxLayout(self.fw)
        fwl.addWidget(text('Cortafuegos', 'eyebrow'))
        self.fw_state = head('—', 14, '#c0ccd8')
        self.fw_state.setWordWrap(True)
        fwl.addWidget(self.fw_state, 1)
        self.net = QFrame()
        self.net.setObjectName('card')
        nl = QVBoxLayout(self.net)
        nl.addWidget(text('Tu red', 'eyebrow'))
        self.net_state = head('—', 13, '#c0ccd8')
        self.net_state.setWordWrap(True)
        nl.addWidget(self.net_state, 1)
        nl.addWidget(button('Barrer mi LAN', self.do_sweep, 'Descubre qué equipos hay vivos en tu red (suave)'))
        board.add('cortafuegos',self.fw,(0,0,6,6))
        board.add('red',self.net,(6,0,6,6))
        def panel(title):
            widget = QFrame()
            widget.setObjectName('card')
            widget.setProperty('habitatSizeKey',title)
            layout = QVBoxLayout(widget)
            layout.setContentsMargins(9,7,9,7)
            layout.addWidget(text(title,'eyebrow'))
            return widget,layout
        ports,left = panel('Puertos a la escucha')
        self.ports = table('Proto', 'Dirección', 'Programa', wide=1)
        left.addWidget(self.ports, 1)
        auth,right = panel('Accesos recientes')
        self.auth = QListWidget()
        right.addWidget(self.auth, 1)
        local,lan=panel('Equipos en tu LAN')
        self.lan_table = table('IP', 'MAC / proveedor', 'Nombre', wide=2)
        self.lan_table.cellDoubleClicked.connect(self._lan_pick)
        lan.addWidget(self.lan_table, 1)
        board.add('puertos',ports,(0,6,7,10))
        board.add('accesos',auth,(7,6,5,10))
        board.add('equipos',local,(0,16,12,8))
        v.addWidget(board,1)
        return page

    def sync_panel(self):
        def done(data):
            fw, ips, gw, ports, auth, dispositivos = data
            self.fw_state.setText(fw)
            self.net_state.setText('\n'.join(f'{dev}: {ip}' for dev, ip in ips) + (f'\nPuerta de enlace: {gw}' if gw else '') or 'Sin red local visible.')
            fill(self.ports, [(p, a, prog) for p, a, prog in ports])
            if auth != self.seen.get('auth'):
                self.seen['auth'] = auth
                self.auth.clear()
                for kind, line in auth:
                    item = QListWidgetItem(('✗  ' if kind == 'fallo' else '•  ' if kind == 'info' else '✓  ') + line)
                    item.setForeground(QColor('#ff7a7a' if kind == 'fallo' else '#6d7d8c' if kind == 'info' else '#7fe0b0'))
                    self.auth.addItem(item)
            self._fill_lan(dispositivos)
        self.work('panel', lambda: (seg.firewall(), seg.own_ips(), seg.gateway(), seg.listening(), seg.auth_events(), seg.known_devices()), done)

    def _fill_lan(self, dispositivos):
        filas = sorted(dispositivos.values(), key=lambda d: tuple(int(x) for x in d['ip'].split('.')) if d['ip'].count('.') == 3 else (0,))
        key = tuple((d['ip'], d.get('mac', ''), d.get('nombre', '')) for d in filas)
        if key == self.seen.get('lan'):
            return
        self.seen['lan'] = key
        fill(self.lan_table, [(d['ip'], d.get('mac') or '—', d.get('nombre') or '—') for d in filas])

    def _lan_pick(self, row, _col):
        item = self.lan_table.item(row, 0)
        if not item:
            return
        self.target.setEditText(item.text())
        self.show_tab('auditar')

    def do_sweep(self):
        self.toast('Barriendo tu red…')

        def done(result):
            encontrados, motivo, nuevos = result
            self.toast(motivo + (f' · {len(nuevos)} nuevo(s): {", ".join(nuevos)}' if nuevos else ''))
            self.sync_panel()
        self.work('sweep', seg.sweep_y_recordar, done)

    # ---------- Defensa: tu Panel, pero explicado ----------
    def make_defensa(self):
        page = QScrollArea()
        page.setWidgetResizable(True)
        page.setFrameShape(QFrame.Shape.NoFrame)
        body = QWidget()
        v = QVBoxLayout(body)
        v.setContentsMargins(2, 2, 2, 2)
        v.setSpacing(8)
        v.addWidget(text('Esto no es una auditoría contra nadie: es tu propio Panel, pero mirado al revés — qué tienes escuchando, qué significa y cómo cerrarlo si no lo necesitas.', 'muted'))
        self.def_summary = head('', 14, '#c0ccd8')
        self.def_summary.setWordWrap(True)
        v.addWidget(self.def_summary)
        self.def_body = QVBoxLayout()
        v.addLayout(self.def_body)
        v.addStretch()
        page.setWidget(body)
        return page

    def sync_defensa(self):
        self.work('defensa', seg.defensa, self.show_defensa)

    def show_defensa(self, rep):
        key = repr(rep['filas'])
        if key == self.seen.get('defensa'):
            return
        self.seen['defensa'] = key
        color = '#ff5a5a' if rep['alto'] else ('#c9822b' if rep['medio'] else '#7fe0b0')
        self.def_summary.setText(rep['resumen'])
        self.def_summary.setStyleSheet(f'color:{color};font-weight:bold;font-size:14px;')
        while self.def_body.count():
            old = self.def_body.takeAt(0).widget()
            if old:
                old.deleteLater()
        if not rep['filas']:
            self.def_body.addWidget(text('No tienes nada escuchando ahora mismo.', 'muted'))
            return
        orden_riesgo = {'alto': 0, 'medio': 1, 'bajo': 2, 'info': 3}
        colores = {'alto': '#ff5a5a', 'medio': '#c9822b', 'bajo': '#6d7d8c', 'info': '#6d7d8c'}
        for f in sorted(rep['filas'], key=lambda f: orden_riesgo[f['riesgo']]):
            card = QFrame()
            card.setObjectName('card')
            lay = QVBoxLayout(card)
            lay.setContentsMargins(12, 8, 12, 8)
            top = QHBoxLayout()
            top.addWidget(head(f"{f['puerto']}/{f['proto']} · {f['nombre']}", 14, colores[f['riesgo']]), 1)
            top.addWidget(text(f['riesgo'].capitalize(), 'muted'))
            lay.addLayout(top)
            que = text(f['que_es'] + ' ' + f['alcance'], 'muted')
            que.setWordWrap(True)
            lay.addWidget(que)
            arreglo = text('→ ' + f['arreglo'], 'muted')
            arreglo.setWordWrap(True)
            lay.addWidget(arreglo)
            if f.get('orden_cerrar'):
                lay.addWidget(copybox(self.screen, 'Cerrarlo con el cortafuegos (para revertirlo, cambia deny por allow)', f['orden_cerrar']))
            self.def_body.addWidget(card)

    # ---------- Campo de tiro: laboratorios ----------
    def make_labs(self):
        page = QScrollArea()
        page.setWidgetResizable(True)
        page.setFrameShape(QFrame.Shape.NoFrame)
        body = QWidget()
        v = QVBoxLayout(body)
        v.setContentsMargins(2, 2, 2, 2)
        v.setSpacing(10)
        v.addWidget(text('Levanta en tu propio PC webs vulnerables a propósito y practica contra ellas. Como son tuyas, están autorizadas. Van atadas a 127.0.0.1: solo se ven desde aquí. Con 7 GB de RAM, de una en una.', 'muted'))
        self.setup_box = QVBoxLayout()
        v.addLayout(self.setup_box)
        v.addWidget(text('Laboratorios', 'eyebrow'))
        self.lab_grid = QGridLayout()
        self.lab_grid.setSpacing(10)
        v.addLayout(self.lab_grid)
        self.lab_cards = {}
        self.pull_procs = {}
        for i, (lab_id, lab) in enumerate(seg.LABS.items()):
            card = QFrame()
            card.setObjectName('card')
            lay = QVBoxLayout(card)
            lay.addWidget(head(lab['nombre'], 15))
            lay.addWidget(text(lab['nivel'] + ' · ~' + str(lab['ram']) + ' MB RAM', 'muted'))
            about = text(lab['sobre'], 'muted')
            about.setWordWrap(True)
            lay.addWidget(about, 1)
            state = text('', 'muted')
            state.setWordWrap(True)
            lay.addWidget(state)
            row = QHBoxLayout()
            go = button('Levantar', lambda i=lab_id: self.start_lab(i), primary=True)
            stop = button('Parar', lambda i=lab_id: self.stop_lab(i))
            restart = button('Reiniciar', lambda i=lab_id: self.restart_lab(i))
            opn = button('Abrir', lambda i=lab_id: self.open_lab(i))
            for b in (go, stop, restart, opn):
                row.addWidget(b)
            row.addStretch()
            lay.addLayout(row)
            self.lab_grid.addWidget(card, i // 2, i % 2)
            self.lab_cards[lab_id] = (state, go, stop, restart, opn)
        v.addStretch()
        page.setWidget(body)
        return page

    def sync_campo(self):
        self.work('labs', lambda: (seg.setup_steps(), seg.running_labs(), seg.engine()), self.show_labs)

    def show_labs(self, data):
        steps, running, eng = data
        if ('setup', repr(steps)) != (self.seen.get('setupkey'), self.seen.get('setup')):
            self.seen['setup'], self.seen['setupkey'] = repr(steps), 'setup'
            while self.setup_box.count():
                old = self.setup_box.takeAt(0).widget()
                if old:
                    old.deleteLater()
            pending = [s for s in steps if s['estado'] in ('falta', 'parcial')]
            if pending:
                self.setup_box.addWidget(text('Preparar el campo de tiro', 'eyebrow'))
                for s in pending:
                    self.setup_box.addWidget(copybox(self.screen, ('⚠ ' if s['estado'] == 'falta' else '◐ ') + s['titulo'] + ' · ' + s['detalle'], s['orden']) if s['orden'] else text('✓ ' + s['titulo'], 'muted'))
        for lab_id, (state, go, stop, restart, opn) in self.lab_cards.items():
            if lab_id in self.pull_procs:
                continue                                                            # está descargando: no pisar su progreso ni sus botones
            live = lab_id in running
            state.setText('● EN MARCHA · ' + running[lab_id]['url'] if live else ('Motor: ' + eng if eng else 'Necesitas Docker (mira arriba)'))
            state.setStyleSheet('color:#7fe0b0;font-weight:bold;' if live else 'color:#6d7d8c;')
            go.setEnabled(not live and bool(eng))
            stop.setEnabled(live)
            restart.setEnabled(live)
            opn.setEnabled(live)

    def start_lab(self, lab_id):
        if not seg.image_present(lab_id):
            return self._pull_then_start(lab_id)
        self.toast('Levantando ' + seg.LABS[lab_id]['nombre'] + '…')
        self.work('start', lambda: seg.start_lab(lab_id), lambda url: (self.toast('En marcha: ' + url), self.sync_campo()))
        return None

    def _pull_then_start(self, lab_id):
        argv = seg.pull_argv(lab_id)
        if not argv:
            return self.toast('Necesitas Docker o Podman (mira arriba, en «Preparar el campo de tiro»).')
        state, go, stop, restart, opn = self.lab_cards[lab_id]
        go.setEnabled(False)
        state.setText(f'Preparando la descarga de {seg.LABS[lab_id]["nombre"]}…')
        state.setStyleSheet('color:#c9822b;')
        proc = QProcess(self)
        env = QProcessEnvironment.systemEnvironment()
        env.insert('LC_ALL', 'C.UTF-8')
        env.insert('LANG', 'C.UTF-8')
        proc.setProcessEnvironment(env)
        proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        capas = {}

        def leer():
            chunk = bytes(proc.readAllStandardOutput()).decode('utf-8', 'replace')
            for linea in chunk.splitlines():
                info = seg.pull_progreso(linea)
                if not info:
                    continue
                if info['capa']:
                    capas[info['capa']] = info['estado']
                hechas = sum(1 for e in capas.values() if 'complete' in e.lower() or 'exists' in e.lower())
                total = len(capas) or 1
                cuenta = f' · {hechas}/{total} capas' if capas else ''
                state.setText(f'Descargando {seg.LABS[lab_id]["nombre"]}{cuenta} · {info["estado"]}')

        def listo(code, _status):
            self.pull_procs.pop(lab_id, None)
            go.setEnabled(True)
            if code == 0:
                self.toast('Imagen descargada. Levantando ' + seg.LABS[lab_id]['nombre'] + '…')
                self.start_lab(lab_id)                                              # ya en caché: arranca al momento
            else:
                state.setText('✗ No se pudo descargar la imagen.')
                state.setStyleSheet('color:#ff7a7a;')
                self.toast('La descarga falló. Revisa tu conexión y reintenta.')
        proc.readyReadStandardOutput.connect(leer)
        proc.finished.connect(listo)
        proc.start(argv[0], argv[1:])
        self.pull_procs[lab_id] = proc
        return None

    def stop_lab(self, lab_id):
        self.work('stop', lambda: (seg.stop_lab(lab_id), 'parado'), lambda _: (self.toast('Parado.'), self.sync_campo()))

    def restart_lab(self, lab_id):
        self.toast('Reiniciando ' + seg.LABS[lab_id]['nombre'] + '…')
        self.work('restart', lambda: (seg.stop_lab(lab_id), seg.start_lab(lab_id))[-1],
                  lambda url: (self.toast('Otra vez en marcha: ' + url), self.sync_campo()))

    def open_lab(self, lab_id):
        running = seg.running_labs()
        if lab_id in running:
            info = seg.lab_help(lab_id)
            self.hub.bridge.OpenWeb(running[lab_id]['url'])
            if info['credenciales']:
                self.toast(info['credenciales'])

    # ---------- Herramientas ----------
    def make_tools(self):
        page = QScrollArea()
        page.setWidgetResizable(True)
        page.setFrameShape(QFrame.Shape.NoFrame)
        body = QWidget()
        v = QVBoxLayout(body)
        v.setContentsMargins(2, 2, 2, 2)
        v.setSpacing(8)
        self.tools_head = text('', 'muted')
        v.addWidget(self.tools_head)
        bar = QHBoxLayout()
        self.install_all_btn = button('Instalar todas las que falten', self.install_all, 'Instala de una sola vez todas las herramientas que no tengas', primary=True)
        bar.addWidget(self.install_all_btn)
        bar.addWidget(button('Descargar todos los diccionarios', self.download_all_lists))
        bar.addStretch()
        v.addLayout(bar)
        self.tools_body = QVBoxLayout()
        v.addLayout(self.tools_body)
        self.tool_rows = {}
        v.addStretch()
        page.setWidget(body)
        return page

    def install_all(self):
        argv = seg.install_all_argv()
        if not argv:
            return self.toast('Ya las tienes todas instaladas.')
        n = len(seg.missing_packages())
        self.konsole(seg.terminal_argv(argv))
        self.toast(f'Instalando {n} herramientas de golpe… teclea tu contraseña en la terminal.')
        return None

    def download_all_lists(self):
        argv = dicc.download_all_argv()
        if not argv:
            return self.toast('Ya tienes todos los diccionarios bajados.')
        self.konsole(seg.terminal_argv(argv))
        self.toast('Bajando todos los diccionarios… mira la terminal.')
        return None

    def _build_tools(self, rack):
        while self.tools_body.count():
            old = self.tools_body.takeAt(0)
            w = old.widget()
            if w:
                w.deleteLater()
            elif old.layout():
                while old.layout().count():
                    w2 = old.layout().takeAt(0).widget()
                    if w2:
                        w2.deleteLater()
        self.tool_rows = {}
        for group, items in rack.items():
            self.tools_body.addWidget(text(group[:1].upper() + group[1:].lower() if group.isupper() else group, 'eyebrow'))
            for it in items:
                card = QFrame()
                card.setObjectName('card')
                lay = QHBoxLayout(card)
                lay.setContentsMargins(12, 7, 12, 7)
                col = QVBoxLayout()
                col.setSpacing(1)
                label = head(it['nombre'] + ('' if it['instalado'] else '  ·  no instalado'), 14, '#c0ccd8' if it['instalado'] else '#6d7d8c')
                col.addWidget(label)
                col.addWidget(text(it['para'] + (f"  ·  practica: {it['practica']}" if it['practica'] != '—' else ''), 'muted'))
                lay.addLayout(col, 1)
                if it['exe'] in seg.WEB_TOOLS:
                    action = button('Abrir web', lambda i=it: self.hub.bridge.OpenWeb(seg.WEB_TOOLS[i['exe']]))
                elif it['instalado']:
                    action = button('Abrir', lambda i=it: self.launch_tool(i))
                else:
                    action = button('Instalar', lambda i=it: self.install_tool(i), primary=True)
                lay.addWidget(action)
                self.tools_body.addWidget(card)
                self.tool_rows[it['exe']] = (card, label, action, it)
        # ---- diccionarios (wordlists) ----
        self.tools_body.addWidget(text('DICCIONARIOS (WORDLISTS)', 'eyebrow'))
        sl = dicc.seclists_dir()
        self.tools_body.addWidget(text(('SecLists del sistema en ' + sl + '. ' if sl else '') + 'Las listas de palabras que usan gobuster, ffuf, hydra y john. «Descargar» las baja de verdad a tu carpeta de Ágora.', 'muted'))
        for it in dicc.catalogo():
            card = QFrame()
            card.setObjectName('card')
            lay = QHBoxLayout(card)
            lay.setContentsMargins(12, 7, 12, 7)
            col = QVBoxLayout()
            col.setSpacing(1)
            col.addWidget(head(it['nombre'] + ('  ·  ✓ bajado' if it['instalado'] else ''), 13, '#7fe0b0' if it['instalado'] else '#c0ccd8'))
            col.addWidget(text(it['sobre'], 'muted'))
            lay.addLayout(col, 1)
            lay.addWidget(button('Descargar' if not it['instalado'] else 'Volver a bajar', lambda i=it: self.download_list(i)))
            self.tools_body.addWidget(card)
        # ---- BlackArch: el «Kali» de Arch ----
        self.tools_body.addWidget(text('BlackArch: 2800 herramientas más', 'eyebrow'))
        if seg.blackarch_ready():
            self.tools_body.addWidget(text('Ya lo tienes: más de 2800 herramientas a tu alcance. Puedes instalar categorías enteras — ojo, cada una baja MUCHO (cientos de paquetes):', 'muted'))
            for grp, name, about in seg.BLACKARCH_GROUPS:
                card = QFrame()
                card.setObjectName('card')
                lay = QHBoxLayout(card)
                lay.setContentsMargins(12, 7, 12, 7)
                col = QVBoxLayout()
                col.setSpacing(1)
                col.addWidget(head(name, 13, '#c0ccd8'))
                col.addWidget(text(about, 'muted'))
                lay.addLayout(col, 1)
                lay.addWidget(button('Instalar categoría', lambda g=grp, n=name: self.install_group(g, n)))
                self.tools_body.addWidget(card)
        else:
            card = QFrame()
            card.setObjectName('card')
            lay = QHBoxLayout(card)
            lay.setContentsMargins(12, 9, 12, 9)
            col = QVBoxLayout()
            col.setSpacing(1)
            col.addWidget(head('Ponte al nivel de Kali/Parrot', 14, RED))
            t = text('Añade el repositorio BlackArch y tendrás más de 2800 herramientas, las mismas que Kali. Se instala con su verificación de seguridad (comparas el SHA1 antes de ejecutar nada).', 'muted')
            t.setWordWrap(True)
            col.addWidget(t)
            lay.addLayout(col, 1)
            lay.addWidget(button('Instalar BlackArch', self.install_blackarch, primary=True))
            self.tools_body.addWidget(card)

    def install_blackarch(self):
        self.konsole(seg.terminal_argv(seg.blackarch_setup_argv()))
        self.toast('Añadiendo BlackArch… verifica el SHA1 en la terminal antes de seguir.')

    def install_group(self, grp, name):
        ask = QMessageBox.question(self, 'Instalar categoría entera',
                                   f'La categoría «{name}» de BlackArch son cientos de herramientas y puede ocupar varios GB.\n\n¿Seguro que quieres instalarla entera? (Para unas pocas, mejor instálalas sueltas arriba.)',
                                   QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel, QMessageBox.StandardButton.Cancel)
        if ask != QMessageBox.StandardButton.Yes:
            return
        self.konsole(seg.terminal_argv(seg.blackarch_group_argv(grp)))
        self.toast('Instalando la categoría ' + name + '… esto tarda.')

    def download_list(self, it):
        self.konsole(seg.terminal_argv(dicc.download_argv(it['id'])))
        self.toast('Bajando ' + it['nombre'] + '… mira la terminal.')

    def sync_tools(self):
        rack = seg.tool_rack()
        state = tuple(it['instalado'] for items in rack.values() for it in items) + tuple(dicc.have(l) for l in dicc.LISTAS) + (seg.blackarch_ready(),)
        if state != self.seen.get('toolsrack'):
            self.seen['toolsrack'] = state
            self._build_tools(rack)
        faltan = len(seg.missing_packages())
        self.install_all_btn.setEnabled(faltan > 0)
        self.install_all_btn.setText(f'Instalar todas las que falten ({faltan})' if faltan else 'Todas instaladas ✓')
        self.tools_head.setText(f'{seg.installed_count()} herramientas y {dicc.count()} diccionarios. «Instalar» instala de verdad (te pide tu contraseña en una terminal). «Abrir» lanza una orden de ejemplo contra un objetivo permitido.')

    def launch_tool(self, it):
        if it['exe'] in seg.GUI_TOOLS:
            self.hub.native.launch({'id': it['exe'] + '.desktop', 'name': it['nombre'], 'argv': [it['exe']], 'any_new': True}, self.screen)
            return
        prep = seg.prepare(it['exe'], '')
        self.konsole(prep['argv'])
        self.toast('Abierto en la Terminal. Revisa la orden antes de darle a Enter.')

    def install_tool(self, it):
        if it['exe'] in seg.WEB_TOOLS:
            self.hub.bridge.OpenWeb(seg.WEB_TOOLS[it['exe']])
            return
        argv = seg.install_one_argv(it['exe'], it['paquete'])
        self.konsole(seg.terminal_argv(argv))
        via = 'con pipx' if it['exe'] in seg.PIPX_TOOLS else ''
        self.toast('Instalando ' + it['nombre'] + ' ' + via + '… teclea tu contraseña si te la pide.')

    # ---------- Auditar ----------
    def make_audit(self):
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(9)
        v.addWidget(text('Lanza una auditoría sobre un objetivo permitido. Esto es lo que Codex y yo orquestamos: elige objetivo y tipo, y lo ejecuto con el candado de alcance puesto.', 'muted'))
        line = QHBoxLayout()
        self.target = QComboBox()
        self.target.setEditable(True)
        self.target.lineEdit().setPlaceholderText('Objetivo: un laboratorio, tu LAN, scanme.nmap.org…')
        line.addWidget(self.target, 2)
        self.kind = QComboBox()
        for key, (name, _) in seg.AUDITS.items():
            self.kind.addItem(name, key)
        self.kind.currentIndexChanged.connect(self._audit_kind_changed)
        line.addWidget(self.kind, 1)
        self.rango = QLineEdit()
        self.rango.setPlaceholderText('ej: 1-1000 o 80,443,8080')
        self.rango.setMaximumWidth(170)
        self.rango.hide()
        line.addWidget(self.rango)
        self.run = button('Auditar', self.do_audit, primary=True)
        line.addWidget(self.run)
        v.addLayout(line)
        self.verdict = head('', 14, '#c0ccd8')
        self.verdict.setWordWrap(True)
        v.addWidget(self.verdict)
        self.out = QPlainTextEdit()
        self.out.setReadOnly(True)
        mono(self.out)
        self.out.setPlaceholderText('Aquí sale el detalle de la auditoría.')
        v.addWidget(self.out, 1)
        self.hint = text('', 'muted')
        v.addWidget(self.hint)
        return page

    def sync_auditar(self):
        here = [self.target.itemText(i) for i in range(self.target.count())]
        want = ['127.0.0.1'] + [v['url'] for v in seg.running_labs().values()] + list(seg.AUTHORIZED) + list(seg.extra())
        if want != here:
            current = self.target.currentText()
            self.target.clear()
            self.target.addItems(want)
            if current:
                self.target.setEditText(current)
        self.hint.setText('Puedes escribir cualquier objetivo: si no es tuyo ni autoriza pruebas, lo rechazo y te digo por qué.')

    def _audit_kind_changed(self):
        self.rango.setVisible(self.kind.currentData() == 'puertos_rango')

    def _scope_ok(self, target, action='scan'):
        """El candado, pero con la última palabra tuya: si el objetivo no está cubierto, te dejo confirmar
        bajo tu responsabilidad que es tuyo o que tienes permiso, y lo añado a tus objetivos."""
        ok, why = seg.allowed(target, action)
        if ok:
            return True
        kind = seg.classify(target)[0]
        if kind != 'desconocido':
            # autorizado pero para otra acción (p.ej. scanme.nmap.org es solo escaneo): esa regla es del dueño, no la fuerzo
            self.toast('' + why)
            return False
        host = seg.host_of(target)
        if not host:
            self.toast('No reconozco ese objetivo.')
            return False
        ask = QMessageBox.question(self, 'Tu decisión, tu responsabilidad',
                                   f'{host} no es tuyo ni está en la lista de sitios que autorizan pruebas.\n\n'
                                   'Escanear o atacar un sistema ajeno sin permiso del dueño es ILEGAL y puede acarrear consecuencias penales.\n\n'
                                   f'¿Confirmas que {host} es tuyo, o que tienes permiso por escrito del dueño? '
                                   'Si confirmas, lo añado a tus objetivos y podrás auditarlo cuando quieras. La responsabilidad es tuya.',
                                   QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel, QMessageBox.StandardButton.Cancel)
        if ask != QMessageBox.StandardButton.Yes:
            return False
        try:
            seg.remember_target(host, 'Confirmado por mí como propio o con permiso por escrito.')
            self.toast(host + ' añadido a tus objetivos. Adelante.')
        except ERRORS as error:
            self.toast(str(error))
            return False
        return True

    def do_audit(self):
        target = self.target.currentText().strip()
        kind = self.kind.currentData()
        if not target:
            return self.toast('Escribe o elige un objetivo.')
        if not self._scope_ok(target, 'scan' if kind in seg.SCAN_KINDS else 'web'):
            self.verdict.setText('Fuera de alcance. Añádelo en Objetivos si es tuyo o tienes permiso.')
            self.verdict.setStyleSheet('color:#ff7a7a;font-weight:bold;font-size:14px;')
            self.out.setPlainText('')
            return None
        self.verdict.setText('Auditando ' + target + '…')
        self.verdict.setStyleSheet('color:#c0ccd8;font-weight:bold;font-size:14px;')
        self.run.setEnabled(False)
        rango = self.rango.text().strip()
        self.work('audit', lambda: seg.audit(kind, target, rango), self.show_audit)
        return None

    def show_audit(self, rep):
        self.run.setEnabled(True)
        if not rep.get('root') and self.current() != 'auditar':
            self.toast(('✓ ' if rep.get('ok') else '✗ ') + rep.get('resumen', 'Auditoría terminada.'))
        if rep.get('root'):
            self.konsole(rep['argv'])
            self.verdict.setText(rep['resumen'])
            self.verdict.setStyleSheet('color:#c9822b;font-weight:bold;font-size:14px;')
            self.out.setPlainText('$ ' + rep['orden'] + '\n\nAbierto en una terminal: teclea tu contraseña allí y verás el resultado ahí mismo.')
            return
        self.verdict.setText(('✓ ' if rep['ok'] else '✗ ') + rep['resumen'])
        self.verdict.setStyleSheet(f'color:{"#7fe0b0" if rep["ok"] else "#ff7a7a"};font-weight:bold;font-size:14px;')
        self.out.setPlainText((('$ ' + rep['orden'] + '\n\n') if rep['orden'] else '') + rep['salida'])
        if rep['ok'] and camp.activa():
            try:
                camp.guardar_escaneo('', rep)
                self.toast('Guardado en la campaña «' + camp.meta(camp.activa()).get('nombre', '') + '».')
            except Exception:
                pass

    # ---------- Simulacro: sandbox visual dinámico ----------
    def make_sandbox(self):
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(9)
        v.addWidget(text('Elige una herramienta real y un objetivo permitido: la lanzo y ves en vivo, dibujado, lo que va haciendo. No es una simulación de mentira: es la herramienta de verdad, con el candado puesto.', 'muted'))
        line = QHBoxLayout()
        self.sim_tool = QComboBox()
        for exe in sim.SANDBOX_TOOLS:
            self.sim_tool.addItem(exe, exe)
        line.addWidget(self.sim_tool, 1)
        self.sim_target = QComboBox()
        self.sim_target.setEditable(True)
        self.sim_target.lineEdit().setPlaceholderText('Objetivo permitido…')
        line.addWidget(self.sim_target, 2)
        self.sim_go = button('Lanzar', self.start_sandbox, primary=True)
        line.addWidget(self.sim_go)
        self.sim_stop = button('Detener', self.stop_sandbox)
        self.sim_stop.setEnabled(False)
        line.addWidget(self.sim_stop)
        v.addLayout(line)
        self.sim_canvas = SandboxCanvas()
        v.addWidget(self.sim_canvas, 3)
        self.sim_status = text('', 'muted')
        v.addWidget(self.sim_status)
        self.sim_log = QPlainTextEdit()
        self.sim_log.setReadOnly(True)
        self.sim_log.setMaximumBlockCount(400)
        mono(self.sim_log)
        v.addWidget(self.sim_log, 2)
        self.sim_proc = None
        return page

    def sync_sandbox(self):
        here = [self.sim_target.itemText(i) for i in range(self.sim_target.count())]
        want = ['127.0.0.1'] + [v['url'] for v in seg.running_labs().values()] + list(seg.AUTHORIZED) + list(seg.extra())
        if want != here:
            current = self.sim_target.currentText()
            self.sim_target.clear()
            self.sim_target.addItems(want)
            if current:
                self.sim_target.setEditText(current)

    def start_sandbox(self):
        if self.sim_proc is not None:
            return self.toast('Ya hay algo corriendo. Dale a Detener primero.')
        exe = self.sim_tool.currentData()
        target = self.sim_target.currentText().strip()
        if exe in ('torsocks', 'proxychains'):
            target = target or sim.TOR_CHECK                                        # la demo de Tor comprueba tu propia salida
        if not target:
            return self.toast('Escribe o elige un objetivo.')
        if exe not in ('torsocks', 'proxychains'):
            if not self._scope_ok(target, seg.action_for(exe)):
                self.sim_status.setText('Fuera de alcance. Añádelo en Objetivos si es tuyo o tienes permiso.')
                return None
        plan = sim.plan(exe, target)
        self.sim_canvas.set_style(plan['style'])
        if not plan['ok']:
            self.sim_status.setText(plan['motivo'])
            return None
        self.sim_log.clear()
        self.sim_log.appendPlainText('$ ' + ' '.join(plan['argv']))
        self.sim_status.setText('Lanzando ' + exe + ' contra ' + target + '…')
        proc = QProcess(self)
        env = QProcessEnvironment.systemEnvironment()
        env.insert('LC_ALL', 'C.UTF-8')
        env.insert('LANG', 'C.UTF-8')
        proc.setProcessEnvironment(env)
        proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        proc.readyReadStandardOutput.connect(lambda: self._sandbox_read(exe))
        proc.finished.connect(lambda code, status: self._sandbox_done(code))
        proc.start(plan['argv'][0], plan['argv'][1:])
        self.sim_proc = proc
        self.sim_go.setEnabled(False)
        self.sim_stop.setEnabled(True)
        return None

    def _sandbox_read(self, exe):
        if not self.sim_proc:
            return
        chunk = bytes(self.sim_proc.readAllStandardOutput()).decode('utf-8', 'replace')
        for line in chunk.splitlines():
            self.sim_log.appendPlainText(line)
            ev = sim.events(exe, line)
            if ev:
                self.sim_canvas.pulse(ev)

    def _sandbox_done(self, code):
        exe = self.sim_tool.currentData()
        hits = self.sim_canvas.hits
        muestra = self.sim_canvas.flags[-1][1] if self.sim_canvas.flags else ''
        porque = sim.explica(exe, hits, muestra)
        self.sim_status.setText(f'Terminado · {hits} hallazgos.  —  {porque}')
        self.sim_log.appendPlainText('\n[ por qué ] ' + porque)
        self.sim_go.setEnabled(True)
        self.sim_stop.setEnabled(False)
        self.sim_proc = None
        if camp.activa():
            try:
                shot = camp.nueva_captura('', exe)
                if shot and self.sim_canvas.grab().save(str(shot)):
                    camp.anotar('', 'captura', f'{exe} · {hits} hallazgos', porque, datos={'captura': str(shot)})
                    self.toast('Captura y resultado guardados en la campaña.')
            except Exception:
                pass

    def stop_sandbox(self):
        if self.sim_proc:
            self.sim_proc.finished.disconnect()                                    # para que no llegue a _sandbox_done
            self.sim_proc.kill()
        self.sim_status.setText('Detenido.')
        self.sim_go.setEnabled(True)
        self.sim_stop.setEnabled(False)
        self.sim_proc = None

    # ---------- Recon: OSINT pasivo de un botón + Shodan ----------
    def make_recon(self):
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(9)
        v.addWidget(text('Reconocimiento pasivo: miro fuentes públicas (whois, DNS, theHarvester) sin escanear puertos ni tocar el objetivo. Solo sobre un dominio tuyo o autorizado.', 'muted'))
        line = QHBoxLayout()
        self.recon_target = QComboBox()
        self.recon_target.setEditable(True)
        self.recon_target.lineEdit().setPlaceholderText('Un dominio tuyo o autorizado…')
        line.addWidget(self.recon_target, 2)
        self.recon_go = button('Reconocer', self.do_recon, primary=True)
        line.addWidget(self.recon_go)
        self.shodan_go = button('Shodan', self.do_shodan, 'Lo que Shodan ya sabe de esa IP (necesita API key)')
        line.addWidget(self.shodan_go)
        v.addLayout(line)
        key_row = QHBoxLayout()
        self.shodan_key = QLineEdit(seg.shodan_key())
        self.shodan_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.shodan_key.setPlaceholderText('Clave de Shodan (gratis en shodan.io) — se guarda solo en tu PC')
        key_row.addWidget(self.shodan_key, 1)
        key_row.addWidget(button('Guardar clave', self._save_shodan_key))
        v.addLayout(key_row)
        self.recon_verdict = head('', 14, '#c0ccd8')
        self.recon_verdict.setWordWrap(True)
        v.addWidget(self.recon_verdict)
        self.recon_out = QPlainTextEdit()
        self.recon_out.setReadOnly(True)
        mono(self.recon_out)
        self.recon_out.setPlaceholderText('whois, DNS y correos/subdominios públicos saldrán aquí.')
        v.addWidget(self.recon_out, 1)
        return page

    def sync_recon(self):
        here = [self.recon_target.itemText(i) for i in range(self.recon_target.count())]
        want = list(seg.extra()) + [h for h in seg.AUTHORIZED] + ['127.0.0.1']
        if want != here:
            cur = self.recon_target.currentText()
            self.recon_target.clear()
            self.recon_target.addItems(want)
            if cur:
                self.recon_target.setEditText(cur)

    def do_recon(self):
        target = self.recon_target.currentText().strip()
        if not target:
            return self.toast('Escribe un dominio.')
        self.recon_verdict.setText('Reconociendo ' + target + '… (puede tardar un poco)')
        self.recon_verdict.setStyleSheet('color:#c0ccd8;font-weight:bold;font-size:14px;')
        self.recon_go.setEnabled(False)
        self.work('recon', lambda: seg.recon(target), self.show_recon)
        return None

    def show_recon(self, rep):
        self.recon_go.setEnabled(True)
        self.recon_verdict.setText(('✓ ' if rep['ok'] else '') + rep['resumen'])
        self.recon_verdict.setStyleSheet(f'color:{"#7fe0b0" if rep["ok"] else "#ff7a7a"};font-weight:bold;font-size:14px;')
        if rep['ok']:
            self.recon_out.setPlainText('\n\n'.join('── ' + nombre + ' ──\n' + cuerpo for nombre, cuerpo in rep['bloques']))
            if camp.activa():
                try:
                    camp.anotar('', 'hallazgo', 'Recon de ' + rep.get('objetivo', ''), self.recon_out.toPlainText()[:2000])
                except Exception:
                    pass
        else:
            self.recon_out.setPlainText('')

    def _save_shodan_key(self):
        seg.set_shodan_key(self.shodan_key.text())
        self.toast('Clave de Shodan guardada.' if self.shodan_key.text().strip() else 'Clave de Shodan borrada.')

    def do_shodan(self):
        target = self.recon_target.currentText().strip()
        if not target:
            return self.toast('Escribe un dominio o IP.')
        key = seg.shodan_key()
        if not key:
            return self.toast('Pega tu clave de Shodan arriba y dale a «Guardar clave» primero.')
        self.recon_verdict.setText('Consultando Shodan…')
        self.recon_verdict.setStyleSheet('color:#c0ccd8;font-weight:bold;font-size:14px;')
        self.work('shodan', lambda: seg.shodan(target, key), self.show_shodan)
        return None

    def show_shodan(self, rep):
        self.recon_verdict.setText(('✓ ' if rep['ok'] else '✗ ') + rep['resumen'])
        self.recon_verdict.setStyleSheet(f'color:{"#7fe0b0" if rep["ok"] else "#ff7a7a"};font-weight:bold;font-size:14px;')
        self.recon_out.setPlainText(rep.get('salida', ''))

    # ---------- Retos: misiones guiadas contra tus labs ----------
    def make_retos(self):
        page = QScrollArea()
        page.setWidgetResizable(True)
        page.setFrameShape(QFrame.Shape.NoFrame)
        body = QWidget()
        v = QVBoxLayout(body)
        v.setContentsMargins(2, 2, 2, 2)
        v.setSpacing(8)
        self.retos_head = text('', 'muted')
        v.addWidget(self.retos_head)
        self.retos_body = QVBoxLayout()
        v.addLayout(self.retos_body)
        v.addStretch()
        page.setWidget(body)
        self._retos_built = False
        return page

    def sync_retos(self):
        hechos, total = retos.progreso()
        self.retos_head.setText(f'Misiones guiadas contra tus laboratorios. Llevas {hechos} de {total}. Levanta el laboratorio en «Campo de tiro» y sigue las pistas: se sueltan de una en una.')
        running = seg.running_labs()
        if 'juice-shop' in running:                                                # Juice Shop tiene marcador propio: se comprueba solo
            self.work('retos-auto', lambda: retos.auto_check('juice-shop', running['juice-shop']['url']), self._retos_auto_done)
        done = tuple(r['id'] for r in retos.todos() if r['hecho'])
        if self._retos_built and done == self.seen.get('retosdone'):
            return
        self.seen['retosdone'] = done
        self._retos_built = True
        while self.retos_body.count():
            old = self.retos_body.takeAt(0).widget()
            if old:
                old.deleteLater()
        for lab_id in seg.LABS:
            lab_retos = retos.para_lab(lab_id)
            if not lab_retos:
                continue
            self.retos_body.addWidget(text(seg.LABS[lab_id]['nombre'] + ('  ● en marcha' if lab_id in running else ''), 'eyebrow'))
            for r in lab_retos:
                self.retos_body.addWidget(self._reto_card(r))

    def _retos_auto_done(self, nuevos):
        if nuevos:
            self.toast(f'¡Resuelto solo! El marcador de Juice Shop ya cuenta {len(nuevos)} reto(s) como hecho(s).')
            self.sync_retos()

    def _reto_card(self, r):
        card = QFrame()
        card.setObjectName('card')
        lay = QVBoxLayout(card)
        lay.setContentsMargins(12, 9, 12, 9)
        top = QHBoxLayout()
        tick = '✓ ' if r['hecho'] else ''
        t = head(tick + r['titulo'], 14, '#7fe0b0' if r['hecho'] else '#c0ccd8')
        top.addWidget(t, 1)
        top.addWidget(text(r['nivel'] + (' · ' + r['herramienta'] if r['herramienta'] != '—' else ''), 'muted'))
        lay.addLayout(top)
        pide = text(r['pide'], 'muted')
        pide.setWordWrap(True)
        lay.addWidget(pide)
        hint_lbl = text('', 'muted')
        hint_lbl.setWordWrap(True)
        hint_lbl.setStyleSheet('color:#c9a86b;')
        lay.addWidget(hint_lbl)
        row = QHBoxLayout()
        state = {'n': 0}

        def pista():
            pistas = r['pistas'] + ['Solución: ' + r['solucion'], '' + r['flag']]
            if state['n'] < len(pistas):
                prev = hint_lbl.text()
                hint_lbl.setText((prev + '\n' if prev else '') + '• ' + pistas[state['n']])
                state['n'] += 1

        row.addWidget(button('Pista', pista))

        def toggle():
            now = retos.marcar(r['id'], not r['hecho'])
            r['hecho'] = now
            self.sync_retos()
        row.addWidget(button('Hecho ✓' if not r['hecho'] else 'Desmarcar', toggle))
        row.addStretch()
        lay.addLayout(row)
        return card

    # ---------- Chuleta: sintaxis y payloads a un clic ----------
    def make_chuleta(self):
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(9)
        v.addWidget(text('La sintaxis de cada herramienta y los payloads típicos, a un clic. Copia y pega en tus laboratorios. Botón «Copiar» en cada línea.', 'muted'))
        line = QHBoxLayout()
        self.chul_pick = QComboBox()
        for exe in chuleta.herramientas():
            self.chul_pick.addItem(exe, exe)
        for fam in chuleta.PAYLOADS:
            self.chul_pick.addItem('◆ ' + fam, 'payload:' + fam)
        self.chul_pick.currentIndexChanged.connect(self.sync_chuleta)
        line.addWidget(self.chul_pick, 1)
        line.addStretch()
        v.addLayout(line)
        self.chul_scroll = QScrollArea()
        self.chul_scroll.setWidgetResizable(True)
        self.chul_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.chul_host = QWidget()
        self.chul_body = QVBoxLayout(self.chul_host)
        self.chul_body.setContentsMargins(2, 2, 2, 2)
        self.chul_scroll.setWidget(self.chul_host)
        v.addWidget(self.chul_scroll, 1)
        return page

    def sync_chuleta(self, *_):
        data = self.chul_pick.currentData()
        if data == self.seen.get('chul'):
            return
        self.seen['chul'] = data
        while self.chul_body.count():
            old = self.chul_body.takeAt(0).widget()
            if old:
                old.deleteLater()
        if data and data.startswith('payload:'):
            fam = data.split(':', 1)[1]
            self.chul_body.addWidget(text('Pégalos en los campos de tus laboratorios para ver cómo reaccionan. Nunca contra algo que no sea tuyo.', 'muted'))
            for payload, nota in chuleta.PAYLOADS.get(fam, []):
                self.chul_body.addWidget(self._chuleta_row(nota, payload))
        else:
            ch = chuleta.para(data)
            if ch:
                self.chul_body.addWidget(text(ch['sobre'], 'muted'))
                for que, cmd in ch['lineas']:
                    self.chul_body.addWidget(self._chuleta_row(que, cmd))
        self.chul_body.addStretch()

    def _chuleta_row(self, label, command):
        return copybox(self.screen, label, command)

    # ---------- Campañas: carpeta por objetivo + informe ----------
    def make_campaigns(self):
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(9)
        v.addWidget(text('Cada campaña guarda todo lo de un objetivo: escaneos, hallazgos y capturas, con su línea de tiempo. Elige la campaña activa arriba a la derecha y lo que audites se irá apuntando aquí.', 'muted'))
        line = QHBoxLayout()
        self.camp_new = QLineEdit()
        self.camp_new.setPlaceholderText('Nombre de una campaña nueva…')
        line.addWidget(self.camp_new, 1)
        line.addWidget(button('Crear', self._create_campaign, primary=True))
        line.addWidget(button('Informe', self._report_campaign, 'Genera el informe en Markdown de la campaña activa'))
        line.addWidget(button('Comparar escaneos', self._diff_campaign, 'Qué puertos han cambiado desde el escaneo anterior'))
        line.addWidget(button('Borrar', self._delete_campaign))
        v.addLayout(line)
        self.camp_title = head('', 15, RED)
        v.addWidget(self.camp_title)
        self.camp_diff = text('', 'muted')
        self.camp_diff.setWordWrap(True)
        v.addWidget(self.camp_diff)
        self.camp_timeline = table('Hora', 'Tipo', 'Qué', wide=2)
        v.addWidget(self.camp_timeline, 1)
        return page

    def sync_campanas(self):
        act = camp.activa()
        if not act:
            self.camp_title.setText('Sin campaña activa — crea una o elígela arriba.')
            fill(self.camp_timeline, [])
            self.camp_diff.setText('')
            return
        m = camp.meta(act)
        evs = camp.eventos(act)
        self.camp_title.setText('● ' + m.get('nombre', act) + (' · ' + m['objetivo'] if m.get('objetivo') else '') + f'  ({len(evs)} eventos)')
        rows = []
        for e in evs:
            rows.append((time.strftime('%H:%M:%S', time.localtime(e['at'])), e['tipo'], e['titulo']))
        fill(self.camp_timeline, rows)
        for i, e in enumerate(evs):
            item = self.camp_timeline.item(i, 1)
            if item:
                col = {'escaneo': '#4f9fe0', 'hallazgo': '#ff7a7a', 'ataque': '#ff7a7a', 'captura': '#c9822b'}.get(e['tipo'], '#8a9aa8')
                item.setForeground(QColor(col))

    def _create_campaign(self):
        nombre = self.camp_new.text().strip()
        if not nombre:
            return self.toast('Escribe un nombre.')
        camp.crear(nombre)
        self.camp_new.clear()
        self.seen['camppick'] = None
        self.sync_campaign_picker()
        self.sync_campanas()
        self.toast('Campaña «' + nombre + '» creada y activa.')
        return None

    def _report_campaign(self):
        act = camp.activa()
        if not act:
            return self.toast('No hay campaña activa.')

        def done(data):
            ruta, _texto = data
            self.toast('Informe guardado: ' + str(ruta))
            self.hub.bridge.OpenWeb('file://' + str(ruta))
        self.work('informe', lambda: camp.informe(act), done)
        return None

    def _diff_campaign(self):
        act = camp.activa()
        if not act:
            return self.toast('No hay campaña activa.')
        d = camp.diff_escaneos(act)
        self.camp_diff.setText('' + d['motivo'])
        self.camp_diff.setStyleSheet('color:#c9a86b;' if d['ok'] else 'color:#8a9aa8;')
        return None

    def _delete_campaign(self):
        act = camp.activa()
        if not act:
            return self.toast('No hay campaña activa.')
        ask = QMessageBox.question(self, 'Borrar campaña', f'¿Borrar la campaña «{camp.meta(act).get("nombre", act)}» y todo lo guardado en ella?',
                                   QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel, QMessageBox.StandardButton.Cancel)
        if ask != QMessageBox.StandardButton.Yes:
            return None
        camp.borrar(act)
        self.seen['camppick'] = None
        self.sync_campaign_picker()
        self.sync_campanas()
        self.toast('Campaña borrada.')
        return None

    # ---------- Actividad: el panel hacker (lo que antes era la ciudad) ----------
    def make_activity(self):
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(9)
        v.addWidget(text('Lo que están haciendo Codex, Claude y el resto del equipo ahora mismo, en modo operaciones.', 'muted'))
        self.act_table = table('Agente', 'Estado', 'Tarea', wide=2)
        v.addWidget(self.act_table, 2)
        v.addWidget(text('Registro', 'eyebrow'))
        self.act_log = QListWidget()
        v.addWidget(self.act_log, 1)
        return page

    def sync_actividad(self):
        state = self.hub.state.get('sample', {}).get('agents', {}) or {}
        labels = state.get('_labels', {})
        from nimbo_equipo import TEAM
        rows = []
        for key, role in TEAM.items():
            busy = labels.get(key, '◌ EN ESPERA')
            rows.append((role.title, '● ACTIVO' if busy and 'ESPERA' not in busy else '◌ en espera', busy.replace('◌ EN ESPERA', '—')))
        from legacy_investigacion import core as research
        for job in [r for r in research.records() if r.get('kind')][:8]:
            state = job.get('status', '')
            label = '● ACTIVO' if state == 'ejecutando' else 'Ⅱ PAUSADO' if state == 'pausado' else state
            rows.append(('Investigación / ' + job.get('title', ''), label, str(job.get('target', ''))[:180]))
        fill(self.act_table, rows)
        for i, (_, estado, _t) in enumerate(rows):
            item = self.act_table.item(i, 1)
            if item:
                item.setForeground(QColor('#2fbf7a' if 'ACTIVO' in estado else '#6d7d8c'))
        trail = state.get('_trail', [])
        if trail != self.seen.get('trail'):
            self.seen['trail'] = list(trail)
            self.act_log.clear()
            for line in trail[-40:]:
                self.act_log.addItem('▚ ' + str(line))

    # ---------- Objetivos ----------
    def make_targets(self):
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(9)
        v.addWidget(text('La regla de oro: solo se audita lo tuyo (tu máquina y tu LAN), tus laboratorios, y los sitios públicos que publican que autorizan pruebas. Lo demás se bloquea.', 'muted'))
        self.tlist = table('Objetivo', 'Permiso', 'Por qué', wide=2)
        v.addWidget(self.tlist, 1)
        line = QHBoxLayout()
        self.newt = QLineEdit()
        self.newt.setPlaceholderText('Añadir un objetivo MÍO o con permiso por escrito (dominio o IP)')
        line.addWidget(self.newt, 1)
        line.addWidget(button('Es mío / tengo permiso → añadir', self.add_target))
        v.addLayout(line)
        rmline = QHBoxLayout()
        self.rmt = QLineEdit()
        self.rmt.setPlaceholderText('Quitar uno de los que añadiste (ya no es tuyo, o te equivocaste)')
        rmline.addWidget(self.rmt, 1)
        rmline.addWidget(button('Quitar', self.remove_target))
        v.addLayout(rmline)
        v.addWidget(text('PLATAFORMAS PARA APRENDER (autorizadas dentro de su cuenta o VPN)', 'eyebrow'))
        grid = QGridLayout()
        for i, (name, url, about) in enumerate(seg.PLATFORMS):
            card = QFrame()
            card.setObjectName('card')
            lay = QVBoxLayout(card)
            lay.setContentsMargins(12, 8, 12, 8)
            top = QHBoxLayout()
            top.addWidget(head(name, 13), 1)
            top.addWidget(button('Abrir', lambda u=url: self.hub.bridge.OpenWeb(u)))
            lay.addLayout(top)
            ab = text(about, 'muted')
            ab.setWordWrap(True)
            lay.addWidget(ab)
            grid.addWidget(card, i // 2, i % 2)
        v.addLayout(grid)
        return page

    def sync_objetivos(self):
        rows = seg.targets()
        fill(self.tlist, [(r['host'], BADGE.get(r['tipo'], ('—', '#888'))[0], r['nota']) for r in rows])
        for i, r in enumerate(rows):
            item = self.tlist.item(i, 1)
            if item:
                item.setForeground(QColor(BADGE.get(r['tipo'], ('', '#888'))[1]))

    def add_target(self):
        host = self.newt.text().strip()
        if not host:
            return self.toast('Escribe un dominio o IP.')
        ask = QMessageBox.question(self, 'Confirmar que es tuyo', f'¿Confirmas que {host} es tuyo o que tienes permiso por escrito para auditarlo?\n\nAtacar algo sin permiso es ilegal.',
                                   QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel, QMessageBox.StandardButton.Cancel)
        if ask != QMessageBox.StandardButton.Yes:
            return None
        try:
            seg.remember_target(host, 'Confirmado como propio o con permiso.')
        except ERRORS as error:
            return self.toast(str(error))
        self.newt.clear()
        self.sync_objetivos()
        self.toast('Añadido. Ya puedes auditarlo.')
        return None

    def remove_target(self):
        host = seg.host_of(self.rmt.text().strip())
        if not host or host not in seg.extra():
            return self.toast('Ese no está en tus objetivos añadidos (los de siempre no se pueden quitar).')
        seg.forget_target(host)
        self.rmt.clear()
        self.sync_objetivos()
        self.toast('Quitado de tus objetivos.')
        return None


class Wall(QWidget):
    """El muro de la segunda pantalla: mapa de la LAN y estado, sin tocar nada."""

    def __init__(self, screen):
        super().__init__()
        self.screen, self.hub = screen, screen.hub
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 2, 4, 4)
        v.setSpacing(8)
        v.addWidget(head('Muro de vigilancia', 20, RED))
        self.radar = Radar(lambda ip: None)
        v.addWidget(self.radar, 3)
        row = QHBoxLayout()
        self.labs = QFrame()
        self.labs.setObjectName('card')
        ll = QVBoxLayout(self.labs)
        ll.addWidget(text('Laboratorios', 'eyebrow'))
        self.labs_state = head('—', 13, '#c0ccd8')
        self.labs_state.setWordWrap(True)
        ll.addWidget(self.labs_state, 1)
        self.feed = QFrame()
        self.feed.setObjectName('card')
        fl = QVBoxLayout(self.feed)
        fl.addWidget(text('Tu máquina', 'eyebrow'))
        self.feed_state = head('—', 12, '#c0ccd8')
        self.feed_state.setWordWrap(True)
        fl.addWidget(self.feed_state, 1)
        row.addWidget(self.labs, 1)
        row.addWidget(self.feed, 1)
        v.addLayout(row, 2)
        self.clock = QTimer(self)
        self.clock.setInterval(5000)
        self.clock.timeout.connect(self.refresh)
        self.spin = QTimer(self)
        self.spin.setInterval(90)
        self.spin.timeout.connect(self.radar.update)

    def showEvent(self, _):
        self.clock.start()
        self.spin.start()
        self.refresh()

    def hideEvent(self, _):
        self.clock.stop()
        self.spin.stop()

    def refresh(self):
        def safe():
            try:
                return (seg.own_ips(), seg.gateway(), seg.neighbors(), seg.running_labs(), seg.firewall(), len(seg.listening())), ''
            except ERRORS as error:
                return None, str(error)[:120]

        def done(result):
            data, _ = result
            if not data:
                return
            ips, gw, neigh, labs, fw, ports = data
            center = ips[0][1].split('/')[0] if ips else 'este PC'
            nodes = neigh or ([(gw, '', 'router')] if gw else [])
            self.radar.set(center, gw, nodes)
            self.labs_state.setText('\n'.join('● ' + v['nombre'] + ' — ' + v['url'] for v in labs.values()) or 'Ninguno en marcha.')
            self.feed_state.setText(f'{fw}\n{ports} puertos a la escucha\nPuerta de enlace: {gw or "—"}')
        self.hub.submit('legacy-wall', safe, done)
