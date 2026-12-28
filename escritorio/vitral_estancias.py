"""Conexiones y Sistema, hechas con las piezas de vidrio. Todo sale de datos y acciones que ya existían."""
import re
import subprocess
from functools import partial
from pathlib import Path

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import QHBoxLayout, QSlider, QVBoxLayout, QWidget

import datos
import luz
from vitral_piezas import Aro, Placa, button, column, label, tiles

GOOD, WARN, OFF = '#2fd3a0', '#f5b21d', '#8aa3ad'
SERVICES = (                                             # nombre en los datos, título, qué da, proveedor, web
    ('Gmail', 'Gmail', 'Google', 'https://mail.google.com/', 'calendario'),
    ('Google Calendar', 'Google Calendar', 'Google', 'https://calendar.google.com/', 'calendario'),
    ('GitHub', 'GitHub', 'GitHub', 'https://github.com/Ant3r0s', 'taller'),
    ('Slack', 'Slack', 'Slack', 'https://app.slack.com/', 'conexiones'),
    ('Notion', 'Notion', 'Notion', 'https://www.notion.so/', 'memoria'),
    ('WhatsApp', 'WhatsApp', 'WhatsApp', 'https://web.whatsapp.com/', 'telegram'),
    ('OpenAI', 'OpenAI', 'OpenAI', 'https://platform.openai.com/', 'gpt'),
    ('Anthropic', 'Anthropic', 'Anthropic', 'https://console.anthropic.com/', 'claude'),
    ('Gemini', 'Gemini', 'Gemini', 'https://aistudio.google.com/', 'web'))


def shade(state):
    """El color dice cómo está: verde listo, ámbar por comprobar, gris sin conectar."""
    low = state.lower()
    if any(w in low for w in ('autorizar', 'sin clave', 'sin conex', 'sin respuesta')):
        return OFF
    return WARN if any(w in low for w in ('revisar', 'sin probar', 'comprobando', 'público', 'caduc')) else GOOD


class Conexiones(QWidget):
    """Cada servicio es una losa: el color dice si está listo; al pulsarla, lo conectas o lo abres."""

    def __init__(self, screen):
        super().__init__()
        self.screen, self.seen = screen, None
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)
        head = QHBoxLayout()
        head.addWidget(label('Conexiones', 'title'))
        self.count = label('', 'muted', False)
        head.addWidget(self.count)
        head.addStretch()
        head.addWidget(button('Comprobar ahora', screen.hub.refresh_connections))
        root.addLayout(head)
        area, box = column(space=12)
        root.addWidget(area, 1)
        rows = [(name, 'Comprobando…', OFF, partial(self.choose, key, provider, url), icon) for key, name, provider, url, icon in SERVICES]
        grid, made = tiles(rows, 3, screen.compact)
        self.stones = {key: made[name] for key, name, *_ in SERVICES}
        box.addLayout(grid)
        pair = QHBoxLayout()
        pair.setSpacing(12)
        mine = Placa('Lo que Claude tiene conectado', '#ff8a63', 21)
        mine.head.addWidget(button('Añadir en Claude', lambda: screen.web('https://claude.ai/customize/connectors'), tip='Abre los conectores de tu cuenta de Claude'))
        self.linked = label('')
        mine.box.addWidget(self.linked)
        mine.box.addWidget(label('Ágora los usa cuando piensa con Claude.', 'muted'))
        mine.box.addStretch()
        pair.addWidget(mine, 1)
        here = Placa('En este equipo', '#7cc4f0', 8)
        self.local = label('')
        here.box.addWidget(self.local)
        line = QHBoxLayout()
        line.addWidget(button('Abrir mis proyectos', lambda: screen.hub.bridge.OpenPath(str(Path.home() / 'Documents/Taller/Proyectos'))))
        line.addWidget(button('Conectar Telegram', screen.open_telegram))
        line.addStretch()
        here.box.addLayout(line)
        here.box.addStretch()
        pair.addWidget(here, 1)
        box.addLayout(pair)
        box.addWidget(label('Las claves se guardan en el llavero de este equipo. Que haya una clave no garantiza que el servicio la acepte.', 'muted'))
        box.addStretch()

    def choose(self, key, provider, url):
        from PyQt6.QtGui import QCursor
        from PyQt6.QtWidgets import QMenu
        menu = QMenu(self)
        menu.addAction('Abrir ' + key, lambda: self.screen.web(url))
        menu.addAction('Conectar o cambiar la cuenta', lambda: self.screen.connect_account(provider))
        menu.addAction('Comprobar', self.screen.hub.refresh_connections)
        menu.exec(QCursor.pos())

    def tell(self, state):
        import nimbo_claude
        rows, docker = (state.get('connections') or {}).get('rows', {}), (state.get('docker') or {}).get('ok')
        linked = nimbo_claude.accounts()
        now = repr((rows, docker, linked))
        if now == self.seen:
            return
        self.seen, ready = now, 0
        for key, stone in self.stones.items():
            text = rows.get(key, 'Comprobando…')
            stone.tell(text, shade(text))
            ready += shade(text) == GOOD
        self.count.setText(f'{ready} de {len(self.stones)} listas')
        self.linked.setText('\n'.join(f"{a['name']}: {'listo' if a['ok'] else a['detail']}" for a in linked) or 'Nada todavía. Añade ahí Gmail, la agenda o lo que uses.')
        self.local.setText(f"Docker: {'en marcha' if docker else 'parado'}\nAplicaciones, archivos, proyectos, rutinas, visión, voz y ventanas: listos")


class Sistema(QWidget):
    """Cómo está el equipo y sus mandos de siempre, sin buscar en menús."""

    def __init__(self, screen):
        super().__init__()
        self.screen, compact = screen, screen.compact
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)
        root.addWidget(label('Sistema', 'title'))
        area, box = column(space=12)
        root.addWidget(area, 1)
        top = QHBoxLayout()
        top.setSpacing(12)
        state = Placa('Cómo va el equipo', '#2fd3a0', 4)
        state.head.addWidget(button('Monitor', lambda: screen.command_app(['/usr/bin/python', str(Path(__file__).resolve().parent / 'monitor.py')], 'org.nimbo.Monitor')))
        rings, self.rings = QHBoxLayout(), {}
        for key, title, color in (('cpu', 'Procesador', '#7cc4f0'), ('mem', 'Memoria', '#b78af0'), ('disk', 'Disco', '#f5b21d'), ('temp', 'Temperatura', '#ff8f6b'), ('battery', 'Batería', '#2fd3a0')):
            self.rings[key] = Aro(title, color, compact)
            rings.addWidget(self.rings[key], 1)
        state.box.addLayout(rings)
        self.note = label('', 'muted')
        state.box.addWidget(self.note)
        top.addWidget(state, 3)
        hands = Placa('Mandos', '#ff8f6b', 9)
        self.volume, self.light = self.slider(hands, 'Sonido', self.set_volume), self.slider(hands, 'Brillo', lambda v: self.set_light('portatil', v))
        self.outside, self.out_id = self.slider(hands, 'El de fuera', lambda v: self.set_light(self.out_id, v)), None
        self.show_outside(None)
        line = QHBoxLayout()
        for text, fn in (('Silenciar', lambda: self.run(['wpctl', 'set-mute', '@DEFAULT_AUDIO_SINK@', 'toggle'])), ('Pausa / seguir', lambda: self.run(['playerctl', 'play-pause'])),
                         ('Bloquear', lambda: self.run(['loginctl', 'lock-session']))):
            line.addWidget(button(text, fn))
        hands.box.addLayout(line)
        line = QHBoxLayout()
        for text, fn in (('Reiniciar', lambda: screen.power('reboot')), ('Apagar', lambda: screen.power('poweroff')), ('Más opciones', screen.session_menu)):
            line.addWidget(button(text, fn))
        hands.box.addLayout(line)
        hands.box.addStretch()
        top.addWidget(hands, 2)
        box.addLayout(top)

        def own(part):
            return lambda: screen.command_app(['/usr/bin/python', str(Path(__file__).with_name('ajustes.py')), part], 'org.nimbo.Ajustes')
        grid, _ = tiles([
            ('Ajustes', 'Todo el equipo en una ventana', '#25c0c8', own('red'), 'ajustes'),
            ('Pantallas', 'Tamaño, escala y brillo', '#7cc4f0', own('pantallas'), 'apps'),
            ('Fondo de esta pantalla', 'La vidriera, la ciudad que se abre y la hora', '#ee4f9b', self.scenery, 'ciudad'),
            ('Wi-Fi', 'Redes y VPN', '#25c0c8', own('red'), 'web'),
            ('Bluetooth', 'Auriculares, ratón y más', '#5a8df0', lambda: screen.open_compa('bluetooth'), 'conexiones'),
            ('Cámara', 'Mírate antes de una llamada', '#1fbf83', lambda: screen.open_compa('camara'), 'm_camera'),
            ('Gestos con la mano', 'Volumen, música, retrato y fiesta', '#ee4f9b', screen.gestures, 'juegos'),
            ('Entrada y salida de sonido', 'Altavoz, micrófono y HDMI', '#ff8f6b', own('sonido'), 'juegos'),
            ('Archivos', 'Tu carpeta personal', '#4f9cf5', lambda: screen.command_app(['dolphin', '--new-window', str(Path.home())], 'org.kde.dolphin'), 'archivos'),
            ('Memoria y trabajos de IA', 'Qué hay en marcha y cómo pararlo', '#b78af0', screen.ram_menu, 'memoria'),
            ('Qué puede hacer Ágora', 'Permisos y rutinas', '#f5b21d', lambda: screen.page('routines'), 'encargos'),
            ('Terminal', 'Aquí abajo, sin salir', '#7cf0b4', lambda: __import__('terminales_estancia').manager(screen.hub).new(screen), 'terminal')], 3, compact)
        box.addLayout(grid)
        box.addStretch()
        self.beat = QTimer(self)
        self.beat.setInterval(2000)
        self.beat.timeout.connect(self.tell)

    def slider(self, card, title, fn):
        line, bar = QHBoxLayout(), QSlider(Qt.Orientation.Horizontal)
        name = label(title, '', False)
        name.setMinimumWidth(70)
        line.addWidget(name)
        bar.setRange(0, 100)
        bar.name = name
        bar.setAccessibleName(title)
        bar.sliderReleased.connect(lambda: fn(bar.value()))
        line.addWidget(bar, 1)
        card.box.addLayout(line)
        return bar

    def scenery(self):
        from PyQt6.QtGui import QCursor
        from PyQt6.QtWidgets import QMenu
        menu = QMenu(self)
        self.screen.wall_menu(menu)
        self.screen.scene_menu(menu.addMenu('Lo que abre el icono Ciudad'))
        menu.addSeparator()
        self.screen.hour_menu(menu)
        menu.exec(QCursor.pos())

    @staticmethod
    def run(argv):
        try:
            subprocess.Popen(argv)
        except OSError:
            pass

    def set_volume(self, value):
        self.run(['wpctl', 'set-volume', '@DEFAULT_AUDIO_SINK@', f'{value}%'])

    def set_light(self, ident, value):
        if ident:
            self.screen.hub.submit('brillo-' + ident, lambda: luz.put(ident, value), lambda ok: ok or self.screen.toast('Brillo', 'Esa pantalla no ha contestado. Prueba otra vez o usa sus botones.'))

    def show_outside(self, row):
        self.out_id = row['id'] if row else None
        for w in (self.outside, self.outside.name):
            w.setVisible(bool(row))
        if row and not self.outside.isSliderDown():
            self.outside.setValue(row['valor'])

    def showEvent(self, event):
        super().showEvent(event)
        self.beat.start()
        self.tell()

        def read():
            loud, rows = re.search(r'Volume: ([0-9.]+)', datos.sound() or ''), luz.screens()
            return round(float(loud[1]) * 100) if loud else None, next((r['valor'] for r in rows if r['id'] == 'portatil'), None), next((r for r in rows if r['id'] != 'portatil'), None)

        def show(found):
            from PyQt6 import sip
            if sip.isdeleted(self) or not isinstance(found, tuple):
                return
            for bar, value in zip((self.volume, self.light), found):
                bar.setEnabled(value is not None)
                if value is not None and not bar.isSliderDown():
                    bar.setValue(value)
            self.show_outside(found[2])
        self.screen.hub.submit('mandos', read, show)

    def hideEvent(self, event):
        super().hideEvent(event)
        self.beat.stop()

    def tell(self):
        data = self.screen.hub.state
        sample = data.get('sample') or {}
        if not sample:
            return
        for key in ('cpu', 'mem', 'disk'):
            self.rings[key].set(f'{sample[key]:.0f} %', sample[key])
        self.rings['temp'].set(f"{sample['temp']:.0f}°" if sample.get('temp') else 'Sin dato', sample.get('temp') or 0)
        full = sample.get('battery')
        self.rings['battery'].set(f'{full:.0f} %' if full is not None else 'Sin batería', full or 0)
        broken = sum(len((data.get('failed') or {}).get(k, [])) for k in ('user', 'system'))
        net = data.get('network') or {}
        self.note.setText(f"{sample['available']:.1f} GB de memoria libres, {sample['free']:.0f} GB de disco. {int(sample['up'] // 3600)} h encendido. Red: {net.get('ssid', 'comprobando')}. "
                          + ('Todos los servicios en orden.' if not broken else f"{broken} {'servicio ha' if broken == 1 else 'servicios han'} fallado."))
