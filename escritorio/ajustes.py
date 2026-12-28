#!/usr/bin/env python3
"""Ajustes: el equipo entero en una ventana. Se busca o se toca, y cada cambio vale al momento.

    ajustes.py [apartado]       red, aparatos, teclas, sonido, pantallas, aspecto, energia, bloqueo, programas, imprimir, facil, persona, equipo
"""
import os
import sys

from PyQt6.QtCore import QSize, Qt, QTimer
from PyQt6.QtWidgets import QCheckBox, QComboBox, QHBoxLayout, QLabel, QLineEdit, QSlider, QVBoxLayout, QWidget

import ajustes_motor as motor
import equipo_motor as equipo
import casa
import control_pc
import luz
import vitral
import vitral_ciudad as ciudad
from ajustes_mas import Mas, resto
from ajustes_partes import PARTS
from ajustes_piezas import Carga, Plano
from archivos_piezas import behind
from casa import button, label
from piezas_vida import Rio, empty
from vitral_piezas import Losa, Placa, column

APP = 'org.nimbo.Ajustes'
BY = {p[0]: p for p in PARTS}


def act(text, fn, tip='', name=''):
    """El botón de una fila: con su vidrio, para que se vea que se pulsa."""
    return button(text, fn, tip, name)


def line(title, detail='', *more):
    """Un ajuste: qué es a la izquierda, con qué se cambia a la derecha."""
    w, row, words = QWidget(), QHBoxLayout(), QVBoxLayout()
    w.setLayout(row)
    row.setContentsMargins(0, 3, 0, 3)
    row.setSpacing(12)
    words.setSpacing(1)
    name = label(title)
    name.setStyleSheet('font-weight:600;')
    words.addWidget(name)
    if detail:
        words.addWidget(label(detail, 'muted', True))
    row.addLayout(words, 1)
    for m in more:
        row.addWidget(m, 0, Qt.AlignmentFlag.AlignVCenter)
        if not m.accessibleName():
            m.setAccessibleName(title)
    return w


def switch(on, fn):
    c = QCheckBox()
    c.setChecked(bool(on))
    c.toggled.connect(fn)
    c.setCursor(Qt.CursorShape.PointingHandCursor)
    c.setStyleSheet('QCheckBox::indicator{width:22px;height:22px;border-radius:7px;}')
    return c


def choice(rows, now, fn):
    """[(valor, nombre)]"""
    c = QComboBox()
    for value, name in rows:
        c.addItem(name, value)
    at = next((k for k, (value, _n) in enumerate(rows) if value == now), -1)
    c.setCurrentIndex(at)
    c.setFixedWidth(230)
    c.activated.connect(lambda k: fn(c.itemData(k)))
    c.wheelEvent = lambda e: e.ignore()                  # al pasar la rueda por encima no se cambia sin querer
    return c


def slide(value, fn, top=100, wait=90):
    s = QSlider(Qt.Orientation.Horizontal)
    s.setRange(0, top)
    s.setValue(int(value))
    s.setMinimumWidth(190)
    s.wheelEvent = lambda e: e.ignore()
    hold = QTimer(s, singleShot=True, interval=wait)
    hold.timeout.connect(lambda: fn(s.value()))
    s.valueChanged.connect(lambda _v: hold.start())
    return s


class Lado(QWidget):
    """La lista de apartados, cada uno con su vidrio."""

    def __init__(self, pick):
        super().__init__()
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(3)
        self.rows = {}
        for key, name, icon, _color, _words in PARTS:
            b = self.rows[key] = button(name, lambda k=key: pick(k), '', 'mini', True)
            b.setIcon(ciudad.icon(icon))
            b.setIconSize(QSize(24, 24))
            b.setStyleSheet('text-align:left;padding:7px 10px;font-size:13px;')
            box.addWidget(b)
        box.addStretch()

    def mark(self, key):
        for k, b in self.rows.items():
            b.setChecked(k == key)


class Ventana(Mas, casa.Ventana):
    least = (420, 400)

    def __init__(self, shell):
        super().__init__(shell, 'Ajustes', (1000, 700))
        self.part, self.turn, self.small = '', 0, None
        box = QHBoxLayout(self)
        box.setContentsMargins(18, 16, 18, 16)
        box.setSpacing(18)
        self.left = QWidget()
        self.left.setFixedWidth(212)
        side = QVBoxLayout(self.left)
        side.setContentsMargins(0, 0, 0, 0)
        side.setSpacing(10)
        self.find = QLineEdit()
        self.find.setPlaceholderText('Buscar un ajuste')
        self.find.setAccessibleName('Buscar un ajuste')
        self.find.setClearButtonEnabled(True)
        self.find.textChanged.connect(self.look)
        self.find.returnPressed.connect(self.first)
        side.addWidget(self.find)
        self.side = Lado(self.go)
        side.addWidget(self.side, 1)
        box.addWidget(self.left)
        right = QVBoxLayout()
        right.setSpacing(10)
        box.addLayout(right, 1)
        head = QHBoxLayout()
        self.pick = choice([(p[0], p[1]) for p in PARTS], '', self.go)
        self.pick.setAccessibleName('Apartado')
        self.name = label('', 'habitatGreeting')
        head.addWidget(self.name)
        head.addWidget(self.pick)
        head.addStretch()
        right.addLayout(head)
        self.area, self.body = column((0, 0, 8, 0), 12)
        right.addWidget(self.area, 1)
        self.keys([('Ctrl+F', self.find.setFocus), (['Ctrl+W'], self.close), ('Esc', lambda: self.find.clear() if self.find.text() else self.close()), ('F5', lambda: self.go(self.part))])
        self.pulse = QTimer(self, interval=12000)
        self.pulse.timeout.connect(self.beat)
        self.pulse.start()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        small = self.width() < 700
        if small != self.small:
            self.small = small
            self.left.setVisible(not small)
            self.pick.setVisible(small)
            self.name.setVisible(not small)

    def state(self):
        return {'abre': [self.part]}

    def beat(self):
        """La red cambia sola; lo demás espera a que lo toques."""
        if self.part == 'red' and self.isActiveWindow() and not self.find.text() and not getattr(self, 'joining', False):
            self.load(motor.wifi, self.show_wifi)

    # ---------- moverse ----------
    def go(self, key):
        if key not in BY:
            key = 'red'
        self.part = key
        self.find.blockSignals(True)
        self.find.clear()
        self.find.blockSignals(False)
        self.side.mark(key)
        self.pick.setCurrentIndex(list(BY).index(key))
        self.name.setText(BY[key][1])
        self.clean()
        getattr(self, 'see_' + key)()

    def clean(self):
        self.turn += 1
        empty(self.body)
        while self.body.count():
            self.body.takeAt(0)
        self.area.verticalScrollBar().setValue(0)

    def load(self, fn, done):
        """Lee sin parar la ventana; si mientras te has ido a otro sitio, no se pinta."""
        turn = self.turn

        def came(value):
            if turn == self.turn and casa.alive(self):
                if isinstance(value, Exception):
                    self.say('No he podido leerlo. Pulsa F5 para volver a probar.')
                else:
                    done(value)
        behind(self, fn, came, 'ajustes')

    def act(self, fn, *args, then=None, said=''):
        """Cambia algo por detrás, y dice si no ha podido."""
        def came(value):
            if isinstance(value, Exception):
                self.say(str(value) if isinstance(value, ValueError) else 'No se ha podido cambiar.')
                self.go(self.part)
            elif said:
                self.say(said)
            if then and not isinstance(value, Exception):
                then(value)
        behind(self, lambda: fn(*args), came, 'ajustes-cambia', 1)

    def card(self, title='', color='', seed=0):
        c = Placa(title, color or BY[self.part][3], seed or sum(map(ord, title or self.part)) % 97, .7)
        self.body.addWidget(c)
        return c.box

    def kde(self, module):
        import propios
        if module in propios.KCM and propios.KCM[module] != self.part:
            return self.go(propios.KCM[module])
        return casa.hub_call('Ir', 'ajuste:' + module) if module not in propios.KCM else casa.run(['kcmshell6', module])

    # ---------- buscar ----------
    def look(self, text):
        words = control_pc.normalize(text).split()
        if not words:
            return self.go(self.part)
        self.clean()
        self.name.setText('Buscar')
        self.side.mark('')
        hits = [(p[1], '', p[3], lambda k=p[0]: self.go(k), p[2]) for p in PARTS if all(w in control_pc.normalize(p[1] + ' ' + p[4]) for w in words)]
        hits += [(r['name'], r['description'], '#7d93a0', lambda m=r['id']: self.kde(m), control_pc.SIGNS[r['group']]) for r in control_pc.rest() if control_pc.matches(r, text)][:14]
        self.found = hits
        for name, detail, color, fn, icon in hits:
            self.body.addWidget(Losa(name, detail, color, fn, icon, True))
        if not hits:
            self.body.addWidget(label(f'No hay ningún ajuste para «{text.strip()}». Prueba con otra palabra: «pantalla», «volumen», «contraseña».', 'muted', True))
        return self.body.addStretch()

    def first(self):
        if self.find.text().strip() and getattr(self, 'found', None):
            self.found[0][3]()

    # ---------- wifi ----------
    def see_red(self):
        self.joining = False
        self.net = self.card()
        self.net.addWidget(label('Buscando redes…', 'muted'))
        self.vpn, self.via, self.lend = self.card('VPN'), self.card('Proxy', seed=23), self.card('Compartir internet', seed=61)
        self.body.addStretch()
        self.load(motor.wifi, self.show_wifi)
        self.load(lambda: (equipo.tunnels(), equipo.proxy(), equipo.sharing()), self.show_ways)
        self.load(lambda: motor.wifi(True), self.show_wifi)

    def show_wifi(self, got):
        empty(self.net)
        if got.get('falta'):
            return self.net.addWidget(label('Este equipo no usa NetworkManager, así que la red no se puede cambiar desde aquí.', '', True))
        self.net.addWidget(line('Wifi', '' if got['on'] else 'Apagado', switch(got['on'], lambda on: self.act(motor.wifi_turn, on, then=lambda _: QTimer.singleShot(2500, lambda: self.part == 'red' and self.go('red'))))))
        for r in got['redes'][:16]:
            detail = 'Conectado' if r['ahora'] else ', '.join(x for x in ('Guardada' if r['guardada'] else '', 'Con contraseña' if r['clave'] else 'Abierta: lo que envíes sin cifrar se puede ver') if x)
            acts = [act('Olvidar', lambda n=r['nombre']: self.forget(n), 'Borra su contraseña de este equipo')] if r['guardada'] else []
            if not r['empresa'] and (r['guardada'] or not r['clave']):
                acts.append(act('Compartir', lambda r=r: self.lend_key(r), 'Un código para que otro móvil entre sin escribir la contraseña'))
            if not r['ahora']:
                acts.append(act('Conectar', lambda r=r: self.join(r), f"Conectar con {r['nombre']}"))
            bars = QLabel()
            bars.setPixmap(self.bars(r['fuerza'], r['ahora']))
            bars.setAccessibleName(f"Señal {r['fuerza']} de 100")
            row = line(r['nombre'], detail, *acts)
            row.layout().insertWidget(0, bars)
            self.net.addWidget(row)
        if got['on'] and not got['redes']:
            self.net.addWidget(label('No se ve ninguna red. Acércate al router o comprueba que está encendido.', 'muted', True))
        return None

    def again(self, _value=None):
        self.go(self.part)

    def show_ways(self, got):
        tunnels, proxy, lend = got
        for r in tunnels:
            self.vpn.addWidget(line(r['nombre'], r['tipo'], act('Quitar', lambda r=r: self.drop_vpn(r)), switch(r['on'], lambda on, r=r: self.act(equipo.tunnel_turn, r['id'], on, then=self.again, said='VPN encendida' if on else 'VPN apagada'))))
        self.vpn.addWidget(line('Añadir una' if tunnels else 'Todavía no tienes ninguna', 'Con el archivo que te da tu proveedor o tu empresa: .conf de WireGuard o .ovpn', act('Elegir archivo', self.add_vpn)))
        host, port = QLineEdit(proxy['servidor']), QLineEdit(proxy['puerto'])
        host.setPlaceholderText('servidor')
        host.setAccessibleName('Servidor del proxy')
        port.setPlaceholderText('puerto')
        port.setAccessibleName('Puerto del proxy')
        host.setFixedWidth(190)
        port.setFixedWidth(80)
        self.via.addWidget(line('Pasar por un servidor', 'Solo si te lo pide tu empresa o tu centro', host, port, switch(proxy['on'], lambda on: self.act(equipo.proxy_set, on, host.text().strip(), port.text().strip(), then=self.again, said='Proxy encendido' if on else 'Proxy apagado'))))
        if lend['on'] or lend['cable']:
            self.lend.addWidget(line('Dar wifi a otros aparatos', 'Con el internet que te llega por cable', switch(lend['on'], self.lend_out)))
            if lend['on']:
                self.load(equipo.share_key, lambda k: self.lend.addWidget(line('Red ' + k['nombre'], 'Contraseña: ' + k['clave'], act('Copiar', lambda: (casa.QApplication.clipboard().setText(k['clave']), self.say('Copiada'))))))
        else:
            self.lend.addWidget(label('Conecta el equipo por cable y podrás repartir internet por wifi. Con la wifi sola no se puede recibir y repartir a la vez.', 'muted', True))

    def lend_out(self, on):
        self.act(equipo.share, on, then=self.again, said='Compartiendo' if on else 'Ya no se comparte')

    def add_vpn(self):
        from PyQt6.QtWidgets import QFileDialog
        path = QFileDialog.getOpenFileName(self, 'El archivo de tu VPN', str(motor.HOME), 'VPN (*.conf *.ovpn)')[0]
        if path:
            self.act(equipo.tunnel_add, path, then=self.again, said='VPN añadida')

    def drop_vpn(self, r):
        if casa.ask(self, f"¿Quitar {r['nombre']}?", 'Para volver a usarla necesitarás su archivo.', buttons=(('no', 'Cancelar', ''), ('si', 'Quitar', 'primary'))) == 'si':
            self.act(equipo.tunnel_forget, r['id'], then=self.again)

    def bars(self, power, on):
        from PyQt6.QtCore import QRectF
        from PyQt6.QtGui import QColor, QPainter, QPixmap
        ratio = self.devicePixelRatioF()
        pix = QPixmap(int(26 * ratio), int(22 * ratio))
        pix.setDevicePixelRatio(ratio)
        pix.fill(Qt.GlobalColor.transparent)
        p = QPainter(pix)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        for k, c in enumerate(('#ff8f6b', '#f5b21d', '#2fd3a0', '#25c0c8')):
            c = QColor(c if on else '#8fb4bd')
            c.setAlpha(255 if power > k * 25 else 60)
            p.setBrush(c)
            p.drawRoundedRect(QRectF(1 + k * 6, 15 - k * 4.5, 4.6, 6 + k * 4.5), 1.6, 1.6)
        p.end()
        return pix

    def join(self, r):
        if r['empresa'] and not r['guardada']:
            return self.join_company(r)
        key = ''
        if r['clave'] and not r['guardada']:
            said, got = casa.ask(self, r['nombre'], 'Escribe la contraseña de esta red. Se guarda en el equipo.', [('clave', 'Contraseña', '', True)], (('no', 'Cancelar', ''), ('si', 'Conectar', 'primary')))
            if said != 'si':
                return
            key = got['clave']
            if not 8 <= len(key) <= 63:
                self.say('La contraseña de un wifi tiene entre 8 y 63 letras.')
                return
        self.joining = True
        self.say(f"Conectando con {r['nombre']}…", seconds=30)

        def done(value):
            self.joining = False
            self.say(str(value) if isinstance(value, ValueError) else 'No se ha podido conectar.' if isinstance(value, Exception) else f"Conectado a {r['nombre']}")
            if self.part == 'red':
                self.load(motor.wifi, self.show_wifi)
        behind(self, lambda: motor.wifi_join(r['nombre'], key), done, 'ajustes-cambia', 1)

    def lend_key(self, r):
        """El código de una red. La contraseña se lee solo ahora, y no se escribe en ningún sitio."""
        def came(key):
            if isinstance(key, Exception) or r['clave'] and not key:
                said, got = casa.ask(self, f"Compartir {r['nombre']}", 'Tu contraseña está guardada donde no puedo leerla. Escríbela y te hago el código.', [('c', 'Contraseña', '', True)])
                key = got['c'] if said == 'si' else ''
                if not key:
                    return
            import codigo_qr
            try:
                codigo_qr.show(self, f"Entrar en {r['nombre']}", 'Apunta con la cámara del otro móvil. Quien lea este código entra en tu wifi y puede ver la contraseña.', codigo_qr.wifi(r['nombre'], key))
            except (ValueError, OSError, motor.subprocess.SubprocessError):
                self.say('No he podido hacer el código.')
        behind(self, (lambda: motor.wifi_key(r['nombre'])) if r['clave'] else lambda: '', came, 'ajustes-cambia', 1)

    def forget(self, name):
        if casa.ask(self, f'¿Olvidar {name}?', 'Para volver a entrar tendrás que escribir su contraseña.', buttons=(('no', 'Cancelar', ''), ('si', 'Olvidar', 'primary'))) == 'si':
            self.act(motor.wifi_forget, name, then=lambda _: self.part == 'red' and self.go('red'), said='Red olvidada')

    # ---------- bluetooth ----------
    def see_aparatos(self):
        box = self.card()
        box.addWidget(line('Tus aparatos', 'Auriculares, mandos, teclados y el móvil. Se buscan, se emparejan y se ve su batería en el panel del escritorio.', act('Abrir aparatos', lambda: casa.hub_call('Control', 'bluetooth'), '', 'primary')))
        self.load(lambda: (equipo.pointers(), equipo.keyboard(), equipo.pads()), self.show_hands)

    def show_hands(self, got):
        mice, keys, pads = got
        for k, m in enumerate(mice):
            box = self.card('Panel táctil' if m['panel'] else 'Ratón: ' + m['nombre'], seed=11 + k * 9)
            put = lambda what, m=m: lambda v: self.act(equipo.pointer_set, m['id'], what, v)
            box.addWidget(line('Velocidad del cursor', '', slide(m['velocidad'], put('velocidad'))))
            box.addWidget(line('Cuánto avanza al desplazar', '', choice([(.5, 'Poco'), (.75, 'Algo menos'), (1.0, 'Normal'), (1.5, 'Más'), (2.5, 'Mucho')], min((.5, .75, 1.0, 1.5, 2.5), key=lambda v: abs(v - m['rueda'])), put('rueda'))))
            box.addWidget(line('La página sigue a los dedos' if m['panel'] else 'Rueda al revés', 'Como en el móvil', switch(m['natural'], put('natural'))))
            if m['panel']:
                box.addWidget(line('Tocar para pulsar', 'Un toque es un clic; con dos dedos, el botón derecho', switch(m['toque'], put('toque'))))
                box.addWidget(line('Quieto mientras escribes', 'Para que la palma no mueva el cursor', switch(m['escribiendo'], put('escribiendo'))))
            if m['panel']:
                import vistas
                box.addWidget(line('Gestos con tres dedos', 'Arriba, tus ventanas; abajo, el escritorio; a los lados, otro espacio; pellizcar, las zonas', switch(not vistas.NOT_FINGERS.exists(), lambda on: self.act(vistas.fingers, on))))
            box.addWidget(line('Para zurdos', 'Cambia los dos botones', switch(m['zurdo'], put('zurdo'))))
        box = self.card('Teclado', seed=37)
        rows = list(equipo.LAYOUTS) if keys['idioma'] in dict(equipo.LAYOUTS) else [(keys['idioma'], keys['idioma'] or 'El del sistema'), *equipo.LAYOUTS]
        box.addWidget(line('Idioma de las teclas', '', choice(rows, keys['idioma'], lambda v: self.act(equipo.layout_set, v, said='Teclado cambiado'))))
        box.addWidget(line('Al dejar una tecla pulsada', 'Lo que tarda en empezar a repetirse', choice([(250, 'Enseguida'), (400, 'Pronto'), (600, 'Normal'), (900, 'Tarda')], min((250, 400, 600, 900), key=lambda v: abs(v - keys['espera'])), lambda v: self.act(equipo.key_set, 'espera', v))))
        box.addWidget(line('Y se repite', '', choice([(12, 'Despacio'), (25, 'Normal'), (40, 'Deprisa')], min((12, 25, 40), key=lambda v: abs(v - keys['ritmo'])), lambda v: self.act(equipo.key_set, 'ritmo', v))))
        box.addWidget(line('Teclado de números al arrancar', '', choice([(0, 'Encendido'), (1, 'Apagado'), (2, 'Como estaba')], keys['numeros'], lambda v: self.act(equipo.key_set, 'numeros', v))))
        box = self.card('Mandos de juego', seed=58)
        for name in pads:
            box.addWidget(line(name, 'Conectado y listo'))
        if not pads:
            box.addWidget(label('Conecta uno por cable o por Bluetooth y aparecerá aquí.', 'muted', True))
        self.load(lambda: (resto.pens(), resto.bolts(), [s.name() for s in casa.QApplication.screens()]), lambda got: (self.show_pens(got), self.body.addStretch()))

    # ---------- sonido ----------
    def see_sonido(self):
        self.load(motor.sound, self.show_sound)

    def show_sound(self, got):
        self.clean()
        for kind, title, none in (('salidas', 'Por dónde suena', 'No hay ningún altavoz.'), ('entradas', 'Por dónde te oye', 'No hay ningún micrófono.')):
            box = self.card(title)
            rows = got[kind]
            now = next((r for r in rows if r['ahora']), None)
            if not rows:
                box.addWidget(label(none, 'muted'))
                continue
            box.addWidget(line('Usar', '', choice([(r['id'], r['nombre']) for r in rows], now and now['id'], lambda v, k=kind: self.act(motor.use, k, v, then=lambda _: self.see_sonido()))))
            if now:
                box.addWidget(line('Volumen', '', slide(now['volumen'], lambda v, k=kind, i=now['id']: self.act(motor.volume, k, i, v)),
                                   act('Silenciado' if now['mudo'] else 'Silenciar', lambda k=kind, r=now: self.act(motor.mute, k, r['id'], not r['mudo'], then=lambda _: self.see_sonido()))))
            if kind == 'entradas' and rows and got.get('limpio', {}).get('puede'):
                box.addWidget(line('Quitar ruido y eco', 'El ventilador, el teclado y lo que sale por tus altavoces. Para llamadas y para cualquier programa que te escuche', switch(got['limpio']['on'], lambda on: self.act(motor.clean_turn, on, said='Micrófono limpio' if on else 'Como siempre', then=lambda _: self.see_sonido()))))
        box = self.card('Cada programa')
        for r in got['programas']:
            box.addWidget(line(r['nombre'], '', slide(r['volumen'], lambda v, i=r['id']: self.act(motor.volume, 'programas', i, v)),
                               act('Silenciado' if r['mudo'] else 'Silenciar', lambda r=r: self.act(motor.mute, 'programas', r['id'], not r['mudo'], then=lambda _: self.see_sonido()))))
        if not got['programas']:
            box.addWidget(label('Cuando algo suene, aquí le bajas el volumen solo a eso.', 'muted', True))
        box = self.card('Sonidos de los avisos', seed=83)
        bells = equipo.bells()
        box.addWidget(line('Que suenen', '', switch(bells['on'], lambda on: self.act(equipo.bells_set, on))))
        box.addWidget(line('Cuáles', 'Al elegir se oye uno', choice([(k, {'freedesktop': 'Los de siempre'}.get(k, n)) for k, n in bells['temas']], bells['ahora'], lambda v: self.act(equipo.bells_set, None, v))))
        self.body.addStretch()

    # ---------- pantallas ----------
    @staticmethod
    def shine(ident, value):
        if not luz.put(ident, value):
            raise ValueError('Esa pantalla no ha contestado. Prueba otra vez o usa sus botones.')

    def see_pantallas(self):
        self.load(lambda: (motor.screens(), luz.screens(), equipo.night(), equipo.places()), self.show_screens)

    def show_screens(self, got):
        rows, light, night, places = got
        self.clean()
        if len(places) > 1:
            box = self.card('Cómo están puestas', seed=5)
            box.addWidget(label('Arrastra cada pantalla a donde la tienes en la mesa. El ratón pasará de una a otra por ahí.', 'muted', True))
            names = {s['id']: s['nombre'] for s in rows}
            plan = Plano(places, names)
            box.addWidget(plan)
            row = QHBoxLayout()
            main = next((p['id'] for p in places if p['principal']), places[0]['id'])
            pick = choice([(p['id'], names.get(p['id'], p['id'])) for p in places], main, lambda v: self.arrange(plan.rows, v))
            pick.setAccessibleName('La principal')
            row.addWidget(label('La principal'))
            row.addWidget(pick)
            row.addStretch()
            put = act('Colocar así', lambda: self.arrange(plan.rows), '', 'primary')
            put.setEnabled(False)
            plan.moved.connect(lambda: put.setEnabled(True))
            row.addWidget(put)
            box.addLayout(row)
        box = self.card('Luz')
        for s in light:
            bar = slide(s['valor'], lambda v, i=s['id']: self.act(self.shine, i, v), wait=250)
            bar.setAccessibleName('Brillo, ' + s['nombre'])
            box.addWidget(line('Brillo ' + ('del portátil' if s['id'] == 'portatil' else 'de ' + s['nombre'][0].lower() + s['nombre'][1:]), '', bar))
        if light:
            dim = luz.settings()
            box.addWidget(line('Bajar solas de noche', 'Con la hora del vidrio; por la mañana vuelven a como estaban', switch(dim['noche'], lambda on: self.act(lambda: luz.save(noche=on), then=lambda _: self.part == 'pantallas' and self.see_pantallas()))))
            if dim['noche']:
                box.addWidget(line('Hasta dónde', '', choice([(20, 'Muy bajas'), (40, 'Bajas'), (60, 'Un poco')], min((20, 40, 60), key=lambda v: abs(v - dim['nivel'])), lambda v: self.act(lambda: luz.save(nivel=v)))))
        box.addWidget(line('Luz nocturna', 'Colores más cálidos cuando cae el sol, para dormir mejor', switch(night['on'], lambda on: self.act(lambda: equipo.night_set(on=on), then=lambda _: self.part == 'pantallas' and self.see_pantallas()))))
        if night['on']:
            box.addWidget(line('Cuándo', '', choice([('sol', 'Al ponerse el sol'), ('horas', 'A las horas que yo diga'), ('siempre', 'Siempre')], night['cuando'], lambda v: self.act(lambda: equipo.night_set(cuando=v), then=lambda _: self.part == 'pantallas' and self.see_pantallas()))))
            if night['cuando'] == 'horas':
                box.addWidget(line('Desde y hasta', '', *(self.time(night[k], k) for k in ('desde', 'hasta'))))
            box.addWidget(line('Cuánto calor', '', choice([(5500, 'Un poco'), (4500, 'Normal'), (3500, 'Mucho'), (2500, 'Como una vela')], min((5500, 4500, 3500, 2500), key=lambda v: abs(v - night['calor'])), lambda v: self.act(lambda: equipo.night_set(calor=v)))))
        for s in rows:
            box = self.card(s['nombre'] + (', la principal' if s['principal'] else ''), seed=len(s['id']))
            box.addWidget(line('Tamaño', '', choice([(i, f'{n}, {hz} Hz') for i, n, hz in s['modos']], s['modo'], lambda v, s=s: self.screen(s['id'], modo=v))))
            box.addWidget(line('Letra y botones', 'Más grandes se leen mejor, pero cabe menos', choice([(v, f'{round(v * 100)} %') for v in sorted({1, 1.25, 1.5, 1.75, 2, s['escala']})], s['escala'], lambda v, s=s: self.screen(s['id'], escala=v))))
            box.addWidget(line('Giro', '', choice(list(motor.TURNS.items()), s['giro'], lambda v, s=s: self.screen(s['id'], giro=v))))
        import tercera
        extra = self.card('El móvil o la tableta, como otra pantalla', '#1fbf83', seed=71)
        self.body.addStretch()
        self.load(tercera.state, lambda s: casa.alive(extra) and self.show_third(extra, s))

    def show_third(self, box, got):
        import tercera
        again = lambda _=None: self.part == 'pantallas' and self.go('pantallas')
        if not got['puesto']:
            box.addWidget(line('Extender Ágora a otro aparato', 'Falta la pieza que crea la pantalla: menos de 2 MB de los repositorios de tu sistema. Verás la orden y tu contraseña la pones tú', act('Instalar', lambda: self.install(tercera.GET), '', 'primary')))
        elif got['on']:
            box.addWidget(line('Está puesta', 'Llévate ventanas a ella como a cualquier otra. Al quitarla, vuelven', act('Quitarla', lambda: self.act(tercera.stop, then=again, said='Quitada'), '', 'primary')))
        else:
            for serial, name in got['aparatos']:
                box.addWidget(line(name, 'Desbloquéalo antes', act('Usar de pantalla', lambda s=serial: self.third(s), '', 'primary')))
            if not got['aparatos']:
                box.addWidget(line('Conecta el aparato con su cable', f"Mira {got['dudan'][0]}: te está pidiendo permiso" if got['dudan'] else 'Con la depuración USB activada. También vale sin cable, si ya lo has enlazado en «Tu móvil»', act('Mirar otra vez', again)))

    def third(self, serial):
        import tercera
        self.say('Creando la pantalla…', seconds=20)

        def came(value):
            if isinstance(value, tercera.SinVisor):
                import codigo_qr
                codigo_qr.show(self, 'Falta AVNC en tu aparato', 'Es la aplicación que enseña la pantalla: libre y gratis. Apunta con la cámara para instalarla, y vuelve a pulsar «Usar de pantalla».', tercera.APP)
            elif isinstance(value, Exception):
                self.say(str(value) if isinstance(value, ValueError) else 'No se ha podido crear.', seconds=10)
            else:
                self.say('Ya la tienes, a la derecha de las demás')
            if self.part == 'pantallas':
                self.go('pantallas')
        behind(self, lambda: tercera.start(serial), came, 'ajustes-cambia', 1)

    def time(self, now, key):
        from PyQt6.QtCore import QTime
        from PyQt6.QtWidgets import QTimeEdit
        e = QTimeEdit(QTime.fromString(now, 'HH:mm'))
        e.setDisplayFormat('HH:mm')
        e.setAccessibleName('Desde' if key == 'desde' else 'Hasta')
        e.wheelEvent = lambda event: event.ignore()
        e.editingFinished.connect(lambda: self.act(lambda: equipo.night_set(**{key: e.time().toString('HH:mm')})))
        return e

    def arrange(self, rows, main=''):
        self.act(equipo.places_set, rows, main, then=lambda was: self.keep(lambda: equipo.places_set(was, next((r['id'] for r in was if r['principal']), ''))))

    def keep(self, undo):
        """Se prueba quince segundos: si no se ve nada, vuelve sola."""
        box = casa.Ask(self, '¿Se ve bien?', 'Si no dices nada, en 15 segundos vuelve a estar como antes.', buttons=(('no', 'Volver a como estaba', ''), ('si', 'Dejarlo así', 'primary')))
        QTimer.singleShot(15000, lambda: casa.alive(box) and box.isVisible() and box.reject())
        box.exec()
        again = lambda _=None: self.part == 'pantallas' and self.see_pantallas()
        if box.said != 'si':
            self.act(undo, then=again)
        else:
            again()

    def screen(self, ident, **what):
        self.act(lambda: motor.screen_set(ident, **what), then=lambda was: self.keep(lambda: motor.screen_set(ident, **was)))

    # ---------- aspecto ----------
    def see_aspecto(self):
        import dia
        now = dia.settings()
        box = self.card('La luz del vidrio')
        row, hold = QHBoxLayout(), QWidget()
        hold.setLayout(row)
        row.setContentsMargins(0, 2, 0, 2)
        for key, name, detail, icon, color in (('dia', 'Día', 'Claro', 'dia', '#8cc8ff'), ('tarde', 'Tarde', 'Cálido', 'tarde', '#ff8f6b'), ('noche', 'Noche', 'Oscuro', 'noche', '#9b6be0'), ('auto', 'Automático', 'Según la hora', 'agora', '#f5b21d')):
            b = Losa(name, detail, color, lambda k=key: self.hour(k), icon, True)
            b.setCheckable(True)
            b.setChecked(vitral.chosen() == key)
            row.addWidget(b)
        box.addWidget(hold)
        box.addWidget(line('Fondo', 'Una vidriera distinta en cada pantalla, y otra cuando el portátil va solo. Se cambia con el botón derecho en el escritorio'))
        box = self.card('Cuando no hay nadie', seed=44)
        box.addWidget(line('Tu día, en la ciudad', 'El salvapantallas: lo que has hecho hoy, contado por la ciudad', switch(now['activo'], lambda on: self.day(activo=on))))
        box.addWidget(line('Sale a los', '', choice([(m, f'{m} minutos') for m in (2, 3, 4, 10)], now['minutos'], lambda v: self.day(minutos=v))))
        box.addWidget(line('Verlo ahora', '', act('Ver', lambda: casa.run(['/usr/bin/python', casa.HERE / 'dia.py', 'ahora']))))
        import despejar
        clear = despejar.settings()
        box = self.card('La pantalla que no usas', seed=52)
        box.addWidget(line('Despejarla', 'Con dos pantallas, la barra y las esquinas de la que no usas se van solas. Lleva allí el ratón y vuelven', switch(clear['activo'], lambda on: self.act(lambda: despejar.settings(activo=on)))))
        box.addWidget(line('Se despeja a los', '', choice([(n, f'{n} segundos') for n in despejar.WAITS], clear['segundos'], lambda v: despejar.settings(segundos=v))))
        import hueco
        box = self.card('La barra y los menús', seed=57)
        now_gap = max((v for row in hueco._read().values() for v in row), default=0.0)
        box.addWidget(line('Con una ventana abierta', 'Más pequeños dejan más sitio a la ventana. También arrastrando su borde: al acercarlo, encogen. Sin ventanas vuelven a su tamaño',
                           choice(list(hueco.STEPS), min((v for v, _n in hueco.STEPS), key=lambda v: abs(v - now_gap)), lambda v: self.act(hueco.everywhere, v))))
        import cabeceras
        box.addWidget(line('Un solo juego de botones', 'Los programas dejan de pintar sus propios minimizar, maximizar y cerrar: se usan los de la ventana de vidrio. Vuelven solos si sacas una ventana de Ágora',
                           switch(cabeceras.settings()['quitar'], lambda on: self.act(lambda: (cabeceras.settings(quitar=on), cabeceras.follow())[1]))))
        box = self.card('Compañía', seed=61)
        box.addWidget(line('Habitantes', 'Los vecinos que pasean por tus ventanas', switch(motor.unit('nimbo-habitantes'), lambda on: self.act(motor.unit_set, 'nimbo-habitantes', on))))
        import ayudantes_motor
        box.addWidget(line('Que ayuden en tus programas', 'Al abrir Archivos, Correo, el Navegador o la Agenda, uno se acerca y te ofrece lo último. No gasta IA', switch(ayudantes_motor.settings()['activo'], lambda on: self.act(lambda: ayudantes_motor.settings(activo=on)))))
        import cine
        box = self.card('Modo cine', seed=73)
        box.addWidget(line('Apagar la otra pantalla', 'Cuando veas un vídeo a pantalla completa. Lleva el ratón a la apagada y se enciende', switch(cine.settings()['activo'], lambda on: self.act(lambda: cine.settings(activo=on)))))
        from PyQt6.QtGui import QFontDatabase
        now = equipo.letter()
        box = self.card('Letra y movimiento', seed=88)
        likes = [x for x in ('Inter', 'Noto Sans', 'Roboto', 'Open Sans', 'Cantarell', 'Ubuntu', 'Fira Sans', 'Lato', 'Noto Serif', 'OpenDyslexic') if x in QFontDatabase.families()]
        box.addWidget(line('Letra de los demás programas', 'La de Ágora va con el vidrio', choice([(x, x) for x in dict.fromkeys([now['familia'], *likes])], now['familia'], lambda v: self.act(equipo.letter_set, v, said='Los programas la cogen al abrirse'))))
        box.addWidget(line('Tamaño', '', choice([(n, f'{n}') for n in sorted({9, 10, 11, 12, 14, now['cuerpo']})], now['cuerpo'], lambda v: self.act(equipo.letter_set, '', v, said='Los programas lo cogen al abrirse'))))
        box.addWidget(line('Las ventanas se mueven', '', choice(list(equipo.PACES), equipo.pace(), lambda v: self.act(equipo.pace_set, v))))
        self.body.addStretch()

    def hour(self, key):
        if not casa.hub_call('Ir', 'hora:' + key):
            vitral.choose(key)
        QTimer.singleShot(350, lambda: casa.alive(self) and (self.shell.beat(), self.part == 'aspecto' and self.go('aspecto')))

    def day(self, **what):
        import dia
        on = dia.settings(**what)['activo']
        self.act(motor.unit_again, 'nimbo-dia', on)

    # ---------- energía ----------
    def see_energia(self):
        self.load(lambda: (motor.power(), equipo.sleep_now(), equipo.charge_story()), self.show_power)

    def show_power(self, got):
        got, sleep, story = got
        self.clean()
        if 'carga' in got:
            box = self.card('Batería')
            word = {'Charging': 'Cargando', 'Discharging': 'Gastando', 'Full': 'Llena', 'Not charging': 'Enchufada, sin cargar'}.get(got['estado'], '')
            health = got.get('salud')
            box.addWidget(line(f"{got['carga']} %", ', '.join(x for x in (word, f'guarda el {health} % de lo que guardaba nueva' if health else '') if x)))
            if len(story) > 3:
                box.addWidget(Carga(story))
        box = self.card('Consumo')
        names = {'power-saver': 'Ahorrar batería', 'balanced': 'Equilibrado', 'performance': 'A tope'}
        if got['perfiles']:
            box.addWidget(line('Modo', '', choice([(p, names.get(p, p)) for p in ('power-saver', 'balanced', 'performance') if p in got['perfiles']], got['perfil'], lambda v: self.act(motor.power_profile, v))))
        times = [(1, '1 minuto'), (2, '2 minutos'), (5, '5 minutos'), (10, '10 minutos'), (15, '15 minutos'), (30, '30 minutos'), (0, 'Nunca')]
        for where, title in (('AC', 'Apagar la pantalla, enchufado'), ('Battery', 'Apagar la pantalla, con batería')):
            now = got['pantalla'][where]
            rows = times if any(v == now for v, _ in times) else sorted([*times[:-1], (now, f'{now} minutos')]) + times[-1:]
            box.addWidget(line(title, 'Si no tocas nada', choice(rows, now, lambda v, w=where: self.act(motor.screen_off, w, v))))
        import penumbra
        box.addWidget(line('Atenuarla antes', 'A los 5 minutos sin tocar nada, o a los 2 con batería. Al volver recupera tu brillo', switch(penumbra.settings()['activo'], lambda on: self.act(lambda: penumbra.settings(activo=on)))))
        box = self.card('Dormir', seed=29)
        naps = [(10, 'A los 10 minutos'), (15, 'A los 15 minutos'), (30, 'A la media hora'), (60, 'A la hora'), (0, 'Nunca')]
        for where, title in (('AC', 'enchufado'), ('Battery', 'con batería')):
            now = sleep[where]
            rows = naps if now['minutos'] in dict(naps) else [(now['minutos'], f"A los {now['minutos']} minutos"), *naps]
            box.addWidget(line('Suspender solo, ' + title, 'Si no tocas nada', choice(rows, now['minutos'], lambda v, w=where: self.act(equipo.sleep_set, w, v))))
        for where, title in (('AC', 'enchufado'), ('Battery', 'con batería')):
            box.addWidget(line('Al cerrar la tapa, ' + title, '', choice(list(equipo.LID), sleep[where]['tapa'], lambda v, w=where: self.act(equipo.lid_set, w, v))))
        self.body.addStretch()

    # ---------- bloqueo ----------
    def see_bloqueo(self):
        self.load(lambda: (motor.lock(), motor.safety()), self.show_lock)

    def show_lock(self, got):
        minutes, rows = got
        self.clean()
        box = self.card('Cuando te levantas')
        times = [(3, 'A los 3 minutos'), (5, 'A los 5 minutos'), (10, 'A los 10 minutos'), (15, 'A los 15 minutos'), (30, 'A la media hora'), (0, 'Nunca')]
        if minutes not in dict(times):
            times.insert(0, (minutes, f'A los {minutes} minutos'))
        box.addWidget(line('Bloquear solo', 'Al volver pide tu contraseña. En los primeros 20 segundos basta con mover el ratón.', choice(times, minutes, lambda v: self.act(motor.lock_set, v, then=lambda _: self.see_bloqueo()))))
        box.addWidget(line('Bloquear ahora', 'También con Meta + L', act('Bloquear', lambda: casa.run(['loginctl', 'lock-session']))))
        box = self.card('Cómo está este equipo')
        for name, ok, words in rows:
            box.addWidget(line(('✓  ' if ok else '!  ') + name, words))
        if equipo.firewall() == 'apagado' and motor.have('ufw'):
            box.addWidget(line('Encender el cortafuegos', 'Se abre la terminal con la orden y tu contraseña la pones tú', act('Encender', lambda: self.install('sudo ufw enable'))))
        box = self.card('Tus contraseñas')
        box.addWidget(line('Llaves', 'Guárdalas cifradas y cópialas con un toque', act('Abrir Llaves', lambda: casa.run(['/usr/bin/python', casa.HERE / 'llaves.py']))))
        if resto.remote():
            box = self.card('Escritorio remoto', seed=77)
            box.addWidget(line('Se puede entrar en este equipo desde otro', 'Con usuario y contraseña, por la red', act('Apagarlo', lambda: self.act(resto.remote_off, then=self.again, said='Apagado'))))
        self.body.addStretch()

    # ---------- programas ----------
    def see_programas(self):
        self.load(lambda: (motor.openers(), motor.startup()), self.show_apps)

    def show_apps(self, got):
        rows, starts = got
        self.clean()
        box = self.card('Con qué se abre')
        for r in rows:
            if r['puede']:
                box.addWidget(line(r['nombre'], '', choice(r['puede'], r['ahora'], lambda v, r=r: self.act(motor.opener_set, r['tipos'], v, said=f"{r['nombre']}: cambiado"))))
        word = QLineEdit()
        word.setPlaceholderText('epub, torrent, stl…')
        word.setAccessibleName('Terminación del archivo')
        word.setFixedWidth(150)
        self.other = box
        word.returnPressed.connect(lambda: self.act(equipo.kind_of, word.text(), then=self.show_kind))
        box.addWidget(line('Otro tipo de archivo', 'Escribe cómo termina su nombre', word, act('Ver', word.returnPressed.emit, 'Con qué se abre')))
        box = self.card('Arranca contigo', seed=31)
        for r in starts:
            box.addWidget(line(r['nombre'], '', switch(r['on'], lambda on, r=r: self.act(motor.startup_set, r['id'], on))))
        if not starts:
            box.addWidget(label('Nada, aparte de Ágora.', 'muted'))
        box = self.card('Al día', seed=55)
        box.addWidget(line('Actualizar el sistema', 'Qué cambia, un punto de vuelta y comprobar que todo arranca', act('Ver novedades', lambda: casa.hub_call('Ir', 'pagina:control'))))
        self.load(lambda: (resto.permits(), resto.folders(), resto.recents(), resto.entry()), self.show_grants)

    def show_kind(self, r):
        if r['puede']:
            self.other.addWidget(line('.' + r['fin'], r['nombre'], choice(r['puede'], r['ahora'], lambda v: self.act(motor.opener_set, (r['tipo'],), v, said=f".{r['fin']}: cambiado"))))
        else:
            self.say(f"No tienes ningún programa que abra .{r['fin']}.")

    # ---------- imprimir ----------
    def see_imprimir(self):
        self.load(motor.printers, self.show_print)

    def show_print(self, got):
        self.clean()
        box = self.card()
        if not got['puesto']:
            box.addWidget(label('Falta lo que hace funcionar impresoras y escáneres. Son 11 MB de los repositorios de tu sistema. Se abre una terminal con la orden escrita y tu contraseña la pones tú.', '', True))
            box.addWidget(line('Imprimir y escanear', '', act('Instalar', lambda: self.install(motor.PRINT), '', 'primary')))
        else:
            for r in got['filas']:
                box.addWidget(line(r['nombre'], r['estado'] + (', la de siempre' if r['ahora'] else ''), act('Quitar', lambda r=r: self.drop_printer(r)), *([] if r['ahora'] else [act('Usar esta', lambda n=r['id']: self.act(motor.printer_use, n, then=lambda _: self.see_imprimir()))])))
            if not got['filas']:
                box.addWidget(label('Todavía no hay ninguna. Enciéndela, conéctala por cable o a tu wifi, y añádela.', '', True))
            box.addWidget(line('Otra impresora', '', act('Buscar', self.find_printers, '', 'primary')))
            self.near = box
            if got['escaner']:
                box.addWidget(line('Escanear un papel', '', act('Abrir el escáner', lambda: casa.run(['simple-scan']))))
        self.body.addStretch()

    def find_printers(self):
        self.say('Buscando impresoras. Puede tardar medio minuto…', seconds=25)

        def came(rows):
            for r in rows:
                self.near.addWidget(line(r['nombre'], 'Encontrada', act('Añadir', lambda r=r: self.act(equipo.printer_add, r['id'], r['nombre'], then=self.again, said='Impresora añadida'), '', 'primary')))
            self.say(f'{len(rows)} encontradas' if rows else 'No aparece ninguna. Enciéndela y ponla en la misma wifi.', *(() if rows else ('Añadir a mano', self.printer_by_hand)))
        self.load(equipo.printers_near, came)

    def printer_by_hand(self):
        said, got = casa.ask(self, 'Añadir a mano', 'La dirección de la impresora en tu red. Suele venir en su pantalla o en la página de configuración que imprime.', [('ip', 'Dirección, por ejemplo 192.168.1.40', '', False), ('nombre', 'Nombre', 'Impresora', False)])
        place = got['ip'].strip()
        if said == 'si' and place:
            self.say('Hablando con ella…', seconds=30)
            self.act(equipo.printer_add, place if '://' in place else f'ipp://{place}/ipp/print', got['nombre'].strip() or 'Impresora', then=self.again, said='Impresora añadida')

    def drop_printer(self, r):
        if casa.ask(self, f"¿Quitar {r['nombre']}?", 'Podrás volver a añadirla cuando quieras.', buttons=(('no', 'Cancelar', ''), ('si', 'Quitar', 'primary'))) == 'si':
            self.act(equipo.printer_forget, r['id'], then=self.again)

    @staticmethod
    def install(order):
        """La terminal enseña la orden y espera: ni se ejecuta sola ni Ágora ve la contraseña."""
        show = f"echo; echo 'Esto es lo que se va a hacer:'; echo; echo '   {order}'; echo; read -rp 'Pulsa Intro para seguir o cierra la ventana. ' _; {order}; echo; read -rp 'Ya puedes cerrar esta ventana. ' _"
        casa.run(['/usr/bin/python', casa.HERE / 'terminal.py', '-e', 'bash', '-c', show])

    # ---------- ver y manejar ----------
    def see_facil(self):
        self.load(motor.ease, self.show_ease)

    def show_ease(self, got):
        self.clean()
        box = self.card('Ver')
        box.addWidget(line('Cursor', 'Se nota en cada programa cuando lo vuelves a abrir', choice([(24, 'Normal'), (36, 'Grande'), (48, 'Muy grande')], got['cursor'], lambda v: self.act(motor.cursor, v))))
        box.addWidget(line('Ampliar la pantalla', 'Meta y + acerca, Meta y − aleja', switch(got['lupa'], lambda on: self.act(motor.magnifier, on))))
        box.addWidget(line('Menos movimiento', 'Las ventanas aparecen sin animación', switch(got['quieto'], lambda on: self.act(motor.still, on))))
        box.addWidget(line('Letra más grande', 'Se cambia para cada pantalla', act('Ir a Pantallas', lambda: self.go('pantallas'))))
        box = self.card('Escribir y tocar', seed=12)
        if got['hay_teclado']:
            box.addWidget(line('Teclado en pantalla', 'Sale al tocar donde se escribe', switch(got['teclado'], lambda on: self.act(motor.screen_keys, on, said='Cierra la sesión y vuelve a entrar para que salga' if on else 'Quitado'))))
        keys = equipo.keyboard()
        box.addWidget(line('Teclas una detrás de otra', 'Meta, Ctrl, Alt y Mayúsculas esperan a la siguiente: no hay que pulsarlas a la vez', switch(keys['fijas'], lambda on: self.act(equipo.key_set, 'fijas', on))))
        box.addWidget(line('Teclas lentas', 'Solo cuentan si las mantienes un momento', switch(keys['lentas'], lambda on: self.act(equipo.key_set, 'lentas', on))))
        box.addWidget(line('Sin repeticiones', 'Si te tiembla la mano, la misma tecla seguida cuenta una vez', switch(keys['rebote'], lambda on: self.act(equipo.key_set, 'rebote', on))))
        tongue = equipo.tongues()
        spoken = self.card('Idioma', seed=41)
        spoken.addWidget(line('Idioma, fechas y moneda', 'Se nota al volver a entrar', choice(tongue['filas'], tongue['ahora'], lambda v: self.act(equipo.tongue_set, v, said='Cierra la sesión y vuelve a entrar para verlo'))))
        box = self.card('Oír la pantalla', seed=70)
        if got['lector']:
            box.addWidget(line('Lector de pantalla', 'Orca lee en voz alta lo que tienes delante', act('Encender o apagar', lambda: casa.run(['bash', '-c', 'pkill -x orca || exec orca']))))
        else:
            box.addWidget(line('Lector de pantalla', 'Orca lee en voz alta lo que tienes delante. No está puesto: son 9 MB de los repositorios de tu sistema.', act('Instalar', lambda: self.install(motor.READER))))
        self.body.addStretch()

    # ---------- tu cuenta ----------
    def see_persona(self):
        import pwd
        who = pwd.getpwuid(os.getuid())
        me = equipo.me()
        box = self.card()
        row = QHBoxLayout()
        face = QLabel()
        face.setPixmap(self.face(me['foto']))
        face.setAccessibleName('Tu foto')
        row.addWidget(face)
        name = QLineEdit(me['nombre'] or who.pw_name)
        name.setAccessibleName('Tu nombre')
        name.returnPressed.connect(lambda: self.act(equipo.name_set, name.text(), said='Nombre cambiado'))
        row.addWidget(line('Tu nombre', f'Entras como {who.pw_name}', name, act('Guardar', name.returnPressed.emit)), 1)
        box.addLayout(row)
        box.addWidget(line('Tu foto', 'La que sale al entrar', act('Elegir foto', self.pick_face)))
        box.addWidget(line('Tu contraseña', 'Se cambia en la terminal: la escribes tú y Ágora no la ve', act('Cambiar', lambda: self.install('passwd'))))
        box = self.card('Tus cuentas', seed=18)
        box.addWidget(line('Claude, ChatGPT y las demás', 'Con qué cuentas contesta Ágora', act('Ver conexiones', lambda: casa.hub_call('Ir', 'pagina:settings'))))
        box.addWidget(line('Correo', 'Añadir o quitar cuentas', act('Abrir Correo', lambda: casa.run(['/usr/bin/python', casa.HERE / 'correo.py']))))
        box.addWidget(line('La bienvenida', 'El recorrido de cuando estrenas Ágora', act('Verla', lambda: casa.run(['/usr/bin/python', casa.HERE / 'bienvenida.py']))))
        self.body.addStretch()

    def face(self, path, side=64):
        from PyQt6.QtCore import QRectF
        from PyQt6.QtGui import QPainter, QPainterPath, QPixmap
        if not path:
            return ciudad.pixmap('contactos', side, self.devicePixelRatioF())
        ratio = self.devicePixelRatioF()
        pix = QPixmap(round(side * ratio), round(side * ratio))
        pix.setDevicePixelRatio(ratio)
        pix.fill(Qt.GlobalColor.transparent)
        p, shape = QPainter(pix), QPainterPath()
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        shape.addRoundedRect(QRectF(0, 0, side, side), 17, 17)
        p.setClipPath(shape)
        p.drawPixmap(QRectF(0, 0, side, side).toRect(), QPixmap(path))
        p.end()
        return pix

    def pick_face(self):
        from PyQt6.QtWidgets import QFileDialog
        path = QFileDialog.getOpenFileName(self, 'Tu foto', str(motor.HOME), 'Fotos (*.png *.jpg *.jpeg *.webp)')[0]
        if path:
            self.act(equipo.face_set, path, then=self.again, said='Foto cambiada')

    # ---------- este equipo ----------
    def see_equipo(self):
        self.load(motor.about, self.show_about)

    def show_about(self, rows):
        self.clean()
        box = self.card()
        for name, value in rows:
            box.addWidget(line(name, value))
        box.addWidget(button('Copiar', lambda: (casa.QApplication.clipboard().setText('\n'.join(f'{n}: {v}' for n, v in rows)), self.say('Copiado'))), 0, Qt.AlignmentFlag.AlignLeft)
        self.body.addWidget(Losa('Qué gasta cada programa', 'Abre el Monitor', '#7cc043', lambda: casa.run(['/usr/bin/python', casa.HERE / 'monitor.py']), 'monitor', True))
        self.body.addWidget(Losa('Qué ocupa sitio', 'Lo que más pesa en el disco', '#f5b21d', lambda: casa.hub_call('Ir', 'pagina:taller/pesos'), 'archivos', True))
        self.body.addWidget(Losa('Discos', 'Salud, espacio y memorias que conectes', '#2fd3a0', lambda: casa.run(['/usr/bin/python', casa.HERE / 'discos.py']), 'discos', True))
        self.when = self.card('Fecha y hora', seed=39)
        self.load(resto.clock, self.show_clock)
        self.facts_card()
        self.body.addStretch()


class Programa(casa.Programa):
    app_id, key, name = APP, 'ajustes', 'Ajustes'

    def open(self, what=()):
        fresh = not self.windows
        w = self.add(Ventana(self)) if fresh else self.windows[0]
        w.show()
        w.activateWindow()
        want = next((x for x in what if x in BY), '')
        if fresh or want:
            w.go(want or 'red')
        return w


if __name__ == '__main__':
    sys.exit(casa.start(Programa))
