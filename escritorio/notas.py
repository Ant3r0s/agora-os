#!/usr/bin/python
"""Las Notas de Ágora: se guardan solas en Documentos/Notas, con casillas que se marcan, fotos, y cada una sabe de dónde salió.

    notas.py [archivo.md]
    notas.py --orden '{"abre": "id"}' | '{"nueva": {"titulo": "...", "texto": "..."}, "une": ["web", "https://…", "Título"]}' | '{"rapida": true}'
"""
import contextlib
import json
import re
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

from PyQt6.QtCore import QFileSystemWatcher, QMimeData, QRectF, QSize, Qt, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import QColor, QDesktopServices, QFont, QIcon, QImage, QPainter, QPixmap, QSyntaxHighlighter, QTextCharFormat, QTextCursor
from PyQt6.QtWidgets import QFileDialog, QHBoxLayout, QLineEdit, QMenu, QPlainTextEdit, QPushButton, QSplitter, QVBoxLayout, QWidget

import casa
import lazos
import notas_motor as motor
import vitral
from casa import alive, button, fill, label, under
from piezas_vida import Lista, Rio, Unidas, carry_rows, empty

APP = 'org.nimbo.Notas'
PHOTO = re.compile(r'!\[([^\]\n]*)\]\(([^)\n]+)\)')
LINK = re.compile(r'https?://[^\s)>\]]+')
NAMES = {'ambar': 'Ámbar', 'coral': 'Coral', 'mar': 'Mar', 'azul': 'Azul', 'malva': 'Malva', 'verde': 'Hierba'}


class Tinta(QSyntaxHighlighter):
    """Los títulos grandes, las casillas hechas tachadas, los enlaces en color. El archivo sigue siendo texto."""

    def __init__(self, document):
        super().__init__(document)
        self.dress()

    def dress(self):
        night = vitral.dark()

        def look(color=None, bold=False, size=0, strike=False, italic=False, under_=False):
            f = QTextCharFormat()
            if color:
                f.setForeground(QColor(color))
            if bold:
                f.setFontWeight(QFont.Weight.Bold)
            if size:
                f.setProperty(QTextCharFormat.Property.FontPixelSize, size)
            f.setFontStrikeOut(strike)
            f.setFontItalic(italic)
            f.setFontUnderline(under_)
            return f
        faint = '#7f9aa1' if night else '#6b8187'
        self.looks = {'h1': look(bold=True, size=22), 'h2': look(bold=True, size=18), 'mark': look(faint), 'done': look(faint, strike=True), 'box': look('#ff8f6b' if night else '#c9502b', True), 'ok': look('#8ff0cd' if night else '#0f7a5c', True),
                      'bold': look(bold=True), 'italic': look(italic=True), 'link': look('#7fd6ff' if night else '#1766a8', under_=True), 'quote': look(faint, italic=True)}
        self.rehighlight()

    def highlightBlock(self, text):
        if m := re.match(r'(#{1,3}) ', text):
            self.setFormat(0, len(text), self.looks['h1' if len(m[1]) == 1 else 'h2'])
            return self.setFormat(0, len(m[1]), self.looks['mark'])
        if m := motor.BOX.match(text):
            start = m.start(2) - 1
            self.setFormat(0, start, self.looks['mark'])
            self.setFormat(start, 3, self.looks['box' if m[2] == ' ' else 'ok'])
            if m[2] != ' ':
                self.setFormat(m.start(3), len(m[3]), self.looks['done'])
        elif text.startswith('>'):
            self.setFormat(0, len(text), self.looks['quote'])
        for pattern, name in ((r'\*\*[^*\n]+\*\*', 'bold'), (r'(?<![*\w])\*[^*\s][^*\n]*\*(?![*\w])', 'italic'), (PHOTO, 'mark'), (LINK, 'link')):
            for m in re.finditer(pattern, text):
                self.setFormat(m.start(), len(m[0]), self.looks[name])
        return None


class Hoja(QPlainTextEdit):
    """Donde se escribe. Clic en una casilla la marca; Intro sigue la lista; se le pueden pegar y soltar fotos."""
    photo = pyqtSignal(object)

    def __init__(self):
        super().__init__()
        self.setAccessibleName('Texto de la nota')
        self.setPlaceholderText('Escribe. Se guarda solo.')
        self.setMouseTracking(True)
        self.setTabStopDistance(28)
        f = QFont(self.font())
        f.setPixelSize(15)
        self.setFont(f)
        self.setStyleSheet('QPlainTextEdit{background:transparent;border:0;padding:4px 10px;font-size:15px;}')
        self.tinta = Tinta(self.document())

    def box_at(self, pos):
        """El cursor de esa casilla, si el ratón está encima de una."""
        cursor = self.cursorForPosition(pos)
        m = motor.BOX.match(cursor.block().text())
        if not m:
            return None
        rect = self.blockBoundingGeometry(cursor.block()).translated(self.contentOffset())
        width = self.fontMetrics().horizontalAdvance(cursor.block().text()[:m.end(2) + 1])
        return cursor.block() if pos.x() <= rect.x() + width + 12 and rect.top() <= pos.y() <= rect.bottom() else None

    def flip(self, block):
        m = motor.BOX.match(block.text())
        c = QTextCursor(block)
        c.movePosition(QTextCursor.MoveOperation.Right, n=m.start(2))
        c.movePosition(QTextCursor.MoveOperation.Right, QTextCursor.MoveMode.KeepAnchor, 1)
        c.insertText('x' if m[2] == ' ' else ' ')

    def link_at(self, pos):
        c = self.cursorForPosition(pos)
        return next((m[0].rstrip('.,;') for m in LINK.finditer(c.block().text()) if m.start() <= c.positionInBlock() <= m.end()), '')

    def mouseMoveEvent(self, event):
        super().mouseMoveEvent(event)
        at, ctrl = event.position().toPoint(), event.modifiers() & Qt.KeyboardModifier.ControlModifier
        self.viewport().setCursor(Qt.CursorShape.PointingHandCursor if self.box_at(at) or ctrl and self.link_at(at) else Qt.CursorShape.IBeamCursor)

    def mousePressEvent(self, event):
        at = event.position().toPoint()
        if event.button() == Qt.MouseButton.LeftButton:
            if block := self.box_at(at):
                return self.flip(block)
            if event.modifiers() & Qt.KeyboardModifier.ControlModifier and (url := self.link_at(at)):
                return QDesktopServices.openUrl(QUrl(url))
        return super().mousePressEvent(event)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not event.modifiers():
            c = self.textCursor()
            m = re.match(r'(\s*)([-*] (?:\[[ xX]\] )?|(\d+)\. )(.*)$', c.block().text())
            if m and c.atBlockEnd():
                if not m[4].strip():                     # una línea vacía de la lista la termina
                    c.movePosition(QTextCursor.MoveOperation.StartOfBlock, QTextCursor.MoveMode.KeepAnchor)
                    c.removeSelectedText()
                    return None
                c.insertText('\n' + m[1] + (f'{int(m[3]) + 1}. ' if m[3] else re.sub(r'\[[xX]\]', '[ ]', m[2])))
                self.setTextCursor(c)
                self.ensureCursorVisible()
                return None
        return super().keyPressEvent(event)

    def lines(self, make):
        """Cambia el principio de las líneas elegidas."""
        c = self.textCursor()
        first, last = self.document().findBlock(c.selectionStart()), self.document().findBlock(c.selectionEnd())
        c.beginEditBlock()
        while True:
            row = QTextCursor(first)
            row.select(QTextCursor.SelectionType.LineUnderCursor)
            text = make(first.text())
            if text != first.text():
                row.setPosition(first.position())
                row.setPosition(first.position() + len(first.text()), QTextCursor.MoveMode.KeepAnchor)
                row.insertText(text)
            if first == last or not first.next().isValid():
                break
            first = first.next()
        c.endEditBlock()
        self.setFocus()

    def boxes(self):
        self.lines(lambda t: re.sub(r'^(\s*)[-*] \[[ xX]\] ', r'\1', t) if motor.BOX.match(t) or re.match(r'\s*- \[ \] $', t) else re.sub(r'^(\s*)(?:[-*] )?', r'\1- [ ] ', t, count=1))

    def heads(self):
        self.lines(lambda t: t[2:] if t.startswith('# ') else '# ' + t.lstrip('# '))

    def bold(self):
        c = self.textCursor()
        text = c.selectedText()
        if text and '\u2029' not in text:
            c.insertText(text[2:-2] if text.startswith('**') and text.endswith('**') and len(text) > 4 else f'**{text}**')

    def canInsertFromMimeData(self, data):
        return data.hasImage() or data.hasUrls() or super().canInsertFromMimeData(data)

    def insertFromMimeData(self, data: QMimeData):
        files = [Path(u.toLocalFile()) for u in data.urls() if u.isLocalFile()]
        if files:
            return [self.photo.emit(f) for f in files]
        if data.hasImage() and not data.hasText():
            return self.photo.emit(QImage(data.imageData()))
        return super().insertFromMimeData(data)


def keep_photo(what):
    """La foto se copia junto a las notas, para que siga ahí aunque borres la otra."""
    box = motor.folder() / 'fotos'
    box.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime('%Y-%m-%d %H.%M.%S')
    if isinstance(what, QImage):
        path = box / f'{stamp}.png'
        if what.isNull() or not what.save(str(path)):
            raise ValueError('No he podido guardar esa imagen.')
        return path
    path = box / (what.name if not (box / what.name).exists() else f'{stamp} {what.name}')
    shutil.copy2(what, path)
    return path


def is_photo(path):
    return Path(path).suffix.lower() in ('.png', '.jpg', '.jpeg', '.webp', '.gif', '.bmp', '.avif')


class Fotos(QWidget):
    """Las fotos de la nota, en fila."""

    def __init__(self, window):
        super().__init__()
        self.window_, self.now = window, None
        self.box = Rio(self, 8)

    def put(self, text):
        rows = [m[2] for m in PHOTO.finditer(text)][:24]
        if rows == self.now:
            return
        self.now = rows
        empty(self.box)
        for name in rows:
            path = Path(name) if name.startswith('/') else motor.folder() / name.replace('%20', ' ')
            image = QImage(str(path))
            b = QPushButton()
            b.setAccessibleName('Foto ' + path.name)
            b.setToolTip(path.name)
            b.setIcon(QIcon(QPixmap.fromImage(image.scaled(240, 180, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))) if not image.isNull() else QIcon())
            b.setText('' if not image.isNull() else path.name)
            b.setIconSize(QSize(120, 90))
            b.clicked.connect(lambda _=False, p=path: casa.open_path(p))
            self.box.addWidget(b)
        self.setVisible(bool(rows))
        self.updateGeometry()


class Suelta:
    """Una nota en su ventanita, encima de todo."""

    def __init__(self, window, note):
        from flota import Flota
        self.window_, self.ref = window, note['id'] or note['ruta']
        self.hoja = Hoja()
        self.hoja.setPlainText(note['texto'])
        self.hoja.setProperty('at', note['at'])
        self.glass = Flota(note['titulo'], self.hoja, window, (300, 320), 2)
        self.wait = QTimer(self.glass, singleShot=True, interval=700)
        self.wait.timeout.connect(self.keep)
        self.hoja.textChanged.connect(self.wait.start)
        self.glass.back.connect(lambda: (window.show(), window.activateWindow(), self.close(), window.show_ref(self.ref)))
        self.glass.gone.connect(self.close)

    def keep(self):
        note = motor.one(self.ref)
        if note and note['texto'].rstrip() != self.hoja.toPlainText().rstrip():
            motor.save({**note, 'texto': self.hoja.toPlainText()})
            self.window_.outside()

    def refresh(self):
        note = motor.one(self.ref)
        if not note:
            return self.close(False)
        if not self.hoja.hasFocus() and not self.wait.isActive() and note['texto'].rstrip() != self.hoja.toPlainText().rstrip():
            self.hoja.blockSignals(True)
            self.hoja.setPlainText(note['texto'])
            self.hoja.blockSignals(False)
        return None

    def close(self, keep=True):
        if keep:
            self.keep()
        self.wait.stop()
        self.window_.loose.pop(self.ref, None)
        self.glass.close()
        self.glass.deleteLater()
        if not self.window_.isVisible() and not self.window_.loose:
            self.window_.close()


class Ventana(casa.Ventana):
    least = (360, 380)

    def __init__(self, shell):
        super().__init__(shell, 'Notas', (1040, 700))
        self.note, self.loose = None, {}
        box = QVBoxLayout(self)
        box.setContentsMargins(12, 10, 12, 12)
        box.setSpacing(8)
        top = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText('Buscar en las notas')
        self.search.setAccessibleName('Buscar en las notas')
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(lambda _: self.fill())
        top.addWidget(self.search, 1)
        top.addWidget(button('Nueva', lambda: self.new(), 'Una nota nueva (Ctrl+N)', 'primary'))
        box.addLayout(top)
        self.split = QSplitter()
        self.split.setChildrenCollapsible(False)
        self.list = Lista('Notas')
        self.list.picked.connect(lambda r: self.show_note(r['nota']))
        self.list.opened.connect(lambda _: self.hoja.setFocus())
        self.list.asked.connect(lambda r, at: self.menu(r['nota']).exec(at))
        self.split.addWidget(self.list)
        page = QWidget()
        col = QVBoxLayout(page)
        col.setContentsMargins(8, 0, 0, 0)
        col.setSpacing(6)
        head = QHBoxLayout()
        self.b_list = button('☰', self.narrow_list, 'Ver la lista')
        head.addWidget(self.b_list)
        self.title = QLineEdit()
        self.title.setPlaceholderText('Título')
        self.title.setAccessibleName('Título')
        self.title.setStyleSheet('QLineEdit{background:transparent;border:0;font-size:21px;font-weight:700;}')
        self.title.textEdited.connect(lambda _: self.wait.start())
        self.title.returnPressed.connect(lambda: self.hoja.setFocus())
        head.addWidget(self.title, 1)
        self.b_more = button('⋯', lambda: self.note and self.menu(self.note).exec(self.b_more.mapToGlobal(self.b_more.rect().bottomLeft())), 'Más')
        head.addWidget(self.b_more)
        col.addLayout(head)
        tools = QWidget()
        rio = Rio(tools, 4)
        self.hoja = Hoja()
        self.b_color = button('Color', self.color_menu, 'Color de la nota')
        for b in (button('☑ Tarea', self.hoja.boxes, 'Casillas para marcar (Ctrl+L)'), button('Título', self.hoja.heads, 'Hacer título la línea (Ctrl+T)'), button('Negrita', self.hoja.bold, 'Ctrl+B'), button('Foto…', self.photo_file, 'Añadir una foto. También puedes pegarla o soltarla'),
                  self.b_color, button('Flotar', self.floating, 'Sacarla a una ventanita encima de todo')):
            rio.addWidget(b)
        col.addWidget(tools)
        col.addWidget(self.hoja, 1)
        self.fotos = Fotos(self)
        self.fotos.hide()
        col.addWidget(self.fotos)
        self.tied = Unidas(self)
        col.addWidget(self.tied)
        self.fact = label('', 'muted')
        col.addWidget(self.fact)
        self.page = page
        self.split.addWidget(page)
        self.split.setSizes([300, 720])
        self.split.setStretchFactor(1, 1)
        box.addWidget(self.split, 1)
        self.wait = QTimer(self, singleShot=True, interval=700)
        self.wait.timeout.connect(self.keep)
        self.hoja.textChanged.connect(self.typed)
        self.hoja.photo.connect(self.photo)
        self.watch = QFileSystemWatcher(self)
        motor.folder().mkdir(parents=True, exist_ok=True)
        self.watch.addPath(str(motor.folder()))
        self.settle = QTimer(self, singleShot=True, interval=300)
        self.settle.timeout.connect(self.outside)
        self.watch.directoryChanged.connect(lambda _: self.settle.start())
        self.keys([('Ctrl+N', lambda: self.new()), ('Ctrl+F', self.search.setFocus), ('Ctrl+S', self.keep), ('Ctrl+L', self.hoja.boxes), ('Ctrl+T', self.hoja.heads), ('Ctrl+B', self.hoja.bold), ('Ctrl+W', self.close), ('Ctrl+Q', self.close)])
        self.fill()
        rows = self.list.rows.items
        self.show_note(rows[0]['nota'] if rows else None)

    # ----- la lista -----
    def fill(self):
        rows = []
        for n in motor.everything(self.search.text()):
            plain = re.sub(r'!\[[^\]]*\]\([^)]*\)|[#*>]|- \[[ xX]\]', '', n['texto'])
            rows.append({'ref': n['id'] or n['ruta'], 'titulo': ('★ ' if n['fija'] else '') + n['titulo'], 'detalle': (f"{n['faltan']} por hacer · " if n['faltan'] else '') + ' '.join(plain.split())[:140], 'color': motor.COLORS[n['color']], 'derecha': _when(n['at']), 'letra': '✓' if n['faltan'] else None, 'nota': n})
        self.list.put(rows)
        if self.note:
            self.list.choose(self.note['id'] or self.note['ruta'])

    def outside(self):
        """Ha cambiado algo en la carpeta: otra ventana, Obsidian, la IA…"""
        if not self.wait.isActive() and self.note and self.note.get('ruta'):
            fresh = motor.one(self.note['id'] or self.note['ruta'])
            if not fresh:
                self.note = None
                self.show_note(None)
            elif abs(fresh['at'] - self.note['at']) > .01:
                if fresh['texto'].rstrip() != self.hoja.toPlainText().rstrip() or fresh['titulo'] != self.title.text():
                    at = self.hoja.textCursor().position()
                    self.show_note(fresh)
                    c = self.hoja.textCursor()
                    c.setPosition(min(at, len(self.hoja.toPlainText())))
                    self.hoja.setTextCursor(c)
                else:
                    self.note = {**fresh, 'base': fresh['texto']}
        self.fill()
        for s in list(self.loose.values()):
            s.refresh()

    def narrow_list(self):
        self.list.setVisible(not self.list.isVisible())
        self.page.setVisible(self.width() >= 640 or not self.list.isVisible())

    # ----- la nota -----
    def show_note(self, note):
        self.keep()
        self.note = {**note, 'base': note['texto']} if note else None
        self.hoja.blockSignals(True)
        self.hoja.setPlainText(note['texto'].rstrip('\n') if note else '')
        self.hoja.blockSignals(False)
        self.title.setText(note['titulo'] if note and note.get('ruta') else '')
        self.dress_note()
        if self.width() < 640 and note:
            self.list.hide()
            self.page.show()
        self.setWindowTitle((note['titulo'] + ' — ' if note else '') + 'Notas')

    def dress_note(self):
        n = self.note
        self.fotos.put(self.hoja.toPlainText())
        self.tied.show_of(('nota', n['id'], n['titulo']) if n and n.get('id') else None)
        self.fact.setText(f"Guardada {_when(n['at'])} · {Path(n['ruta']).name}" if n and n.get('ruta') else 'Se guarda en cuanto escribas algo.')
        self.page.update()

    def typed(self):
        self.wait.start()
        self.fotos.put(self.hoja.toPlainText())

    def new(self, first=None, tie=None):
        self.show_note(None)
        self.list.selectionModel().clear()
        self.search.clear()
        if first or tie:
            self.title.setText(str((first or {}).get('titulo') or ''))
            self.hoja.setPlainText(str((first or {}).get('texto') or ''))
            self.keep()
            if tie and self.note:
                lazos.une(tie, ('nota', self.note['id'], self.note['titulo']))
                self.dress_note()
        (self.hoja if self.title.text() else self.title).setFocus()

    def keep(self):
        """Guardar, si hay algo que guardar."""
        self.wait.stop()
        text, title = self.hoja.toPlainText(), self.title.text().strip()
        if not self.note and not text.strip() and not title:
            return
        if self.note and text.rstrip() == self.note['base'].rstrip() and (not title or title == self.note['titulo']):
            return
        try:
            done = motor.save({**(self.note or {}), 'titulo': title, 'texto': text})
        except OSError as error:
            return self.say(f'No he podido guardar: {error.strerror}', 'Otra vez', self.keep, 20)
        if self.note and done['titulo'] != self.note['titulo']:
            lazos.llama('nota', done['id'], done['titulo'])
        self.note = {**done, 'base': done['texto']}
        if not self.title.hasFocus():
            self.title.setText(done['titulo'])
        self.setWindowTitle(done['titulo'] + ' — Notas')
        self.dress_note()
        self.fill()
        if done.get('choque'):
            self.say(f"Otro programa la había cambiado: esa versión está en «{done['choque']}».", seconds=15)
        return None

    def show_ref(self, ref):
        note = motor.one(ref)
        if not note:
            return self.say('Esa nota ya no está.')
        self.search.clear()
        self.show_note(note)
        self.list.choose(ref)
        return None

    def change(self, note, **what):
        self.keep()
        note = motor.one(note['id'] or note['ruta']) or note
        done = motor.save({**note, **what})
        if self.note and self.note['ruta'] == done['ruta']:
            self.note = {**done, 'base': done['texto']}
        self.fill()
        self.dress_note()
        return done

    def color_menu(self):
        if self.note:
            under(self.b_color, [(NAMES[k], lambda k=k: self.change(self.note, color=k), self.note['color'] == k) for k in motor.COLORS])

    def menu(self, n):
        ref = n['id'] or n['ruta']
        return fill(QMenu(self), [('Dejar arriba', lambda: self.change(n, fija=not n['fija']), n['fija']), ('Color', [(NAMES[k], lambda k=k: self.change(n, color=k), n['color'] == k) for k in motor.COLORS]), ('Flotar', lambda: (self.show_ref(ref), self.floating())),
                                  ('Llevar a', carry_rows(self, ('nota', n['id'], n['titulo']), n['titulo'] + '\n\n' + n['texto'], self.dress_note)) if n['id'] else ('Llevar a', None), ('Enviar por correo…', lambda: lazos.orden('correo.py', {'escribe': {'asunto': n['titulo'], 'texto': n['texto']}})),
                                  ('Abrir en el Editor', lambda: (self.keep(), casa.run(['/usr/bin/python', casa.HERE / 'editor.py', n['ruta']]))), ('Ver el archivo', lambda: casa.show_in_folder(n['ruta'])), None, ('Quitar', lambda: self.remove(n))])

    def remove(self, n):
        ref = n['id'] or n['ruta']
        if self.note and ref == (self.note['id'] or self.note['ruta']):
            self.keep()
            self.note = None
            self.hoja.blockSignals(True)
            self.hoja.setPlainText('')
            self.hoja.blockSignals(False)
            self.title.clear()
        if ref in self.loose:
            self.loose[ref].close()
        away = motor.bin(ref)
        self.fill()
        rows = self.list.rows.items
        self.show_note(rows[0]['nota'] if rows else None)
        if away:
            self.say('Nota quitada', 'Deshacer', lambda: (motor.back(*away), self.fill(), self.show_ref(ref)))

    def floating(self):
        self.keep()
        if not self.note:
            return self.say('Escribe algo primero.')
        ref = self.note['id'] or self.note['ruta']
        if ref in self.loose:
            return self.loose[ref].close()
        self.loose[ref] = Suelta(self, self.note)
        return None

    # ----- fotos -----
    def photo_file(self):
        for path in QFileDialog.getOpenFileNames(self, 'Añadir una foto', str(casa.special('Imágenes')), 'Imágenes (*.png *.jpg *.jpeg *.webp *.gif *.bmp)')[0]:
            self.photo(Path(path))

    def photo(self, what):
        if isinstance(what, Path) and not is_photo(what):
            self.hoja.insertPlainText(f'[{what.name}](file://{str(what).replace(" ", "%20")})')
            self.keep()
            if self.note:
                lazos.une(('nota', self.note['id'], self.note['titulo']), ('archivo', str(what), what.name))
                self.dress_note()
            return
        try:
            path = keep_photo(what)
        except (OSError, ValueError) as error:
            return self.say(str(error) if type(error) is ValueError else 'No he podido guardar esa foto.')
        c = self.hoja.textCursor()
        c.insertText(('' if c.atBlockStart() else '\n') + f'![{path.stem}](fotos/{path.name.replace(" ", "%20")})\n')

    # ----- lo demás -----
    def resizeEvent(self, event):
        super().resizeEvent(event)
        narrow = self.width() < 640
        self.b_list.setVisible(narrow)
        if not narrow:
            self.list.show()
            self.page.show()
        elif self.list.isVisible() and self.page.isVisible():
            self.list.setVisible(not self.note)
            self.page.setVisible(bool(self.note))

    def dressed(self):
        super().dressed()
        self.hoja.tinta.dress()
        self.fill()

    def hands(self):
        def step(way):
            rows = self.list.rows.items
            if rows:
                k = self.list.currentIndex().row()
                self.list.setCurrentIndex(self.list.rows.index((k + way) % len(rows)))
        return {'siguiente': ('Nota siguiente', lambda: step(1)), 'anterior': ('Nota anterior', lambda: step(-1))}

    def on_view(self):
        return {'titulo': self.title.text() or 'Nota nueva', 'texto': self.hoja.toPlainText()[:20000], 'seleccion': self.hoja.textCursor().selectedText().replace('\u2029', '\n'), 'archivo': self.note['ruta'] if self.note else ''}

    def do(self, what):
        text = str(what.get('texto', ''))[:20000]
        if what['op'] not in ('nota', 'escribe') or not text.strip():
            return super().do(what)
        c = self.hoja.textCursor()
        c.movePosition(QTextCursor.MoveOperation.End)
        c.insertText(('\n' if self.hoja.toPlainText().strip() else '') + text)
        return 'Añadido al final de la nota. Con Ctrl+Z se quita.'

    def leaving(self):
        self.keep()
        if self.loose and self.isVisible():              # las que flotan siguen; el programa espera por ellas
            self.hide()
            return False
        return True


def _when(at):
    from buscador_motor import _day
    return 'ahora' if time.time() - at < 60 else _day(at)


class Programa(casa.Programa):
    app_id, key, name = APP, 'notas', 'Notas'

    def open(self, what):
        w = self.windows[0] if self.windows else self.add(Ventana(self))
        w.show()
        w.activateWindow()
        for path in what:
            p = Path(path)
            if p.parent == motor.folder() and p.exists():
                w.show_ref(str(p))
            elif p.is_file() and p.suffix.lower() in ('.md', '.txt') and p.stat().st_size < 3_000_000:
                w.new({'titulo': p.stem, 'texto': p.read_text(errors='replace')}, ('archivo', str(p), p.name))
        return w

    def order(self, text):
        w = self.open([])
        with contextlib.suppress(ValueError, AttributeError):
            row = json.loads(text)
            if row.get('abre'):
                w.show_ref(str(row['abre']))
            elif row.get('nueva') is not None:
                w.new(row['nueva'], tuple(row['une']) if row.get('une') else None)
            elif row.get('rapida'):
                w.new()

    def restore(self, _rows):
        self.open([])


if __name__ == '__main__':
    sys.exit(casa.start(Programa))
