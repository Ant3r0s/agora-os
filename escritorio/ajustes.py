#!/usr/bin/env python3
"""Ajustes: el equipo entero en una ventana. Se busca o se toca, y cada cambio vale al momento.

    ajustes.py [apartado]       red, aparatos, sonido, pantallas, aspecto, energia, bloqueo, programas, imprimir, facil, persona, equipo
"""
import os
import sys

from PyQt6.QtCore import QSize, Qt, QTimer
from PyQt6.QtWidgets import QCheckBox, QComboBox, QHBoxLayout, QLabel, QLineEdit, QSlider, QVBoxLayout, QWidget

import ajustes_motor as motor
import casa
import control_pc
import vitral
import vitral_ciudad as ciudad
from archivos_piezas import behind
from casa import button, label
from piezas_vida import Rio, empty
from vitral_piezas import Losa, Placa, column

APP = 'org.nimbo.Ajustes'
# clave, nombre, icono, color, qué más se puede escribir para dar con él
PARTS = (
    ('red', 'Wifi y red', 'web', '#25c0c8', 'wifi internet conexion contraseña red cable vpn proxy'),
    ('aparatos', 'Bluetooth', 'conexiones', '#5a8df0', 'bluetooth auriculares mando raton teclado movil aparatos emparejar'),
    ('sonido', 'Sonido', 'musica', '#ee4f9b', 'sonido volumen altavoz microfono audio hdmi silenciar'),
    ('pantallas', 'Pantallas', 'visor', '#ff8f6b', 'pantalla monitor resolucion escala brillo girar hdmi luz nocturna noche'),
    ('aspecto', 'Aspecto', 'agora', '#ffd38a', 'aspecto tema claro oscuro noche dia tarde fondo paisaje ciudad bahia salvapantallas habitantes colores cine pelicula video oscurecer despejar limpia esconder barra'),
    ('energia', 'Energía', 'sistema', '#7cc043', 'energia bateria ahorro rendimiento apagar pantalla suspender'),
    ('bloqueo', 'Bloqueo y seguridad', 'fortaleza', '#4f7fd6', 'bloqueo contraseña seguridad cortafuegos cifrado huella pantalla de bloqueo'),
    ('programas', 'Programas', 'apps', '#9b6be0', 'predeterminado abrir con navegador correo arranque inicio aplicaciones actualizar'),
    ('imprimir', 'Imprimir y escanear', 'archivos', '#2f7de0', 'impresora imprimir escaner escanear papel'),
    ('facil', 'Ver y manejar mejor', 'hoy', '#f5b21d', 'accesibilidad cursor lupa teclado en pantalla lector movimiento animaciones ver oir grande'),
    ('persona', 'Tu cuenta', 'contactos', '#2fd3a0', 'usuario nombre foto cuenta contraseña personas'),
    ('equipo', 'Este equipo', 'monitor', '#7cc4f0', 'equipo version memoria disco procesador sistema informacion actualizar'))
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


class Ventana(casa.Ventana):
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

    def more(self, *rows):
        """Lo que no hace falta casi nunca sigue en los ajustes de KDE."""
        w = QWidget()
        river = Rio(w)
        self.body.addWidget(w)
        self.body.addStretch()

        def came(have):
            have = {r['id'] for r in have}
            for name, module in rows:
                if module in have:
                    river.addWidget(button(name, lambda m=module: self.kde(m), 'Se abre en los ajustes de KDE'))
            w.setMinimumHeight(river.heightForWidth(max(200, self.area.width() - 20)))
        self.load(control_pc.catalog, came)              # la primera vez tarda, y la ventana no espera

    @staticmethod
    def kde(module):
        if not casa.hub_call('Ir', 'ajuste:' + module):
            casa.run(['kcmshell6', module])

    # ---------- buscar ----------
    def look(self, text):
        words = control_pc.normalize(text).split()
        if not words:
            return self.go(self.part)
        self.clean()
        self.name.setText('Buscar')
        self.side.mark('')
        hits = [(p[1], '', p[3], lambda k=p[0]: self.go(k), p[2]) for p in PARTS if all(w in control_pc.normalize(p[1] + ' ' + p[4]) for w in words)]
        hits += [(r['name'], r['description'], '#7d93a0', lambda m=r['id']: self.kde(m), 'sistema') for r in control_pc.catalog() if control_pc.matches(r, text)][:14]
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
        self.more(('VPN y conexiones', 'kcm_networkmanagement'), ('Proxy', 'kcm_proxy'), ('Compartir internet', 'kcm_mobile_hotspot'))
        self.load(motor.wifi, self.show_wifi)
        self.load(lambda: motor.wifi(True), self.show_wifi)

    def show_wifi(self, got):
        empty(self.net)
        if got.get('falta'):
            return self.net.addWidget(label('Este equipo no usa NetworkManager, así que la red se cambia en KDE.', '', True))
        self.net.addWidget(line('Wifi', '' if got['on'] else 'Apagado', switch(got['on'], lambda on: self.act(motor.wifi_turn, on, then=lambda _: QTimer.singleShot(2500, lambda: self.part == 'red' and self.go('red'))))))
        for r in got['redes'][:16]:
            detail = 'Conectado' if r['ahora'] else ', '.join(x for x in ('Guardada' if r['guardada'] else '', 'Con contraseña' if r['clave'] else 'Abierta: lo que envíes sin cifrar se puede ver') if x)
            acts = [act('Olvidar', lambda n=r['nombre']: self.forget(n), 'Borra su contraseña de este equipo')] if r['guardada'] else []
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
            self.say('Esta red pide usuario y contraseña de empresa.', 'Abrir en KDE', lambda: self.kde('kcm_networkmanagement'))
            return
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

    def forget(self, name):
        if casa.ask(self, f'¿Olvidar {name}?', 'Para volver a entrar tendrás que escribir su contraseña.', buttons=(('no', 'Cancelar', ''), ('si', 'Olvidar', 'primary'))) == 'si':
            self.act(motor.wifi_forget, name, then=lambda _: self.part == 'red' and self.go('red'), said='Red olvidada')

    # ---------- bluetooth ----------
    def see_aparatos(self):
        box = self.card()
        box.addWidget(line('Tus aparatos', 'Auriculares, mandos, teclados y el móvil. Se buscan, se emparejan y se ve su batería en el panel del escritorio.', act('Abrir aparatos', lambda: casa.hub_call('Control', 'bluetooth') or self.kde('kcm_bluetooth'), '', 'primary')))
        self.more(('Bluetooth en KDE', 'kcm_bluetooth'), ('Mandos de juego', 'kcm_gamecontroller'), ('Ratón', 'kcm_mouse'), ('Panel táctil', 'kcm_touchpad'), ('Teclado', 'kcm_keyboard'))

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
        box = self.card('Cada programa')
        for r in got['programas']:
            box.addWidget(line(r['nombre'], '', slide(r['volumen'], lambda v, i=r['id']: self.act(motor.volume, 'programas', i, v)),
                               act('Silenciado' if r['mudo'] else 'Silenciar', lambda r=r: self.act(motor.mute, 'programas', r['id'], not r['mudo'], then=lambda _: self.see_sonido()))))
        if not got['programas']:
            box.addWidget(label('Cuando algo suene, aquí le bajas el volumen solo a eso.', 'muted', True))
        self.more(('Sonido en KDE', 'kcm_pulseaudio'), ('Sonidos de los avisos', 'kcm_soundtheme'))

    # ---------- pantallas ----------
    def see_pantallas(self):
        self.load(lambda: (motor.screens(), motor.light(), motor.night()), self.show_screens)

    def show_screens(self, got):
        rows, light, night = got
        self.clean()
        box = self.card('Luz')
        if light is not None:
            box.addWidget(line('Brillo del portátil', '', slide(light, lambda v: self.act(motor.light_set, v))))
        box.addWidget(line('Luz nocturna', 'Colores más cálidos cuando cae el sol, para dormir mejor', switch(night, lambda on: self.act(motor.night_set, on))))
        for s in rows:
            box = self.card(s['nombre'] + (', la principal' if s['principal'] else ''), seed=len(s['id']))
            box.addWidget(line('Tamaño', '', choice([(i, f'{n}, {hz} Hz') for i, n, hz in s['modos']], s['modo'], lambda v, s=s: self.screen(s['id'], modo=v))))
            box.addWidget(line('Letra y botones', 'Más grandes se leen mejor, pero cabe menos', choice([(v, f'{round(v * 100)} %') for v in sorted({1, 1.25, 1.5, 1.75, 2, s['escala']})], s['escala'], lambda v, s=s: self.screen(s['id'], escala=v))))
            box.addWidget(line('Giro', '', choice(list(motor.TURNS.items()), s['giro'], lambda v, s=s: self.screen(s['id'], giro=v))))
        self.more(('Colocar una junto a otra', 'kcm_kscreen'), ('Horario de la luz nocturna', 'kcm_nightlight'))

    def screen(self, ident, **what):
        """Se prueba quince segundos: si no se ve nada, vuelve sola."""
        def changed(was):
            box = casa.Ask(self, '¿Se ve bien?', 'Si no dices nada, en 15 segundos vuelve a estar como antes.', buttons=(('no', 'Volver a como estaba', ''), ('si', 'Dejarlo así', 'primary')))
            QTimer.singleShot(15000, lambda: casa.alive(box) and box.isVisible() and box.reject())
            box.exec()
            if box.said != 'si':
                self.act(lambda: motor.screen_set(ident, **was), then=lambda _: self.part == 'pantallas' and self.see_pantallas())
            elif self.part == 'pantallas':
                self.see_pantallas()
        self.act(lambda: motor.screen_set(ident, **what), then=changed)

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
        box = self.card('Compañía', seed=61)
        box.addWidget(line('Habitantes', 'Los vecinos que pasean por tus ventanas', switch(motor.unit('nimbo-habitantes'), lambda on: self.act(motor.unit_set, 'nimbo-habitantes', on))))
        import ayudantes_motor
        box.addWidget(line('Que ayuden en tus programas', 'Al abrir Archivos, Correo, el Navegador o la Agenda, uno se acerca y te ofrece lo último. No gasta IA', switch(ayudantes_motor.settings()['activo'], lambda on: self.act(lambda: ayudantes_motor.settings(activo=on)))))
        import cine
        box = self.card('Modo cine', seed=73)
        box.addWidget(line('Apagar la otra pantalla', 'Cuando veas un vídeo a pantalla completa. Lleva el ratón a la apagada y se enciende', switch(cine.settings()['activo'], lambda on: self.act(lambda: cine.settings(activo=on)))))
        self.more(('Colores', 'kcm_colors'), ('Letra', 'kcm_fonts'), ('Efectos de las ventanas', 'kcm_kwin_effects'), ('Iconos', 'kcm_icons'))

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
        self.load(motor.power, self.show_power)

    def show_power(self, got):
        self.clean()
        if 'carga' in got:
            box = self.card('Batería')
            word = {'Charging': 'Cargando', 'Discharging': 'Gastando', 'Full': 'Llena', 'Not charging': 'Enchufada, sin cargar'}.get(got['estado'], '')
            health = got.get('salud')
            box.addWidget(line(f"{got['carga']} %", ', '.join(x for x in (word, f'guarda el {health} % de lo que guardaba nueva' if health else '') if x)))
        box = self.card('Consumo')
        names = {'power-saver': 'Ahorrar batería', 'balanced': 'Equilibrado', 'performance': 'A tope'}
        if got['perfiles']:
            box.addWidget(line('Modo', '', choice([(p, names.get(p, p)) for p in ('power-saver', 'balanced', 'performance') if p in got['perfiles']], got['perfil'], lambda v: self.act(motor.power_profile, v))))
        times = [(1, '1 minuto'), (2, '2 minutos'), (5, '5 minutos'), (10, '10 minutos'), (15, '15 minutos'), (30, '30 minutos'), (0, 'Nunca')]
        for where, title in (('AC', 'Apagar la pantalla, enchufado'), ('Battery', 'Apagar la pantalla, con batería')):
            now = got['pantalla'][where]
            rows = times if any(v == now for v, _ in times) else sorted([*times[:-1], (now, f'{now} minutos')]) + times[-1:]
            box.addWidget(line(title, 'Si no tocas nada', choice(rows, now, lambda v, w=where: self.act(motor.screen_off, w, v))))
        self.more(('Suspender y tapa del portátil', 'kcm_powerdevilprofilesconfig'), ('Consumo a lo largo del día', 'kcm_energyinfo'))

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
        box = self.card('Tus contraseñas')
        box.addWidget(line('Llaves', 'Guárdalas cifradas y cópialas con un toque', act('Abrir Llaves', lambda: casa.run(['/usr/bin/python', casa.HERE / 'llaves.py']))))
        self.more(('Aspecto del bloqueo', 'kcm_screenlocker'), ('Cortafuegos', 'kcm_firewall'))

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
        box = self.card('Arranca contigo', seed=31)
        for r in starts:
            box.addWidget(line(r['nombre'], '', switch(r['on'], lambda on, r=r: self.act(motor.startup_set, r['id'], on))))
        if not starts:
            box.addWidget(label('Nada, aparte de Ágora.', 'muted'))
        box = self.card('Al día', seed=55)
        box.addWidget(line('Actualizar el sistema', 'Qué cambia, un punto de vuelta y comprobar que todo arranca', act('Ver novedades', lambda: casa.hub_call('Ir', 'pagina:taller/actualizar'))))
        self.more(('Todos los tipos de archivo', 'kcm_filetypes'), ('Permisos de las aplicaciones', 'kcm_app-permissions'))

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
                box.addWidget(line(r['nombre'], r['estado'] + (', la de siempre' if r['ahora'] else ''), *([] if r['ahora'] else [act('Usar esta', lambda n=r['id']: self.act(motor.printer_use, n, then=lambda _: self.see_imprimir()))])))
            if not got['filas']:
                box.addWidget(label('Todavía no hay ninguna. Enciéndela, conéctala por cable o a tu wifi, y añádela.', '', True))
            box.addWidget(line('Otra impresora', '', act('Añadir', lambda: self.kde('kcm_printer_manager'), '', 'primary')))
            if got['escaner']:
                box.addWidget(line('Escanear un papel', '', act('Abrir el escáner', lambda: casa.run(['simple-scan']))))
        self.more()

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
        box.addWidget(line('Teclas', 'Una detrás de otra en vez de a la vez, o más lentas', act('Cambiar', lambda: self.kde('kcm_access'))))
        box = self.card('Oír la pantalla', seed=70)
        if got['lector']:
            box.addWidget(line('Lector de pantalla', 'Orca lee en voz alta lo que tienes delante', act('Encender o apagar', lambda: casa.run(['bash', '-c', 'pkill -x orca || exec orca']))))
        else:
            box.addWidget(line('Lector de pantalla', 'Orca lee en voz alta lo que tienes delante. No está puesto: son 9 MB de los repositorios de tu sistema.', act('Instalar', lambda: self.install(motor.READER))))
        self.more(('Toda la accesibilidad', 'kcm_access'), ('Idioma y formatos', 'kcm_regionandlang'))

    # ---------- tu cuenta ----------
    def see_persona(self):
        import pwd
        who = pwd.getpwuid(os.getuid())
        box = self.card()
        name = who.pw_gecos.split(',')[0] or who.pw_name
        box.addWidget(line(name, f'Entras como {who.pw_name}', act('Cambiar nombre, foto o contraseña', lambda: self.kde('kcm_users'))))
        box.addWidget(line('Claude, ChatGPT y las demás', 'Con qué cuentas contesta Ágora', act('Ver conexiones', lambda: casa.hub_call('Ir', 'pagina:settings'))))
        box.addWidget(line('Correo', 'Añadir o quitar cuentas', act('Abrir Correo', lambda: casa.run(['/usr/bin/python', casa.HERE / 'correo.py']))))
        box.addWidget(line('La bienvenida', 'El recorrido de cuando estrenas Ágora', act('Verla', lambda: casa.run(['/usr/bin/python', casa.HERE / 'bienvenida.py']))))
        self.more(('Cuentas en la red', 'kcm_kaccounts'))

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
        self.more(('Toda la información', 'kcm_about-distro'), ('Discos', 'kcm_disks'))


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
