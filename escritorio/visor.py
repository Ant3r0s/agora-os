#!/usr/bin/python
"""El Visor de Ágora: fotos, PDF, vídeo, música, documentos y comprimidos en una sola ventana.

    visor.py [archivo…]
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path.home() / '.local/share/taller')]
from PyQt6.QtCore import QMimeData, Qt, QTimer, QUrl  # noqa: E402
from PyQt6.QtGui import QColor, QDrag, QImage, QImageReader, QImageWriter, QMovie, QPainter  # noqa: E402
from PyQt6.QtWidgets import (QApplication, QFileDialog, QHBoxLayout, QLineEdit, QPlainTextEdit, QSlider, QSplitter, QStackedWidget, QTableWidget, QTableWidgetItem, QTabWidget,  # noqa: E402
                             QTextBrowser, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

import archivos_motor as files  # noqa: E402
import casa  # noqa: E402
import visor_motor as motor  # noqa: E402
import visor_pdf as pdf  # noqa: E402
from archivos_piezas import behind  # noqa: E402
from casa import ask, button, fill, label, under  # noqa: E402
from visor_foto import COLORS, TOOLS, Foto  # noqa: E402

APP = 'org.nimbo.Visor'


def line(*widgets, gap=4):
    box = QWidget()
    row = QHBoxLayout(box)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(gap)
    for w in widgets:
        row.addStretch() if w is None else row.addWidget(w)
    return box


def read_image(path):
    reader = QImageReader(path)
    reader.setDecideFormatFromContent(True)
    reader.setAutoTransform(True)
    full = reader.size()
    vector = Path(path).suffix.lower() in ('.svg', '.svgz')
    if full.isValid() and (vector and max(full.width(), full.height()) < 1600 or max(full.width(), full.height()) > 12000):
        reader.setScaledSize(full.scaled(1600 if vector else 12000, 1600 if vector else 12000, Qt.AspectRatioMode.KeepAspectRatio))
    image = reader.read()
    if image.isNull():
        raise ValueError('No es una imagen que se pueda leer: ' + reader.errorString())
    image.setDevicePixelRatio(1)
    return image


class Swatch(QWidget):
    """Los colores para marcar."""

    def __init__(self, pick):
        super().__init__()
        self.at, self.pick = 0, pick
        self.setFixedSize(len(COLORS) * 21, 24)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip('Color')

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for k, c in enumerate(COLORS):
            p.setPen(QColor('#ff8f6b') if k == self.at else QColor(127, 150, 160, 130))
            p.setBrush(QColor(c))
            r = 8 if k == self.at else 6
            p.drawEllipse(k * 21 + 10 - r, 12 - r, 2 * r, 2 * r)

    def mousePressEvent(self, event):
        self.at = min(len(COLORS) - 1, max(0, int(event.position().x() // 21)))
        self.pick(COLORS[self.at])
        self.update()


# ---------- fotos ----------
class VistaFoto(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window_, self.path = window, ''
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        self.foto = Foto()
        self.said = QPlainTextEdit()
        self.said.setMaximumHeight(170)
        self.said.hide()
        box.addWidget(self.foto, 1)
        box.addWidget(self.said)
        self.tools = {}
        for key, name in TOOLS[1:]:
            self.tools[key] = button(name, lambda k=key: self.pick(k), '', 'mini', True)
        self.b_cut = button('Cortar por aquí', self.foto.cut, 'También con doble clic o Intro', 'primary')
        self.b_undo = button('Deshacer', self.foto.undo, 'Ctrl+Z')
        self.b_save = button('Guardar', self.save_menu, 'Ctrl+S', 'primary')
        self.color = Swatch(lambda c: setattr(self.foto, 'color', c))
        self.b_mark = button('Marcar', self.toggle_marks, 'Recortar, señalar, escribir y tapar', 'mini', True)
        self.b_turn = button('Girar', lambda: self.foto.turn(90), 'Girar a la derecha (R)')
        self.b_text = button('Copiar el texto', self.read, 'Lee lo que pone en la imagen, sin salir del PC')
        self.b_fit = button('Tamaño real', self.flip_size, 'También con doble clic')
        self.head = line(self.b_turn, self.b_mark, self.b_text, self.b_fit)
        self.foot = line(*self.tools.values(), self.color, None, self.b_cut, self.b_undo, self.b_save)
        box.addWidget(self.foot)
        self.foto.changed.connect(self.refresh)
        self.foto.done_crop.connect(lambda: self.pick('recorte'))
        self.refresh()

    def load(self, path):
        self.path = path
        self.said.hide()
        self.foto.movie = None

        def got(image):
            if path != self.path:
                return
            if not isinstance(image, QImage):
                return self.window_.trouble(image)
            self.foto.set_tool('mano')
            self.foto.show_image(image)
            if Path(path).suffix.lower() in ('.gif', '.webp'):
                movie = QMovie(path, parent=self)
                if movie.frameCount() != 1 and movie.isValid():
                    self.foto.movie = movie
                    movie.frameChanged.connect(lambda _: self.foto.update())
                    movie.start()
            self.window_.detail(f'{image.width()} × {image.height()}')
        behind(self, lambda: read_image(path), got, 'foto', 2)

    def leave(self):
        if self.foto.movie:
            self.foto.movie.stop()
            self.foto.movie = None

    def pick(self, key):
        self.foto.set_tool('mano' if self.foto.tool == key else key)

    def toggle_marks(self):
        if not self.b_mark.isChecked():
            self.foto.set_tool('mano')
        self.refresh()

    def flip_size(self):
        self.foto.set_zoom(0 if self.foto.zoom else 1 / self.devicePixelRatioF())

    def refresh(self):
        f = self.foto
        self.foot.setVisible(self.b_mark.isChecked() or f.dirty())
        for key, b in self.tools.items():
            b.setChecked(f.tool == key)
        self.b_cut.setVisible(f.crop is not None and f.crop.normalized().width() > 4)
        self.b_undo.setEnabled(bool(f.past))
        self.b_save.setEnabled(f.dirty())
        self.b_fit.setText('Ajustar' if f.zoom else 'Tamaño real')

    def dirty(self):
        return self.foto.dirty()

    def save_menu(self):
        under(self.b_save, [('Guardar una copia', self.save_copy), ('Sustituir la original (la de antes va a la papelera)', self.replace), ('Guardar como…', self.save_as)])

    def write(self, path):
        writer = QImageWriter(str(path))
        writer.setQuality(93)
        flat = self.foto.flat()
        if Path(path).suffix.lower() in ('.jpg', '.jpeg') and flat.hasAlphaChannel():
            solid = QImage(flat.size(), QImage.Format.Format_RGB32)
            solid.fill(QColor('#ffffff'))
            p = QPainter(solid)
            p.drawImage(0, 0, flat)
            p.end()
            flat = solid
        if not writer.write(flat):
            raise ValueError(writer.errorString())

    def ending(self):
        end = Path(self.path).suffix.lower()
        return end if end.lstrip('.').encode() in [bytes(f) for f in QImageWriter.supportedImageFormats()] and end not in ('.svg', '.svgz', '.gif', '.ico', '.pdf') else '.png'

    def save_copy(self):
        here = Path(self.path)
        folder = here.parent if os.access(here.parent, os.W_OK) and motor.CACHE not in here.parents else casa.special('Imágenes')
        self.save_to(files.free_name(folder / f'{here.stem} (marcada){self.ending()}'))

    def save_as(self):
        name, _ = QFileDialog.getSaveFileName(self, 'Guardar como', str(Path(self.path).with_suffix(self.ending())))
        if name:
            self.save_to(Path(name if Path(name).suffix else name + '.png'))

    def save_to(self, path):
        try:
            self.write(path)
        except (OSError, ValueError) as error:
            return self.window_.say(f'No se ha podido guardar: {error}')
        self.foto.saved = len(self.foto.past)
        self.foto.marks and self.foto.past and self.refresh()
        self.kept = True
        self.window_.say(f'Guardada: {path.name}', 'Enseñar', lambda: casa.show_in_folder(path))
        self.window_.open_path(str(path), force=True)

    def replace(self):
        here = Path(self.path)
        if self.ending() != here.suffix.lower():
            return self.save_copy()
        half = here.with_name(f'.agora-{os.getpid()}{here.suffix}')
        try:
            self.write(half)
            half.chmod(here.stat().st_mode & 0o777)
            files.trash(str(here))
            files.rename(half, here)
        except (OSError, ValueError) as error:
            half.unlink(missing_ok=True)
            return self.window_.say(f'No se ha podido guardar: {error}')
        self.window_.say('Guardada. La de antes está en la papelera.')
        return self.window_.open_path(str(here), force=True)

    def read(self):
        import lupa_motor
        self.b_text.setEnabled(False)
        image = self.foto.flat()

        def work():
            with tempfile.NamedTemporaryFile(suffix='.png', prefix='nimbo-') as f:
                big = image if max(image.width(), image.height()) > 1500 else image.scaled(image.size() * 2, transformMode=Qt.TransformationMode.SmoothTransformation)
                flat = QImage(big.size(), QImage.Format.Format_RGB32)
                flat.fill(QColor('#ffffff'))
                p = QPainter(flat)
                p.drawImage(0, 0, big)
                p.end()
                flat.save(f.name)
                return lupa_motor.text(lupa_motor.words(f.name))

        def got(text):
            self.b_text.setEnabled(True)
            if not isinstance(text, str) or not text.strip():
                return self.window_.say('No encuentro texto en esta imagen.')
            QApplication.clipboard().setText(text)
            self.said.setPlainText(text)
            self.said.show()
            self.window_.say('Texto copiado.')
        behind(self, work, got, 'leer-foto', 1)

    def key(self, key):
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.foto.crop is not None:
            return self.foto.cut()
        if key == Qt.Key.Key_R:
            self.foto.turn(90)
            return True
        if key == Qt.Key.Key_Escape and (self.foto.tool != 'mano' or self.said.isVisible()):
            self.said.hide()
            self.foto.set_tool('mano')
            return True
        return False

    def extra(self):
        return [('Girar a la izquierda', lambda: self.foto.turn(-90)), ('Voltear', lambda: self.foto.turn(mirror=True)), ('Copiar la imagen', lambda: QApplication.clipboard().setImage(self.foto.flat())),
                ('Pasar a PDF', self.to_pdf)]

    def to_pdf(self):
        from PyQt6.QtCore import QMarginsF, QSizeF
        from PyQt6.QtGui import QPageSize, QPdfWriter
        target = files.free_name(Path(self.path).with_suffix('.pdf'))
        flat = self.foto.flat()
        w = QPdfWriter(str(target))
        w.setPageSize(QPageSize(QSizeF(flat.width() * .75, flat.height() * .75), QPageSize.Unit.Point))
        w.setPageMargins(QMarginsF(0, 0, 0, 0))
        p = QPainter(w)
        ok = p.isActive()
        p.drawImage(p.viewport(), flat)
        p.end()
        self.window_.say(f'Hecho: {target.name}' if ok else 'No se ha podido crear el PDF.', 'Abrir' if ok else '', lambda: self.window_.open_path(str(target)))


# ---------- PDF ----------
class VistaPdf(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window_, self.path, self.first, self.moved, self.text = window, '', [], False, ''
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        split = QSplitter(Qt.Orientation.Horizontal)
        self.minis, self.paper = pdf.Paginas(), pdf.Papel()
        split.addWidget(self.minis)
        split.addWidget(self.paper)
        split.setStretchFactor(1, 1)
        self.minis.itemClicked.connect(lambda i: self.paper.go(self.minis.row(i)))
        self.minis.ordered.connect(self.reorder)
        self.minis.menu.connect(self.page_menu)
        self.paper.moved.connect(self.where)
        self.paper.changed.connect(self.refresh)
        self.paper.chosen.connect(self.picked)
        self.find = QLineEdit()
        self.find.setPlaceholderText('Buscar')
        self.find.setAccessibleName('Buscar en el PDF')
        self.find.setFixedWidth(150)
        self.find.returnPressed.connect(self.search)
        self.sought = ''
        self.b_side = button('Páginas', self.flip_side, 'Ver, ordenar, girar y separar páginas', 'mini', True)
        self.b_more = button('Unir y separar', self.join_menu, 'Con otros PDF, o en varios')
        self.head = line(self.find, self.b_side, self.b_more)
        self.tools = {k: button(n, lambda k=k: self.pick(k), tip, 'mini', True) for k, n, tip in (('marca', 'Subrayar', 'Pasa por encima del texto'), ('tinta', 'Lápiz', ''), ('texto', 'Escribir', 'Rellenar algo: haz clic donde vaya'),
                      ('firma', 'Firmar', 'Pon tu firma donde hagas clic'), ('tapar', 'Tapar', 'Quita de verdad lo que haya debajo: esa página se guarda como imagen'))}
        self.color = Swatch(lambda c: setattr(self.paper, 'color', c))
        self.color.at = 1
        self.count = label('', 'muted')
        self.b_copy = button('Copiar', lambda: (QApplication.clipboard().setText(self.text), self.window_.say('Copiado.')))
        self.b_undo, self.b_save = button('Deshacer', self.paper.undo, 'Ctrl+Z'), button('Guardar una copia', self.save, 'Ctrl+S', 'primary')
        self.foot = line(*self.tools.values(), self.color, None, self.count, button('−', lambda: self.paper.set_zoom(self.paper.zoom / 1.15), 'Más pequeño'), button('+', lambda: self.paper.set_zoom(self.paper.zoom * 1.15), 'Más grande'),
                         button('Ajustar', lambda: self.paper.set_zoom(0), 'Al ancho de la ventana'), self.b_copy, self.b_undo, self.b_save)
        box.addWidget(split, 1)
        box.addWidget(self.foot)
        self.minis.hide()

    def load(self, path, password=None, name=''):
        self.path, self.moved, self.text = path, False, ''
        try:
            doc = pdf.load(path, password)
        except pdf.Clave:
            said, got = ask(self, 'Este PDF tiene contraseña', '' if password is None else 'Esa no era.', [('clave', 'Contraseña', '', True)], (('no', 'Cancelar', ''), ('si', 'Abrir', 'primary')))
            return self.load(path, got['clave'], name) if said == 'si' else self.window_.trouble(ValueError('Hace falta su contraseña para verlo.'))
        except ValueError as error:
            return self.window_.trouble(error)
        self.locked = password
        self.paper.past = []
        self.pick('elegir')
        sheets = [pdf.Hoja(doc, '' if password else path, n) for n in range(doc.get_n_pages())]
        self.first = [(s.n, 0) for s in sheets]
        self.paper.show_sheets(sheets)
        if self.minis.isVisible():
            self.minis.fill(sheets)
        self.paper.verticalScrollBar().setValue(0)
        self.refresh()
        self.window_.detail(f'{len(sheets)} página' + 's' * (len(sheets) != 1))
        return None

    def leave(self):
        pass

    def pick(self, key):
        if key == 'firma' and self.paper.tool != 'firma' and not pdf.SIGN.is_file() and not self.sign():
            key = 'elegir'
        self.paper.tool = 'elegir' if self.paper.tool == key else key
        self.paper.sel = None
        self.refresh()
        self.paper.viewport().update()

    def sign(self):
        return bool(pdf.Firma(self).exec())

    def picked(self, text):
        self.text = text
        self.refresh()

    def where(self):
        self.count.setText(f'{self.paper.page() + 1} de {len(self.paper.sheets)}' if self.paper.sheets else '')

    def dirty(self):
        return self.moved or any(s.marks for s in self.paper.sheets) and not getattr(self, 'kept', False)

    def refresh(self):
        for k, b in self.tools.items():
            b.setChecked(self.paper.tool == k)
        changed = self.moved or any(s.marks for s in self.paper.sheets)
        self.kept = False
        self.b_save.setVisible(changed)
        self.b_undo.setVisible(any(s.marks for s in self.paper.sheets))
        self.b_copy.setVisible(bool(self.text))
        self.where()

    def flip_side(self):
        self.minis.setVisible(self.b_side.isChecked())
        if self.b_side.isChecked():
            self.minis.fill(self.paper.sheets)

    def search(self):
        text = self.find.text().strip()
        if text == self.sought and self.paper.hits:
            return self.paper.next_hit(1)
        self.sought = text
        n = self.paper.search(text)
        return self.window_.say(f'{n} veces. Intro para la siguiente.' if n > 1 else 'Una vez.' if n else 'No sale en este PDF.') if text else None

    # ----- páginas -----
    def put(self, sheets, say=''):
        if not sheets:
            return self.window_.say('Un PDF necesita al menos una página.')
        self.moved = True
        self.paper.show_sheets(sheets)
        self.minis.fill(sheets)
        self.refresh()
        self.window_.say(say) if say else None
        return self.window_.detail(f'{len(sheets)} páginas')

    def reorder(self, order):
        rows = self.paper.sheets
        QTimer.singleShot(0, lambda: self.put([rows[k] for k in order if k < len(rows)]))

    def turn(self, rows):
        for k in rows:
            self.paper.sheets[k].rot = (self.paper.sheets[k].rot + 90) % 360
        self.put(self.paper.sheets)

    def page_menu(self, at):
        rows = self.minis.picked() or [self.paper.page()]
        from PyQt6.QtWidgets import QMenu
        what = 'esta página' if len(rows) == 1 else f'estas {len(rows)}'
        fill(QMenu(self), [(f'Girar {what}', lambda: self.turn(rows)), (f'Quitar {what}', lambda: self.put([s for k, s in enumerate(self.paper.sheets) if k not in rows])),
                           (f'Sacar {what} a otro PDF', lambda: self.write([self.paper.sheets[k] for k in rows], 'páginas'))]).exec(at)

    def join_menu(self):
        under(self.b_more, [('Añadir otro PDF al final…', self.join), ('Separar en un PDF por página', self.split), ('Girar esta página', lambda: self.turn([self.paper.page()])), None,
                            ('Cambiar mi firma…', self.sign), ('Copiar todo el texto', self.all_text)])

    def join(self):
        names, _ = QFileDialog.getOpenFileNames(self, 'Añadir al final', str(Path(self.path).parent), 'PDF (*.pdf)')
        self.add(names)

    def add(self, names):
        more = []
        for name in names:
            try:
                doc = pdf.load(name)
            except (pdf.Clave, ValueError):
                self.window_.say(f'«{Path(name).name}» no se puede unir: tiene contraseña o está dañado.')
                continue
            more += [pdf.Hoja(doc, name, n) for n in range(doc.get_n_pages())]
        if more:
            self.put([*self.paper.sheets, *more], 'Añadido al final. Guarda la copia cuando esté a tu gusto.')

    def split(self):
        folder = files.free_name(self.home() / f'{Path(self.path).stem} por páginas')
        rows = list(self.paper.sheets)

        def work():
            folder.mkdir()
            for k, s in enumerate(rows):
                pdf.write([(s.doc, s.file, s.n, s.rot, s.marks)], folder / f'{Path(self.path).stem} {k + 1:03d}.pdf')
        self.window_.say(f'Separando {len(rows)} páginas…')
        behind(self, work, lambda e: self.window_.say(f'No se ha podido: {e}') if isinstance(e, Exception) else self.window_.say(f'{len(rows)} archivos en «{folder.name}»', 'Enseñar', lambda: casa.show_in_folder(folder)), 'pdf-guardar', 1)

    def home(self):
        here = Path(self.path).parent
        return here if os.access(here, os.W_OK) and motor.CACHE not in here.parents and here != motor.CACHE else casa.special('Documentos')

    def save(self):
        self.write(self.paper.sheets, 'editado', True)

    def write(self, sheets, tail, mine=False):
        target = files.free_name(self.home() / f'{Path(self.window_.path or self.path).stem} ({tail}).pdf')
        rows = [(s.doc, s.file, s.n, s.rot, list(s.marks)) for s in sheets]

        def done(value):
            if isinstance(value, Exception):
                target.unlink(missing_ok=True)
                return self.window_.say(f'No se ha podido guardar: {value}')
            if mine:
                self.kept, self.moved = True, False
            return self.window_.say(f'Guardado: {target.name}', 'Enseñar', lambda: casa.show_in_folder(target))
        behind(self, lambda: pdf.write(rows, target), done, 'pdf-guardar', 1)

    def all_text(self):
        def work():
            with pdf._turn:
                return '\n\n'.join(s.doc.get_page(s.n).get_text() or '' for s in self.paper.sheets)
        behind(self, work, lambda t: (QApplication.clipboard().setText(t), self.window_.say('Copiado todo el texto.')) if isinstance(t, str) and t.strip() else self.window_.say('Este PDF no tiene texto: son imágenes.'), 'pdf-guardar', 1)

    def key(self, key):
        if key in (Qt.Key.Key_PageDown, Qt.Key.Key_Right, Qt.Key.Key_PageUp, Qt.Key.Key_Left):
            self.paper.go(self.paper.page() + (1 if key in (Qt.Key.Key_PageDown, Qt.Key.Key_Right) else -1))
            return True
        if key == Qt.Key.Key_Escape and self.paper.tool != 'elegir':
            self.pick('elegir')
            return True
        return False

    def extra(self):
        return []


# ---------- vídeo y música ----------
class VistaMedia(QWidget):
    def __init__(self, window):
        super().__init__()
        from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer
        from PyQt6.QtMultimediaWidgets import QVideoWidget
        self.window_, self.path, self.M = window, '', QMediaPlayer
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        self.player, self.out, self.film = QMediaPlayer(self), QAudioOutput(self), QVideoWidget()
        self.player.setAudioOutput(self.out)
        self.player.setVideoOutput(self.film)
        self.stack = QStackedWidget()
        self.stack.addWidget(self.film)
        self.cover = label('', 'title', True)
        self.cover.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.stack.addWidget(self.cover)
        box.addWidget(self.stack, 1)
        self.time, self.bar, self.vol = label('0:00', 'muted'), QSlider(Qt.Orientation.Horizontal), QSlider(Qt.Orientation.Horizontal)
        self.bar.setAccessibleName('Por dónde va')
        self.vol.setAccessibleName('Volumen')
        self.vol.setToolTip('Volumen')
        self.vol.setFixedWidth(90)
        self.vol.setRange(0, 100)
        self.vol.valueChanged.connect(lambda v: self.out.setVolume((v / 100) ** 2))
        self.vol.setValue(85)
        self.bar.sliderMoved.connect(self.player.setPosition)
        self.bar.actionTriggered.connect(lambda _: QTimer.singleShot(0, lambda: self.player.setPosition(self.bar.sliderPosition())))
        self.b_play = button('Pausa', self.flip, 'Espacio')
        self.b_speed = button('1×', self.speeds, 'Velocidad')
        self.b_tracks = button('Pistas', self.tracks, 'Idioma y subtítulos')
        self.b_float = button('Flotar', self.float_, 'En pequeño y siempre delante')
        self.glass = None
        self.b_shot = button('Sacar foto', self.shot, 'Guarda este fotograma')
        self.head = line(self.b_speed, self.b_tracks, self.b_shot, self.b_float)
        box.addWidget(line(self.b_play, button('−10', lambda: self.jump(-10), '10 segundos atrás (←)'), button('+10', lambda: self.jump(10), '10 segundos adelante (→)'), self.bar, self.time, self.vol))
        self.player.positionChanged.connect(self.tick)
        self.player.durationChanged.connect(lambda d: self.bar.setRange(0, d))
        self.player.playbackStateChanged.connect(lambda s: self.b_play.setText('Pausa' if s == self.M.PlaybackState.PlayingState else 'Seguir'))
        self.player.mediaStatusChanged.connect(self.status)
        self.player.errorOccurred.connect(lambda _e, text: self.window_.say('No se puede reproducir: ' + text))
        self.film.mouseDoubleClickEvent = lambda _e: window.whole()

    @staticmethod
    def clock(ms):
        s = ms // 1000
        return f'{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}' if s >= 3600 else f'{s // 60}:{s % 60:02d}'

    def load(self, path):
        self.path = path
        self.stack.setCurrentIndex(0 if motor.kind(path) == 'video' else 1)
        self.cover.setText(Path(path).stem)
        for b in (self.b_shot, self.b_float):
            b.setVisible(motor.kind(path) == 'video')
        self.player.setSource(QUrl.fromLocalFile(path))
        self.player.play()

    def leave(self):
        self.land()
        self.player.stop()
        self.player.setSource(QUrl())

    def dirty(self):
        return False

    def tick(self, at):
        if not self.bar.isSliderDown():
            self.bar.setValue(at)
        self.time.setText(f'{self.clock(at)} / {self.clock(self.player.duration())}')

    def status(self, status):
        if status == self.M.MediaStatus.EndOfMedia and motor.kind(self.path) == 'musica':
            self.window_.step(1, False)                  # la siguiente canción
        elif status == self.M.MediaStatus.LoadedMedia:
            K = __import__('PyQt6.QtMultimedia', fromlist=['QMediaMetaData']).QMediaMetaData.Key
            data = self.player.metaData()
            who, what = data.stringValue(K.ContributingArtist) or data.stringValue(K.AlbumArtist), data.stringValue(K.Title)
            if what:
                self.cover.setText(what + ('\n' + who if who else ''))
            size = data.value(K.Resolution)
            self.window_.detail(f'{size.width()} × {size.height()}' if size else who or '')

    def flip(self):
        self.player.pause() if self.player.playbackState() == self.M.PlaybackState.PlayingState else self.player.play()

    def jump(self, s):
        self.player.setPosition(max(0, min(self.player.duration(), self.player.position() + s * 1000)))

    def speeds(self):
        def put(v):
            self.player.setPlaybackRate(v)
            self.b_speed.setText(f'{v:g}×'.replace('.', ','))
        under(self.b_speed, [(f'{v:g}×'.replace('.', ','), lambda v=v: put(v), self.player.playbackRate() == v) for v in (.5, .75, 1, 1.25, 1.5, 2)])

    def tracks(self):
        K = __import__('PyQt6.QtMultimedia', fromlist=['QMediaMetaData']).QMediaMetaData.Key
        p = self.player

        def name(t, k, kind):
            return t.stringValue(K.Language) or t.stringValue(K.Title) or f'{kind} {k + 1}'
        rows = [(name(t, k, 'Sonido'), lambda k=k: p.setActiveAudioTrack(k), p.activeAudioTrack() == k) for k, t in enumerate(p.audioTracks())]
        subs = [(name(t, k, 'Subtítulos'), lambda k=k: p.setActiveSubtitleTrack(k), p.activeSubtitleTrack() == k) for k, t in enumerate(p.subtitleTracks())]
        under(self.b_tracks, [('Sonido', rows) if rows else ('Sin otras pistas de sonido', None), *([('Subtítulos', [('Ninguno', lambda: p.setActiveSubtitleTrack(-1), p.activeSubtitleTrack() < 0), *subs])] if subs else [('Sin subtítulos dentro', None)])])

    def shot(self):
        frame = self.film.videoSink().videoFrame().toImage()
        if frame.isNull():
            return self.window_.say('Todavía no hay imagen.')
        path = files.free_name(casa.special('Imágenes') / f'{Path(self.path).stem} {self.clock(self.player.position()).replace(":", ".")}.png')
        frame.save(str(path))
        return self.window_.say(f'Guardada: {path.name}', 'Abrir', lambda: self.window_.shell.open([str(path)]))

    def float_(self):
        from flota import Flota
        if self.glass:
            return self.land()
        self.glass = Flota(Path(self.path).stem, self.film, self)
        self.glass.back.connect(self.land)
        self.glass.gone.connect(lambda: (self.player.pause(), self.land()))
        self.window_.showMinimized()
        return None

    def land(self):
        if self.glass:
            glass, self.glass = self.glass, None
            self.stack.insertWidget(0, self.film)
            self.stack.setCurrentIndex(0 if motor.kind(self.path) == 'video' else 1)
            glass.hide()
            glass.deleteLater()
            self.window_.showNormal()
            self.window_.activateWindow()

    def key(self, key):
        if key == Qt.Key.Key_Space:
            self.flip()
        elif key in (Qt.Key.Key_Left, Qt.Key.Key_Right):
            self.jump(10 if key == Qt.Key.Key_Right else -10)
        elif key in (Qt.Key.Key_Up, Qt.Key.Key_Down):
            self.vol.setValue(self.vol.value() + (5 if key == Qt.Key.Key_Up else -5))
        else:
            return False
        return True

    def extra(self):
        return []


# ---------- documentos ----------
class VistaDoc(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window_, self.path = window, ''
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        self.stack, self.text, self.book = QStackedWidget(), QTextBrowser(), QTabWidget()
        self.text.setOpenExternalLinks(False)
        self.text.document().setDocumentMargin(26)
        for w in (self.text, self.book):
            self.stack.addWidget(w)
        box.addWidget(self.stack)
        self.b_edit = button('Editar en LibreOffice', self.edit, '', 'primary')
        self.b_print = button('Verlo como se imprime', self.printed)
        self.head = line(self.b_print, self.b_edit)

    def load(self, path):
        self.path = path
        kind = motor.kind(path)
        if kind == 'oficina':
            self.text.setPlainText('Preparándolo…')
            self.stack.setCurrentIndex(0)
            return self.printed()

        def got(value):
            if path != self.path:
                return None
            if isinstance(value, Exception):
                return self.printed()                    # raro por dentro: que lo intente LibreOffice
            if kind == 'texto':
                self.text.setHtml(value)
                self.stack.setCurrentIndex(0)
            else:
                self.tables(value)
            return None
        behind(self, lambda: motor.docx_html(path) if kind == 'texto' else motor.sheets(path), got, 'doc', 2)
        return None

    def tables(self, sheets):
        self.book.clear()
        for name, rows, whole in sheets:
            wide = max([len(r) for r in rows] or [0])
            t = QTableWidget(len(rows), wide)
            t.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            t.setHorizontalHeaderLabels([self.letters(k) for k in range(wide)])
            for y, row in enumerate(rows):
                for x, v in enumerate(row):
                    if v:
                        item = QTableWidgetItem(v)
                        if v.replace('.', '').replace(',', '').replace('-', '').isdigit():
                            item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                        t.setItem(y, x, item)
            t.resizeColumnsToContents() if len(rows) < 1500 else None
            for k in range(wide):
                t.setColumnWidth(k, min(320, max(60, t.columnWidth(k))))
            self.book.addTab(t, name if whole else f'{name} (primeras {len(rows)} filas)')
        self.book.tabBar().setVisible(len(sheets) > 1 or not all(s[2] for s in sheets))
        self.stack.setCurrentIndex(1)
        self.window_.detail(f'{len(sheets)} hojas' if len(sheets) > 1 else f'{len(sheets[0][1])} filas' if sheets else '')

    @staticmethod
    def letters(k):
        text = ''
        k += 1
        while k:
            k, r = divmod(k - 1, 26)
            text = chr(65 + r) + text
        return text

    def printed(self):
        path = self.path
        self.b_print.setEnabled(False)
        self.window_.say('LibreOffice lo está preparando…', seconds=60)

        def got(value):
            self.b_print.setEnabled(True)
            self.window_.aviso.hide()
            if path != self.path or self.window_.path != path:
                return
            if isinstance(value, Exception):
                self.text.setPlainText('No se puede enseñar aquí. Ábrelo en LibreOffice.')
                self.stack.setCurrentIndex(0)
                return
            self.window_.show_view('pdf', value)
        behind(self, lambda: motor.as_pdf(path), got, 'oficina', 1)

    def edit(self):
        casa.run(['soffice', self.path])

    def leave(self):
        pass

    def dirty(self):
        return False

    def key(self, _key):
        return False

    def extra(self):
        return []


# ---------- comprimidos ----------
class Arbol(QTreeWidget):
    """Lo de dentro. Al arrastrar algo fuera, se saca en ese momento."""

    def __init__(self, view):
        super().__init__()
        self.view = view
        self.setHeaderLabels(['Nombre', 'Tamaño'])
        self.setSelectionMode(QTreeWidget.SelectionMode.ExtendedSelection)
        self.setDragEnabled(True)
        self.setAccessibleName('Lo que hay dentro')

    def startDrag(self, _actions):
        names = self.view.names()
        if names:
            made = self.view.to_cache(names)
            if made:
                data = QMimeData()
                data.setUrls([QUrl.fromLocalFile(p) for p in made])
                drag = QDrag(self)
                drag.setMimeData(data)
                drag.exec(Qt.DropAction.CopyAction)


class VistaZip(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window_, self.path = window, ''
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        self.tree = Arbol(self)
        self.tree.itemDoubleClicked.connect(self.look)
        self.tree.itemSelectionChanged.connect(self.refresh)
        box.addWidget(self.tree)
        self.b_some, self.b_all = button('Sacar lo elegido', self.some, 'También puedes arrastrarlo fuera'), button('Sacarlo todo', self.all, 'En una carpeta con su nombre', 'primary')
        self.head = line(self.b_some, self.b_all)

    def load(self, path):
        self.path = path
        self.tree.clear()

        def got(rows):
            if path != self.path:
                return
            if isinstance(rows, Exception):
                self.window_.trouble(rows)
                return
            nodes = {}

            def node(name, folder):
                if name in nodes:
                    return nodes[name]
                up, _, last = name.rpartition('/')
                item = QTreeWidgetItem(node(up, True) if up else self.tree, [last, ''])
                item.setData(0, Qt.ItemDataRole.UserRole, (name, folder))
                nodes[name] = item
                return item
            for name, size, folder in sorted(rows, key=lambda r: files.natural(r[0]))[:20000]:
                item = node(name.strip('/'), folder)
                item.setText(1, '' if folder else files.size(size))
            self.tree.setColumnWidth(0, max(260, self.width() - 170))
            if self.tree.topLevelItemCount() == 1:
                self.tree.topLevelItem(0).setExpanded(True)
            count = sum(not r[2] for r in rows)
            self.window_.detail(f'{count} archivo' + 's' * (count != 1) + f', {files.size(sum(r[1] for r in rows))}')
            self.refresh()
        behind(self, lambda: motor.listing(path), got, 'zip', 1)

    def names(self):
        rows = [i.data(0, Qt.ItemDataRole.UserRole)[0] for i in self.tree.selectedItems()]
        return [n for n in rows if not any(n != m and n.startswith(m + '/') for m in rows)]

    def refresh(self):
        self.b_some.setEnabled(bool(self.tree.selectedItems()))

    def home(self):
        here = Path(self.path).parent
        return here if os.access(here, os.W_OK) and motor.CACHE not in here.parents else casa.special('Descargas')

    def done(self, value):
        self.b_all.setEnabled(True)
        if isinstance(value, Exception):
            return self.window_.say(str(value))
        rows = value if isinstance(value, list) else [value]
        return self.window_.say(f'Fuera: {Path(rows[0]).name}' + (f' y {len(rows) - 1} más' if len(rows) > 1 else ''), 'Enseñar', lambda: casa.show_in_folder(rows[0]))

    def some(self):
        names, path, home = self.names(), self.path, self.home()
        if names:
            behind(self, lambda: motor.pull(path, names, home), self.done, 'zip', 1)

    def all(self):
        self.b_all.setEnabled(False)
        path = self.path
        behind(self, lambda: files.unpack(path), self.done, 'zip', 1)

    def to_cache(self, names):
        motor.CACHE.mkdir(parents=True, exist_ok=True, mode=0o700)
        try:
            return motor.pull(self.path, names, tempfile.mkdtemp(prefix='dentro-', dir=motor.CACHE))
        except (OSError, ValueError) as error:
            self.window_.say(str(error))
            return []

    def look(self, item):
        name, folder = item.data(0, Qt.ItemDataRole.UserRole)
        if folder:
            return
        path = self.path

        def got(value):
            if isinstance(value, Exception):
                return self.window_.say(str(value))
            return self.window_.shell.open([value]) if motor.kind(value) else casa.open_path(value)
        behind(self, lambda: motor.look_inside(path, name), got, 'zip', 1)

    def leave(self):
        pass

    def dirty(self):
        return False

    def key(self, _key):
        return False

    def extra(self):
        return []


VIEWS = {'foto': VistaFoto, 'pdf': VistaPdf, 'video': VistaMedia, 'musica': VistaMedia, 'tabla': VistaDoc, 'texto': VistaDoc, 'oficina': VistaDoc, 'zip': VistaZip}


# ---------- la ventana ----------
class Ventana(casa.Ventana):
    least = (380, 260)

    def __init__(self, shell):
        super().__init__(shell, 'Visor', (1060, 720))
        self.path, self.views, self.view, self.row = '', {}, None, []
        self.setAcceptDrops(True)
        box = QVBoxLayout(self)
        box.setContentsMargins(10, 8, 10, 10)
        box.setSpacing(8)
        self.top = QWidget()
        self.bar = QHBoxLayout(self.top)
        self.bar.setContentsMargins(0, 0, 0, 0)
        self.bar.setSpacing(4)
        self.b_prev, self.b_next = button('‹', lambda: self.step(-1), 'Anterior'), button('›', lambda: self.step(1), 'Siguiente')
        self.name, self.more = label('', 'laminaTitulo'), label('', 'muted')
        self.name.setMinimumWidth(40)
        for w in (self.b_prev, self.b_next, self.name, self.more):
            self.bar.addWidget(w)
        self.bar.addStretch(1)
        self.b_menu = button('⋯', self.menu, 'Más')
        self.bar.addWidget(self.b_menu)
        box.addWidget(self.top)
        self.pile = QStackedWidget()
        box.addWidget(self.pile, 1)
        self.blank = QWidget()
        inner = QVBoxLayout(self.blank)
        inner.addStretch()
        self.word = label('Suelta aquí una foto, un PDF, un vídeo, un documento o un ZIP', 'title', True)
        self.word.setAlignment(Qt.AlignmentFlag.AlignCenter)
        inner.addWidget(self.word)
        self.b_open = button('Abrir un archivo…', self.choose, 'Ctrl+O', 'primary')
        inner.addWidget(self.b_open, 0, Qt.AlignmentFlag.AlignCenter)
        inner.addStretch()
        self.pile.addWidget(self.blank)
        self.keys([('Ctrl+O', self.choose), ('Ctrl+W', self.close), ('Ctrl+S', self.save), ('Ctrl+P', self.paper), ('Ctrl+Z', self.undo), ('F11', self.whole), ('Ctrl+C', self.copy), ('Ctrl+F', self.seek), ('Delete', self.bin)])
        self.empty()

    # ----- abrir -----
    def choose(self):
        names, _ = QFileDialog.getOpenFileNames(self, 'Abrir', str(Path(self.path).parent if self.path else casa.HOME))
        if names:
            self.open_path(names[0])
            self.shell.open(names[1:]) if names[1:] else None

    def may_leave(self):
        if not self.view or not self.view.dirty():
            return True
        said = ask(self, 'Hay cambios sin guardar', Path(self.path).name, (), (('no', 'Seguir aquí', ''), ('tirar', 'Descartarlos', 'danger'), ('si', 'Guardar una copia', 'primary')))
        if said == 'si':
            self.view.save_copy() if hasattr(self.view, 'save_copy') else self.view.save()
        return said in ('si', 'tirar')

    def open_path(self, path, force=False):
        path = os.path.abspath(path)
        if not force and not self.may_leave():
            return False
        kind = motor.kind(path) if os.path.isfile(path) else ''
        self.path, self.row, self.fact = path, [], ''
        self.name.setText(self.name.fontMetrics().elidedText(Path(path).name, Qt.TextElideMode.ElideMiddle, max(150, self.width() // 3)))
        self.name.setToolTip(path)
        self.setWindowTitle(Path(path).name)
        self.more.setText('')
        if not kind:
            self.trouble(ValueError('Ese archivo ya no está.' if not os.path.exists(path) else 'El Visor no conoce este tipo de archivo.'))
            return False
        self.show_view(kind, path)
        behind(self, lambda: motor.neighbours(path), lambda rows: self.around(path, rows), 'vecinos', 1)
        return True

    def show_view(self, kind, path):
        cls = VIEWS[kind]
        if self.view:
            self.view.leave()
            self.view.head.hide()
        if cls not in self.views:
            view = self.views[cls] = cls(self)
            self.pile.addWidget(view)
            self.bar.insertWidget(self.bar.count() - 1, view.head)
        self.view = self.views[cls]
        self.view.head.show()
        self.pile.setCurrentWidget(self.view)
        self.view.load(path)
        self.view.setFocus()

    def trouble(self, error):
        if self.view:
            self.view.leave()
            self.view.head.hide()
        self.view = None
        self.word.setText(files.plain(error) if isinstance(error, OSError) else str(error))
        self.pile.setCurrentWidget(self.blank)

    def empty(self):
        for b in (self.b_prev, self.b_next):
            b.hide()

    def around(self, path, rows):
        if path == self.path and isinstance(rows, list):
            self.row = rows
            for b in (self.b_prev, self.b_next):
                b.setVisible(len(rows) > 1)
            self.detail(None)

    def detail(self, text):
        if text is not None:
            self.fact = text
        at = f'{self.row.index(self.path) + 1} de {len(self.row)}' if len(self.row) > 1 and self.path in self.row else ''
        self.more.setText(', '.join(x for x in (getattr(self, 'fact', ''), at) if x))

    def step(self, by, around=True):
        if len(self.row) > 1 and self.path in self.row:
            k = self.row.index(self.path) + by
            if around or 0 <= k < len(self.row):
                rows = self.row
                if self.open_path(rows[k % len(rows)]):
                    self.around(self.path, rows)

    # ----- acciones -----
    def save(self):
        if self.view and self.view.dirty():
            self.view.save_copy() if hasattr(self.view, 'save_copy') else self.view.save()

    def undo(self):
        if isinstance(self.view, VistaFoto):
            self.view.foto.undo()
        elif isinstance(self.view, VistaPdf):
            self.view.paper.undo()

    def copy(self):
        if isinstance(self.view, VistaFoto) and not self.view.said.hasFocus():
            QApplication.clipboard().setImage(self.view.foto.flat())
            self.say('Imagen copiada.')
        elif isinstance(self.view, VistaPdf) and self.view.text:
            QApplication.clipboard().setText(self.view.text)
            self.say('Copiado.')

    def seek(self):
        if isinstance(self.view, VistaPdf):
            self.view.find.setFocus()

    def bin(self):
        if not self.path or not os.path.exists(self.path) or motor.CACHE in Path(self.path).parents:
            return
        path, rows = self.path, self.row
        after = rows[(rows.index(path) + 1) % len(rows)] if len(rows) > 1 and path in rows else ''
        try:
            files.discard([path])
        except OSError as error:
            return self.say(files.plain(error))
        self.open_path(after, True) if after else self.trouble(ValueError('A la papelera.'))

        def back():
            files.undo()
            self.open_path(path, True)
        return self.say(f'«{Path(path).name}» está en la papelera.', 'Deshacer', back)

    def menu(self):
        here = bool(self.path and os.path.exists(self.path))
        under(self.b_menu, [('Abrir otro…', self.choose), *([*self.view.extra(), None] if self.view else [None]),
                            ('Imprimir…', self.paper if here and self.printable() else None),
                            ('Enseñar en su carpeta', (lambda: casa.show_in_folder(self.path)) if here else None),
                            ('Llevar a la conversación', (lambda: casa.hub_call('Adjuntar', __import__('json').dumps([self.path]), '') or self.say('Ágora no contesta ahora mismo.')) if here else None),
                            ('Abrir con otro programa', self.others() if here else None) if here else ('Abrir con otro programa', None),
                            ('Pantalla completa', self.whole), ('Mandar a la papelera', self.bin if here else None)])

    def printable(self):
        end = os.path.splitext(self.path)[1].lower()
        return 'imagen' if end in ('.png', '.jpg', '.jpeg', '.gif', '.tif', '.tiff') else 'pdf' if end == '.pdf' else 'documento' if end in ('.docx', '.doc', '.odt', '.rtf', '.xlsx', '.ods', '.pptx', '.odp') else ''

    def paper(self):
        """Ctrl+P. Los documentos de oficina pasan antes por LibreOffice, que es quien sabe cómo quedan en papel."""
        import imprimir
        kind, path = self.printable() if self.path else '', self.path
        if not kind:
            return self.say('Esto no se puede imprimir desde aquí.') if self.path else None
        name = os.path.basename(path)
        if kind != 'documento':
            return imprimir.show(self, path, name, kind == 'pdf')
        self.say('Preparando las hojas…', seconds=60)

        def got(value):
            self.aviso.hide()
            self.say('No se ha podido preparar para imprimir.') if isinstance(value, Exception) or not value else imprimir.show(self, value, name)
        behind(self, lambda: motor.as_pdf(path), got)

    def others(self):
        from gi.repository import Gio
        kind = Gio.content_type_guess(self.path, None)[0]
        rows = [a for a in Gio.AppInfo.get_all_for_type(kind) if a.get_id() and a.get_id() != APP + '.desktop' and a.get_filename()]
        return [(a.get_name(), lambda a=a: casa.run(['gio', 'launch', a.get_filename(), self.path])) for a in rows[:12]] or [('No hay otro para esto', None)]

    def whole(self):
        big = not self.isFullScreen()
        self.top.setVisible(not big)
        self.showFullScreen() if big else self.showNormal()

    def keyPressEvent(self, event):
        key = event.key()
        if self.view and self.view.key(key):
            return event.accept()
        if key in (Qt.Key.Key_Left, Qt.Key.Key_Right):
            self.step(1 if key == Qt.Key.Key_Right else -1)
        elif key == Qt.Key.Key_Escape and self.isFullScreen():
            self.whole()
        else:
            return super().keyPressEvent(event)
        return event.accept()

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        names = [u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()]
        if names and isinstance(self.view, VistaPdf) and all(motor.kind(n) == 'pdf' for n in names):
            self.view.add(names)                         # soltar un PDF sobre otro los une
        elif names:
            self.open_path(names[0])
            self.shell.open(names[1:]) if names[1:] else None

    def state(self):
        return {'titulo': self.windowTitle(), 'abre': [self.path]} if self.path and motor.CACHE not in Path(self.path).parents else None

    def on_view(self):
        return {'titulo': self.windowTitle(), 'sitio': self.path, 'archivo': self.path} if self.path else {}

    def leaving(self):
        if not self.may_leave():
            return False
        if self.view:
            self.view.leave()
        return True


class Programa(casa.Programa):
    app_id, key, name = APP, 'visor', 'Visor'

    def open(self, what):
        paths = [w for w in ([QUrl(x).toLocalFile() if x.startswith('file:') else x for x in what] or ['']) if w or not what]
        for path in paths[:10]:
            w = next((w for w in self.windows if path and w.path == os.path.abspath(path)), None) or next((w for w in self.windows if not w.path), None) or self.add(Ventana(self))
            w.activateWindow()
            if path and w.path != os.path.abspath(path):
                w.open_path(path)
        return self.windows[-1] if self.windows else None


if __name__ == '__main__':
    sys.exit(casa.start(Programa))
