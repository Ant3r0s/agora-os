"""Modo Legacy: el centro de operaciones. Panel de tu máquina, campo de tiro, herramientas, auditorías y objetivos."""
import math
import time

from PyQt6.QtCore import Qt, QTimer, QPointF
from PyQt6.QtGui import QColor, QFont, QGuiApplication, QPainter, QPen
from PyQt6.QtWidgets import (QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                             QMessageBox, QPlainTextEdit, QScrollArea, QStackedWidget, QVBoxLayout, QWidget)

import nimbo_seguridad as seg
from conversacion import button
from extras import text
from utilidades_vista import fill
from PyQt6.QtWidgets import QTableWidget, QHeaderView

RED = '#ff5a5a'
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
        screen.toast('Modo Legacy', 'Copiado. Pégalo en Konsole.')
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
        for i in range(1, 4):
            p.setPen(QPen(QColor(90, 120, 140, 70), 1))
            p.drawEllipse(QPointF(cx, cy), rad * i / 3, rad * i / 3)
        p.setPen(QPen(QColor(120, 40, 50, 120), 1))
        for a in range(0, 360, 30):
            p.drawLine(QPointF(cx, cy), QPointF(cx + math.cos(math.radians(a)) * rad, cy + math.sin(math.radians(a)) * rad))
        sweep = (time.time() * 1.2) % (2 * math.pi)
        p.setPen(QPen(QColor(255, 90, 90, 150), 2))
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
        p.setPen(QColor('#ffd0d0'))
        p.setFont(QFont('Noto Sans', 8, QFont.Weight.Bold))
        p.drawText(QPointF(cx + 14, cy + 4), self.center)


class Legacy(QWidget):
    """El centro de operaciones completo (pantalla principal)."""

    def __init__(self, screen):
        super().__init__()
        self.screen, self.hub, self.seen = screen, screen.hub, {}
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(10)
        banner = QHBoxLayout()
        banner.addWidget(head('NIMBO ▚ LEGACY', 23, RED))
        banner.addWidget(text('CENTRO DE OPERACIONES · AUDITORÍA Y APRENDIZAJE', 'muted'))
        banner.addStretch()
        self.scope = text('Solo lo tuyo o lo que autorice.', 'muted')
        banner.addWidget(self.scope)
        box.addLayout(banner)
        line, self.tabs, self.stack = QHBoxLayout(), {}, QStackedWidget()
        for key, name, make in (('panel', 'Panel', self.make_panel), ('campo', 'Campo de tiro', self.make_labs),
                                ('tools', 'Herramientas', self.make_tools), ('auditar', 'Auditar', self.make_audit), ('objetivos', 'Objetivos', self.make_targets)):
            b = button(name, lambda k=key: self.show(k))
            b.setCheckable(True)
            line.addWidget(b)
            view = make()
            self.tabs[key] = (b, view)
            self.stack.addWidget(view)
        line.addStretch()
        box.addLayout(line)
        box.addWidget(self.stack, 1)
        self.clock = QTimer(self)
        self.clock.setInterval(4000)
        self.clock.timeout.connect(self.refresh)
        self.show('panel')

    # ---------- utilidades ----------
    def toast(self, msg):
        self.screen.toast('Modo Legacy', msg)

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
        self.hub.native.launch({'id': 'org.kde.konsole.desktop', 'name': 'Legacy', 'argv': argv, 'any_new': True}, self.screen)

    def show(self, key):
        for k, (b, view) in self.tabs.items():
            b.setChecked(k == key)
            if k == key:
                self.stack.setCurrentWidget(view)
        self.refresh()

    def current(self):
        return next((k for k, (b, v) in self.tabs.items() if v is self.stack.currentWidget()), 'panel')

    def showEvent(self, _):
        self.clock.start()
        self.refresh()

    def hideEvent(self, _):
        self.clock.stop()

    def refresh(self):
        getattr(self, 'sync_' + self.current(), lambda: None)()

    # ---------- Panel: tu máquina ----------
    def make_panel(self):
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(10)
        top = QHBoxLayout()
        self.fw = QFrame()
        self.fw.setObjectName('card')
        fwl = QVBoxLayout(self.fw)
        fwl.addWidget(text('CORTAFUEGOS', 'eyebrow'))
        self.fw_state = head('—', 14, '#c0ccd8')
        self.fw_state.setWordWrap(True)
        fwl.addWidget(self.fw_state, 1)
        self.net = QFrame()
        self.net.setObjectName('card')
        nl = QVBoxLayout(self.net)
        nl.addWidget(text('TU RED', 'eyebrow'))
        self.net_state = head('—', 13, '#c0ccd8')
        self.net_state.setWordWrap(True)
        nl.addWidget(self.net_state, 1)
        nl.addWidget(button('Barrer mi LAN', self.do_sweep, 'Descubre qué equipos hay vivos en tu red (suave)'))
        top.addWidget(self.fw, 1)
        top.addWidget(self.net, 1)
        v.addLayout(top)
        grid = QHBoxLayout()
        left = QVBoxLayout()
        left.addWidget(text('PUERTOS A LA ESCUCHA EN TU MÁQUINA', 'eyebrow'))
        self.ports = table('Proto', 'Dirección', 'Programa', wide=1)
        left.addWidget(self.ports, 1)
        right = QVBoxLayout()
        right.addWidget(text('ACCESOS RECIENTES', 'eyebrow'))
        self.auth = QListWidget()
        right.addWidget(self.auth, 1)
        grid.addLayout(left, 3)
        grid.addLayout(right, 2)
        v.addLayout(grid, 1)
        return page

    def sync_panel(self):
        def done(data):
            fw, ips, gw, ports, auth = data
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
        self.work('panel', lambda: (seg.firewall(), seg.own_ips(), seg.gateway(), seg.listening(), seg.auth_events()), done)

    def do_sweep(self):
        self.toast('Barriendo tu red…')
        self.work('sweep', seg.sweep, lambda r: self.toast(r[1]))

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
        v.addWidget(text('LABORATORIOS', 'eyebrow'))
        self.lab_grid = QGridLayout()
        self.lab_grid.setSpacing(10)
        v.addLayout(self.lab_grid)
        self.lab_cards = {}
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
            lay.addWidget(state)
            row = QHBoxLayout()
            go = button('Levantar', lambda i=lab_id: self.start_lab(i), primary=True)
            stop = button('Parar', lambda i=lab_id: self.stop_lab(i))
            opn = button('Abrir', lambda i=lab_id: self.open_lab(i))
            for b in (go, stop, opn):
                row.addWidget(b)
            row.addStretch()
            lay.addLayout(row)
            self.lab_grid.addWidget(card, i // 2, i % 2)
            self.lab_cards[lab_id] = (state, go, stop, opn)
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
                self.setup_box.addWidget(text('PREPARAR EL CAMPO DE TIRO', 'eyebrow'))
                for s in pending:
                    self.setup_box.addWidget(copybox(self.screen, ('⚠ ' if s['estado'] == 'falta' else '◐ ') + s['titulo'] + ' · ' + s['detalle'], s['orden']) if s['orden'] else text('✓ ' + s['titulo'], 'muted'))
        for lab_id, (state, go, stop, opn) in self.lab_cards.items():
            live = lab_id in running
            state.setText('● EN MARCHA · ' + running[lab_id]['url'] if live else ('Motor: ' + eng if eng else 'Necesitas Docker (mira arriba)'))
            state.setStyleSheet('color:#7fe0b0;font-weight:bold;' if live else 'color:#6d7d8c;')
            go.setEnabled(not live and bool(eng))
            stop.setEnabled(live)
            opn.setEnabled(live)

    def start_lab(self, lab_id):
        self.toast('Levantando ' + seg.LABS[lab_id]['nombre'] + '… (la primera vez baja la imagen y tarda)')
        self.work('start', lambda: seg.start_lab(lab_id), lambda url: (self.toast('En marcha: ' + url), self.sync_campo()))

    def stop_lab(self, lab_id):
        self.work('stop', lambda: (seg.stop_lab(lab_id), 'parado'), lambda _: (self.toast('Parado.'), self.sync_campo()))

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
        rack = seg.tool_rack()
        for group, items in rack.items():
            v.addWidget(text(group.upper(), 'eyebrow'))
            for it in items:
                card = QFrame()
                card.setObjectName('card')
                lay = QHBoxLayout(card)
                lay.setContentsMargins(12, 7, 12, 7)
                col = QVBoxLayout()
                col.setSpacing(1)
                col.addWidget(head(it['nombre'] + ('' if it['instalado'] else '  ·  no instalado'), 14, '#c0ccd8' if it['instalado'] else '#6d7d8c'))
                col.addWidget(text(it['para'] + (f"  ·  practica: {it['practica']}" if it['practica'] != '—' else ''), 'muted'))
                lay.addLayout(col, 1)
                if it['instalado']:
                    lay.addWidget(button('Abrir', lambda i=it: self.launch_tool(i)))
                else:
                    lay.addWidget(button('Instalar', lambda i=it: self.copy_install(i)))
                v.addWidget(card)
        v.addStretch()
        page.setWidget(body)
        return page

    def sync_tools(self):
        self.tools_head.setText(f'{seg.installed_count()} herramientas instaladas. Las que falten, el botón te copia la orden para instalarlas. «Abrir» las lanza en Konsole con una orden de ejemplo contra un objetivo permitido.')

    def launch_tool(self, it):
        if it['exe'] in seg.GUI_TOOLS:
            self.hub.native.launch({'id': it['exe'] + '.desktop', 'name': it['nombre'], 'argv': [it['exe']], 'any_new': True}, self.screen)
            return
        prep = seg.prepare(it['exe'], '')
        self.konsole(prep['argv'])
        self.toast('Abierto en Konsole. Revisa la orden antes de darle a Enter.')

    def copy_install(self, it):
        cmd = 'sudo pacman -S --needed ' + it['paquete']
        QGuiApplication.clipboard().setText(cmd)
        self.toast('Copiado: ' + cmd)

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
        line.addWidget(self.kind, 1)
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

    def do_audit(self):
        target = self.target.currentText().strip()
        kind = self.kind.currentData()
        if not target:
            return self.toast('Escribe o elige un objetivo.')
        ok, why = seg.allowed(target, 'scan' if kind in ('puertos', 'servicios', 'tls') else 'web')
        if not ok:
            self.verdict.setText('🔒 ' + why)
            self.verdict.setStyleSheet('color:#ff7a7a;font-weight:bold;font-size:14px;')
            self.out.setPlainText('')
            return None
        self.verdict.setText('Auditando ' + target + '…')
        self.verdict.setStyleSheet('color:#c0ccd8;font-weight:bold;font-size:14px;')
        self.run.setEnabled(False)
        self.work('audit', lambda: seg.audit(kind, target), self.show_audit)
        return None

    def show_audit(self, rep):
        self.run.setEnabled(True)
        self.verdict.setText(('✓ ' if rep['ok'] else '✗ ') + rep['resumen'])
        self.verdict.setStyleSheet(f'color:{"#7fe0b0" if rep["ok"] else "#ff7a7a"};font-weight:bold;font-size:14px;')
        self.out.setPlainText((('$ ' + rep['orden'] + '\n\n') if rep['orden'] else '') + rep['salida'])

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


class Wall(QWidget):
    """El muro de la segunda pantalla: mapa de la LAN y estado, sin tocar nada."""

    def __init__(self, screen):
        super().__init__()
        self.screen, self.hub = screen, screen.hub
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 2, 4, 4)
        v.setSpacing(8)
        v.addWidget(head('NIMBO ▚ LEGACY · MURO DE OPERACIONES', 20, RED))
        self.radar = Radar(lambda ip: None)
        v.addWidget(self.radar, 3)
        row = QHBoxLayout()
        self.labs = QFrame()
        self.labs.setObjectName('card')
        ll = QVBoxLayout(self.labs)
        ll.addWidget(text('LABORATORIOS', 'eyebrow'))
        self.labs_state = head('—', 13, '#c0ccd8')
        self.labs_state.setWordWrap(True)
        ll.addWidget(self.labs_state, 1)
        self.feed = QFrame()
        self.feed.setObjectName('card')
        fl = QVBoxLayout(self.feed)
        fl.addWidget(text('TU MÁQUINA', 'eyebrow'))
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
