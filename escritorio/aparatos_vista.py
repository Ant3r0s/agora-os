"""Bluetooth y cámara en vidrio, sin salir del escritorio."""
import re
import time
from pathlib import Path

from PyQt6.QtCore import QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QImage, QPainter, QPainterPath
from PyQt6.QtWidgets import QComboBox, QMessageBox, QSizePolicy, QWidget

import azul
import pedidos
from avisos import camera_users
from maravillas_vista import Lamina
from orquesta_vista import mini
from pedidos_vista import label


class Bluetooth(Lamina):
    def __init__(self, screen):
        super().__init__(screen, 'bluetooth', 'Bluetooth', '#5a8df0', 'Pon el aparato en modo de emparejar y búscalo. Lo que ya es tuyo se conecta de un toque.')
        self.state, self.busy, self.said, self.asked = None, '', {}, 0
        self.searching, self.phones = 0, []
        self.beat = QTimer(self)
        self.beat.setInterval(2000)
        self.beat.timeout.connect(self.ask)
        self.beat.start()
        self.paint()
        self.ask()

    def mark(self):
        return self.state, self.phones, self.busy, self.said, self.searching > time.monotonic()

    def leave(self):
        self.beat.stop()
        if self.searching and self.state:
            self.searching = 0
            path = self.state['path']
            self.hub.submit('azul-calla', lambda: self.try_(azul.look, path, False), lambda _: None)

    @staticmethod
    def try_(fn, *args):
        try:
            fn(*args)
            return ''
        except azul.Problema as error:
            return str(error)

    def ask(self):
        from PyQt6 import sip

        def work():
            phones = [*azul.phones(), *({**r, 'nuevo': True} for r in azul.new_phones())]
            try:
                found = azul.state()
                return found if found['path'] or not azul.fallen() else azul.FALLEN, phones
            except azul.Problema as error:
                return str(error), phones

        def done(found):
            if not sip.isdeleted(self):
                self.state, self.phones = found
                self.update_quota(None)
        if self.searching and time.monotonic() > self.searching:
            self.search(False)
        self.hub.submit('azul', work, done)

    def do(self, key, busy, fn, *args):
        """Una cosa cada vez; lo que diga el aparato se queda en su ficha."""
        from PyQt6 import sip
        if self.busy:
            return
        self.busy = key
        self.said = {key: busy}

        def done(problem):
            if sip.isdeleted(self):
                if problem:
                    self.hub.tell('Bluetooth', problem)
                return
            self.busy, self.said = '', {key: problem} if problem else {}
            self.ask()
        self.hub.submit('azul-hace', lambda: self.try_(fn, *args), done)
        self.update_quota(None)

    def search(self, on=True):
        self.searching = time.monotonic() + 30 if on else 0
        path = self.state['path']
        self.hub.submit('azul-busca', lambda: self.try_(azul.look, path, on), lambda problem: self.toast(problem) if problem and on else None)
        self.update_quota(None)

    def forget(self, row):
        if QMessageBox.question(self, 'Olvidar', f"¿Olvidar «{row['name']}»? Para volver a usarlo habrá que emparejarlo de nuevo.") == QMessageBox.StandardButton.Yes:
            self.do(row['path'], 'Olvidando…', azul.forget, self.state['path'], row['path'])

    def forget_phone(self, row):
        if QMessageBox.question(self, 'Olvidar', f"¿Olvidar «{row['name']}»? Dejarán de llegar sus avisos y habrá que enlazarlo de nuevo.") == QMessageBox.StandardButton.Yes:
            self.do(row['path'], 'Olvidando…', azul.phone_forget, row['path'])

    def paint(self):
        self.empty()
        s = self.state
        for r in self.phones:
            if r.get('nuevo'):
                v = self.card(r['name'], f"Quiere enlazarse contigo. Acepta solo si en el móvil sale el mismo código: {r['codigo']}" if r['pide'] else f"Acéptalo en el móvil. Tiene que salir este código: {r['codigo']}" if r['espera'] else 'Un móvil de tu wifi, sin enlazar.',
                              color='#f5b21d', alert=self.said.get(r['path'], ''))
                self.foot(v, mini('Aceptar' if r['pide'] else 'Enlazar', lambda r=r: self.do(r['path'], 'Llamándolo…', azul.phone_join, r['path'], r['pide'])) if r['pide'] or not r['espera'] else None,
                          mini('Dejarlo', lambda r=r: self.do(r['path'], '', azul.phone_stop, r['path'])) if r['espera'] else None)
                continue
            v = self.card(r['name'], ('Tu móvil, conectado por la wifi con KDE Connect' + (f". Batería al {r['battery']} %" if r['battery'] is not None else '')) if r['on'] else 'Tu móvil, enlazado con KDE Connect. Ahora no está en la wifi.',
                          color='#1fbf83' if r['on'] else '#5a8df0', alert=self.said.get(r['path'], ''))
            if r['on'] and self.busy != r['path']:
                self.foot(v, mini('Hacer que suene', lambda r=r: self.do(r['path'], 'Llamándolo…', azul.ring, r['path'])), mini('Olvidar', lambda r=r: self.forget_phone(r)))
        if not self.phones:
            self.card('¿Y tu móvil?', 'Instala KDE Connect en él, ábrelo con la misma wifi, y aparecerá aquí para enlazarlo.', color='#9fb4bd')
        if s is None:
            self.box.addWidget(label('Mirando…'))
        elif isinstance(s, str) or not s['path']:
            v = self.card('No encuentro el Bluetooth de este PC', s if isinstance(s, str) else 'El adaptador no aparece. Apaga el PC del todo, espera diez segundos y enciéndelo.', color='#e0705f')
        elif not s['on']:
            v = self.card('Está apagado', self.said.get('luz', ''))
            self.foot(v, mini('Encender', lambda: self.do('luz', 'Encendiendo…', azul.power, s['path'], True)))
        else:
            looking = self.searching > time.monotonic()
            for r in s['rows']:
                if not r['mine'] and not looking and r['near'] is None:
                    continue
                state = 'Conectado' if r['on'] else 'Tuyo, sin conectar' if r['mine'] else 'Cerca'
                v = self.card(r['name'], f"{r['kind']}. {state}" + (f". Batería al {r['battery']} %" if r['battery'] is not None else ''), color='#1fbf83' if r['on'] else '#5a8df0' if r['mine'] else '#9fb4bd',
                              alert=self.said.get(r['path'], ''))
                if self.busy == r['path']:
                    continue
                self.foot(v, mini('Desconectar', lambda r=r: self.do(r['path'], 'Desconectando…', azul.leave, r['path'])) if r['on'] else
                          mini('Conectar' if r['mine'] else 'Emparejar', lambda r=r: self.do(r['path'], 'Llamando… Si sale un código, comprueba que es el mismo en los dos.' if not r['mine'] else 'Llamando…', azul.join, r['path'], r['mine'])),
                          mini('Olvidar', lambda r=r: self.forget(r)) if r['mine'] else None)
            v = self.card('Buscando cerca…' if looking else '¿Falta alguno?', f"Hay {s['unnamed']} aparatos cerca que no dicen su nombre." if looking and s['unnamed'] else '')
            self.foot(v, mini('Parar', lambda: self.search(False)) if looking else mini('Buscar aparatos', self.search),
                      mini('Apagar Bluetooth', lambda: self.do('luz', 'Apagando…', azul.power, s['path'], False)),
                      mini('Ratón, teclado y mandos', lambda: self.screen.hub.bridge.Ir('ajustes:aparatos')))
        self.box.addStretch()


class Luna(QWidget):
    """El espejo: la imagen de la cámara, del revés como en un espejo de verdad."""

    def __init__(self, tip):
        super().__init__()
        self.image, self.tip = QImage(), tip
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAccessibleName('Lo que ve la cámara')

    def resizeEvent(self, _event):
        self.setFixedHeight(round(self.width() * 9 / 16))

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        shape = QPainterPath()
        shape.addRoundedRect(QRectF(self.rect()), 16, 16)
        p.setClipPath(shape)
        p.fillRect(self.rect(), QColor('#0b2a38'))
        if self.image.isNull():
            p.setPen(QColor('#d3e0e8'))
            p.drawText(self.rect().adjusted(16, 16, -16, -16), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, self.tip)
        else:
            size = self.image.size().scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatioByExpanding)
            p.translate(self.width(), 0)
            p.scale(-1, 1)
            p.drawImage(QRectF((self.width() - size.width()) / 2, (self.height() - size.height()) / 2, size.width(), size.height()), self.image)


def slow_cable(node, root=Path('/sys/class/video4linux')):
    """¿Va esta cámara por un USB de los lentos (12 Mb/s)? Ahí solo cabe una imagen diminuta."""
    try:
        return float((root / Path(node).name / 'device/../speed').read_text()) <= 12
    except (OSError, ValueError):
        return False


class Camara(Lamina):
    def __init__(self, screen):
        super().__init__(screen, 'camara', 'Cámara', '#1fbf83', 'Mírate antes de una llamada. La imagen no sale de aquí ni se guarda, salvo que hagas una foto.')
        self.camera, self.last, self.choice = None, 0, QComboBox()
        self.choice.setAccessibleName('Qué cámara')
        self.root.insertWidget(3, self.choice)
        self.glass = Luna('Encendiendo la cámara…')
        self.root.insertWidget(4, self.glass)
        self.good = label('')
        self.root.insertWidget(5, self.good)
        self.wait = QTimer(self)
        self.wait.setSingleShot(True)
        self.wait.timeout.connect(self.nothing)
        v = self.card('')
        self.foot(v, mini('Hacer una foto', self.shoot), mini('Abrir las fotos', lambda: (self.folder().mkdir(parents=True, exist_ok=True), self.open_path(str(self.folder())))))
        self.box.addStretch()
        QTimer.singleShot(0, self.begin)

    @staticmethod
    def folder():
        return pedidos.bases()['imagen'] / 'Fotos de la cámara'

    def begin(self):
        from PyQt6.QtMultimedia import QMediaCaptureSession, QMediaDevices, QVideoSink
        self.devices = QMediaDevices(self)
        self.link, self.sink = QMediaCaptureSession(self), QVideoSink(self)
        self.link.setVideoSink(self.sink)
        self.sink.videoFrameChanged.connect(self.frame)
        self.devices.videoInputsChanged.connect(self.fill)
        self.choice.currentIndexChanged.connect(lambda _: self.start())
        self.fill()

    def fill(self):
        self.choice.blockSignals(True)
        kept = self.choice.currentText()
        self.choice.clear()
        self.inputs = list(self.devices.videoInputs())
        self.inputs.sort(key=lambda d: slow_cable(bytes(d.id()).decode(errors='ignore')))
        for d in self.inputs:
            self.choice.addItem(re.sub(r'^([^:]+): .*', r'\1', d.description()))
        self.choice.setCurrentIndex(max(0, self.choice.findText(kept)))
        self.choice.blockSignals(False)
        self.start()

    def start(self):
        from PyQt6.QtMultimedia import QCamera
        self.leave()
        self.glass.image = QImage()
        if not self.inputs:
            self.glass.tip = 'No veo ninguna cámara. Si es externa, desenchúfala y vuelve a enchufarla.'
            self.hub.submit('camara-usb', azul.fallen, self.blame)
            return self.glass.update()
        device = self.inputs[self.choice.currentIndex()]
        node = bytes(device.id()).decode(errors='ignore')
        self.slow = slow_cable(node)
        users = [n for n in camera_users([node]) if n != 'Ágora']
        self.owner = users[0] if users else ''
        self.camera = QCamera(device, self)
        forms = [f for f in device.videoFormats() if f.resolution().width() <= 1280 and f.maxFrameRate() >= 15]
        if forms:
            self.camera.setCameraFormat(max(forms, key=lambda f: (f.resolution().width(), f.maxFrameRate())))
        self.camera.errorOccurred.connect(lambda _code, _text: self.nothing())
        self.link.setCamera(self.camera)
        self.glass.tip = 'Encendiendo la cámara…'
        self.glass.update()
        self.good.setText('')
        self.camera.start()
        self.wait.start(7000)

    def blame(self, fallen):
        from PyQt6 import sip
        if fallen and not sip.isdeleted(self) and not self.inputs:
            self.glass.tip = azul.FALLEN
            self.glass.update()

    def nothing(self):
        if self.glass.image.isNull():
            self.glass.tip = f'La está usando {self.owner}. Ciérralo y vuelve a abrir esto.' if getattr(self, 'owner', '') else 'La cámara no da imagen. Comprueba que no lleva la tapa puesta y vuelve a abrir esto.'
            self.glass.update()

    def frame(self, frame):
        now = time.monotonic()
        if now - self.last < .045 or not self.isVisible():
            return
        self.last = now
        image = frame.toImage()
        if image.isNull():
            return
        first, self.glass.image = self.glass.image.isNull(), image
        self.glass.update()
        if first:
            self.wait.stop()
            size = f'{image.width()} × {image.height()}'
            self.good.setText(f'Se ve pequeña ({size}) porque va por un USB lento. Enchúfala directamente al portátil, sin el concentrador.' if self.slow else f'Funciona. {size}')

    def shoot(self):
        if self.glass.image.isNull():
            return self.toast('Todavía no hay imagen.')
        folder = self.folder()
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / time.strftime('Foto %Y-%m-%d %H.%M.%S.jpg')
        ok = self.glass.image.save(str(path), 'JPG', 93)
        return self.toast(f'Foto guardada en {folder.name}.' if ok else 'No he podido guardar la foto.')

    def leave(self):
        """Al cerrar la lámina la cámara se apaga de verdad."""
        if self.camera is not None:
            self.wait.stop()
            self.camera.stop()
            self.link.setCamera(None)
            self.camera.deleteLater()
            self.camera = None

    def hideEvent(self, event):
        self.leave()
        super().hideEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        if self.camera is None and hasattr(self, 'inputs'):
            self.start()


SHEETS = {'bluetooth': Bluetooth, 'camara': Camara}
