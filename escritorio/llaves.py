#!/usr/bin/env python3
"""Llaves: tus contraseñas a mano y a cubierto. Un toque y están copiadas; a los 30 segundos se borran de lo copiado.

    llaves.py
"""
import json
import sys
import time
from pathlib import Path

from PyQt6.QtCore import QMimeData, QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QPainter, QPen, QPolygonF
from PyQt6.QtWidgets import QApplication, QCheckBox, QFileDialog, QHBoxLayout, QLineEdit, QPlainTextEdit, QSlider, QStackedWidget, QVBoxLayout, QWidget

import casa
import control_pc
import llaves_motor as motor
import vitral
import vitral_ciudad as ciudad
from archivos_piezas import behind
from casa import button, label
from piezas_vida import Lista, shade
from vitral_piezas import PALETTE, Placa, column, ink

APP = 'org.nimbo.Llaves'
AWAY = 180                                               # tres minutos sin mirarla y se cierra la puerta
SIGHS = ('#ff5d4d', '#ff8f6b', '#f5b21d', '#7cc043', '#2fd3a0')


class Fuerza(QWidget):
    """Cinco vidrios: cuántos se encienden dice cuánto aguanta."""

    def __init__(self):
        super().__init__()
        self.n, self.on = 0, False
        self.setFixedHeight(12)

    def show_of(self, n, on):
        self.n, self.on = n, on
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = self.width() / 5
        for k in range(5):
            c = QColor(SIGHS[self.n] if self.on and k <= self.n else '#7d93a0')
            c.setAlpha(230 if self.on and k <= self.n else 60)
            p.setPen(QPen(QColor(255, 255, 255, 90), .8))
            p.setBrush(c)
            x, slant = k * w + 1, 6
            p.drawPolygon(QPolygonF([QPointF(x + (slant if k else 0), 1), QPointF(x + w - 2 + (slant if k < 4 else 0), 1), QPointF(x + w - 2, 11), QPointF(x, 11)]))


class Puerta(QWidget):
    """Lo que se ve cuando está cerrada."""

    def __init__(self, open_):
        super().__init__()
        box = QVBoxLayout(self)
        box.addStretch()
        self.words = label('Llaves cerradas', 'habitatGreeting')
        self.words.setAlignment(Qt.AlignmentFlag.AlignCenter)
        box.addSpacing(150)
        box.addWidget(self.words)
        more = label('Se cierran solas cuando dejas de mirarlas.', 'muted')
        more.setAlignment(Qt.AlignmentFlag.AlignCenter)
        box.addWidget(more)
        self.go = button('Abrir', open_, 'Intro', 'primary')
        self.go.setMinimumSize(140, 40)
        box.addWidget(self.go, 0, Qt.AlignmentFlag.AlignCenter)
        box.addStretch()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        p.drawPixmap(QPointF(self.width() / 2 - 60, self.words.y() - 140), ciudad.pixmap('llaves', 120, self.devicePixelRatioF()))


class Ventana(casa.Ventana):
    least = (380, 460)

    def __init__(self, shell):
        super().__init__(shell, 'Llaves', (900, 640))
        self.rows, self.ident, self.now, self.left_at, self.copied, self.narrow = [], None, {}, 0, '', None
        self.stack = QStackedWidget()
        box = QVBoxLayout(self)
        box.setContentsMargins(18, 14, 18, 16)
        box.addWidget(self.stack)
        inside = QWidget()
        self.stack.addWidget(Puerta(self.unlock))
        self.stack.addWidget(inside)
        row = QHBoxLayout(inside)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(16)
        self.left = QWidget()
        side = QVBoxLayout(self.left)
        side.setContentsMargins(0, 0, 0, 0)
        self.find = QLineEdit()
        self.find.setPlaceholderText('Buscar')
        self.find.setAccessibleName('Buscar una llave')
        self.find.setClearButtonEnabled(True)
        self.find.textChanged.connect(self.show_list)
        self.find.returnPressed.connect(lambda: self.list.now() is None and self.list.rows.items and self.pick(self.list.rows.items[0]))
        side.addWidget(self.find)
        self.list = Lista('Llaves')
        self.list.picked.connect(self.pick)
        self.list.opened.connect(lambda r: self.copy_key(r['id']))
        self.list.asked.connect(self.asked)
        side.addWidget(self.list, 1)
        self.health = label('', 'muted', True)
        side.addWidget(self.health)
        foot = QHBoxLayout()
        foot.addWidget(button('Nueva', self.new, 'Ctrl + N', 'primary'))
        self.b_more = button('Más', self.menu, 'Traer de otro sitio, cerrar')
        foot.addWidget(self.b_more)
        foot.addStretch()
        side.addLayout(foot)
        row.addWidget(self.left, 2)
        self.right = QWidget()
        lay = QVBoxLayout(self.right)
        lay.setContentsMargins(0, 0, 0, 0)
        self.b_back = button('‹ Todas', self.home, 'Volver a la lista')
        lay.addWidget(self.b_back, 0, Qt.AlignmentFlag.AlignLeft)
        self.area, self.body = column((0, 0, 8, 0), 10)
        lay.addWidget(self.area, 1)
        row.addWidget(self.right, 3)
        self.build()
        self.keys([('Ctrl+N', self.new), ('Ctrl+F', self.find.setFocus), ('Ctrl+L', self.lock), ('Ctrl+W', self.close), ('Esc', self.back), ('Ctrl+S', self.save), ('Ctrl+Shift+C', lambda: self.ident and self.copy_key(self.ident))])
        self.beat = QTimer(self, interval=1000)
        self.beat.timeout.connect(self.tick)
        self.beat.start()
        self.wipe = QTimer(self, singleShot=True, interval=30000)
        self.wipe.timeout.connect(self.forget)
        self.unlock()

    # ---------- la ficha ----------
    def build(self):
        self.card = Placa('', '#f5b21d', 21)
        self.head = label('', 'habitatGreeting')
        self.card.box.addWidget(self.head)
        self.fields = {}
        for key, name, hint in (('titulo', 'Nombre', 'Banco, correo, la tienda…'), ('usuario', 'Usuario o correo', ''), ('clave', 'Contraseña', ''), ('web', 'Web', 'ejemplo.com'), ('dos', 'Clave de dos pasos', 'La que da la web al activar la verificación')):
            self.card.box.addWidget(label(name, 'muted'))
            row, line = QHBoxLayout(), QLineEdit()
            line.setPlaceholderText(hint)
            line.setAccessibleName(name)
            line.textEdited.connect(self.typed)
            line.returnPressed.connect(self.save)
            self.fields[key] = line
            row.addWidget(line, 1)
            if key in ('clave', 'dos'):
                line.setEchoMode(QLineEdit.EchoMode.Password)
                eye = button('Ver', lambda k=key: self.see(k), 'Enseñar u ocultar', 'mini', True)
                row.addWidget(eye)
                setattr(self, 'eye_' + key, eye)
            if key in ('usuario', 'clave'):
                row.addWidget(button('Copiar', lambda k=key: self.copy(k), 'Copiar', ''))
            if key == 'web':
                row.addWidget(button('Abrir', self.visit, 'Abrir la web', ''))
            self.card.box.addLayout(row)
            if key == 'clave':
                self.force = Fuerza()
                self.card.box.addWidget(self.force)
                row = QHBoxLayout()
                self.verdict = label('', 'muted')
                row.addWidget(self.verdict, 1)
                self.b_make = button('Crear una buena', self.maker, 'Inventa una contraseña nueva', 'mini', True)
                row.addWidget(self.b_make)
                self.card.box.addLayout(row)
                self.kit = self.make_kit()
                self.card.box.addWidget(self.kit)
        self.two = QWidget()
        row = QHBoxLayout(self.two)
        row.setContentsMargins(0, 0, 0, 0)
        self.six = label('')
        self.six.setStyleSheet('font-size:26px;font-weight:700;letter-spacing:3px;')
        self.remains = label('', 'muted')
        row.addWidget(self.six)
        row.addWidget(self.remains, 1)
        row.addWidget(button('Copiar código', lambda: self.put(motor.code(self.now['dos'])[0], 'Código copiado'), '', ''))
        self.card.box.addWidget(self.two)
        self.card.box.addWidget(label('Notas', 'muted'))
        self.notes = QPlainTextEdit()
        self.notes.setAccessibleName('Notas')
        self.notes.setMaximumHeight(90)
        self.notes.textChanged.connect(self.typed)
        self.card.box.addWidget(self.notes)
        row = QHBoxLayout()
        self.b_drop = button('Quitar', self.drop, 'Quita esta llave')
        self.b_save = button('Guardar', self.save, 'Ctrl + S', 'primary')
        row.addWidget(self.b_drop)
        row.addStretch()
        row.addWidget(self.b_save)
        self.card.box.addLayout(row)
        self.body.addWidget(self.card)
        self.blank = label('', '', True)
        self.blank.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.body.addWidget(self.blank)
        self.body.addStretch()

    def make_kit(self):
        w = QWidget()
        row = QHBoxLayout(w)
        row.setContentsMargins(0, 0, 0, 0)
        self.size_ = QSlider(Qt.Orientation.Horizontal)
        self.size_.setRange(12, 40)
        self.size_.setValue(18)
        self.size_.setAccessibleName('Largo')
        self.signs, self.words = QCheckBox('Con signos'), QCheckBox('Que se pueda leer')
        self.signs.setChecked(True)
        self.long = label('18', 'muted')
        for x in (self.size_, self.long, self.signs, self.words):
            row.addWidget(x)
        row.addWidget(button('Otra', self.invent))
        self.size_.valueChanged.connect(lambda _v: self.invent())
        self.signs.toggled.connect(lambda _v: self.invent())
        self.words.toggled.connect(lambda _v: self.invent())
        w.hide()
        return w

    def maker(self):
        self.kit.setVisible(self.b_make.isChecked())
        if self.b_make.isChecked():
            self.invent()

    def invent(self):
        self.long.setText(str(self.size_.value()))
        self.signs.setEnabled(not self.words.isChecked())
        self.fields['clave'].setText(motor.make(self.size_.value(), self.signs.isChecked(), self.words.isChecked()))
        self.eye_clave.setChecked(True)
        self.see('clave')
        self.typed()

    # ---------- abrir y cerrar ----------
    def unlock(self):
        self.stack.setCurrentIndex(1)
        self.load()
        self.find.setFocus()

    def lock(self):
        self.now, self.ident, self.rows = {}, None, []
        for f in self.fields.values():
            f.clear()
        self.notes.clear()
        self.list.put([])
        self.stack.setCurrentIndex(0)
        self.stack.widget(0).go.setFocus()

    def tick(self):
        inside = self.stack.currentIndex() == 1
        if self.isActiveWindow() or QApplication.activeModalWidget():
            self.left_at = time.time()
        elif inside and self.left_at and time.time() - self.left_at > AWAY and not self.dirty():
            self.lock()
        if inside and self.now.get('dos') and self.two.isVisible():
            six, left = motor.code(self.now['dos'])
            self.six.setText(f'{six[:3]} {six[3:]}')
            self.remains.setText(f'{left} s')

    def leaving(self):
        if self.dirty():
            said = casa.ask(self, '¿Guardar los cambios?', 'Has cambiado esta llave y no está guardada.', buttons=(('no', 'Seguir aquí', ''), ('tira', 'No guardar', ''), ('si', 'Guardar', 'primary')))
            if said == 'no':
                return False
            if said == 'si':
                motor.save(self.ident or '', **self.values())
        self.forget()
        return True

    def back(self):
        if self.find.text():
            self.find.clear()
        elif self.narrow and self.right.isVisible():
            self.home()
        else:
            self.close()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        narrow = self.width() < 640
        if narrow != self.narrow:
            self.narrow = narrow
            self.fold()

    def fold(self):
        full = self.ident is not None
        self.left.setVisible(not self.narrow or not full)
        self.right.setVisible(not self.narrow or full)
        self.b_back.setVisible(bool(self.narrow))

    def home(self):
        self.show_one(None, {})

    # ---------- la lista ----------
    def load(self, then=None):
        def came(value):
            if self.stack.currentIndex() != 1:
                return
            if isinstance(value, Exception):
                self.say('No he podido abrir la cartera del sistema. Suele pasar si está cerrada: vuelve a entrar en tu sesión.')
                return
            self.rows = value
            self.show_list()
            if then:
                then()
            elif self.ident is None:
                self.show_one(None, {})
        behind(self, motor.rows, came, 'llaves', 1)

    def show_list(self, *_):
        words = control_pc.normalize(self.find.text()).split()
        out = []
        for r in self.rows:
            if all(w in control_pc.normalize(' '.join((r['titulo'], r['usuario'], r['web'], r['notas']))) for w in words):
                out.append({**r, 'detalle': r['usuario'] or motor.site(r['web']), 'color': shade(r['titulo']), 'derecha': 'Repetida' if r['repetida'] else 'Floja' if r['floja'] else ''})
        self.list.put(out, 'id')
        bad = sum(r['repetida'] or r['floja'] for r in self.rows)
        self.health.setText('' if not self.rows else 'Nada con ese nombre.' if not out else f'{bad} para cambiar: flojas o repetidas' if bad else 'Todas distintas y fuertes')

    def asked(self, r, at):
        from PyQt6.QtWidgets import QMenu
        casa.fill(QMenu(self), [('Copiar contraseña', lambda: self.copy_key(r['id'])), ('Copiar usuario', lambda: self.put(r['usuario'], 'Usuario copiado', False))]).exec(at)

    def pick(self, r):
        if self.dirty() and self.leaving_one() is False:
            self.list.choose(self.ident, 'id')
            return
        behind(self, lambda: motor.full(r['id']), lambda v: self.say('Esa llave ya no está.') if isinstance(v, Exception) else self.show_one(r['id'], v), 'llaves', 1)

    def leaving_one(self):
        said = casa.ask(self, '¿Guardar los cambios?', '', buttons=(('no', 'Seguir aquí', ''), ('tira', 'No guardar', ''), ('si', 'Guardar', 'primary')))
        if said == 'si':
            self.save()
        return said != 'no'

    def new(self):
        if self.dirty() and self.leaving_one() is False:
            return
        self.list.clearSelection()
        self.show_one('', {'web': '', 'clave': ''})
        self.fields['titulo'].setFocus()

    def show_one(self, ident, r):
        """None: ninguna. Vacío: una nueva."""
        self.ident, self.now = ident, dict(r)
        self.card.setVisible(ident is not None)
        self.blank.setVisible(ident is None)
        self.blank.setText('Elige una de la lista. Con doble clic se copia su contraseña.' if self.rows else 'Aquí guardas tus contraseñas, cifradas por el sistema y sin salir de este equipo.\n\nCrea la primera con «Nueva», o tráelas de Chrome, Firefox o Bitwarden desde «Más».')
        self.head.setText(r.get('titulo') or 'Nueva llave')
        for k, f in self.fields.items():
            f.setText(r.get(k, ''))
            f.setCursorPosition(0)
        self.notes.blockSignals(True)
        self.notes.setPlainText(r.get('notas', ''))
        self.notes.blockSignals(False)
        for k in ('clave', 'dos'):
            getattr(self, 'eye_' + k).setChecked(False)
            self.see(k)
        self.b_make.setChecked(False)
        self.kit.hide()
        self.b_drop.setVisible(bool(ident))
        self.two.setVisible(bool(r.get('dos')))
        self.card.color = shade(r['titulo']) if r.get('titulo') else PALETTE[2]
        self.typed()
        self.fold()
        self.tick()

    # ---------- cambiar ----------
    def values(self):
        return {**{k: f.text() for k, f in self.fields.items()}, 'notas': self.notes.toPlainText()}

    def dirty(self):
        return self.ident is not None and any((v or '') != (self.now.get(k) or '') for k, v in self.values().items())

    def typed(self, *_):
        key = self.fields['clave'].text()
        n, words = motor.strength(key)
        self.force.show_of(n, bool(key))
        when = self.now.get('cambiada')
        self.verdict.setText(words + (f", puesta en {time.strftime('%m/%Y', time.localtime(when))}" if words and when and key == self.now.get('clave') else ''))
        self.b_save.setEnabled(self.dirty())

    def see(self, key):
        on = getattr(self, 'eye_' + key).isChecked()
        self.fields[key].setEchoMode(QLineEdit.EchoMode.Normal if on else QLineEdit.EchoMode.Password)

    def save(self):
        if not self.dirty():
            return
        got = self.values()
        if not got['clave'] and not got['notas'] and not got['dos']:
            self.say('Falta la contraseña.')
            return

        def came(value):
            if isinstance(value, Exception):
                self.say(str(value) if isinstance(value, ValueError) else 'La cartera del sistema no la ha guardado.')
                return
            self.say('Guardada')
            self.load(lambda: (self.list.choose(value, 'id'), behind(self, lambda: motor.full(value), lambda v: isinstance(v, dict) and self.show_one(value, v), 'llaves', 1)))
        behind(self, lambda: motor.save(self.ident or '', **got), came, 'llaves', 1)

    def drop(self):
        ident, title = self.ident, self.now.get('titulo', '')
        if casa.ask(self, f'¿Quitar {title}?', 'Se borra su contraseña de este equipo.', buttons=(('no', 'Cancelar', ''), ('si', 'Quitar', 'primary'))) != 'si':
            return

        def came(old):
            if isinstance(old, Exception):
                self.say('No se ha podido quitar.')
                return
            self.show_one(None, {})
            self.load()
            self.say('Quitada', 'Deshacer', lambda: behind(self, lambda: motor.back(old), lambda _: self.load(), 'llaves', 1))
        behind(self, lambda: motor.drop(ident), came, 'llaves', 1)

    # ---------- copiar ----------
    def copy(self, key):
        self.put(self.fields[key].text(), 'Copiada. Se borra en 30 segundos' if key == 'clave' else 'Usuario copiado', key == 'clave')

    def copy_key(self, ident):
        behind(self, lambda: motor.full(ident).get('clave', ''), lambda v: self.say('Esa llave ya no está.') if isinstance(v, Exception) else self.put(v, 'Contraseña copiada. Se borra en 30 segundos'), 'llaves', 1)

    def put(self, text, said, secret=True):
        if not text:
            self.say('Aquí no hay nada que copiar.')
            return
        data = QMimeData()
        data.setText(text)
        if secret:                                       # con esta marca, el historial de copiado no la guarda
            data.setData('x-kde-passwordManagerHint', b'secret')
        QApplication.clipboard().setMimeData(data)
        self.copied = text if secret else ''
        if secret:
            self.wipe.start()
        self.say(said)

    def forget(self):
        self.wipe.stop()
        board = QApplication.clipboard()
        if self.copied and board.ownsClipboard() and board.text() == self.copied:
            board.clear()
        self.copied = ''

    def visit(self):
        web = self.fields['web'].text().strip()
        if web:
            web = web if '://' in web else 'https://' + web
            if web.startswith(('https://', 'http://')):
                casa.open_path(web)

    # ---------- más ----------
    def menu(self):
        casa.under(self.b_more, [('Traer de un archivo CSV…', self.bring), ('Cómo sacarlo de Chrome', lambda: self.say('En Chrome: Ajustes, Contraseñas, Ajustes, «Descargar archivo». Luego, aquí, «Traer de un archivo CSV».', seconds=20)), None, ('Cerrar las llaves', self.lock)])

    def bring(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Archivo con las contraseñas', str(casa.special('Descargas')), 'CSV (*.csv)')
        if not path:
            return

        def came(value):
            if isinstance(value, Exception):
                self.say(str(value) if isinstance(value, ValueError) else 'No he podido leer ese archivo.')
                return
            self.load()
            new, old = value
            text = f"{new} {'llave nueva' if new == 1 else 'llaves nuevas'}" + (f', {old} ya estaban' if old else '')
            if casa.ask(self, text, f'«{Path(path).name}» sigue teniendo todas tus contraseñas sin cifrar. Conviene borrarlo. No va a la papelera: se borra del todo.', buttons=(('no', 'Dejarlo', ''), ('si', 'Borrar el archivo', 'primary'))) == 'si':
                Path(path).unlink(missing_ok=True)
                self.say('Archivo borrado')
        behind(self, lambda: motor.bring(path), came, 'llaves', 1)


class Programa(casa.Programa):
    app_id, key, name = APP, 'llaves', 'Llaves'

    def open(self, what=()):
        w = self.windows[0] if self.windows else self.add(Ventana(self))
        w.show()
        w.activateWindow()
        return w

    def order(self, _text):
        self.open()


if __name__ == '__main__':
    sys.exit(casa.start(Programa))
