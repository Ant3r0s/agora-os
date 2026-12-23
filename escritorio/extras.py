"""Página Extras: habitantes, memoria visual, móvil como mando y la ciudad que baila."""
import subprocess
import time

from PyQt6.QtCore import QSize, Qt, QTimer
from PyQt6.QtGui import QIcon, QPixmap
from PyQt6.QtWidgets import (QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit, QSizePolicy, QSpinBox, QVBoxLayout, QWidget)

import nimbo_extras
import nimbo_recuerdos as recuerdos
import tema
from conversacion import button


def text(content, name=''):
    label = QLabel(content)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    if name:
        label.setObjectName(name)
    return label


class Card(QFrame):
    def __init__(self, page, key, title, about):
        super().__init__()
        self.page, self.key, self.name = page, key, title
        self.setObjectName('card')
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(16, 12, 16, 12)
        self.box.setSpacing(7)
        top = QHBoxLayout()
        head = QLabel(title)
        head.setStyleSheet('font-size:16px;font-weight:bold;color:#23455f;')
        top.addWidget(head, 1)
        self.state = text('', 'muted')
        self.state.setWordWrap(False)
        top.addWidget(self.state)
        self.switch = button('Encender', lambda: page.turn(key, not nimbo_extras.on(key)))
        top.addWidget(self.switch)
        self.box.addLayout(top)
        self.box.addWidget(text(about, 'muted'))

    def sync(self):
        on = nimbo_extras.on(self.key)
        self.state.setText('Encendido' if on else 'Apagado')
        self.switch.setText('Apagar' if on else 'Encender')
        self.switch.setAccessibleName(self.switch.text() + ' ' + self.name)


class Extras(QWidget):
    def __init__(self, screen):
        super().__init__()
        self.screen, self.hub, self.busy = screen, screen.hub, False
        root = QGridLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)
        root.setColumnStretch(0, 5)
        root.setColumnStretch(1, 4)
        root.setRowStretch(0, 1)
        # memoria visual
        self.eye = Card(self, 'recuerdos', '¿Dónde vi aquello?', 'Lee cada poco la ventana que miras y te deja buscar en ella. Todo se queda en este PC y se borra solo.')
        line = QHBoxLayout()
        self.query = QLineEdit()
        self.query.setPlaceholderText('Busca algo que viste: «vuelo a Lisboa», «presupuesto carta QR»…')
        self.query.textChanged.connect(lambda _: self.wait.start(250))
        line.addWidget(self.query, 1)
        self.pause = button('Pausar 1 h', self.pause_eye, 'No mirar nada durante una hora')
        line.addWidget(self.pause)
        line.addWidget(button('Ajustes', self.settings, 'Qué no mirar nunca y cuántos días guardar'))
        self.eye.box.addLayout(line)
        self.found = QListWidget()
        self.found.setIconSize(QSize(112, 63))
        self.found.setWordWrap(True)
        self.found.itemActivated.connect(self.open)
        self.found.itemClicked.connect(self.open)
        self.eye.box.addWidget(self.found, 1)
        foot = QHBoxLayout()
        self.eye_note = text('', 'muted')
        foot.addWidget(self.eye_note, 1)
        foot.addWidget(button('Borrar última hora', lambda: self.erase(time.time() - 3600)))
        foot.addWidget(button('Borrar todo', lambda: self.erase(None)))
        self.eye.box.addLayout(foot)
        root.addWidget(self.eye, 0, 0, 2, 1)
        # móvil
        self.phone = Card(self, 'movil', 'El móvil como mando', 'Botones, permisos, charla y la ciudad en directo desde el navegador del móvil, en tu misma wifi. Solo para redes de confianza: lo que se ve no va cifrado.')
        row = QHBoxLayout()
        self.code = QLabel()
        self.code.setFixedSize(264, 264) if not screen.compact else self.code.setFixedSize(128, 128)
        self.code.setScaledContents(True)
        row.addWidget(self.code)
        side = QVBoxLayout()
        self.phone_note = text('')
        side.addWidget(self.phone_note)
        side.addStretch()
        self.unlink = button('Desvincular móviles', self.unlink_phones, 'Cambia la clave: habrá que volver a escanear el QR')
        side.addWidget(self.unlink)
        row.addLayout(side, 1)
        self.phone.box.addLayout(row)
        self.phone.box.addStretch()
        root.addWidget(self.phone, 0, 1)
        # habitantes y baile
        below = QHBoxLayout() if not screen.compact else QVBoxLayout()
        below.setSpacing(12)
        self.people = Card(self, 'habitantes', 'Habitantes sueltos', 'Salen de la ciudad y caminan sobre tus ventanas. Al acabar un trabajo largo, uno te trae el informe. Se pueden coger y lanzar; clic derecho para mandarlos a casa.')
        self.people.box.addStretch()
        self.dance = Card(self, 'baile', 'La ciudad que baila', 'Los edificios se mueven y se iluminan con lo que suene en el PC: YouTube, Spotify o un vídeo. Escucha la salida de sonido, nunca el micrófono, y no graba nada.')
        self.dance.box.addStretch()
        self.dance.box.addWidget(button('Verla en la ciudad', lambda: screen.page('agents')))
        for card in (self.people, self.dance):
            card.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
            below.addWidget(card, 1)
        holder = QWidget()
        holder.setLayout(below)
        below.setContentsMargins(0, 0, 0, 0)
        root.addWidget(holder, 1, 1)
        self.wait = QTimer(self)
        self.wait.setSingleShot(True)
        self.wait.timeout.connect(self.fill)
        self.beat = QTimer(self)
        self.beat.setInterval(5000)
        self.beat.timeout.connect(self.sync)
        self.shown = None
        self.sync()

    def showEvent(self, _):
        self.beat.start()
        self.sync()

    def hideEvent(self, _):
        self.beat.stop()

    # ----- interruptores -----
    def turn(self, key, value):
        if self.busy:
            return self.sync()
        if key == 'recuerdos' and value:
            need = recuerdos.missing()
            if need:
                self.sync()
                return self.explain('Falta un lector de texto', 'La memoria visual necesita Tesseract, que lee el texto de las imágenes en tu PC. Instálalo en Konsole y vuelve a encenderla:', need)
            ask = QMessageBox.question(self, 'Memoria visual', 'Guardará el texto y una miniatura de las ventanas que mires durante ' + str(recuerdos.config()['dias'])
                                       + ' días, sin cifrar, en tu carpeta personal. El correo, la mensajería, los bancos, los gestores de claves y las ventanas privadas quedan fuera de fábrica, pero la lista no es infalible. '
                                         'Si trabajas con datos de clientes, añade antes esas aplicaciones en Ajustes.\n\n¿Encenderla?',
                                       QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel, QMessageBox.StandardButton.Cancel)
            if ask != QMessageBox.StandardButton.Yes:
                return self.sync()
        self.busy = True

        def work():
            try:
                nimbo_extras.put(key, value)
                return ''
            except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
                return str(error)

        def done(problem):
            self.busy = False
            if not problem and key == 'movil':
                try:
                    self.hub.remote().start() if value else self.hub.remote().stop()
                except RuntimeError as error:
                    problem = str(error)
                    nimbo_extras.put(key, False)
            if problem:
                self.screen.toast('Extras', problem)
            self.sync()
        self.hub.submit('extra-' + key, work, done)
        return None

    def explain(self, title, about, command):
        box = QDialog(self)
        box.setWindowTitle(title)
        box.setStyleSheet(tema.STYLE + 'QDialog{background:#edf4fa;}')
        box.setMinimumWidth(520)
        lay = QVBoxLayout(box)
        lay.addWidget(text(about))
        field = QLineEdit(command)
        field.setReadOnly(True)
        lay.addWidget(field)
        row = QHBoxLayout()
        row.addStretch()

        def copy():
            from PyQt6.QtWidgets import QApplication
            QApplication.clipboard().setText(command)
            self.screen.toast('Copiado', 'Pégalo en Konsole.')
            box.accept()
        row.addWidget(button('Copiar orden', copy, primary=True))
        lay.addLayout(row)
        box.exec()

    # ----- estado -----
    def sync(self):
        for card in (self.eye, self.phone, self.people, self.dance):
            card.sync()
        remote = self.hub.remote()
        url = remote.url
        if url != self.shown:
            self.shown = url
            if url:
                import qr
                self.code.setPixmap(qr.pixmap(url))
            else:
                self.code.clear()
            self.code.setVisible(bool(url))
        phones = [ip for ip, at in remote.phones.items() if time.time() - at < 15]
        self.phone_note.setText((('Conectado: ' + ', '.join(phones)) if phones else 'Escanea el QR con la cámara. El móvil queda vinculado.\n\nSi no carga, abre el puerto en Konsole:\n' + self.firewall(remote.host)) if url
                                else 'Enciéndelo y escanea el QR con la cámara del móvil. No hay que instalar nada.')
        self.phone_note.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.unlink.setVisible(bool(url))
        info, settings = recuerdos.stats(), recuerdos.config()
        resting = settings['pausa'] > time.time()
        self.pause.setText('Reanudar' if resting else 'Pausar 1 h')
        self.eye_note.setText((f"En pausa hasta las {time.strftime('%H:%M', time.localtime(settings['pausa']))} · " if resting else '') + f"{info['vistas']} vistas · {info['mb']:g} MB · se borran a los {settings['dias']} días".replace('.', ','))
        if not self.query.text().strip():
            self.fill()

    @staticmethod
    def firewall(host):
        from movil import PORT
        return f"sudo ufw allow from {host.rsplit('.', 1)[0]}.0/24 to any port {PORT} proto tcp"

    def fill(self):
        query = self.query.text().strip()
        rows = recuerdos.search(query) if query else recuerdos.recent()
        if repr((query, rows)) == getattr(self, 'seen', None):
            return
        self.seen = repr((query, rows))
        self.found.clear()
        for row in rows:
            item = QListWidgetItem(time.strftime('%d/%m %H:%M · ', time.localtime(row['at'])) + (row['titulo'] or row['app'])[:90] + '\n' + ' '.join(row['trozo'].split())[:170])
            picture = recuerdos.photo(row)
            if picture:
                item.setIcon(QIcon(str(picture)))
            item.setData(Qt.ItemDataRole.UserRole, row)
            self.found.addItem(item)
        if not rows:
            item = QListWidgetItem('Nada con esas palabras.' if query else 'Aquí aparecerá lo que vayas viendo cuando la enciendas.')
            item.setFlags(Qt.ItemFlag.NoItemFlags)
            self.found.addItem(item)

    # ----- memoria visual -----
    def pause_eye(self):
        now = recuerdos.config()['pausa'] > time.time()
        recuerdos.configure(pausa=0 if now else int(time.time()) + 3600)
        self.sync()

    def open(self, item):
        row = item.data(Qt.ItemDataRole.UserRole)
        if not row:
            return
        box = QDialog(self)
        box.setWindowTitle(row['titulo'][:80])
        box.setStyleSheet(tema.STYLE + 'QDialog{background:#edf4fa;}')
        lay = QVBoxLayout(box)
        lay.addWidget(text(time.strftime('%d/%m/%Y a las %H:%M · ', time.localtime(row['at'])) + row['app']))
        picture = recuerdos.photo(row)
        if picture:
            label = QLabel()
            label.setPixmap(QPixmap(str(picture)).scaled(960, 600, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            lay.addWidget(label)
        line = QHBoxLayout()
        line.addStretch()
        line.addWidget(button('Olvidar esta', lambda: (recuerdos.forget(row['id']), box.accept(), self.fill())))
        line.addWidget(button('Cerrar', box.accept))
        lay.addLayout(line)
        box.exec()

    def erase(self, since):
        ask = QMessageBox.question(self, 'Borrar', '¿Borrar lo visto en la última hora?' if since else '¿Borrar toda la memoria visual? No se puede recuperar.', QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                                   QMessageBox.StandardButton.Cancel)
        if ask == QMessageBox.StandardButton.Yes:
            recuerdos.forget(since=since) if since else recuerdos.forget()
            self.sync()
            self.fill()

    def settings(self):
        now = recuerdos.config()
        box = QDialog(self)
        box.setWindowTitle('Memoria visual')
        box.setStyleSheet(tema.STYLE + 'QDialog{background:#edf4fa;}')
        box.setMinimumWidth(560)
        lay = QVBoxLayout(box)
        lay.addWidget(text('No mirar nunca estas aplicaciones (una por línea)'))
        apps = QPlainTextEdit('\n'.join(now['excluidas']))
        apps.setMaximumHeight(120)
        lay.addWidget(apps)
        lay.addWidget(text('Ni ventanas cuyo título contenga alguna de estas palabras: clientes, bancos, correo…'))
        words = QPlainTextEdit('\n'.join(now['palabras']))
        lay.addWidget(words)
        row = QHBoxLayout()
        row.addWidget(text('Días que se guarda'))
        days = QSpinBox()
        days.setRange(1, 30)
        days.setValue(now['dias'])
        row.addWidget(days)
        row.addStretch()
        lay.addLayout(row)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(button('Cancelar', box.reject))
        row.addWidget(button('Guardar', box.accept, primary=True))
        lay.addLayout(row)
        if box.exec():
            recuerdos.configure(excluidas=apps.toPlainText().splitlines(), palabras=words.toPlainText().splitlines(), dias=days.value())
            self.sync()

    def unlink_phones(self):
        self.hub.remote().unlink()
        self.sync()
        self.screen.toast('Móvil', 'Clave nueva. Escanea otra vez el QR.')
