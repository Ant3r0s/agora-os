"""Los apartados y filas de Ajustes que antes eran ventanas de KDE. Ventana (ajustes.py) hereda de aquí."""
from pathlib import Path

from PyQt6.QtCore import QEvent, Qt, QTimer
from PyQt6.QtGui import QKeySequence
from PyQt6.QtWidgets import QCompleter, QDialog, QFileDialog, QLineEdit, QPlainTextEdit, QVBoxLayout

import ajustes_motor as motor
import ajustes_resto as resto
import casa
import vitral
from archivos_piezas import behind
from casa import button, label

ONLY = (Qt.Key.Key_Control, Qt.Key.Key_Shift, Qt.Key.Key_Alt, Qt.Key.Key_Meta, Qt.Key.Key_AltGr, Qt.Key.Key_Super_L, Qt.Key.Key_Super_R, Qt.Key.Key_unknown, 0)


def spoken(key):
    """La tecla como se dice: Meta + Mayús + S."""
    text = QKeySequence(key).toString(QKeySequence.SequenceFormat.PortableText).replace('++', '+＋')
    names = {'Shift': 'Mayús', 'Print': 'Impr Pant', 'Space': 'Espacio', 'Left': '←', 'Right': '→', 'Up': '↑', 'Down': '↓', 'PgUp': 'Re Pág', 'PgDown': 'Av Pág', 'Del': 'Supr', 'Search': 'Buscar', 'Tools': 'Ajustes'}
    return ' + '.join(names.get(x, x) for x in text.split('+') if x)


class Pulsa(QDialog):
    """Espera una combinación. Mientras tanto ninguna tecla hace lo suyo; a los doce segundos lo deja."""

    def __init__(self, parent, name, hush):
        super().__init__(parent)
        self.hush, self.got = hush, 0
        self.setWindowTitle('Cambiar la tecla')
        self.setStyleSheet(vitral.sheet() + 'QDialog{background:%s;}' % ('#143645' if vitral.dark() else '#f6faf7'))
        box = QVBoxLayout(self)
        box.setContentsMargins(24, 20, 24, 20)
        box.setSpacing(10)
        box.addWidget(label(name, 'laminaTitulo', True))
        self.show_ = label('Pulsa la combinación nueva', 'habitatGreeting')
        self.show_.setAlignment(Qt.AlignmentFlag.AlignCenter)
        box.addWidget(self.show_)
        box.addWidget(label('Tiene que llevar Meta, Ctrl o Alt, o ser una F. Esc lo deja como está.', 'muted', True))
        self.setMinimumWidth(400)
        QTimer.singleShot(12000, self.reject)

    def exec(self):
        try:
            self.hush(True)
            return super().exec()
        finally:
            self.hush(False)

    def event(self, event):                              # Tab y las flechas también valen: que no muevan el foco
        if event.type() == QEvent.Type.KeyPress:
            self.keyPressEvent(event)
            return True
        return super().event(event)

    def keyPressEvent(self, event):
        key, mods = event.key(), event.modifiers()
        if key == Qt.Key.Key_Escape and mods == Qt.KeyboardModifier.NoModifier:
            return self.reject()
        if key in ONLY:
            return None
        if key == Qt.Key.Key_Backtab:
            key = Qt.Key.Key_Tab
        whole = event.keyCombination().toCombined() & ~Qt.KeyboardModifier.KeypadModifier.value if key == event.key() else key | mods.value
        alone = not mods & (Qt.KeyboardModifier.MetaModifier | Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier)
        if alone and not (Qt.Key.Key_F1 <= key <= Qt.Key.Key_F35 or key >= Qt.Key.Key_Back or key == Qt.Key.Key_Print):
            self.show_.setText('Esa se usa para escribir')
            return None
        self.got = int(whole)
        return self.accept()


class Mas:
    # ---------- teclas ----------
    def see_teclas(self):
        self.load(self.keys_now, self.show_keys)

    @staticmethod
    def keys_now():
        import atajos_kde
        from gi.repository import Gio
        return atajos_kde.listed(Gio.bus_get_sync(Gio.BusType.SESSION))

    def show_keys(self, rows):
        from ajustes import act, line
        self.clean()
        for who, title, seed in (('Ágora', 'De Ágora', 5), ('sistema', 'Del sistema', 33)):
            box = self.card(title, seed=seed)
            for r in rows:
                if r['de'] == who:
                    said = '   o   '.join(spoken(k) for k in r['teclas']) or 'Sin tecla'
                    box.addWidget(line(r['nombre'], '', act(said, lambda r=r: self.new_key(r), 'Pulsa para cambiarla', 'Cambiar la tecla de ' + r['nombre'])))
        self.body.addStretch()

    def new_key(self, r):
        import atajos_kde
        from gi.repository import Gio, GLib
        bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        try:
            ask = Pulsa(self, r['nombre'], lambda on: atajos_kde.hush(bus, on))
            if not ask.exec() or not ask.got or ask.got in r['teclas']:
                return
            taken = [name.replace('Ágora · ', '').replace('Nimbo · ', '') for a, name in atajos_kde.owners(bus, ask.got) if a[:2] != r['accion'][:2]]
        except GLib.Error:
            return self.say('Ahora mismo no se pueden cambiar las teclas.')
        if taken and casa.ask(self, f'{spoken(ask.got)} ya se usa', f'La tiene «{taken[0]}». Si la cambias, se queda sin ella.', buttons=(('no', 'Dejarlo', ''), ('si', 'Cambiarla', 'primary'))) != 'si':
            return
        self.act(atajos_kde.change, bus, r['accion'], ask.got, then=self.again, said=f"{r['nombre']}: {spoken(ask.got)}")

    # ---------- wifi de empresa ----------
    def join_company(self, r):
        said, got = casa.ask(self, r['nombre'], 'Es una red de empresa o de un centro: cada persona entra con lo suyo. El servidor te lo dicen con los datos de la red, por ejemplo universidad.es.',
                             [('usuario', 'Usuario', '', False), ('clave', 'Contraseña', '', True), ('servidor', 'Servidor (para comprobar que la red es la auténtica)', '', False)],
                             (('no', 'Cancelar', ''), ('ttls', 'Conectar con TTLS', ''), ('peap', 'Conectar', 'primary')))
        if said == 'no':
            return
        if not got['usuario'].strip() or not got['clave']:
            return self.say('Hacen falta el usuario y la contraseña.')
        server = got['servidor'].strip()
        if not server and casa.ask(self, '¿Conectar sin comprobar la red?', 'Sin el servidor no se puede saber si la red es la auténtica. Alguien que la imite podría quedarse con tu contraseña.',
                                   buttons=(('no', 'Dejarlo', 'primary'), ('si', 'Conectar igualmente', ''))) != 'si':
            return
        self.joining = True
        self.say(f"Conectando con {r['nombre']}…", seconds=30)

        def done(value):
            self.joining = False
            self.say('No ha entrado. Revisa el usuario, la contraseña y el servidor.' if isinstance(value, Exception) else f"Conectado a {r['nombre']}")
            if self.part == 'red':
                self.load(motor.wifi, self.show_wifi)
        behind(self, lambda: motor.wifi_company(r['nombre'], got['usuario'].strip(), got['clave'], server, said), done, 'ajustes-cambia', 1)

    # ---------- lápices y Thunderbolt ----------
    def show_pens(self, got):
        from ajustes import act, choice, line, switch
        pens, bolts, screens = got
        for k, p in enumerate(pens):
            box = self.card(f"{p['clase']}: {p['nombre']}", seed=81 + k)
            put = lambda what, p=p: lambda v: self.act(resto.pen_set, p['id'], what, v)      # noqa: E731
            box.addWidget(line('En marcha', '', switch(p['on'], put('on'))))
            box.addWidget(line('Pantalla', 'Dónde escribe o toca', choice([('', 'La que toque')] + [(s, s) for s in screens], p['pantalla'], put('pantalla'))))
            if p['clase'] != 'Pantalla táctil':
                box.addWidget(line('Para zurdos', 'Le da la vuelta', switch(p['zurdo'], put('zurdo'))))
        if bolts:
            box = self.card('Thunderbolt', seed=95)
            for b in bolts:
                box.addWidget(line(b['nombre'], 'Permitido' if b['on'] else 'Conectado, sin permiso', *([] if b['on'] else [act('Permitir siempre', lambda b=b: self.act(resto.bolt_allow, b['id'], then=self.again), 'Te pedirá la contraseña de administrador')])))

    # ---------- programas ----------
    def show_grants(self, got):
        from ajustes import act, choice, line, switch
        permits, folders, recents, entry = got
        box = self.card('Permisos que has dado', seed=17)
        for r in permits:
            box.addWidget(line(r['nombre'], r['que'], act('Quitar', lambda r=r: self.act(resto.permit_drop, r, then=self.again, said='Quitado: la próxima vez volverá a preguntar'), 'La próxima vez volverá a preguntar')))
        if not permits:
            box.addWidget(label('Ninguno. Cuando un programa quiera ver tu pantalla o usar la cámara, preguntará, y aquí podrás quitárselo.', 'muted', True))
        box = self.card('Tus carpetas', seed=23)
        for r in folders:
            path = r['ruta'].replace(str(motor.HOME), '~')
            box.addWidget(line(r['nombre'], path, act('Cambiar', lambda r=r: self.move_folder(r), 'Elegir otra carpeta. Lo que hay en la de ahora no se mueve', 'Cambiar ' + r['nombre'])))
        box.addWidget(line('Recordar los archivos recientes', 'Para que los programas enseñen lo último que abriste', switch(recents, lambda on: self.act(resto.recents_set, on))))
        box = self.card('Al entrar', seed=29)
        box.addWidget(line('Empezar', '', choice(resto.ENTRIES, entry, lambda v: self.act(resto.entry_set, v))))
        self.body.addStretch()

    def move_folder(self, r):
        path = QFileDialog.getExistingDirectory(self, f"Carpeta de {r['nombre']}", r['ruta'] if Path(r['ruta']).is_dir() else str(motor.HOME))
        if path and path != r['ruta']:
            self.act(resto.folder_set, r['clave'], path, then=self.again, said=f"{r['nombre']}: cambiada. Los programas lo notan al abrirse")

    # ---------- la hora y los datos técnicos ----------
    def show_clock(self, now):
        from ajustes import act, line, switch
        box = self.when
        box.addWidget(line('En hora sola', 'La pone internet', switch(now['sola'], lambda on: self.act(resto.ntp_set, on, then=self.again))))
        names = {resto.zone_name(z): z for z in now['zonas']}
        word = QLineEdit(resto.zone_name(now['zona']))
        word.setFixedWidth(230)
        word.setAccessibleName('Zona horaria')
        fill = QCompleter(list(names), word)
        fill.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        fill.setFilterMode(Qt.MatchFlag.MatchContains)
        word.setCompleter(fill)

        def change():
            zone = names.get(word.text().strip())
            if not zone:
                return self.say('Elige una de la lista: escribe la ciudad y tócala.')
            if zone != now['zona']:
                self.act(resto.zone_set, zone, then=self.again, said='Zona horaria cambiada')
        word.returnPressed.connect(change)
        box.addWidget(line('Zona horaria', 'Escribe una ciudad. Puede pedir la contraseña de administrador', word, act('Cambiar', change, '', 'Cambiar la zona horaria')))

    def show_fact(self, name):
        if not name:
            return
        self.paper.setPlainText('Mirando…')
        self.paper.show()
        self.load(lambda: resto.fact(name), lambda text: self.paper.setPlainText(text))

    def facts_card(self):
        from ajustes import choice, line
        box = self.card('Información técnica', seed=63)
        rows = [('', 'Elige qué mirar')] + [(n, n) for n in resto.facts()]
        box.addWidget(line('Mirar', 'Tal como lo cuenta el equipo. Sirve para pedir ayuda', choice(rows, '', self.show_fact)))
        self.paper = QPlainTextEdit()
        self.paper.setReadOnly(True)
        self.paper.setAccessibleName('Información técnica')
        self.paper.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.paper.setStyleSheet('font-family:monospace;font-size:12px;')
        self.paper.setMinimumHeight(260)
        self.paper.hide()
        box.addWidget(self.paper)
        box.addWidget(button('Copiar', lambda: self.paper.toPlainText() and (casa.QApplication.clipboard().setText(self.paper.toPlainText()), self.say('Copiado')), '', 'mini'), 0, Qt.AlignmentFlag.AlignLeft)
