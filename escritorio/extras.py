"""Página Extras: habitantes, memoria visual, móvil como mando y la ciudad que baila."""
import subprocess
import time

from PyQt6.QtCore import QSize, Qt, QTimer
from PyQt6.QtGui import QIcon, QPixmap
from PyQt6.QtWidgets import (QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit, QSizePolicy, QSpinBox, QStackedWidget, QVBoxLayout, QWidget)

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
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(8)
        tabs, self.tabs = QHBoxLayout(), []
        self.sheets = QStackedWidget()
        for i, name in enumerate(('Escritorio y móvil', 'Tele, cámara y Bluetooth')):
            b = button(name, lambda k=i: self.sheet(k))
            b.setCheckable(True)
            tabs.addWidget(b)
            self.tabs.append(b)
        tabs.addStretch()
        outer.addLayout(tabs)
        outer.addWidget(self.sheets, 1)
        first = QWidget()
        self.sheets.addWidget(first)
        root = QGridLayout(first)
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
        self.phone = Card(self, 'movil', 'El móvil como mando', 'Botones, tele, ratón y teclado, envío de archivos, charla y la ciudad en directo, en tu misma wifi. Solo para redes de confianza: lo que se ve no va cifrado.')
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
        self.people = Card(self, 'habitantes', 'Habitantes sueltos', 'Vecinos de vidrio que salen volando de su edificio, pasean por la barra y tus ventanas, juegan y vuelven a casa. Al acabar un trabajo largo, el de ese edificio te lo trae: tócalo y se abre. Se visten en Juegos, Vestuario.')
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
        self.sheets.addWidget(self.more())
        self.sheet(0)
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

    def sheet(self, index):
        self.sheets.setCurrentIndex(index)
        for i, b in enumerate(self.tabs):
            b.setChecked(i == index)
        if index and hasattr(self, 'phones_box'):
            self.fill_phones()

    def more(self):
        """Modo sofá, gestos con la webcam y bloqueo al irte."""
        page = QWidget()
        root = QGridLayout(page)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)
        sofa = QFrame()
        sofa.setObjectName('card')
        box = QVBoxLayout(sofa)
        box.setContentsMargins(16, 12, 16, 12)
        head = QLabel('Modo sofá')
        head.setStyleSheet('font-size:16px;font-weight:bold;color:#23455f;')
        box.addWidget(head)
        box.addWidget(text('Busca un vídeo y sale a pantalla completa en la tele, sin abrir el navegador. Salta los patrocinios. Desde el móvil lo tienes en la pestaña Sofá.', 'muted'))
        line = QHBoxLayout()
        self.watch = QLineEdit()
        self.watch.setPlaceholderText('¿Qué te apetece ver? O pega un enlace')
        self.watch.setAccessibleName('Buscar un vídeo')
        self.watch.returnPressed.connect(self.look_video)
        line.addWidget(self.watch, 1)
        line.addWidget(button('Buscar', self.look_video, primary=True))
        box.addLayout(line)
        self.videos = QListWidget()
        self.videos.setWordWrap(True)
        self.videos.itemClicked.connect(self.put_video)
        self.videos.itemActivated.connect(self.put_video)
        box.addWidget(self.videos, 1)
        line = QHBoxLayout()
        for name, key in (('−10 s', 'atras'), ('Pausa', 'pausa'), ('+30 s', 'adelante'), ('Quitar', 'cerrar')):
            line.addWidget(button(name, lambda k=key: self.sofa_key(k)))
        box.addLayout(line)
        root.addWidget(sofa, 0, 0, 2, 1)
        self.hands = Card(self, 'gestos', 'Gestos con la webcam', 'Mueve la mano delante de la cámara. La imagen se mira en este PC y se tira: no se guarda nada. Se apaga sola al bloquear la sesión.')
        self.hands.box.addWidget(text('✋  Palma quieta: pausa o sigue. Si la cierras: silencio\n👉  Palma a un lado: cambia de escritorio\n👍 👎  Pulgar: sube o baja el volumen\n☝  Índice a un lado: otra canción\n✌  Dedos en V: abre Ágora\n🤏  Pellizca y mueve: lleva la ventana que hay bajo el ratón\n👌  Pulgar e índice, quietos: retrato de vidrio\n🤘 🫶  Cuernos o corazón: míralo'))
        self.mouse_btn = button('🖐 Ratón con la mano: ' + ('SÍ' if nimbo_extras.on('raton') else 'no'), self.toggle_mouse, 'Mueve el cursor con el índice; junta pulgar e índice para clicar o arrastrar')
        self.hands.box.addWidget(self.mouse_btn)
        self.hands.box.addStretch()
        root.addWidget(self.hands, 0, 1)
        self.away = Card(self, 'cerca', 'Se bloquea al irte', 'Si tu móvil se aleja y llevas un rato sin tocar el PC, se bloquea. Nunca se desbloquea solo. Algunos móviles duermen el Bluetooth y pueden dar un falso aviso.')
        line = QHBoxLayout()
        self.phones_box = QComboBox()
        self.phones_box.setAccessibleName('Móvil que vigila')
        self.phones_box.activated.connect(self.pick_phone)
        line.addWidget(self.phones_box, 1)
        line.addWidget(button('Probar', self.try_phone, 'Mira si tu móvil contesta ahora'))
        self.away.box.addLayout(line)
        self.away.box.addStretch()
        root.addWidget(self.away, 1, 1)
        root.setColumnStretch(0, 5)
        root.setColumnStretch(1, 4)
        return page

    # ----- modo sofá -----
    def look_video(self):
        import nimbo_sofa
        words = self.watch.text().strip()
        if not words:
            return None
        if nimbo_sofa.missing():
            return self.explain('Falta el reproductor', 'El modo sofá usa mpv y yt-dlp. Instálalos en Konsole:', nimbo_sofa.missing())
        self.videos.clear()
        self.videos.addItem('Buscando…')
        ident = nimbo_sofa.video(words)

        def work():
            try:
                return [{'id': ident, 'titulo': 'Este enlace', 'canal': 'YouTube', 'dura': ''}] if ident else nimbo_sofa.search(words), ''
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
                return [], str(error)[:200]

        def done(result):
            self.videos.clear()
            for row in result[0]:
                item = QListWidgetItem(row['titulo'] + '\n' + ' · '.join(x for x in (row['canal'], row['dura']) if x))
                item.setData(Qt.ItemDataRole.UserRole, row)
                self.videos.addItem(item)
            if not result[0]:
                self.videos.addItem(result[1] or 'No he encontrado nada con eso.')
        self.hub.submit('sofa', work, done)
        return None

    def put_video(self, item):
        import nimbo_sofa
        row = item.data(Qt.ItemDataRole.UserRole)
        if row:
            self.screen.toast('Modo sofá', 'Poniéndolo en la tele…')

            def work():
                try:
                    nimbo_sofa.play(row['id'], row['titulo'])
                    return ''
                except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
                    return str(error)
            self.hub.submit('sofa-pon', work, lambda problem: problem and self.screen.toast('Modo sofá', problem))

    def sofa_key(self, key):
        import nimbo_sofa
        if not nimbo_sofa.press(key):
            self.screen.toast('Modo sofá', 'No hay ningún vídeo puesto.')

    # ----- bloqueo al irte -----
    def fill_phones(self):
        import nimbo_cerca
        now = nimbo_cerca.config()

        def done(rows):
            self.phones_box.clear()
            self.phones_box.addItem('Elige tu móvil' if rows else 'Empareja antes tu móvil por Bluetooth', '')
            for mac, name in rows:
                self.phones_box.addItem(name, mac)
                if mac == now['mac']:
                    self.phones_box.setCurrentIndex(self.phones_box.count() - 1)
        self.hub.submit('moviles', nimbo_cerca.paired, done)

    def pick_phone(self, _):
        import nimbo_cerca
        if self.phones_box.currentData():
            nimbo_cerca.choose(self.phones_box.currentData(), self.phones_box.currentText())

    def try_phone(self):
        import nimbo_cerca
        mac = nimbo_cerca.config()['mac']
        if not mac:
            return self.screen.toast('Se bloquea al irte', 'Elige antes tu móvil.')
        self.screen.toast('Se bloquea al irte', 'Llamando a tu móvil…')
        self.hub.submit('cerca', lambda: nimbo_cerca.near(mac), lambda seen: self.screen.toast('Se bloquea al irte', {True: 'Tu móvil contesta. Está cerca.', False: 'No contesta. Mira que tenga el Bluetooth encendido.'}.get(seen, 'El Bluetooth de este PC está apagado.')))
        return None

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
        if key == 'gestos' and value:
            import nimbo_gestos
            if nimbo_gestos.missing():
                self.sync()
                return self.explain('Falta el lector de manos', 'Los gestos usan MediaPipe, de Google, en un entorno aparte. Funciona sin conexión. Ocupa unos 360 MB de disco y 250 MB de memoria mientras está encendido. Pega esto en Konsole:', nimbo_gestos.missing())
        if key == 'cerca' and value:
            import nimbo_cerca
            if not nimbo_cerca.config()['mac']:
                self.sync()
                return self.screen.toast('Se bloquea al irte', 'Elige antes tu móvil en la lista.')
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

    def toggle_mouse(self):
        import nimbo_gestos
        on = not nimbo_extras.on('raton')
        if on:
            need = nimbo_gestos.missing_mouse()
            if need:
                return self.explain('Falta ydotool', 'Para mover el ratón con la mano en Wayland hace falta ydotool y permiso de /dev/uinput. Pega esto en Konsole (te pedirá la contraseña; al final cierra sesión y vuelve a entrar):', need)
            if not nimbo_extras.on('gestos'):
                self.screen.toast('Ratón con la mano', 'Enciende antes «Gestos con la webcam»: usa la misma cámara.')
        nimbo_extras.put('raton', on)
        self.mouse_btn.setText('🖐 Ratón con la mano: ' + ('SÍ' if on else 'no'))
        if on:
            self.screen.toast('Ratón con la mano', 'Apunta con el índice para mover el cursor. Junta pulgar e índice para clicar o arrastrar.')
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
        for card in (self.eye, self.phone, self.people, self.dance, self.hands, self.away):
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
