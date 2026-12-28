#!/usr/bin/python
"""Capturas de Ágora: eliges una zona y la marcas al momento.

    capturas.py [zona|pantalla|ventana|imagen.png]
"""
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path.home() / '.local/share/taller')]
from PyQt6.QtCore import QMimeData, QPoint, QSize, Qt, QTimer, QUrl  # noqa: E402
from PyQt6.QtGui import QDrag, QIcon, QImage, QPixmap  # noqa: E402
from PyQt6.QtWidgets import QApplication, QFrame, QHBoxLayout, QListWidget, QListWidgetItem, QVBoxLayout  # noqa: E402

import archivos_motor as files  # noqa: E402
import casa  # noqa: E402
from archivos_piezas import behind  # noqa: E402
from casa import button, label  # noqa: E402
from visor import Swatch, read_image  # noqa: E402
from visor_foto import TOOLS, Foto  # noqa: E402

APP = 'org.nimbo.Capturas'
WAYS = {'zona': None, 'pantalla': '-m', 'ventana': '-a'}      # la zona se elige con recorte.py; lo demás, el motor del sistema, sin ventana


def home():
    return casa.special('Imágenes') / 'Capturas'


class Arrastra(QFrame):
    """Un asa para llevar la captura a otro programa."""

    def __init__(self, window):
        super().__init__()
        self.window_ = window
        self.setObjectName('card')
        box = QHBoxLayout(self)
        box.setContentsMargins(12, 5, 12, 5)
        box.addWidget(label('Arrástrala'))
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setToolTip('Suéltala en un correo, un chat o una carpeta')
        self.at = QPoint()

    def mousePressEvent(self, event):
        self.at = event.position().toPoint()

    def mouseMoveEvent(self, event):
        if (event.position().toPoint() - self.at).manhattanLength() > 8:
            path = self.window_.keep()
            if path:
                data = QMimeData()
                data.setUrls([QUrl.fromLocalFile(str(path))])
                data.setImageData(self.window_.foto.flat())
                drag = QDrag(self)
                drag.setMimeData(data)
                drag.setPixmap(QPixmap.fromImage(self.window_.foto.flat()).scaled(160, 110, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
                drag.exec(Qt.DropAction.CopyAction)


class Ventana(casa.Ventana):
    least = (560, 380)

    def __init__(self, shell):
        super().__init__(shell, 'Capturas', (1060, 700))
        self.path, self.shooting = None, False
        box = QVBoxLayout(self)
        box.setContentsMargins(12, 10, 12, 10)
        box.setSpacing(8)
        top = QHBoxLayout()
        self.b_zone = button('Elegir una zona', lambda: self.shoot('zona'), 'Impr Pant, o Mayús+Windows+S, desde cualquier sitio', 'primary')
        top.addWidget(self.b_zone)
        self.b_whole = button('Pantalla', lambda: casa.under(self.b_whole, [('Ahora', lambda: self.shoot('pantalla')), ('En 5 segundos, para pillar un menú abierto', lambda: self.shoot('pantalla', 5))]), 'La pantalla entera')
        top.addWidget(self.b_whole)
        self.b_film = button('Grabar vídeo', self.film, 'Meta+R graba una zona, y Meta+R la acaba')
        top.addWidget(self.b_film)
        top.addStretch()
        self.drag = Arrastra(self)
        self.b_text, self.b_pin, self.b_city = button('Copiar el texto', self.read), button('Clavarla', self.pin, 'La deja encima de todo'), button('A la conversación', self.to_city)
        self.b_copy, self.b_save = button('Copiar', self.copy, 'Ctrl+C'), button('Guardar', self.save, 'Ctrl+S', 'primary')
        for w in (self.drag, self.b_text, self.b_pin, self.b_city, self.b_copy, self.b_save):
            top.addWidget(w)
        box.addLayout(top)
        self.foto = Foto()
        self.blank = label('Elige una zona o una ventana y márcala aquí: flechas, texto, números o tapar un dato.', 'muted', True)
        self.blank.setAlignment(Qt.AlignmentFlag.AlignCenter)
        box.addWidget(self.blank, 1)
        box.addWidget(self.foto, 1)
        tools = QHBoxLayout()
        self.tools = {}
        for key, name in TOOLS:
            self.tools[key] = button(name, lambda k=key: self.pick(k), '', 'mini', True)
            tools.addWidget(self.tools[key])
        tools.addWidget(Swatch(lambda c: setattr(self.foto, 'color', c)))
        tools.addStretch()
        self.b_cut = button('Cortar por aquí', self.foto.cut, 'También con doble clic', 'primary')
        self.b_undo = button('Deshacer', self.foto.undo, 'Ctrl+Z')
        tools.addWidget(self.b_cut)
        tools.addWidget(self.b_undo)
        box.addLayout(tools)
        self.strip = QListWidget()
        self.strip.setFlow(QListWidget.Flow.LeftToRight)
        self.strip.setIconSize(QSize(104, 60))
        self.strip.setFixedHeight(84)
        self.strip.setAccessibleName('Capturas de antes')
        self.strip.itemClicked.connect(lambda i: self.load(i.data(Qt.ItemDataRole.UserRole)))
        box.addWidget(self.strip)
        self.foto.changed.connect(self.refresh)
        self.keys([('Ctrl+C', self.copy), ('Ctrl+S', self.save), ('Ctrl+Z', self.foto.undo), ('Ctrl+Shift+Z', self.foto.redo), ('Ctrl+W', self.close), ('Ctrl+N', lambda: self.shoot('zona')), ('Return', self.foto.cut)])
        self.refresh()
        self.recent()

    def refresh(self):
        here = not self.foto.image.isNull()
        self.foto.setVisible(here)
        self.blank.setVisible(not here)
        for w in (self.drag, self.b_text, self.b_pin, self.b_city, self.b_copy, self.b_save, *self.tools.values()):
            w.setEnabled(here)
        for k, b in self.tools.items():
            b.setChecked(self.foto.tool == k)
        self.b_undo.setEnabled(bool(self.foto.past))
        self.b_cut.setVisible(self.foto.crop is not None and self.foto.crop.normalized().width() > 4)

    def pick(self, key):
        self.foto.set_tool('mano' if self.foto.tool == key else key)

    def recent(self):
        def work():
            rows = sorted(home().glob('*.png'), key=lambda p: -p.stat().st_mtime)[:14] if home().is_dir() else []
            return [(str(p), QImage(str(p)).scaled(208, 120, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)) for p in rows]

        def got(rows):
            if isinstance(rows, list):
                self.strip.clear()
                for path, image in rows:
                    item = QListWidgetItem(QIcon(QPixmap.fromImage(image)), '')
                    item.setData(Qt.ItemDataRole.UserRole, path)
                    item.setToolTip(Path(path).stem)
                    self.strip.addItem(item)
                self.strip.setVisible(bool(rows))
        behind(self, work, got, 'capturas', 1)

    # ----- hacerla -----
    def shoot(self, way, wait=0):
        if self.shooting:
            return
        self.shooting = True
        self.hide()                                      # que no salga ella
        QTimer.singleShot(350 + wait * 1000, lambda: self.take(way))

    def film(self):
        """Grabar, y qué se oye. Lo que está en marcha se para en la isla o con la misma tecla."""
        import grabar_ajustes
        now = grabar_ajustes.choices()

        def go(way):
            self.hide()
            QTimer.singleShot(350, lambda: (casa.hub_call('Utensilio', 'graba:' + way) or casa.run(['/usr/bin/python', casa.HERE / 'grabar.py', way]), self.close()))
        casa.under(self.b_film, [('Una zona', lambda: go('zona')), ('La pantalla entera', lambda: go('pantalla')), None,
                                                  ('Con lo que suena', lambda: grabar_ajustes.choices(sonido=not now['sonido']), now['sonido']), ('Con mi voz', lambda: grabar_ajustes.choices(micro=not now['micro']), now['micro']), None,
                                                  ('Ver las grabaciones', lambda: casa.run(['/usr/bin/python', casa.HERE / 'archivos.py', self.films()]))])

    @staticmethod
    def films():
        place = casa.special('Vídeos') / 'Grabaciones'
        place.mkdir(parents=True, exist_ok=True)
        return place

    def take(self, way):
        fd, name = tempfile.mkstemp(suffix='.png', prefix='nimbo-captura-', dir=os.environ.get('XDG_RUNTIME_DIR'))
        os.close(fd)

        def work():
            if WAYS[way] is None:
                from recorte_llamada import pick
                pick(name)
            else:
                subprocess.run(['spectacle', '--new-instance', WAYS[way], '-b', '-n', '-o', name], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20, check=False)
            image = QImage(name) if os.path.isfile(name) and os.path.getsize(name) else QImage()
            Path(name).unlink(missing_ok=True)
            return image

        def got(image):
            self.shooting = False
            if not isinstance(image, QImage) or image.isNull():
                return self.show() if self.path or not self.foto.image.isNull() else self.close()       # la has cancelado
            image.setDevicePixelRatio(1)
            self.fresh(image)
            return None
        behind(self, work, got, 'capturas', 1)

    def fresh(self, image):
        """Recién hecha: guardada y copiada antes de que hagas nada."""
        home().mkdir(parents=True, exist_ok=True)
        self.path = files.free_name(home() / f'Captura {datetime.now():%Y-%m-%d %H.%M.%S}.png')
        image.save(str(self.path))
        self.foto.set_tool('flecha')
        self.foto.show_image(image)
        QApplication.clipboard().setImage(image)
        self.show()
        self.activateWindow()
        self.say('Copiada y guardada en Capturas. Si la marcas, dale a Copiar o Guardar otra vez.')
        self.recent()

    def load(self, path):
        try:
            self.foto.show_image(read_image(path))
            self.path = Path(path)
        except ValueError as error:
            self.say(str(error))

    # ----- usarla -----
    def keep(self):
        """El archivo con lo que se ve ahora. La original se queda si la has marcado."""
        if self.foto.image.isNull():
            return None
        if self.foto.dirty() or not self.path:
            home().mkdir(parents=True, exist_ok=True)
            stem = self.path.stem.replace(' (marcada)', '') if self.path else f'Captura {datetime.now():%Y-%m-%d %H.%M.%S}'
            self.path = files.free_name(home() / f'{stem} (marcada).png')
            self.foto.flat().save(str(self.path))
            self.foto.saved = len(self.foto.past)
            self.foto.show_image(self.foto.flat(), True)
            self.recent()
        return self.path

    def copy(self):
        if not self.foto.image.isNull():
            QApplication.clipboard().setImage(self.foto.flat())
            self.say('Copiada')

    def save(self):
        path = self.keep()
        if path:
            self.say(f'Guardada: {path.name}', 'Enseñar', lambda: casa.show_in_folder(path))

    def pin(self):
        path = self.keep()
        if path:
            casa.run(['/usr/bin/python', casa.HERE / 'lienzo.py', 'clavar', path])

    def to_city(self):
        path = self.keep()
        if path and not casa.hub_call('Adjuntar', json.dumps([str(path)]), ''):
            self.say('Ágora no contesta ahora mismo.')

    def read(self):
        import lupa_motor
        image = self.foto.flat()

        def work():
            with tempfile.NamedTemporaryFile(suffix='.png', prefix='nimbo-') as f:
                (image if max(image.width(), image.height()) > 1500 else image.scaled(image.size() * 2, transformMode=Qt.TransformationMode.SmoothTransformation)).save(f.name)
                return lupa_motor.text(lupa_motor.words(f.name))

        def got(text):
            if isinstance(text, str) and text.strip():
                QApplication.clipboard().setText(text)
                self.say('Texto copiado: ' + text)
            else:
                self.say('No encuentro texto.')
        behind(self, work, got, 'capturas-texto', 1)


class Programa(casa.Programa):
    app_id, key, name = APP, 'capturas', 'Capturas'

    def open(self, what):
        w = self.windows[0] if self.windows else Ventana(self)
        if not self.windows:
            self.windows.append(w)
        way = what[0] if what else ''
        if way in WAYS:
            w.shoot(way)
        else:
            if way and os.path.isfile(way):
                w.load(way)
            w.show()
            w.activateWindow()
        return w


if __name__ == '__main__':
    sys.exit(casa.start(Programa))
